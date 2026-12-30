"""Campaign header/navigation and stage actions. Disposable SQL only."""

import socket
import threading
import time
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService
from apps.backend.app.modules.studio.operations import OperationsService
from apps.backend.scripts.browser_qa import BrowserDashboard, assert_no_overflow
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.tests.marketing_fixtures import FakeWorkbench
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(
        Settings(public_url=base, session_secret="campaign-layout-ram-only")
    )
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row["owner_id"] = auth.profile["id"]
    studio.rows[0]["name"] = "[QA] Thử một hướng mới"
    bridge = PostgresBridge(auth, studio)
    service = CampaignService(bridge)
    campaign = studio.rows[0]["id"]
    who = {"profile": auth.profile, "access_token": "qa-token"}
    for status in ("planning", "koc_search"):
        flow = service.load(who, campaign)
        service.command(
            who,
            campaign,
            CampaignCommand(
                request_id=uuid4(),
                expected_updated_at=flow["campaign"]["updated_at"],
                action="transition",
                payload={"status": status},
            ),
        )
    app.state.auth = auth
    app.state.dashboard = BrowserDashboard()
    app.state.studio = studio
    app.state.workbench = FakeWorkbench(studio)
    app.state.campaign_workflows = service
    app.state.operations = OperationsService(bridge)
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
            url = base + f"/app#/campaign/dashboard?campaign={campaign}"
            page.goto(url)
            expect(page.locator(".campaign-identity h1")).to_have_text(
                studio.rows[0]["name"]
            )
            expect(page.locator(".campaign-stage-current h2")).to_have_text("Tìm KOC")
            expect(page.locator(".campaign-workspace-tabs > a")).to_have_count(3)
            expect(page.locator(".campaign-stage-list li")).to_have_count(11)
            expect(page.locator(".campaign-stage-list")).not_to_be_visible()
            expect(page.locator('[data-wb="campaign"]')).not_to_be_visible()
            expect(
                page.locator('[data-campaign-do="transition"]:visible')
            ).to_have_count(1)
            expect(page.locator(".campaign-next-stage")).to_have_attribute(
                "data-value", "shortlisted"
            )
            for width in (1920, 1440, 1024, 768, 390, 320):
                page.set_viewport_size({"width": width, "height": 1000})
                page.evaluate('document.activeElement?.blur()')
                page.mouse.move(0, 0)
                assert_no_overflow(page)
                page.evaluate("scrollTo(0,0)")
                page.screenshot(path=str(output / f"campaign-clean-header-{width}.png"))
                for menu in (
                    ".campaign-switcher",
                    ".campaign-actions-menu",
                    ".campaign-section-menu",
                    ".campaign-transition-menu",
                ):
                    summary = page.locator(menu + " > summary")
                    summary.click()
                    expect(
                        page.locator(menu + " .campaign-menu-content")
                    ).to_be_visible()
                    assert_no_overflow(page)
                    assert page.locator(menu + " .campaign-menu-content").evaluate(
                        "el=>{const b=el.getBoundingClientRect();return b.left>=0&&b.right<=innerWidth;}"
                    )
                    summary.press("Escape")
                    expect(summary).to_be_focused()
                    expect(page.locator(menu)).not_to_have_attribute("open", "")
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.locator(".campaign-stage-history > summary").click()
            expect(page.locator(".campaign-stage-list")).to_be_visible()
            expect(
                page.locator('.campaign-stage-list [aria-current="step"]')
            ).to_contain_text("Tìm KOC")
            page.locator(".campaign-stage-history > summary").click()
            for panel in ("overview", "expenses", "targets", "notes"):
                page.locator(f'[data-campaign-panel="{panel}"]').click()
                expect(
                    page.locator(f'[data-campaign-panel="{panel}"]')
                ).to_have_attribute("aria-pressed", "true")
                expect(page.locator("#workbench-body")).not_to_be_empty()
            for tab in ("packets", "budget", "questions"):
                page.locator(".campaign-section-menu > summary").click()
                page.locator(f'.campaign-section-menu a[href*="/{tab}?"]').click()
                expect(page.locator(".workbench-breadcrumb")).to_contain_text(
                    {
                        "packets": "Hồ sơ duyệt",
                        "budget": "Xin ngân sách & điều kiện",
                        "questions": "Trao đổi phê duyệt",
                    }[tab]
                )
                expect(page.locator("#workbench-body")).not_to_be_empty()
            page.goto(url)
            for theme in ("dark", "forest", "light"):
                page.evaluate(
                    "theme=>document.documentElement.dataset.theme=theme", theme
                )
                page.wait_for_timeout(350)
                page.screenshot(path=str(output / f"campaign-clean-header-{theme}.png"))
            for target, title in (("planning", "Lập kế hoạch"), ("draft", "Bản nháp")):
                page.locator(".campaign-transition-menu > summary").click()
                page.locator(
                    f'[data-campaign-do="transition"][data-value="{target}"]'
                ).click()
                dialog = page.locator(".campaign-dialog")
                expect(dialog).to_be_visible()
                dialog.locator('button[type="submit"]').click()
                expect(dialog).not_to_be_visible()
                expect(page.locator(".campaign-stage-current h2")).to_have_text(title)
            page.locator(".campaign-actions-menu > summary").click()
            expect(
                page.locator('.campaign-actions-menu a[title="Sửa bản nháp"]')
            ).to_be_visible()
            page.locator(
                '.campaign-actions-menu a[title="Nhân bản cấu hình chiến dịch"]'
            ).click()
            expect(page.locator("#campaign-wizard")).to_be_visible()
            expect(page.locator('[name="name"]')).to_have_value(
                studio.rows[0]["name"] + " (bản sao)"
            )
            page.goto(url)
            page.locator(".campaign-switcher > summary").click()
            page.locator('[data-wb="campaign"]').select_option(studio.rows[1]["id"])
            expect(page.locator(".campaign-identity h1")).to_have_text(
                studio.rows[1]["name"]
            )
            page.locator(".campaign-actions-menu > summary").click()
            page.locator('.campaign-actions-menu a[href="#/new-campaign"]').click()
            expect(page.locator("#campaign-wizard")).to_be_visible()
            assert not errors, errors
            browser.close()
        print(
            "Campaign layout QA passed: six widths, popup fit/keyboard, stage disclosure, four dashboard panels, approval routes, transitions, draft edit access, clone/create and switching. RAM only."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
