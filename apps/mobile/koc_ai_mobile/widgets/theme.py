from pathlib import Path

from kivy.core.text import LabelBase
from kivy.metrics import Metrics
from kivy.utils import get_color_from_hex

ASSETS = Path(__file__).resolve().parents[1] / "assets"
# Initialize both factors before sp() conversions. The public fontscale setter
# also syncs Kivy 2.3.1's cache when an environment override bypasses its getter.
if Metrics.density <= 0:
    Metrics.density = 1
Metrics.fontscale = Metrics.fontscale if Metrics.fontscale > 0 else 1
# Match the web's default clay palette (apps/web/static/css/clay.css).
BG = get_color_from_hex("#eee5f5")
PAPER = get_color_from_hex("#fff9f4")
WELL = get_color_from_hex("#f4ebf1")
INK = get_color_from_hex("#43364f")
MUTED = get_color_from_hex("#76677e")
PURPLE = get_color_from_hex("#7a54ae")
LAVENDER = get_color_from_hex("#e5d8f3")
MINT = get_color_from_hex("#dce9d7")
PINK = get_color_from_hex("#f6d8e2")
YELLOW = get_color_from_hex("#fae9c4")
PEACH = get_color_from_hex("#f9d9cb")
BLUE = get_color_from_hex("#dce6f2")
EDGE = get_color_from_hex("#ac8ac329")
SHADOW = get_color_from_hex("#6e488c26")
ERROR = get_color_from_hex("#8b3649")
WHITE = [1, 1, 1, 1]


def register_fonts():
    LabelBase.register(
        "Vietnam",
        fn_regular=str(ASSETS / "fonts/BeVietnamPro-Regular.ttf"),
        fn_bold=str(ASSETS / "fonts/BeVietnamPro-Bold.ttf"),
    )
    LabelBase.register(
        "Studio",
        fn_regular=str(ASSETS / "fonts/Nunito-SemiBold.ttf"),
        fn_bold=str(ASSETS / "fonts/Nunito-ExtraBold.ttf"),
    )


def state_color(value):
    if value in ("running", "approved", "confirmed", "completed"):
        return MINT
    if value in ("waiting", "waiting_approval", "waiting_high_approval", "open"):
        return YELLOW
    if value in ("rejected", "revision_required", "reopened"):
        return PINK
    return LAVENDER
