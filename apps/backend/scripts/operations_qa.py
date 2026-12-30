"""Four-role browser -> real FastAPI -> ephemeral PostgreSQL. No Supabase writes."""

import socket
import threading
import time
from datetime import date, timedelta
from io import BytesIO
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService
from apps.backend.app.modules.studio.kocs import KocService
from apps.backend.app.modules.studio.operations import OperationsService
from apps.backend.scripts.browser_qa import (
    BrowserDashboard,
    assert_no_overflow,
    screenshot,
)
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.tests.marketing_fixtures import FakeWorkbench
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(Settings(public_url=base, session_secret="ephemeral-four-role-qa"))
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row["owner_id"] = auth.profile["id"]
    bridge = PostgresBridge(auth, studio)
    fixtures = bridge.send({"prepare_manual": True})
    service = CampaignService(bridge)
    app.state.auth, app.state.studio, app.state.dashboard = (
        auth,
        studio,
        BrowserDashboard(),
    )
    app.state.workbench = FakeWorkbench(studio)
    app.state.campaign_workflows, app.state.operations = (
        service,
        OperationsService(bridge),
    )
    app.state.kocs = KocService(bridge)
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
    company = auth.profile["company_id"]
    marketing = auth.profile.copy()
    campaign = studio.rows[0]["id"]
    identity = {"profile": marketing, "access_token": "ephemeral-jwt"}

    def seed_home(action, payload):
        flow = service.load(identity, campaign)
        return service.command(
            identity,
            campaign,
            CampaignCommand.model_validate(
                {
                    "action": action,
                    "payload": payload,
                    "request_id": str(uuid4()),
                    "expected_updated_at": flow["campaign"]["updated_at"],
                }
            ),
        )

    seed_home(
        "milestone_save",
        {
            "title": "Mốc trễ chỉ trong QA",
            "due_date": (date.today() - timedelta(days=1)).isoformat(),
        },
    )
    seed_home(
        "task_save",
        {
            "title": "Việc được giao trong Studio",
            "due_date": (date.today() + timedelta(days=1)).isoformat(),
            "assigned_to": marketing["id"],
        },
    )
    seed_home("note_add", {"text": "Hoạt động cho trang Không gian của tôi"})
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
            dialog = page.locator(".operation-dialog:visible")

            def form(action):
                page.locator(f'[data-operation="{action}"]').first.click()
                expect(dialog).to_be_visible()
                expect(dialog).to_have_count(1)

            def save():
                dialog.locator("button[type=submit]").click()
                expect(dialog).to_have_count(0, timeout=15000)
                page.wait_for_timeout(200)

            def screen(name):
                for width in [1440, 390, 320]:
                    page.set_viewport_size({"width": width, "height": 960})
                    page.wait_for_timeout(250)
                    assert_no_overflow(page)
                    assert page.locator(".card .card").count() == 0
                    clipped = page.locator(
                        ".home-moods button, .home-metric, .home-quest, .home-inbox-copy"
                    ).evaluate_all(
                        "(nodes) => nodes.filter(n => n.scrollWidth > n.clientWidth + 1).map(n => n.className)"
                    )
                    assert not clipped, clipped
                    if width != 320:
                        screenshot(page, output / f"operations-{name}-{width}.png")
                page.set_viewport_size({"width": 1440, "height": 1000})

            def nav(view):
                button = page.locator(f'[data-view="{view}"]')
                if not button.is_visible():
                    page.locator("#menu-toggle").click()
                button.click()
                expect(page.locator(".studio-loading")).to_have_count(0)
                page.wait_for_timeout(150)

            expect(page.locator("#home-inbox-title")).to_be_visible(timeout=15000)
            page.locator(".home-progress-fold > summary").click()
            page.locator(".home-review-fold > summary").click()
            expect(page.locator(".home-quest")).to_have_count(5)
            expect(page.locator(".home-metric strong").first).to_have_text("Chưa có")
            expect(page.locator(".home-inbox-row")).to_contain_text(
                ["Việc được giao trong Studio"]
            )
            expect(page.locator("#home-alerts")).to_contain_text("Mốc trễ chỉ trong QA")
            expect(page.locator("#home-activity-title")).to_be_visible()
            initial_idea = page.locator("#home-idea").inner_text()
            page.locator('[data-home-action="idea"]').click()
            assert page.locator("#home-idea").inner_text() != initial_idea
            page.locator('[data-home-mood="focus"]').click()
            page.reload()
            expect(page.locator('[data-home-mood="focus"]')).to_have_attribute(
                "aria-pressed", "true"
            )
            expect(page.locator("#home-inbox-title")).to_be_visible()
            page.locator('[data-home-filter="overdue"]').click()
            expect(page.locator("#home-queue")).to_contain_text("Không có việc nào")
            page.locator('[data-home-filter="all"]').click()
            page.locator("[data-home-hide]").first.click()
            expect(page.locator("#home-alerts")).not_to_contain_text(
                "Mốc trễ chỉ trong QA"
            )
            page.locator('[data-home-action="restore"]').click()
            expect(page.locator("#home-alerts")).to_contain_text("Mốc trễ chỉ trong QA")
            expect(page.locator("#toast")).to_be_hidden(timeout=5000)
            screen("marketing-home-empty-metrics")
            seed_home(
                "actual_save",
                {
                    "source": "Bản đo chỉ trong QA tạm",
                    "measured_from": "2020-01-01",
                    "measured_to": "2020-01-02",
                    "views": 10000,
                    "engagements": 1500,
                    "clicks": 80,
                    "cost_million": 2,
                    "revenue_million": 6,
                    "attribution_method": "utm",
                },
            )
            page.locator('[data-action="refresh"]').click()
            expect(page.locator(".home-metric strong").first).to_have_text("10.000")
            page.locator(".home-review-fold > summary").click()
            expect(page.locator(".home-chart-row")).to_have_count(1)
            expect(page.locator(".home-metric strong").nth(2)).to_have_text("3x")
            screen("marketing-home")

            # A failed read must not turn missing data into zero or fake success.
            page.route(
                "**/api/v1/studio/home",
                lambda route: route.fulfill(
                    status=503,
                    content_type="application/json",
                    body='{"message":"Khong tai duoc du lieu QA"}',
                ),
            )
            page.reload()
            expect(page.locator('#home-business [role="alert"]')).to_contain_text(
                "Khong tai duoc du lieu QA"
            )
            expect(page.locator(".home-metric")).to_have_count(0)
            page.unroute("**/api/v1/studio/home")
            page.locator('[data-home-action="retry"]').click()
            expect(page.locator(".home-metric strong").first).to_have_text("10.000")
            # Late home responses cannot overwrite a newly selected route.
            page.evaluate("""() => {
                window.qaFetch = window.fetch;
                window.fetch = async (...args) => {
                    const response = await window.qaFetch(...args);
                    if (String(args[0]).includes('/studio/home')) await new Promise(r => setTimeout(r, 1000));
                    return response;
                };
                location.hash = '/campaigns';
            }""")
            expect(page.locator("#campaign-results")).to_be_visible()
            page.locator('[data-studio-view="overview"]').first.click()
            expect(page.locator("#home-welcome")).to_be_visible()
            page.locator('[data-studio-view="campaigns"]').first.click()
            page.wait_for_timeout(1200)
            expect(page.locator("#campaign-results")).to_be_visible()
            expect(page.locator("#home-business")).to_have_count(0)
            page.evaluate("window.fetch = window.qaFetch")

            page.goto(base + f"/app#/content/posts?campaign={campaign}")
            expect(page.locator('[data-operation="content_save"]')).to_be_visible()
            form("content_save")
            dialog.locator("[name=title]").fill(
                "Nội dung tiếng Việt <img src=x onerror=alert(1)>"
            )
            dialog.locator("[name=brief]").fill("Brief chuẩn bị trước khi có KOC thật")
            dialog.locator("[name=caption]").fill("Một câu chuyện sáng tạo. #QuangCao")
            dialog.locator("[name=publish_date]").fill("2026-10-20")
            screen("marketing-content-form")
            save()
            expect(page.locator(".operation-board")).to_contain_text(
                "Nội dung tiếng Việt"
            )
            assert page.locator("img[src=x]").count() == 0
            screen("marketing-content")
            for tab in ["briefs", "calendar", "compliance"]:
                page.goto(base + f"/app#/content/{tab}?campaign={campaign}")
                expect(page.locator(".operation-section")).not_to_have_count(0)
                screen("marketing-" + tab)
            page.goto(base + f"/app#/content/calendar?campaign={campaign}")
            form("content_schedule")
            dialog.locator("[name=draft_due_date]").fill("2026-10-17")
            dialog.locator("[name=review_due_date]").fill("2026-10-19")
            save()
            page.locator("[data-calendar-month]").fill("2026-10")
            page.locator("[data-calendar-month]").dispatch_event("change")
            page.locator("[data-content-field=draft_due_date]").drag_to(
                page.locator('[data-calendar-day="2026-10-18"]')
            )
            expect(dialog).to_be_visible()
            expect(dialog.locator("[name=draft_due_date]")).to_have_value("2026-10-18")
            expect(dialog.locator("[name=publish_date]")).to_have_value("2026-10-20")
            save()
            screen("calendar-drag")
            page.goto(base + f"/app#/kocs/discover?campaign={campaign}")
            expect(page.locator(".directory-koc")).to_be_visible()
            page.locator('[data-koc="add"]').click()
            koc_dialog = page.locator(".koc-edit-dialog")
            koc_dialog.locator("[name=group_type]").select_option("main")
            koc_dialog.locator("[type=submit]").click()
            expect(koc_dialog).not_to_be_visible(timeout=15000)
            page.goto(base + f"/app#/kocs/shortlist?campaign={campaign}")
            expect(page.locator(".koc-shortlist-board")).to_contain_text(
                "KOC chỉ trong PostgreSQL tạm"
            )
            page.goto(base + f"/app#/content/posts?campaign={campaign}")
            form("content_save")
            # The first command is new content; close and edit the existing entry.
            dialog.locator("[data-op-close]").click()
            page.locator(
                '[data-operation=content_save][data-id]:not([data-id=""])'
            ).first.click()
            koc_link = (
                dialog.locator("[name=campaign_koc_id] option")
                .nth(1)
                .get_attribute("value")
            )
            dialog.locator("[name=campaign_koc_id]").select_option(koc_link)
            save()
            page.locator("[data-content-select]").first.check()
            page.locator("[data-content-bulk=brief_bulk_sent]").click()
            save()
            page.locator("[data-content-bulk=content_bulk_submit]").click()
            save()
            expect(page.locator("[data-content-column=draft]")).to_contain_text(
                "Đã nộp"
            )
            expect(page.locator("[data-content-column=approved] .card")).to_have_count(
                0
            )
            page.goto(base + f"/app#/kocs/discover?campaign={campaign}")
            page.locator('[data-koc="crm"]').click()
            expect(koc_dialog).to_be_visible()
            koc_dialog.locator("[name=stage]").select_option("contacted")
            koc_dialog.locator("[name=notes]").fill(
                "Đã liên hệ, lưu trực tiếp ở CRM doanh nghiệp"
            )
            koc_dialog.locator("[type=submit]").click()
            expect(koc_dialog).not_to_be_visible(timeout=15000)
            page.goto(base + f"/app#/kocs/relationships?campaign={campaign}")
            page.locator("[data-koc=crm-view][data-id=table]").click()
            expect(page.locator("tbody")).to_contain_text(
                "Đã liên hệ, lưu trực tiếp ở CRM doanh nghiệp"
            )
            screen("marketing-crm")
            page.goto(base + f"/app#/collaboration/negotiation?campaign={campaign}")
            form("offer_add")
            dialog.locator("[name=amount_million]").fill("5")
            dialog.locator("[name=deliverables]").fill("Một video dọc")
            save()
            form("fee_finalize")
            dialog.locator("[name=amount_million]").fill("5")
            save()
            screen("marketing-negotiation")
            page.goto(base + f"/app#/results/overview?campaign={campaign}")
            form("actual_save")
            dialog.locator("[name=source]").fill(
                "Nguồn chỉ trong QA tạm, không phải đo thật"
            )
            dialog.locator("[name=measured_from]").fill("2020-01-01")
            dialog.locator("[name=measured_to]").fill("2020-01-02")
            dialog.locator("[name=views]").fill("100")
            save()
            screen("marketing-results")
            page.locator("[data-results-import=actuals]").click()
            csv = "measured_from,measured_to,views,engagements,clicks,orders,cost_million,revenue_million,attribution_method,source\n2026-01-01,2026-01-07,10000,780,200,10,1,3.4,utm,CSV chi trong QA\n"
            dialog.locator("[name=file]").set_input_files(
                {"name": "qa.csv", "mimeType": "text/csv", "buffer": csv.encode()}
            )
            dialog.locator("[type=submit]").click()
            expect(dialog.locator("[data-import-confirm]")).to_be_visible()
            expect(dialog).to_contain_text("1 bản đo hợp lệ")
            screen("results-import-preview")
            dialog.locator("[data-import-confirm]").click()
            expect(dialog).to_have_count(0, timeout=15000)
            expect(page.locator("#studio-content")).to_contain_text("3,4x")
            page.goto(base + f"/app#/results/reports?campaign={campaign}")
            with page.expect_download() as download_info:
                page.locator('a[href*="kind=actuals"][href*="format=xlsx"]').click()
            download = download_info.value
            assert download.suggested_filename.endswith(".xlsx")
            from openpyxl import load_workbook

            workbook = load_workbook(
                BytesIO(download.path().read_bytes()), read_only=True
            )
            assert workbook.active.max_row >= 3
            assert "ROAS" in next(workbook.active.values)
            workbook.close()
            # Each other role uses its own real database identity and RPC checks.
            for role in ["marketing_manager", "business_admin"]:
                actor = next(x for x in bridge.actors if x["role"] == role)
                auth.profile.update({**actor, "company_id": company, "is_active": True})
                page.goto(base + "/app")
                views = (
                    [
                        "portfolio",
                        "manual",
                        "payments-review",
                        "content-review",
                        "sla",
                        "delegations",
                        "analysis",
                        "weekly",
                        "alerts",
                        "account",
                        "audit",
                    ]
                    if role == "marketing_manager"
                    else [
                        "company",
                        "brands",
                        "rules",
                        "budget-limits",
                        "permissions",
                        "legal",
                        "portfolio",
                        "payments-review",
                        "alerts",
                        "account",
                        "audit",
                    ]
                )
                for view in views:
                    nav(view)
                    assert page.locator("[data-operations-retry]").count() == 0, (
                        page.locator("#workspace-content").inner_text()
                    )
                    screen(role + "-" + view)
                if role == "business_admin":
                    nav("brands")
                    form("brand_save")
                    dialog.locator("[name=name]").fill("Thương hiệu kiểm thử")
                    dialog.locator("[name=tone]").fill("Chân thật, sáng tạo")
                    dialog.locator("[name=competitors]").fill("Đối thủ kiểm thử")
                    save()
                    expect(page.locator("#workspace-content")).to_contain_text(
                        "Thương hiệu kiểm thử"
                    )
                    expect(page.locator("#workspace-content")).to_contain_text(
                        "Đối thủ kiểm thử"
                    )
                    nav("rules")
                    form("rules_save")
                    dialog.locator("[name=approval_sla_days]").fill("3")
                    save()
                    nav("audit")
                    page.locator("[data-audit-search] [name=search]").fill("brand_save")
                    page.locator("[data-audit-search] [type=submit]").click()
                    expect(page.locator("[data-audit-record]").first).to_be_visible()
                    page.locator("[data-audit-record]").first.click()
                    expect(dialog).to_contain_text("Đối thủ kiểm thử")
                    dialog.locator("[aria-label=Đóng]").click()
            auth.profile.update(fixtures["system"])
            page.goto(base + "/app")
            for view in [
                "tenants",
                "system-users",
                "policies",
                "legal",
                "health",
                "broadcasts",
                "audit",
            ]:
                nav(view)
                assert page.locator("[data-operations-retry]").count() == 0, (
                    page.locator("#workspace-content").inner_text()
                )
                screen("system-" + view)
            nav("broadcasts")
            form("broadcast_save")
            dialog.locator("[name=title]").fill("Thông báo cho cả bốn vai trò")
            dialog.locator("[name=body]").fill(
                "Nội dung kiểm thử, chỉ trong PostgreSQL tạm."
            )
            save()
            auth.profile.update(marketing)
            page.goto(base + "/app")
            expect(page.locator("#studio-content")).to_be_visible()
            page.goto(base + "/app#/notifications")
            expect(page.locator("#studio-content")).to_contain_text(
                "Thông báo cho cả bốn vai trò"
            )
            form("notification_read")
            save()
            expect(page.locator("#studio-content")).to_contain_text("Đã đọc")
            assert not errors, errors
            browser.close()
        print(
            "Four-role browser QA passed: content bulk actions, calendar drag, sourced CSV preview/commit, actual Excel, competitors, audit, health, RBAC and responsive Vietnamese UI. No Supabase writes."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
