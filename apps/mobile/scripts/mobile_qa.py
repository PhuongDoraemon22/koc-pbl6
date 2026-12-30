"""Native Kivy rendering + real FastAPI/CSRF + disposable PostgreSQL, never Supabase."""

import os
from pathlib import Path
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
os.environ["KIVY_NO_ARGS"] = "1"
os.environ["KIVY_NO_FILELOG"] = "1"
os.environ["KIVY_HOME"] = str(ROOT / ".local/kivy-qa")
from kivy.config import Config

Config.set("graphics", "window_state", "hidden")
Config.set("graphics", "width", "390")
Config.set("graphics", "height", "844")
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.metrics import Metrics
from kivy.logger import Logger

Logger.setLevel("INFO")
from kivy.uix.button import Button
from kivy.uix.label import Label
from PIL import Image, ImageStat
import httpx

from apps.backend.app.core.config import Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignService
from apps.backend.scripts.browser_qa import BrowserDashboard
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import FakeAuth, PROFILE
from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient
from apps.mobile.koc_ai_mobile.widgets.core import IconButton, Text
from apps.mobile.tests.test_api_client import FastAPITransport


class Transport(FastAPITransport):
    offline = False
    expired = False

    def handle_request(self, request):
        if self.offline:
            raise httpx.ConnectError("Simulated offline", request=request)
        if self.expired and request.url.path.startswith("/api/v1/studio/"):
            self.expired = False
            return httpx.Response(401, json={"message": "Phiên đăng nhập đã hết hạn."})
        return super().handle_request(request)


def tick(count=8):
    for _ in range(count):
        EventLoop.idle()
        time.sleep(0.01)


def until(predicate, timeout=20):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        tick(1)
        if predicate():
            tick(5)
            return
    raise AssertionError("Native UI did not reach expected state")


def main():
    backend = create_app(Settings(session_secret="native-mobile-qa-only"))
    auth = FakeAuth()
    auth.profile.update(company_id=str(uuid4()), full_name="Người làm sáng tạo")
    studio = FakeStudio(auth.profile)
    bridge = PostgresBridge(auth, studio)
    backend.state.auth, backend.state.studio, backend.state.dashboard = (
        auth,
        studio,
        BrowserDashboard(),
    )
    backend.state.campaign_workflows = CampaignService(bridge)
    transport = Transport(backend)
    client = ApiClient(MobileConfig(), transport=transport)
    app = MobileApp(api=client)
    output = ROOT / "test-results"
    output.mkdir(exist_ok=True)

    def shot(name, width=390, height=844):
        ratio = Window.width / Window.system_size[0]
        Window.size = (round(width / ratio), round(height / ratio))
        tick(15)
        target = output / f"mobile-native-{name}-{width}.png"
        app.root.export_to_png(str(target))
        with Image.open(target) as image:
            assert (image.width, image.height) == tuple(map(round, Window.size))
            assert max(ImageStat.Stat(image.convert("RGB")).var) > 100, (
                "Blank native canvas"
            )
        # Text is allowed beyond the viewport only inside scrollable content, not its own row.
        for widget in app.root.walk():
            if isinstance(widget, Label) and widget.text:
                assert widget.font_size > 0, (name, widget.text, widget.font_size)
                assert widget.texture_size[1] >= 10, (
                    name,
                    widget.text,
                    widget.texture_size,
                )
            if (
                isinstance(widget, Text)
                and widget.parent
                and widget.parent.orientation == "horizontal"
            ):
                assert widget.height <= widget.parent.height + 2, (
                    name,
                    widget.text,
                    widget.height,
                    widget.parent.height,
                )

    def sign_in():
        app.controls["email"].text = PROFILE["email"]
        app.controls["password"].text = "Valid@123"
        app.controls["login"].dispatch("on_release")
        until(
            lambda: (
                not app.busy
                and app.view == "campaigns"
                and app.state.page.get("total") == 14
            )
        )

    try:
        app._run_prepare()
        assert Metrics.density > 0
        tick(20)
        for width, height in [(320, 640), (390, 844), (420, 880)]:
            shot("login", width, height)
        app.controls["email"].text = PROFILE["email"]
        app.controls["password"].text = "wrong"
        app.controls["login"].dispatch("on_release")
        until(lambda: not app.busy and bool(app.error))
        assert "mật khẩu" in app.error and not app.state.profile
        assert app.controls["password"].text == ""
        sign_in()
        for width, height in [(320, 640), (390, 844), (768, 1024)]:
            shot("campaigns", width, height)
        next(
            w
            for w in app.root.walk()
            if isinstance(w, IconButton) and w.title == "Trang sau"
        ).dispatch("on_release")
        until(lambda: not app.busy and app.state.filters.page == 2)
        assert len(app.state.page["items"]) == 2
        app.controls["search"].text = "Không có tên này"
        app.controls["search"].dispatch("on_text_validate")
        until(lambda: not app.busy and app.state.page.get("total") == 0)
        shot("empty")
        app.controls["search"].text = ""
        app.controls["search"].dispatch("on_text_validate")
        until(lambda: not app.busy and app.state.page.get("total") == 14)
        app.open_campaign(app.state.page["items"][0]["id"])
        until(lambda: not app.busy and bool(app.state.detail))
        for tab in ["overview", "plan", "tasks", "approvals"]:
            app.change_detail_tab(tab)
            for width, height in [(320, 640), (390, 844), (768, 1024)]:
                shot("detail-" + tab, width, height)
        app._keyboard(None, 27)
        until(lambda: not app.busy and app.view == "campaigns")
        transport.offline = True
        app.load_campaigns()
        until(lambda: not app.busy and bool(app.error))
        shot("offline")
        transport.offline = False
        next(
            w for w in app.root.walk() if isinstance(w, Button) and w.text == "Thử lại"
        ).dispatch("on_release")
        until(lambda: not app.busy and not app.error)
        app.navigate("notifications")
        until(lambda: not app.busy and bool(app.state.notifications))
        shot("inbox")
        app.navigate("account")
        shot("account")
        transport.offline = True
        app.logout()
        until(lambda: not app.busy and app.view == "login")
        assert (
            not app.state.profile
            and not app.state.page
            and not app.state.detail
            and not client.http.cookies
        )
        assert "Chưa xác nhận" in app.notice
        transport.offline = False
        sign_in()
        transport.expired = True
        app.load_campaigns()
        until(lambda: not app.busy and app.view == "login")
        assert not app.state.profile and not app.state.page
        manager = next(a for a in bridge.actors if a["role"] == "marketing_manager")
        auth.profile.update(manager)
        sign_in()
        app.open_campaign(app.state.page["items"][0]["id"])
        until(lambda: not app.busy and bool(app.state.detail))
        assert app.state.detail["role"] == "marketing_manager"
        shot("manager-detail")
        print(
            "Native mobile QA passed: actual Kivy canvas, Vietnamese text, login/CSRF, real PostgreSQL workflow, filtering, pagination, detail tabs, inbox, offline/logout/expiry, 320/390/420/768 widths. No Supabase writes."
        )
    finally:
        app.stop()
        bridge.close()
        Window.close()


if __name__ == "__main__":
    main()
