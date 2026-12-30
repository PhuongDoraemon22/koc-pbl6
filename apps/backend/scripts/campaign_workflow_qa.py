"""Browser -> FastAPI -> real ephemeral PostgreSQL RPC. Never touches Supabase."""

import json
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService
from apps.backend.scripts.browser_qa import (
    BrowserDashboard,
    assert_no_overflow,
    screenshot,
)
from apps.backend.tests.marketing_fixtures import FakeWorkbench
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth


class PostgresBridge:
    def __init__(self, auth, studio):
        self.auth, self.studio = auth, studio
        self.lock = threading.Lock()
        self.lost_response = False
        self.process = subprocess.Popen(
            ["node", "apps/backend/tests/campaign_postgres.mjs"],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        assert json.loads(self.process.stdout.readline())["ready"]
        self.actors = self.send(
            {"init": {"profile": auth.profile, "campaigns": studio.rows}}
        )["actors"]

    def send(self, message):
        with self.lock:
            self.process.stdin.write(json.dumps(message, ensure_ascii=True) + "\n")
            self.process.stdin.flush()
            result = json.loads(self.process.stdout.readline())
        if "error" in result:
            error = RuntimeError(result["error"])
            error.code = result["code"]
            raise error
        return result["data"]

    @contextmanager
    def client(self, **kwargs):
        bridge, actor = self, self.auth.profile["id"]
        worker = kwargs.get("admin", False)

        class Client:
            def rpc(self, name, params):
                def execute():
                    value = bridge.send(
                        {
                            "actor": actor,
                            "name": name,
                            "params": params,
                            "worker": worker,
                        }
                    )
                    if (
                        name
                        in (
                            "campaign_command",
                            "campaign_scenario_command",
                            "koc_command",
                        )
                        and bridge.lost_response
                    ):
                        bridge.lost_response = False
                        raise RuntimeError(
                            "Simulated lost response after committed transaction"
                        )
                    return SimpleNamespace(data=value)

                return SimpleNamespace(execute=execute)

        yield Client()

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=15)
        assert self.process.returncode == 0, self.process.stderr.read()


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(
        Settings(public_url=base, session_secret="ephemeral-campaign-postgres-qa")
    )
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row["owner_id"] = auth.profile["id"]
    bridge = PostgresBridge(auth, studio)
    service = CampaignService(bridge)

    class Workbench(FakeWorkbench):
        def load(self, identity, campaign_id=None):
            result = super().load(identity, campaign_id)
            flow = service.load(identity, result["campaign"]["id"])
            result["campaign"] = flow["campaign"]
            for key in [
                "scenarios",
                "milestones",
                "budgets",
                "approvals",
                "conditions",
                "sla",
                "questions",
                "decisions",
            ]:
                result[key] = flow[key]
            result.update(
                kocs=[], koc_profiles=[], contracts=[], payments=[], content=[]
            )
            studio.rows = [
                flow["campaign"] if r["id"] == flow["campaign"]["id"] else r
                for r in studio.rows
            ]
            return result

    app.state.auth, app.state.studio, app.state.workbench = (
        auth,
        studio,
        Workbench(studio),
    )
    app.state.campaign_workflows, app.state.dashboard = service, BrowserDashboard()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    output = ROOT / "test-results"
    output.mkdir(exist_ok=True)
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/auth/login")
            page.locator("#email").fill(PROFILE["email"])
            page.locator("#password").fill("Valid@123")
            page.get_by_role("button", name="Đăng nhập", exact=True).click()
            page.wait_for_url(base + "/app")
            campaign = studio.rows[0]["id"]
            dialog = page.locator(".campaign-dialog")

            def route(tab):
                page.goto(base + f"/app#/campaign/{tab}?campaign={campaign}")
                expect(
                    page.locator(
                        "#scenario-workbench"
                        if tab == "scenarios"
                        else "#workbench-body .campaign-history"
                    )
                ).to_be_visible()

            def open_form(action):
                page.locator(f'[data-campaign-form="{action}"]').first.click()
                expect(dialog).to_be_visible()

            def save():
                dialog.locator("button[type=submit]").click()
                expect(dialog).not_to_be_visible(timeout=15000)
                expect(
                    page.locator("#scenario-workbench, .campaign-history").first
                ).to_be_visible()

            route("dashboard")
            expect(
                page.get_by_role("heading", name="Sức khỏe chiến dịch")
            ).to_be_visible()
            expect(page.get_by_role("heading", name="Tiến độ từng KOC")).to_be_visible()
            for panel in ["overview", "expenses", "targets", "notes"]:
                page.locator(f'[data-campaign-panel="{panel}"]').click()
                for width in [1440, 768, 390, 320]:
                    page.set_viewport_size({"width": width, "height": 960})
                    assert_no_overflow(page)
                    assert page.locator(".card .card").count() == 0
                    if width in [1440, 390]:
                        screenshot(page, output / f"campaign-{panel}-{width}.png")
            page.set_viewport_size({"width": 1440, "height": 1000})
            open_form("note_add")
            text = "Ghi chú chiến dịch <img src=x onerror=alert(1)>"
            dialog.locator("[name=text]").fill(text)
            save()
            expect(page.locator(".campaign-notes")).to_contain_text(text)
            assert page.locator("img[src=x]").count() == 0
            open_form("task_save")
            dialog.locator("[name=title]").fill("Chuẩn bị tài liệu")
            dialog.locator("[name=due_date]").fill("2026-11-05")
            save()
            page.locator('[data-campaign-toggle="task_toggle"]').check()
            expect(page.locator('[data-campaign-toggle="task_toggle"]')).to_be_checked()
            expect(page.locator('[data-campaign-toggle="task_toggle"]')).to_be_enabled()
            # Unsaved cancel preserves data when dismissed, and clears after approval.
            open_form("note_add")
            dialog.locator("[name=text]").fill("Chưa lưu")
            page.once("dialog", lambda d: d.dismiss())
            dialog.locator("[data-campaign-close]").first.click()
            expect(dialog).to_be_visible()
            page.once("dialog", lambda d: d.accept())
            dialog.locator("[data-campaign-close]").first.click()
            expect(dialog).not_to_be_visible()
            # Lost response retries exactly once in PostgreSQL, not duplicate notes.
            bridge.lost_response = True
            open_form("note_add")
            dialog.locator("[name=text]").fill("Chỉ tạo một lần")
            dialog.locator("button[type=submit]").click()
            expect(dialog.locator(".form-error")).to_be_visible()
            save()
            expect(page.locator(".campaign-notes article")).to_have_count(2)
            page.locator('[data-campaign-panel="expenses"]').click()
            open_form("expense_add")
            dialog.locator("[name=title]").fill("Chụp ảnh sản phẩm")
            dialog.locator("[name=amount_million]").fill("2.35")
            save()
            expect(page.locator("#workbench-body")).to_contain_text("2,35 triệu")
            page.locator('[data-campaign-panel="targets"]').click()
            open_form("targets")
            dialog.locator("[name=target_views]").fill("250000")
            dialog.locator("[name=target_er]").fill("3.5")
            save()
            expect(page.locator("#workbench-body")).to_contain_text("250.000")
            route("scenarios")
            page.locator("#scenario-workbench details summary").click()
            open_form("strategy")
            dialog.locator("[name=product]").fill("Sản phẩm kiểm thử có nguồn")
            dialog.locator("[name=platform]").select_option("Instagram")
            dialog.locator("[name=region]").fill("Đà Nẵng")
            dialog.locator("[name=desired_koc_count]").fill("4")
            dialog.locator('[name=styles][value="Kể chuyện"]').check()
            save()
            expect(page.locator("#workbench-body")).to_contain_text("Đà Nẵng")
            page.reload()
            expect(page.locator("#workbench-body")).to_contain_text(
                "Sản phẩm kiểm thử có nguồn"
            )
            editor = page.locator("#scenario-editor")

            def save_scenario():
                editor.locator("button[type=submit]").click()
                expect(page.locator("#scenario-save-state")).to_have_text(
                    "Đã lưu", timeout=15000
                )

            expect(page.locator(".scenario-forecast")).to_contain_text("Chưa có dự báo")
            expect(page.locator(".scenario-option")).not_to_contain_text(
                "Đã chọn gửi duyệt"
            )
            editor.locator("[name=name]").fill("Kế hoạch năng động")
            editor.locator("[name=estimated_cost_million]").fill("25")
            editor.locator("[name=micro_count]").fill("3")
            editor.locator("[name=micro_fee_million]").fill("2.25")
            editor.locator("[name=production_cost_million]").fill("0")
            editor.locator("[name=cost_source]").fill("Tài liệu lập kế hoạch kiểm thử")
            editor.locator('[name=format][value="Livestream"]').check(force=True)
            expect(page.locator("#scenario-costs")).to_contain_text("10,5")
            expect(page.locator("#scenario-what-if")).to_contain_text("Chưa có dự báo")
            expect(page.locator("#scenario-shortlist")).to_contain_text("Cần 3 · Có 0")
            # Unsaved route changes and strategy edits cannot silently discard a plan.
            page.once("dialog", lambda d: d.dismiss())
            page.locator(".workbench-tabs a").first.click()
            expect(editor.locator("[name=name]")).to_have_value("Kế hoạch năng động")
            page.once("dialog", lambda d: d.dismiss())
            page.locator('.campaign-switcher > summary').click()
            page.locator("[data-wb=campaign]").select_option(studio.rows[1]["id"])
            expect(page.locator("[data-wb=campaign]")).to_have_value(campaign)
            expect(editor.locator("[name=name]")).to_have_value("Kế hoạch năng động")
            page.locator("#scenario-workbench details summary").click()
            page.once("dialog", lambda d: d.dismiss())
            page.locator("[data-campaign-form=strategy]").click()
            expect(dialog).not_to_be_visible()
            expect(editor.locator("[name=micro_count]")).to_have_value("3")
            for width in [1440, 390, 320]:
                page.set_viewport_size({"width": width, "height": 960})
                assert_no_overflow(page)
                assert page.locator(".card .card").count() == 0
                screenshot(page, output / f"campaign-scenario-form-{width}.png")
                page.screenshot(
                    path=str(output / f"campaign-scenario-viewport-{width}.png")
                )
            # A committed save with a lost response must replay, never insert twice.
            bridge.lost_response = True
            editor.locator("button[type=submit]").click()
            expect(page.locator("#scenario-error")).to_be_visible()
            save_scenario()
            expect(page.locator(".scenario-option")).to_have_count(1)
            page.locator("[data-scenario-action=select]").click()
            expect(page.locator("#scenario-selection")).to_contain_text(
                "Phương án đã được chọn"
            )
            page.locator("[data-scenario-action=clone]").click()
            editor.locator("[name=name]").fill("Phương án micro mở rộng")
            editor.locator("[name=micro_count]").fill("4")
            save_scenario()
            expect(page.locator(".scenario-option")).to_have_count(2)
            expect(page.locator(".scenario-option.is-active")).to_contain_text(
                "Phương án micro mở rộng"
            )
            expect(page.locator(".scenario-option").first).to_contain_text(
                "Đã chọn gửi duyệt"
            )
            expect(page.locator("#scenario-selection")).to_contain_text(
                "Chưa chọn phương án này"
            )
            expect(page.locator("#scenario-comparison th")).to_have_count(3)
            page.reload()
            expect(page.locator(".scenario-option").first).to_contain_text(
                "Đã chọn gửi duyệt"
            )
            expect(editor.locator("[name=name]")).to_have_value("Kế hoạch năng động")
            page.locator(".scenario-option").nth(1).click()
            expect(editor.locator("[name=micro_count]")).to_have_value("4")
            # Concurrent edit preserves the inline buffer until an explicit reload.
            editor.locator("[name=description]").fill("Bản nháp đang giữ lại")
            current = service.load(
                {"profile": auth.profile, "access_token": "fake"}, campaign
            )
            service.command(
                {"profile": auth.profile, "access_token": "fake"},
                campaign,
                CampaignCommand.model_validate(
                    {
                        "action": "note_add",
                        "payload": {"text": "Other tab scenario edit"},
                        "request_id": str(uuid4()),
                        "expected_updated_at": current["campaign"]["updated_at"],
                    }
                ),
            )
            editor.locator("button[type=submit]").click()
            expect(
                page.locator("#scenario-error [data-scenario-action=reload]")
            ).to_be_visible()
            expect(editor.locator("[name=description]")).to_have_value(
                "Bản nháp đang giữ lại"
            )
            page.once("dialog", lambda d: d.dismiss())
            page.locator("#scenario-error [data-scenario-action=reload]").click()
            expect(editor.locator("[name=description]")).to_have_value(
                "Bản nháp đang giữ lại"
            )
            page.once("dialog", lambda d: d.accept())
            page.locator("#scenario-error [data-scenario-action=reload]").click()
            expect(page.locator("#scenario-error")).to_be_hidden()
            page.locator("[data-scenario-action=clone]").click()
            save_scenario()
            expect(page.locator(".scenario-option")).to_have_count(3)
            expect(page.locator("[data-scenario-action=clone]")).to_be_disabled()
            page.once("dialog", lambda d: d.accept())
            page.locator("[data-scenario-action=delete]").click()
            expect(page.locator(".scenario-option")).to_have_count(2)
            page.locator(".scenario-option").first.click()
            page.once("dialog", lambda d: d.accept())
            page.locator("[data-scenario-action=delete]").click()
            expect(page.locator(".scenario-option")).to_have_count(1)
            expect(page.locator(".scenario-option")).not_to_contain_text(
                "Đã chọn gửi duyệt"
            )
            route("readiness")
            expect(page.locator(".campaign-blocker a")).to_have_count(6)
            expect(page.locator(".campaign-blocker a").first).to_have_attribute(
                "href", f"#/kocs/shortlist?campaign={campaign}"
            )
            page.locator('[data-campaign-check="utm"]').check()
            expect(page.locator('[data-campaign-check="utm"]')).to_be_checked()
            expect(page.locator('[data-campaign-check="utm"]')).to_be_enabled()
            route("packets")
            open_form("packet_submit")
            dialog.locator("button[type=submit]").click()
            expect(dialog.locator(".form-error")).to_contain_text("KOC chính")
            dialog.locator("[data-campaign-close]").first.click()
            route("budget")
            open_form("budget_request")
            dialog.locator("[name=amount_million]").fill("5")
            dialog.locator("[name=reason]").fill("Mở rộng sản xuất nội dung")
            save()
            expect(page.locator("#workbench-body")).to_contain_text(
                "Mở rộng sản xuất nội dung"
            )
            # Real API version collision from a second writer while form is open.
            open_form("budget_request")
            dialog.locator("[name=amount_million]").fill("1")
            dialog.locator("[name=reason]").fill("Giữ nội dung khi xung đột")
            actor = {"profile": auth.profile, "access_token": "private-test-token"}
            current = service.load(actor, campaign)
            service.command(
                actor,
                campaign,
                CampaignCommand.model_validate(
                    {
                        "action": "note_add",
                        "request_id": str(uuid4()),
                        "expected_updated_at": current["campaign"]["updated_at"],
                        "payload": {"text": "Concurrent writer"},
                    }
                ),
            )
            dialog.locator("button[type=submit]").click()
            expect(dialog.locator(".form-error")).to_contain_text("vừa thay đổi")
            expect(dialog.locator("[name=reason]")).to_have_value(
                "Giữ nội dung khi xung đột"
            )
            page.once("dialog", lambda d: d.accept())
            dialog.locator("[data-campaign-reload]").click()
            expect(dialog).not_to_be_visible()
            for tab in [
                "dashboard",
                "scenarios",
                "readiness",
                "packets",
                "budget",
                "questions",
            ]:
                route(tab)
                for width in [1440, 390, 320]:
                    page.set_viewport_size({"width": width, "height": 960})
                    assert_no_overflow(page)
                    assert page.locator(".card .card").count() == 0
                    screenshot(page, output / f"campaign-full-{tab}-{width}.png")
            page.goto(base + "/app#/campaigns")
            expect(page.locator("#campaign-portfolio-summary")).to_contain_text(
                "Tổng chiến dịch"
            )
            page.locator("#campaign-layout").select_option("timeline")
            expect(page.locator(".campaign-gantt")).to_be_visible()
            expect(page.locator(".campaign-gantt-row")).to_have_count(14)
            page.locator(f'[data-catalog-schedule="{campaign}"]').click()
            expect(dialog).to_be_visible()
            dialog.locator("[name=start_date]").fill("2026-11-01")
            dialog.locator("[name=end_date]").fill("2026-11-20")
            dialog.locator("button[type=submit]").click()
            expect(dialog).not_to_be_visible()
            page.reload()
            expect(
                page.locator(f'.campaign-gantt-name[href*="{campaign}"]')
            ).to_be_visible()
            updated = service.load(
                {"profile": auth.profile, "access_token": "qa"}, campaign
            )["campaign"]
            assert (
                updated["start_date"] == "2026-11-01"
                and updated["end_date"] == "2026-11-20"
            )
            page.locator('[data-campaign-group="pending"]').click()
            expect(page.locator(".campaign-gantt-row")).to_have_count(2)
            page.locator('[data-campaign-group=""]').click()
            expect(page.locator(".campaign-gantt-row")).to_have_count(14)
            page.locator("#campaign-layout").select_option("gallery")
            page.locator(f'.campaign-tile h3 a[href*="{campaign}"]').click()
            expect(
                page.get_by_role("heading", name="Sức khỏe chiến dịch")
            ).to_be_visible()
            assert page.locator(".studio-detail-tabs").count() == 0
            # Old deep links now lead to actionable workflow panels as well.
            page.goto(base + f"/app#/campaigns/{campaign}/budget")
            expect(page.locator('[data-campaign-form="expense_add"]')).to_be_visible()
            page.goto(base + f"/app#/new-campaign?source={campaign}")
            expect(page.locator("[name=name]")).to_have_value("Một ngày xanh (bản sao)")
            page.locator("[name=industry]").fill("Sáng tạo")
            page.locator('[data-wizard="next"]').click()
            page.locator('[data-wizard="next"]').click()
            page.locator('[data-wizard="next"]').click()
            expect(page.locator("[name=desired_koc_count]")).to_have_value("4")
            page.once("dialog", lambda d: d.accept())
            page.locator('[data-wizard="cancel"]').click()
            page.goto(base + "/app#/new-campaign")
            expect(page.locator('[data-wizard="template"]')).to_have_count(4)
            page.locator('[data-wizard="template"][data-index="3"]').click()
            expect(page.locator("[name=platform]:checked")).to_have_value("Instagram")
            page.once("dialog", lambda d: d.accept())
            page.locator('[data-wizard="cancel"]').click()
            assert_no_overflow(page)
            # Complete the other side of a budget request in the manager UI.
            manager = next(a for a in bridge.actors if a["role"] == "marketing_manager")
            auth.profile.update(manager)
            page.goto(base + "/app")
            page.locator("#menu-toggle").click()
            page.locator('[data-view="campaign-review"]').click()
            expect(page.locator("[data-review-campaign]")).to_be_visible()
            page.locator("[data-review-campaign]").select_option(campaign)
            page.locator('[data-review-tab="budget"]').click()
            open_form("budget_decide")
            dialog.locator("[name=reason]").fill("Đồng ý mở rộng")
            save()
            expect(page.locator("#campaign-review-body")).to_contain_text("35 triệu")
            open_form("condition_add")
            dialog.locator("[name=content]").fill("Bổ sung đối soát chi phí")
            dialog.locator("[name=due_date]").fill("2026-11-10")
            save()
            expect(page.locator("#campaign-review-body")).to_contain_text(
                "Bổ sung đối soát chi phí"
            )
            assert_no_overflow(page)
            screenshot(page, output / "campaign-manager-budget-320.png")
            assert not errors, errors
            browser.close()
        print(
            json.dumps(
                {
                    "status": "passed",
                    "database": "ephemeral PostgreSQL, actual RPC",
                    "coverage": [
                        "notes",
                        "tasks",
                        "expenses",
                        "KPI",
                        "scenarios",
                        "inline scenario editor/shortlist/what-if/comparison",
                        "active vs chosen option/clone/delete/three-option limit",
                        "checklist",
                        "blocked KOC submit",
                        "budget request/approval",
                        "conditions",
                        "idempotent retry",
                        "409 buffer",
                        "portfolio/Gantt",
                        "320/390/768/1440 responsive",
                    ],
                },
                ensure_ascii=True,
            )
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
