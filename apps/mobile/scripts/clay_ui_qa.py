"""Native clay layout/interaction checks with in-memory HTTP fixtures only."""

import argparse
import json
import os
import time
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ.update(
    KIVY_NO_ARGS="1",
    KIVY_NO_FILELOG="1",
    KIVY_HOME=str(ROOT / ".local/kivy-clay-qa"),
    KIVY_DPI="96",
    KIVY_METRICS_DENSITY="1",
    KIVY_METRICS_FONTSCALE="1",
)
from kivy.config import Config

Config.set("graphics", "window_state", "hidden")
Config.set("graphics", "width", "420")
Config.set("graphics", "height", "880")
import httpx
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView

from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient
from apps.mobile.koc_ai_mobile.state.collaboration import can_browse
from apps.mobile.koc_ai_mobile.widgets.core import IconButton, NavItem, Text


def tick(count=12):
    for _ in range(count):
        EventLoop.idle()
        time.sleep(0.005)


def until(predicate):
    end = time.monotonic() + 12
    while time.monotonic() < end:
        tick(1)
        if predicate():
            tick()
            return
    raise AssertionError("Mobile did not reach the expected state")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", action="store_true")
    args = parser.parse_args()
    profile = {
        "id": "qa-user",
        "company_id": "qa-company",
        "role": "marketing",
        "full_name": "Người làm sáng tạo",
        "email": "mobile-qa@example.org",
        "is_active": True,
    }
    campaign = {
        "id": "00000000-0000-4000-8000-000000000001",
        "name": "Một ngày xanh, ngàn câu chuyện mới",
        "status": "running",
        "objective": "Kể câu chuyện thương hiệu qua những góc nhìn mới.",
        "total_budget_million": 30,
        "reserve_budget_million": 3,
        "start_date": "2026-11-01",
        "end_date": "2026-11-21",
        "metadata": {},
    }
    detail = {
        "campaign": campaign,
        "finance": {
            "commitment_million": 12,
            "expenses_million": 5,
            "checks": [{"title": "Kế hoạch và ngân sách đã sẵn sàng", "ok": True}],
        },
        "scenarios": [
            {"name": "Câu chuyện từ trải nghiệm", "estimated_cost_million": 30}
        ],
        "tasks": [
            {
                "title": "Hoàn thiện thông điệp mở đầu của chiến dịch",
                "due_date": "2026-11-05",
            }
        ],
        "milestones": [],
        "members": [],
        "conditions": [],
        "questions": [],
        "sla": [],
        "approvals": [
            {
                "packet_no": 1,
                "id": "qa-packet",
                "status": "waiting",
                "current_level": "level_1",
                "submitted_at": "2026-11-01",
            }
        ],
    }
    requests = []
    offline = False

    def handler(request):
        requests.append((request.method, request.url.path))
        if offline:
            raise httpx.ConnectError("Fixture offline", request=request)
        path = request.url.path
        if path == "/auth/login":
            return httpx.Response(
                200, headers={"set-cookie": "koc_csrf=fixture; Path=/"}, text="login"
            )
        if path == "/api/v1/auth/login":
            assert request.headers["x-csrf-token"] == "fixture"
            if json.loads(request.content)["password"] != "Fixture@123":
                return httpx.Response(
                    401, json={"message": "Email hoặc mật khẩu chưa đúng."}
                )
            return httpx.Response(200, json={"message": "OK"})
        if path == "/api/v1/auth/me":
            return httpx.Response(200, json={"profile": profile})
        if path in ("/api/v1/studio/campaigns", "/api/v1/studio/portfolio"):
            query = request.url.params
            items = [deepcopy(campaign)]
            if (
                query.get("search")
                and query["search"].lower() not in campaign["name"].lower()
            ):
                items = []
            if query.get("status") and query["status"] != campaign["status"]:
                items = []
            return httpx.Response(
                200,
                json={"items": items, "total": len(items), "page": 1, "page_size": 12},
            )
        if path.endswith("/workflow"):
            return httpx.Response(200, json=deepcopy(detail))
        if path in ("/api/v1/studio", "/api/v1/dashboard"):
            return httpx.Response(
                200,
                json={
                    "notifications": [
                        {
                            "title": "Brief đã có phản hồi",
                            "body": "Cùng xem lại thông điệp và kết nối với cả đội.",
                            "created_at": "2026-11-01",
                        }
                    ]
                },
            )
        if path == "/api/v1/auth/logout":
            return httpx.Response(200, json={"message": "OK"})
        raise AssertionError(f"Unexpected fixture request: {request.method} {path}")

    app = MobileApp(
        api=ApiClient(MobileConfig(), transport=httpx.MockTransport(handler))
    )
    output = ROOT / "test-results/mobile-clay"
    output.mkdir(parents=True, exist_ok=True)
    layouts = []

    def check(name):
        tick(20)
        for widget in app.root.walk():
            if isinstance(widget.parent, FloatLayout) and widget.size_hint_y is None:
                assert widget.height <= widget.parent.height + 1, (
                    name,
                    "Artwork copy overflow",
                    widget.height,
                    widget.parent.height,
                )
            if isinstance(widget, Image):
                assert widget.texture, (name, "Missing image", widget.source)
            if isinstance(widget, Label) and widget.text:
                assert widget.font_size > 0 and widget.texture_size[1] >= 10, (
                    name,
                    widget.text,
                )
            if (
                isinstance(widget, Text)
                and isinstance(widget.parent, BoxLayout)
                and widget.parent.orientation == "horizontal"
            ):
                assert widget.height <= widget.parent.height + 2, (
                    name,
                    widget.text,
                    widget.height,
                    widget.parent.height,
                )
            if (
                isinstance(widget, ScrollView)
                and widget.do_scroll_y
                and widget.children
            ):
                assert widget.children[0].width <= widget.width + 1, (
                    name,
                    "Horizontal overflow",
                )
        nav = [w for w in app.root.walk() if isinstance(w, NavItem)]
        assert not nav or len(nav) == (4 if can_browse(app.state.profile) else 3)
        for item in nav:
            assert item.width >= 56, (name, "Navigation target too narrow")
        if args.screenshots:
            app.root.export_to_png(str(output / f"{name}-{round(Window.width)}.png"))
        layouts.append({"view": name, "width": Window.width, "height": Window.height})

    def sizes(name):
        for width, height in ((320, 640), (390, 844), (420, 880), (768, 1024)):
            ratio = Window.width / Window.system_size[0]
            Window.size = (round(width / ratio), round(height / ratio))
            tick()
            check(name)

    try:
        app._run_prepare()
        sizes("login")
        assert requests == [], "Rendering the login screen must not call any API"
        app.show_server_settings()
        tick()
        popup = next(w for w in Window.children if isinstance(w, ModalView))
        popup.dismiss()
        tick()
        eye = next(
            w
            for w in app.root.walk()
            if isinstance(w, IconButton) and w.title == "Hiện hoặc ẩn mật khẩu"
        )
        eye.dispatch("on_release")
        assert not app.controls["password"].password
        eye.dispatch("on_release")
        app.controls["email"].text = profile["email"]
        app.controls["password"].text = "incorrect"
        app.controls["login"].dispatch("on_release")
        until(lambda: not app.busy and bool(app.error))
        assert app.controls["password"].text == ""
        sizes("login-error")
        app.controls["password"].text = "Fixture@123"
        app.controls["login"].dispatch("on_release")
        until(lambda: app.view == "campaigns" and not app.busy and bool(app.state.page))
        sizes("campaigns")
        app.controls["status"].is_open = True
        tick()
        assert len(app.controls["status"]._dropdown.container.children) > 1
        app.controls["status"].is_open = False
        app.controls["search"].text = "Không có tên này"
        app.controls["search"].dispatch("on_text_validate")
        until(lambda: not app.busy and app.state.page.get("total") == 0)
        sizes("empty")
        app.search_campaigns("")
        until(lambda: not app.busy and app.state.page.get("total") == 1)
        app.open_campaign(campaign["id"])
        until(lambda: not app.busy and bool(app.state.detail))
        for tab in ("overview", "plan", "tasks", "approvals"):
            count = len(requests)
            app.change_detail_tab(tab)
            sizes("detail-" + tab)
            assert len(requests) == count, (
                "Changing presentation tabs must not call the API"
            )
        app.navigate("notifications")
        until(lambda: not app.busy and bool(app.state.notifications))
        sizes("notifications")
        app.navigate("account")
        sizes("account")
        offline = True
        app.load_campaigns()
        until(lambda: not app.busy and bool(app.error))
        sizes("offline")
        offline = False
        app.logout()
        until(lambda: not app.busy and app.view == "login")
        assert not app.state.profile and not app.api.http.cookies
        report = {
            "layouts": layouts,
            "requests": len(requests),
            "screenshots_saved": len(layouts) if args.screenshots else 0,
        }
        (output / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            f"PASS: {len(layouts)} native layouts; login, errors, search, dropdown, tabs, navigation and logout. No live services used."
        )
    finally:
        app.stop()
        Window.close()


if __name__ == "__main__":
    main()
