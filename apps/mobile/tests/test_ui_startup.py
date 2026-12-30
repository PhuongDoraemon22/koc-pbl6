"""Fresh-process regression for the Windows DPI/font-scale initialization bug."""

from importlib.util import find_spec
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[3]
PROBE = r"""
import sys
from kivy.config import Config

Config.set("graphics", "window_state", "hidden")
Config.set("graphics", "width", "420")
Config.set("graphics", "height", "880")
for provider in ("wm_pen", "wm_touch"):
    Config.remove_option("input", provider)

from kivy.core.window import Window

# Emulate a display's initial DPI, not a DPI-change event that would initialize
# all metrics early and conceal the startup bug. No scale is forced in the app.
Window.funbind("dpi", Window._reset_metrics_dpi)
Window.dpi = float(sys.argv[1])

import httpx
from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient
from kivy.base import EventLoop
from kivy.uix.label import Label

def no_network(request):
    raise AssertionError("Startup must not send API requests")

api = ApiClient(MobileConfig(), transport=httpx.MockTransport(no_network))
app = MobileApp(api=api)
try:
    app._run_prepare()
    expected = float(sys.argv[2])
    for key in ("login", "email", "password"):
        actual = app.controls[key].font_size
        assert abs(actual - expected) < 0.01, (key, actual, expected)
    for _ in range(20):
        EventLoop.idle()
    labels = [w for w in app.root.walk() if isinstance(w, Label) and w.text]
    assert len(labels) >= 8
    for label in labels:
        assert label.font_size > 0, (label.text, label.font_size)
        label.texture_update()
        assert label.texture_size[1] >= 10, (label.text, label.texture_size)
    print("Startup text visible; expected input font:", expected)
finally:
    app.stop()
    Window.close()
"""


@pytest.mark.skipif(
    sys.platform != "win32" or find_spec("kivy") is None,
    reason="Native Windows/Kivy startup regression",
)
@pytest.mark.parametrize(
    "dpi,fontscale",
    [(0, None), (96, None), (144, None), (192, None), (144, 0.85), (144, 1.2)],
)
def test_startup_renders_positive_scaled_text_in_fresh_process(
    tmp_path, dpi, fontscale
):
    env = os.environ.copy()
    for key in ("KIVY_DPI", "KIVY_METRICS_DENSITY", "KIVY_METRICS_FONTSCALE"):
        env.pop(key, None)
    env.update(
        KIVY_NO_ARGS="1",
        KIVY_NO_FILELOG="1",
        KIVY_HOME=str(tmp_path / "kivy"),
    )
    if fontscale is not None:
        env["KIVY_METRICS_FONTSCALE"] = str(fontscale)
    expected = 14 * (dpi / 96 if dpi > 0 else 1) * (fontscale or 1)
    result = subprocess.run(
        [sys.executable, "-c", PROBE, str(dpi), str(expected)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
