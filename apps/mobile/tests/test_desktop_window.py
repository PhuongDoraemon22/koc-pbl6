"""Regression for the mobile preview footer sitting behind the Windows taskbar."""

import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

from apps.mobile.koc_ai_mobile.desktop import fitted_bounds

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    "outer,work",
    [
        ((689, -48, 1232, 1099), (0, 0, 1920, 1020)),  # User's 125% display.
        ((0, 0, 630, 1367), (0, 0, 1920, 1020)),  # Larger physical window at 150%.
        ((-1750, -30, -1200, 1200), (-1920, 0, 0, 1040)),  # Left-hand monitor.
        ((0, -100, 600, 1100), (60, 40, 1920, 1080)),  # Side/top taskbars.
        ((0, 0, 800, 1100), (0, 0, 1024, 720)),
        ((0, 0, 800, 1100), (0, 0, 12, 10)),
    ],
)
def test_outer_window_fits_monitor_work_area(outer, work):
    x, y, width, height = fitted_bounds(outer, work)
    assert work[0] <= x < x + width <= work[2]
    assert work[1] <= y < y + height <= work[3]
    assert width <= outer[2] - outer[0] and height <= outer[3] - outer[1]


def test_fitting_window_keeps_user_size_and_position():
    assert fitted_bounds((100, 80, 520, 800), (0, 0, 1920, 1020)) == (100, 80, 420, 720)


NATIVE_PROBE = r"""
import ctypes
from ctypes import wintypes
from kivy.config import Config
Config.set("graphics", "window_state", "hidden")
Config.set("graphics", "width", "420")
Config.set("graphics", "height", "1200")
Config.set("graphics", "minimum_width", "320")
Config.set("graphics", "minimum_height", "560")
for name in ("wm_pen", "wm_touch"):
    Config.remove_option("input", name)
from kivy.base import EventLoop
from kivy.core.window import Window
from apps.mobile.koc_ai_mobile.widgets.core import NavItem, Text
import httpx
from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient
from apps.mobile.koc_ai_mobile.desktop import fit_window_to_work_area

class Monitor(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("screen", wintypes.RECT),
                ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
api = ctypes.WinDLL("user32")
api.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
api.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
api.MonitorFromWindow.restype = wintypes.HANDLE
api.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Monitor)]
api.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
api.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
api.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))

def no_network(request):
    raise AssertionError("Window sizing must not send API requests")

app = MobileApp(api=ApiClient(MobileConfig(), transport=httpx.MockTransport(no_network)))
try:
    app._run_prepare()
    app.state.profile = {"id": "qa-owner", "role": "marketing", "company_id": "qa-company", "is_active": True}
    app.view = "campaigns"
    app.paint()
    import time
    for _ in range(30):
        EventLoop.idle()
        time.sleep(0.01)
    hwnd = Window.get_window_info().window
    rect, monitor = wintypes.RECT(), Monitor()
    monitor.size = ctypes.sizeof(monitor)
    assert api.GetWindowRect(hwnd, ctypes.byref(rect))
    assert api.GetMonitorInfoW(api.MonitorFromWindow(hwnd, 2), ctypes.byref(monitor))
    area = monitor.work
    assert area.left <= rect.left < rect.right <= area.right, (rect.left, rect.right, area.left, area.right)
    assert area.top <= rect.top < rect.bottom <= area.bottom, (rect.top, rect.bottom, area.top, area.bottom)
    labels = ("Chiến dịch", "KOC", "Hộp thư", "Tài khoản")
    nav = [w for w in app.root.walk() if isinstance(w, NavItem)]
    assert len(nav) == 4
    for w in nav:
        label = next(c for c in w.children if isinstance(c, Text))
        assert label.text in labels
        assert w.y >= 0 and w.top <= app.root.height + 1, (label.text, w.y, w.top, app.root.height)
        assert label.texture_size[1] <= w.height, (label.text, label.texture_size, w.height)
        assert label.width <= w.width and label.height <= w.height
    assert not fit_window_to_work_area(Window), "An already fitted window must stay unchanged"
    print("PASS: physical window within monitor work area; all four navigation buttons visible")
finally:
    app.stop()
    Window.close()
"""


@pytest.mark.skipif(
    sys.platform != "win32" or find_spec("kivy") is None,
    reason="Native Windows/Kivy regression",
)
def test_native_oversized_startup_keeps_footer_above_taskbar(tmp_path):
    env = {
        **os.environ,
        "KIVY_NO_ARGS": "1",
        "KIVY_NO_FILELOG": "1",
        "KIVY_HOME": str(tmp_path / "kivy"),
    }
    result = subprocess.run(
        [sys.executable, "-c", NATIVE_PROBE],
        check=False,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
