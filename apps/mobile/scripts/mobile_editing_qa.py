"""Hidden native UI checks against an in-memory API; never connects to Supabase."""

import os
import time
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
os.environ["KIVY_NO_ARGS"] = "1"
os.environ["KIVY_NO_FILELOG"] = "1"
os.environ["KIVY_HOME"] = str(ROOT / ".local/kivy-editing-qa")

from kivy.config import Config

Config.set("graphics", "window_state", "hidden")
Config.set("graphics", "width", "390")
Config.set("graphics", "height", "844")
for provider in ("wm_pen", "wm_touch"):
    Config.remove_option("input", provider)

from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.uix.label import Label

from apps.backend.app.modules.studio.campaigns import CampaignCommand
from apps.backend.app.modules.studio.schemas import CampaignDraft, CampaignUpdate
from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.services.api_client import ApiError
from apps.mobile.tests.test_editing import KOC, OWNER, PROFILE_DATA, context


class MemoryApi:
    def __init__(self):
        self.data = context()
        self.data.update(
            finance={"commitment_million": 0, "expenses_million": 0, "checks": []},
            scenarios=[],
            conditions=[],
            approvals=[],
            questions=[],
            sla=[],
            actuals=[],
            performance=[],
        )
        self.data["campaign"]["brief"] = "Brief hiện tại"
        self.receipts = {}
        self.calls = []
        self.timeout_once = False
        self.expired = False
        self.counter = 0

    def bump(self):
        self.counter += 1
        self.data["campaign"]["updated_at"] = (
            f"2026-10-20T01:{self.counter:02}:00+00:00"
        )

    def login(self, *_):
        return deepcopy(PROFILE_DATA)

    def campaigns(self, filters):
        return {
            "items": [deepcopy(self.data["campaign"])],
            "page": 1,
            "page_size": 12,
            "total": 1,
        }

    def campaign_options(self):
        return {"brands": []}

    def campaign_draft(self, campaign_id):
        return {"campaign": deepcopy(self.data["campaign"]), "brands": []}

    def campaign(self, campaign_id):
        return deepcopy(self.data)

    manual = campaign

    def create_campaign(self, body):
        parsed = CampaignDraft.model_validate(body)
        self.data["campaign"].update(id=str(parsed.request_id), name=parsed.name)
        self.bump()
        return {"campaign": deepcopy(self.data["campaign"])}

    def update_campaign(self, campaign_id, body):
        parsed = CampaignUpdate.model_validate(body)
        if body["expected_updated_at"] != self.data["campaign"]["updated_at"]:
            raise ApiError("Chiến dịch vừa thay đổi.", 409)
        self.data["campaign"]["name"] = parsed.name
        self.bump()
        return {"campaign": deepcopy(self.data["campaign"])}

    def campaign_command(self, campaign_id, body):
        self.calls.append(deepcopy(body))
        if self.expired:
            raise ApiError("Phiên đã hết hạn.", 401)
        parsed = CampaignCommand.model_validate(body)
        if body["request_id"] in self.receipts:
            return deepcopy(self.receipts[body["request_id"]])
        if body["expected_updated_at"] != self.data["campaign"]["updated_at"]:
            raise ApiError("Chiến dịch vừa thay đổi.", 409)
        action, payload = parsed.action, parsed.payload
        if action in ("task_save", "milestone_save", "content_save"):
            key = {
                "task_save": "tasks",
                "milestone_save": "milestones",
                "content_save": "content",
            }[action]
            old = next(
                (r for r in self.data[key] if r["id"] == payload.get("id")), None
            )
            if old:
                old.update(payload)
            else:
                self.data[key].append(
                    {
                        **payload,
                        "id": str(uuid4()),
                        "status": "assigned" if action == "content_save" else "open",
                        "completed_at": None,
                    }
                )
        elif action in ("task_toggle", "milestone_toggle"):
            key = "tasks" if action == "task_toggle" else "milestones"
            old = next(r for r in self.data[key] if r["id"] == payload["id"])
            old["completed_at"] = (
                self.data["campaign"]["updated_at"] if payload["done"] else None
            )
        elif action == "content_stage":
            next(r for r in self.data["content"] if r["id"] == payload["id"]).update(
                status=payload["status"]
            )
        elif action in ("actual_save", "performance_add"):
            self.data["actuals" if action == "actual_save" else "performance"].append(
                {"id": str(uuid4()), **payload}
            )
        self.bump()
        result = {"campaign": deepcopy(self.data["campaign"])}
        self.receipts[body["request_id"]] = deepcopy(result)
        if self.timeout_once:
            self.timeout_once = False
            raise ApiError("Mất phản hồi sau khi lưu.")
        return result

    def close(self):
        pass


def tick(count=5):
    for _ in range(count):
        EventLoop.idle()
        time.sleep(0.01)


def until(predicate, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        tick(1)
        if predicate():
            tick(4)
            return
    raise AssertionError("Native UI did not reach the expected state")


def main():
    api = MemoryApi()
    app = MobileApp(api=api)
    output = ROOT / "test-results/mobile-editing"
    output.mkdir(parents=True, exist_ok=True)

    def shot(name, width=390):
        ratio = Window.width / Window.system_size[0]
        Window.size = (round(width / ratio), round(844 / ratio))
        tick(10)
        for widget in app.root.walk():
            if isinstance(widget, Label) and widget.text:
                assert widget.font_size > 0 and widget.texture_size[1] > 0, (
                    name,
                    widget.text,
                )
                assert widget.width <= app.root.width + 1, (
                    name,
                    widget.text,
                    widget.width,
                )
        app.root.export_to_png(str(output / f"{name}-{width}.png"))

    def set_values(**values):
        for key, value in values.items():
            app.editor["values"][key] = value
        app.paint()

    def save():
        app.save_editor()
        try:
            until(
                lambda: not app.busy and app.view == "detail" and bool(app.state.detail)
            )
        except AssertionError:
            raise AssertionError((app.view, app.error, app.editor)) from None

    try:
        app._run_prepare()
        app.controls["email"].text = "mobile@qa.org"
        app.controls["password"].text = "Test password"
        app.do_login()
        until(lambda: app.view == "campaigns" and not app.busy and app.state.page)
        app.controls["create_campaign"].dispatch("on_release")
        until(lambda: app.view == "editor" and not app.busy)
        app.controls["name"].text = "Chiến dịch trên mobile"
        app.controls["product"].text = "Sản phẩm"
        app.controls["industry"].text = "Làm đẹp"
        app.controls["objective"].text = "Tăng nhận diện"
        assert app.editor["values"]["name"] == "Chiến dịch trên mobile"
        app.editor["values"]["total_budget_million"] = "50,25"
        for step in range(4):
            app.editor["step"] = step
            app.paint()
            for width in (320, 390, 420, 768):
                shot(f"campaign-step-{step + 1}", width)
        save()
        assert api.data["campaign"]["name"] == "Chiến dịch trên mobile"
        app.open_campaign_editor(editing=True)
        until(lambda: app.view == "editor" and not app.busy)
        set_values(name="Chiến dịch đã sửa")
        save()
        assert api.data["campaign"]["name"] == "Chiến dịch đã sửa"

        app.change_detail_tab("tasks")
        app.open_editor("task_save", "Thêm công việc")
        assert "title" in app.controls and "save" in app.controls
        set_values(
            title="Chuẩn bị nội dung tiếng Việt",
            assigned_to=OWNER,
            due_date="25/10/2026",
        )
        shot("task-form", 320)
        save()
        task = app.state.detail["tasks"][0]
        app.open_editor("task_save", "Sửa công việc", task)
        set_values(title="Công việc đã cập nhật")
        save()
        task = app.state.detail["tasks"][0]
        app.open_editor("task_toggle", "Cập nhật tiến độ", task)
        set_values(done=True)
        save()
        assert app.state.detail["tasks"][0]["completed_at"]
        app.open_editor("milestone_save", "Thêm mốc")
        set_values(title="Ngày ra mắt")
        save()

        app.change_detail_tab("content")
        app.open_editor("content_save", "Tạo nội dung")
        set_values(
            title="Video giới thiệu",
            campaign_koc_id=KOC,
            caption="Nội dung có dấu tiếng Việt",
            publish_time="18:30",
        )
        shot("content-form", 390)
        save()
        item = app.state.detail["content"][0]
        app.open_editor("content_save", "Sửa nội dung", item)
        set_values(title="Video đã cập nhật")
        save()
        assert app.state.detail["content"][0]["title"] == "Video đã cập nhật"
        app.open_editor(
            "content_stage",
            "Nộp kiểm tra",
            app.state.detail["content"][0],
            stage="submitted",
        )
        save()
        assert app.state.detail["content"][0]["status"] == "submitted"

        app.change_detail_tab("results")
        app.open_editor("actual_save", "Nhập kết quả")
        set_values(
            source="TikTok Analytics",
            views="0",
            likes="1",
            comments="2",
            shares="3",
            saves="4",
        )
        app.editor["step"] = 1
        app.paint()
        shot("actual-form", 320)
        api.timeout_once = True
        app.save_editor()
        until(lambda: not app.busy and bool(app.editor) and app.editor["uncertain"])
        original_body = deepcopy(api.calls[-1])
        app.set_editor_value("views", "999")
        assert app.editor["values"]["views"] == "0"
        shot("timeout-retains-form", 390)
        save()
        assert api.calls[-1] == original_body and len(api.data["actuals"]) == 1
        assert (
            api.data["actuals"][0]["views"] == 0
            and api.data["actuals"][0]["orders"] is None
        )
        app.open_editor("performance_add", "Nhập kết quả KOC")
        set_values(campaign_koc_id=KOC, source="Affiliate dashboard", orders="12")
        save()
        assert len(api.data["performance"]) == 1
        shot("results", 390)

        app.change_detail_tab("tasks")
        app.open_editor("task_save", "Sửa công việc", app.state.detail["tasks"][0])
        set_values(title="Phần đang nhập cần giữ")
        api.data["tasks"][0]["title"] = "Thay đổi từ web"
        api.bump()
        app.save_editor()
        until(lambda: not app.busy and app.editor["conflict"])
        assert app.editor["values"]["title"] == "Phần đang nhập cần giữ"
        shot("stale-form", 390)
        app.refresh_editor()
        until(lambda: not app.busy and not app.editor["conflict"])
        assert "Thay đổi từ web" in app.editor["message"]
        assert app.editor["values"]["title"] == "Phần đang nhập cần giữ"
        save()
        assert api.data["tasks"][0]["title"] == "Phần đang nhập cần giữ"
        app.open_editor("task_save", "Thêm công việc")
        set_values(title="Dữ liệu riêng")
        api.expired = True
        app.save_editor()
        until(lambda: not app.busy and app.view == "login")
        assert app.editor is None and app.state.profile is None and not app.state.detail

        app.state.profile = {**PROFILE_DATA, "role": "marketing_manager"}
        app.state.detail = deepcopy(api.data)
        app.view, app.error = "detail", ""
        for tab in ("overview", "tasks", "content", "results"):
            app.detail_tab = tab
            app.paint()
            labels = [w.text for w in app.root.walk() if hasattr(w, "text")]
            assert not any(
                v in labels
                for v in (
                    "Sửa chiến dịch",
                    "Thêm công việc",
                    "Tạo nội dung",
                    "Nhập kết quả chiến dịch",
                )
            )
        print(
            "PASS: native create/edit/task/content/results, timeout deduplication, stale edits, expiry, role visibility; 320/390/420/768 screenshots."
        )
    finally:
        app.stop()
        Window.close()


if __name__ == "__main__":
    main()
