"""Hidden native mobile -> FastAPI -> PostgreSQL in RAM. No real accounts."""

import logging
from copy import deepcopy

# The bootstrap must configure the hidden window and disable file logging before Kivy imports.
# isort: off
from apps.mobile.scripts.mobile_editing_qa import ROOT, tick, until
# isort: on

from kivy.core.window import Window
from kivy.logger import Logger
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.spinner import Spinner

from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.services.api_client import ApiError
from apps.mobile.koc_ai_mobile.state.editing import specs, today
from apps.mobile.tests.review_fixtures import ReviewHarness


def main():
    Logger.setLevel("WARNING")
    for name in ("httpx", "httpcore", "asyncio"):
        logging.getLogger(name).setLevel(logging.WARNING)
    harness = ReviewHarness()
    app = MobileApp(api=harness.api)
    output = ROOT / "test-results/mobile-reviews"
    output.mkdir(parents=True, exist_ok=True)

    def shot(name, width=390):
        ratio = Window.width / Window.system_size[0]
        Window.size = (round(width / ratio), round(844 / ratio))
        tick(10)
        for w in app.root.walk():
            if isinstance(w, Label) and w.text:
                assert w.font_size > 0 and w.texture_size[1] > 0, (name, w.text)
                assert w.width <= app.root.width + 1, (name, w.text)
        app.root.export_to_png(str(output / f"{name}-{width}.png"))

    def actor(role, tab):
        assert not app.busy
        app.state.profile = harness.act_as(role)
        app.selected_campaign = harness.campaign_id
        app.view, app.detail_tab = "detail", tab
        app.editor, app.snapshot, app.error, app.notice = None, None, "", ""
        app.state.detail.clear()
        app.reload_campaign()
        until(lambda: not app.busy and bool(app.state.detail))

    def open_form(action, record=None):
        app.open_editor(
            action, "Xét duyệt" if action.endswith("_decide") else "Gửi yêu cầu", record
        )
        assert app.view == "editor", (action, app.error, app.state.detail)

    def values(**changes):
        for key, value in changes.items():
            control = app.controls[key]
            if isinstance(control, CheckBox):
                control.active = bool(value)
            elif isinstance(control, Spinner):
                field = next(
                    f
                    for _, fields in specs(app.editor["kind"], app.editor["context"])
                    for f in fields
                    if f.key == key
                )
                control.text = next(
                    label for code, label in field.choices if code == value
                )
            else:
                control.text = str(value)

    def save():
        app.controls["save"].dispatch("on_release")
        try:
            until(
                lambda: not app.busy and app.view == "detail" and bool(app.state.detail)
            )
        except AssertionError:
            raise AssertionError((app.error, app.view, app.editor)) from None

    try:
        link = harness.prepare_contract()
        app._run_prepare()
        actor("marketing", "approvals")
        shot("owner-approvals", 390)
        open_form("packet_submit")
        app.show_snapshot(app.editor["context"]["preview"], "Bản xem trước")
        assert app.view == "snapshot"
        shot("snapshot", 320)
        shot("snapshot", 768)
        app.close_snapshot()
        assert app.view == "editor"
        values(_confirmed=True)
        shot("submit-form", 320)
        save()
        assert app.state.detail["campaign"]["status"] == "waiting_approval"

        actor("marketing_manager", "approvals")
        record = app.state.detail["approvals"][0]
        open_form("packet_decide", record)
        values(decision="approve")
        values(_confirmed=True)
        values(reason="Ghi chú trước khi quyết định")
        assert not app.editor["values"]["_confirmed"]
        app.save_editor()
        assert "xác nhận" in app.error and not app.busy
        values(_confirmed=True)
        shot("manager-decision", 390)
        save()
        assert app.state.detail["campaign"]["status"] == "waiting_high_approval"
        actor("business_admin", "approvals")
        open_form("packet_decide", app.state.detail["approvals"][0])
        values(
            decision="request_revision",
            reason="Bổ sung hồ sơ trước khi duyệt",
            _confirmed=True,
        )
        shot("admin-revision", 390)
        save()
        assert app.state.detail["campaign"]["status"] == "revision_required"
        actor("marketing", "approvals")
        open_form("packet_submit")
        values(_confirmed=True)
        save()
        actor("marketing_manager", "approvals")
        open_form("packet_decide", app.state.detail["approvals"][0])
        values(decision="approve", _confirmed=True)
        save()
        actor("business_admin", "approvals")
        open_form("packet_decide", app.state.detail["approvals"][0])
        values(decision="approve", _confirmed=True)
        save()
        assert app.state.detail["campaign"]["status"] == "approved"
        shot("approval-history", 390)

        actor("marketing", "budget")
        open_form("budget_request")
        values(amount_million="5", reason="Mở rộng nội dung", _confirmed=True)
        shot("budget-request", 320)
        save()
        actor("marketing_manager", "budget")
        open_form("budget_decide", app.state.detail["budgets"][0])
        values(decision="reject", reason="Cần đối chiếu thêm chi phí", _confirmed=True)
        shot("budget-reject", 390)
        save()
        actor("marketing", "budget")
        open_form("budget_request")
        values(
            request_type="move_from_reserve",
            amount_million="3",
            reason="Sử dụng dự phòng",
            _confirmed=True,
        )
        save()
        actor("business_admin", "budget")
        open_form("budget_decide", app.state.detail["budgets"][0])
        values(decision="approve", _confirmed=True)
        save()
        assert app.state.detail["campaign"]["reserve_budget_million"] == 7
        shot("budgets", 390)

        actor("marketing", "payments")
        open_form("payment_save")
        values(
            campaign_koc_id=link,
            label="Thanh toán đợt đầu",
            amount_million="12",
            due_date=today().isoformat(),
            _confirmed=True,
        )
        shot("payment-create", 320)
        save()
        open_form("payment_submit", app.state.detail["payments"][0])
        values(_confirmed=True)
        save()
        actor("marketing_manager", "payments")
        open_form("payment_decide", app.state.detail["payments"][0])
        values(decision="reject", reason="Cần đối soát chứng từ", _confirmed=True)
        shot("payment-reject", 390)
        save()
        actor("marketing", "payments")
        open_form("payment_submit", app.state.detail["payments"][0])
        values(_confirmed=True)
        save()
        actor("business_admin", "payments")
        open_form("payment_decide", app.state.detail["payments"][0])
        values(decision="approve", _confirmed=True)
        save()
        actor("marketing", "payments")
        open_form("payment_paid", app.state.detail["payments"][0])
        values(_confirmed=True)
        shot("payment-confirm", 390)
        save()
        assert app.state.detail["payments"][0]["status"] == "paid"
        shot("payments", 390)

        actor("marketing", "budget")
        original = app.api.campaign_command
        lost = [True]
        calls = []

        def lose_once(campaign_id, body):
            calls.append(deepcopy(body))
            result = original(campaign_id, body)
            if lost[0]:
                lost[0] = False
                raise ApiError("Mất phản hồi sau khi giao dịch đã lưu.")
            return result

        app.api.campaign_command = lose_once
        count = len(app.state.detail["budgets"])
        open_form("budget_request")
        values(
            amount_million="2", reason="Đề nghị dùng thử kiểm tra mạng", _confirmed=True
        )
        app.save_editor()
        until(lambda: not app.busy and bool(app.editor) and app.editor["uncertain"])
        shot("retry-confirmation", 390)
        save()
        assert len(app.state.detail["budgets"]) == count + 1 and calls[0] == calls[1]
        app.api.campaign_command = original

        actor("marketing_manager", "budget")
        open_form("budget_decide", app.state.detail["budgets"][0])
        values(
            decision="reject", reason="Lý do đang nhập cần được giữ", _confirmed=True
        )
        harness.setup_command("note_add", {"text": "Thay đổi đồng thời trên máy chủ"})
        app.save_editor()
        until(lambda: not app.busy and bool(app.editor) and app.editor["conflict"])
        shot("stale-decision", 390)
        app.refresh_editor()
        until(lambda: not app.busy and not app.editor["conflict"])
        assert app.editor["values"]["reason"] == "Lý do đang nhập cần được giữ"
        assert not app.editor["values"]["_confirmed"]
        values(_confirmed=True)
        save()
        assert app.state.detail["budgets"][0]["status"] == "rejected"
        print(
            "PASS: native mobile -> FastAPI -> PostgreSQL RAM: multi-level packet approval, revisions, budget rejection/reserve, payment rejection/resubmit/approve/paid, frozen retry, stale review reconfirmation; screenshots 320/390/768."
        )
    finally:
        app.stop()
        harness.close()
        Window.close()


if __name__ == "__main__":
    main()
