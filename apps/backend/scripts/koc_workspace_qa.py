"""KOC browser -> FastAPI -> disposable PostgreSQL. Never writes Supabase."""

import socket
import threading
import time
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignService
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
    app = create_app(Settings(public_url=base, session_secret="koc-disposable-qa"))
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row["owner_id"] = auth.profile["id"]
    bridge = PostgresBridge(auth, studio)
    catalogue = bridge.send({"prepare_kocs": True})

    class Workbench(FakeWorkbench):
        def load(self, identity, campaign_id=None):
            result = super().load(identity, campaign_id)
            result["koc_profiles"] = catalogue
            return result

    app.state.auth = auth
    app.state.studio = studio
    app.state.workbench = Workbench(studio)
    app.state.dashboard = BrowserDashboard()
    app.state.campaign_workflows = CampaignService(bridge)
    app.state.operations = OperationsService(bridge)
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
            form = page.locator(".koc-edit-dialog")
            profile = page.locator("#koc-profile-dialog")

            def route(tab):
                page.goto(base + f"/app#/kocs/{tab}?campaign={campaign}")
                expect(page.locator("#koc-workspace")).to_be_visible()

            def save():
                form.locator("button[type=submit]").click()
                expect(form).not_to_be_visible(timeout=15000)
                expect(page.locator("#koc-workspace")).to_be_visible()

            def screen(name):
                for width in [1440, 390, 320]:
                    page.set_viewport_size({"width": width, "height": 960})
                    assert_no_overflow(page)
                    assert page.locator(".card .card").count() == 0
                    screenshot(page, output / f"koc-{name}-{width}.png")
                    if name == "profile-overview":
                        page.screenshot(path=str(output / f"koc-metrics-{width}.png"), full_page=False)
                page.set_viewport_size({"width": 1440, "height": 1000})

            route("discover")
            expect(page.locator(".directory-koc")).to_have_count(12)
            expect(page.locator(".koc-summary").first).to_contain_text("14")
            page.locator('[data-koc=page][data-id="1"]').click()
            expect(page.locator(".directory-koc")).to_have_count(2)
            page.locator('[data-koc=page][data-id="-1"]').click()
            expect(page.locator(".directory-koc")).to_have_count(12)
            page.locator("[name=platforms][value=TikTok]").check()
            page.locator("#koc-search-form [type=submit]").click()
            expect(page.locator(".directory-koc")).to_have_count(7)
            expect(page.locator("#koc-filter-chips")).to_contain_text("TikTok")
            page.locator("[data-koc=reset]").click()
            expect(page.locator(".directory-koc")).to_have_count(12)
            page.locator("[name=audience_gender]").select_option("female")
            page.locator("#koc-search-form [type=submit]").click()
            expect(page.locator(".koc-summary").first).to_contain_text("13")
            page.locator("[data-koc=reset]").click()
            expect(page.locator(".directory-koc")).to_have_count(12)
            page.locator(f'[data-koc=profile][data-id="{catalogue[2]["id"]}"]').first.click()
            expect(profile).to_be_visible()
            expect(profile.locator('.koc-metrics')).to_contain_text('ER trung vị')
            expect(profile.locator('.koc-metrics')).to_contain_text('7,8%')
            expect(profile.locator('.koc-metrics')).to_contain_text('Chưa đủ dữ liệu')
            assert 'NaN' not in profile.inner_text()
            assert profile.locator('a[href^="javascript:"]').count() == 0
            for tab in ["overview", "audience", "content", "risks", "history"]:
                profile.locator(f"[data-koc=profile-tab][data-id={tab}]").click()
                expect(page.locator("#koc-profile-content")).to_be_visible()
                screen("profile-" + tab)
            profile.locator("[data-koc=profile-close]").click()
            # Cross-page selection and comparison remain independent of AI scores.
            page.locator("[data-koc-select]").nth(0).check()
            page.locator("[data-koc-select]").nth(1).check()
            page.locator("[data-koc=compare-selected]").click()
            expect(page.locator("#koc-comparison th")).to_have_count(3)
            page.locator("[data-koc=watch-selected]").click()
            expect(page.locator(".directory-koc")).to_have_count(12)
            page.locator("[data-koc=mode][data-id=followed]").click()
            expect(page.locator(".directory-koc")).to_have_count(2)
            page.locator("[data-koc=hide]").first.click()
            expect(page.locator(".directory-koc")).to_have_count(1)
            page.locator("[data-koc=mode][data-id=hidden]").click()
            expect(page.locator(".directory-koc")).to_have_count(1)
            page.locator("[data-koc=hide]").click()
            expect(page.locator(".directory-koc")).to_have_count(0)
            page.locator("[data-koc=mode][data-id=discover]").click()
            expect(page.locator(".directory-koc")).to_have_count(12)
            page.locator("[data-koc=layout][data-id=table]").click()
            expect(page.locator("#koc-directory-results tbody tr")).to_have_count(12)
            screen("directory-table")
            page.locator("[data-koc=layout][data-id=cards]").click()
            screen("directory-cards")
            # Save and restore the complete manual filter set through workspace RPC.
            page.locator("[name=platforms][value=TikTok]").check()
            page.locator("[data-koc=save-search]").click()
            op = page.locator(".operation-dialog[open]")
            expect(op).to_be_visible()
            op.locator("[name=name]").fill("TikTok kiểm thử")
            op.locator("[type=submit]").click()
            expect(op).not_to_be_visible()
            page.locator("[data-koc=mode][data-id=saved]").click()
            expect(page.locator("#koc-workspace")).to_contain_text("TikTok kiểm thử")
            page.locator("[data-koc=apply-search]").click()
            expect(page.locator(".directory-koc")).to_have_count(7)
            page.locator("[data-koc=reset]").click()
            expect(page.locator(".directory-koc")).to_have_count(12)
            # Add two main KOCs and one reserve using atomic commands.
            page.locator("[data-koc-select]").nth(0).check()
            page.locator("[data-koc-select]").nth(1).check()
            page.locator("[data-koc=add-selected]").click()
            form.locator("[name=group_type]").select_option("main")
            save()
            page.locator("[data-koc=add]").nth(2).click()
            save()
            route("shortlist")
            expect(page.locator(".koc-short-item")).to_have_count(3)
            screen("shortlist")
            page.locator("[data-koc=swap]").click()
            save()
            expect(page.locator("[data-koc-drop=main] .koc-short-item")).to_have_count(
                2
            )
            # Desktop drag has the same reviewed mutation as the accessible move button.
            source = page.locator("[data-koc-drop=backup] .koc-short-item").first
            source.drag_to(page.locator("[data-koc-drop=risky]"))
            expect(form).to_be_visible()
            form.locator("[name=notes]").fill("Giữ để kiểm chứng dữ liệu nguồn")
            save()
            expect(page.locator("[data-koc-drop=risky] .koc-short-item")).to_have_count(
                1
            )
            with page.expect_response(
                lambda r: (
                    r.url.endswith("/studio/kocs/commands")
                    and r.request.method == "POST"
                )
            ) as contact_response:
                page.locator("[data-koc=contact-main]").click()
            assert contact_response.value.status == 200, contact_response.value.text()
            route("relationships")
            expect(page.locator(".koc-crm-item")).to_have_count(2)
            screen("crm-board")
            page.locator("[data-koc=crm]").first.click()
            form.locator("[name=health]").select_option("4")
            form.locator("[name=notes]").fill("Ghi chú <img src=x onerror=alert(1)>")
            save()
            assert page.locator("img[src=x]").count() == 0
            page.locator("[data-koc=contact]").first.click()
            form.locator("[name=note]").fill("Đã trao đổi về brief")
            bridge.lost_response = True
            form.locator("[type=submit]").click()
            expect(form.locator("#koc-form-error")).to_be_visible()
            expect(form.locator("[name=note]")).to_have_value("Đã trao đổi về brief")
            screen("contact-form")
            save()
            page.locator("[data-koc=crm-next]").first.click()
            expect(page.locator(".koc-crm-item")).to_have_count(2)
            page.locator("[data-koc=crm-view][data-id=table]").click()
            expect(page.locator("#koc-workspace tbody tr")).to_have_count(2)
            screen("crm-table")
            page.locator("[data-koc=profile]").first.click()
            profile.locator("[data-koc=profile-tab][data-id=history]").click()
            expect(profile).to_contain_text("Đã trao đổi về brief")
            assert (
                profile.locator(".koc-history-event")
                .filter(has_text="Đã trao đổi về brief")
                .count()
                == 1
            )
            profile.locator("[data-koc=profile-close]").click()
            page.locator("[data-koc=crm-view][data-id=funnel]").click()
            expect(page.locator("#koc-workspace")).to_contain_text("Đã tới hoặc vượt")
            screen("crm-funnel")
            assert not errors, errors
            browser.close()
        print(
            "KOC browser QA passed: advanced filters, full-catalogue counts, profiles, comparison, bulk actions, saved searches, atomic shortlist/swap/drag, CRM/contact history/retry and desktop/mobile. No Supabase writes."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
