"""Discovery -> private shortlist -> bounded paid handoff -> public profile. Mock/RAM only."""

import json
import socket
import threading
import time
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignService
from apps.backend.app.modules.studio.koc_collections import KocCollectionService
from apps.backend.app.modules.studio.koc_imports import ImportQuery, KocImportService
from apps.backend.app.modules.studio.koc_scans import (
    KocDiscoveryService,
    KocScanService,
)
from apps.backend.app.modules.studio.kocs import KocService
from apps.backend.app.modules.studio.operations import OperationsService
from apps.backend.app.services.apify import ApifyProvider
from apps.backend.scripts.browser_qa import (
    BrowserDashboard,
    assert_no_overflow,
    screenshot,
)
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.tests.marketing_fixtures import FakeWorkbench
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth
from apps.backend.tests.test_koc_imports import raw_post
from apps.web.tests.layout_checks import assert_dialog_header, assert_table_layout


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(
        Settings(
            public_url=base,
            session_secret="discovery-qa-only",
            apify_enabled=True,
            apify_token="mock-only",
        )
    )
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    marketing = auth.profile.copy()
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row["owner_id"] = auth.profile["id"]
    bridge = PostgresBridge(auth, studio)
    fixture = bridge.send({"prepare_manual": True})
    app.state.auth = auth
    app.state.dashboard = BrowserDashboard()
    app.state.studio = studio
    app.state.workbench = FakeWorkbench(studio)
    app.state.operations = OperationsService(bridge)
    app.state.campaign_workflows = CampaignService(bridge)
    app.state.kocs = KocService(bridge)
    app.state.koc_imports = KocImportService(bridge)
    calls, runs = [], {}
    provider_finished = False

    def row(handle, kid, post):
        item = raw_post(
            id=post,
            webVideoUrl=f"https://www.tiktok.com/@{handle}/video/{post}",
            collectCount=20,
            searchQuery="review mỹ phẩm",
        )
        item["authorMeta"].update(
            id=kid, name=handle, nickName="Ứng viên <img src=x onerror=alert(1)>",
            signature=("Review mỹ phẩm, chăm sóc da và trải nghiệm sản phẩm hằng ngày. " * 6)
            + "Liên hệ: preview-contact@example.test #" + "skincare" * 18,
        )
        return item

    one = row("candidate.one", "710000000000000081", "720000000000000081")
    two = row("candidate.two", "710000000000000082", "720000000000000082")

    def provider_response(request):
        calls.append(request)
        if request.method == "POST":
            payload = json.loads(request.content)
            rid = f"DiscoveryQaRun{len(runs) + 1}"
            dataset = f"DiscoveryQaData{len(runs) + 1}"
            rows = (
                [one, one, two]
                if "searchQueries" in payload
                else [one if payload["profiles"][0] == "candidate.one" else two]
            )
            runs[rid] = {
                "id": rid,
                "defaultDatasetId": dataset,
                "finishedAt": datetime.now(UTC).isoformat(),
                "rows": rows,
            }
            return httpx.Response(201, json={"data": {"id": rid}})
        if "/actor-runs/" in request.url.path:
            run = runs[request.url.path.split("/")[-1]]
            return httpx.Response(
                200,
                json={
                    "data": {k: v for k, v in run.items() if k != "rows"}
                    | {"status": "SUCCEEDED" if provider_finished else "RUNNING"}
                },
            )
        dataset = request.url.path.split("/")[-2]
        return httpx.Response(
            200,
            json=next(
                run["rows"]
                for run in runs.values()
                if run["defaultDatasetId"] == dataset
            ),
        )

    provider = ApifyProvider(app.state.settings, httpx.MockTransport(provider_response))
    app.state.koc_scans = KocScanService(bridge, provider)
    app.state.koc_discovery = KocDiscoveryService(bridge, provider)
    app.state.koc_collections = KocCollectionService(bridge, provider)
    auth.profile.update(fixture["system"])
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    errors = []
    output = ROOT / "test-results"
    output.mkdir(exist_ok=True)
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
            page.locator("[data-view=koc-data]").click()
            expect(page.locator("[data-discovery-new]")).to_be_enabled()
            page.locator("[data-discovery-new]").click()
            dialog = page.locator(".koc-discovery-dialog")

            def screen(name):
                for width, theme in ((1440, 'light'), (1440, 'dark'), (1024, 'forest'), (390, 'light'), (320, 'dark')):
                    page.set_viewport_size({"width": width, "height": 960})
                    page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
                    page.wait_for_timeout(250)
                    assert_no_overflow(page)
                    consent = dialog.locator(".koc-import-consent span")
                    if consent.count():
                        assert consent.evaluate(
                            "el => el.scrollWidth <= el.clientWidth + 1"
                        )
                    screenshot(page, output / f"koc-discovery-{name}-{width}-{theme}.png")
                    assert_table_layout(page)
                    assert_dialog_header(page)
                    if name == 'candidates':
                        tables = dialog.locator('.studio-table-scroll')
                        tables.evaluate_all('nodes => nodes.forEach(node => node.scrollLeft = node.scrollWidth)')
                        screenshot(page, output / f"koc-discovery-{name}-columns-end-{width}-{theme}.png")
                        assert_table_layout(page)
                        tables.evaluate_all('nodes => nodes.forEach(node => node.scrollLeft = 0)')
                page.set_viewport_size({"width": 1440, "height": 1000})
                page.evaluate("document.documentElement.dataset.theme = 'light'")

            dialog.locator("[name=queries]").fill("review mỹ phẩm\nskincare")
            dialog.locator("[name=category]").fill("Làm đẹp")
            dialog.locator("[name=max_charge_usd]").fill("0.10")
            dialog.locator("[name=acknowledge_cost]").check()
            screen("form")
            dialog.locator("[type=submit]").click()
            expect(dialog).to_contain_text("Run Apify")
            screen("running")
            dialog.locator("[data-discovery-close]").click()
            provider_finished = True
            expect(page.locator("[data-koc-discovery]")).to_contain_text(
                "Danh sách sẵn sàng",
                timeout=15000,
            )
            page.locator("[data-discovery-open]").first.click()
            expect(dialog.locator("[data-candidate-select]")).to_have_count(
                2, timeout=15000
            )
            assert dialog.locator("img[src=x]").count() == 0
            identity = {"profile": auth.profile, "access_token": "qa-token"}
            assert app.state.koc_imports.list(identity, ImportQuery())["total"] == 0
            dialog.get_by_role(
                "checkbox", name="Chọn candidate.one", exact=True
            ).check()
            expect(dialog.locator("[data-discovery-selected]")).to_have_text(
                "1 đã chọn"
            )
            row_two = dialog.locator("tr").filter(has_text="@candidate.two")
            row_two.get_by_role("button", name="Bỏ qua ứng viên", exact=True).click()
            expect(row_two).to_contain_text("Bỏ qua")
            row_two.get_by_role("button", name="Khôi phục ứng viên", exact=True).click()
            expect(row_two).to_contain_text("Ứng viên")
            dialog.get_by_role(
                "checkbox", name="Chọn candidate.two", exact=True
            ).check()
            expect(dialog.locator("[data-discovery-selected]")).to_have_text(
                "2 đã chọn"
            )
            screen("candidates")
            dialog.locator("[data-discovery-close]").click()
            page.locator("[data-discovery-open]").first.click()
            expect(dialog.locator("[data-discovery-selected]")).to_have_text(
                "2 đã chọn"
            )
            provider_finished = False
            dialog.locator("[data-discovery-launch-form]").click()
            dialog.locator("[name=max_posts]").fill("20")
            dialog.locator("[name=total_max_charge_usd]").fill("0.20")
            dialog.locator("[name=acknowledge_cost]").check()
            screen("confirm-cost")

            def lost_response(route):
                upstream = route.fetch()
                assert upstream.status == 200
                route.fulfill(
                    status=503,
                    content_type="application/json",
                    body='{"message":"Mất phản hồi sau khi tạo lượt, chỉ trong QA"}',
                )

            page.route("**/koc-discovery/*/launch", lost_response, times=1)
            dialog.locator("[type=submit]").click()
            expect(dialog.locator("[data-discovery-error]")).to_contain_text(
                "Mất phản hồi", timeout=30000
            )
            expect(dialog.locator("[name=total_max_charge_usd]")).to_be_disabled()
            dialog.locator("[type=submit]").click()
            expect(dialog).to_contain_text("Lượt quét đã tạo", timeout=15000)
            assert len([r for r in calls if r.method == "POST"]) == 3
            assert app.state.koc_imports.list(identity, ImportQuery())["total"] == 0
            screen("handoff")
            dialog.locator("[data-discovery-scan]").first.click()
            scan_dialog = page.locator(".koc-scan-dialog")
            expect(scan_dialog).to_be_visible()
            provider_finished = True
            scan_dialog.locator("[data-koc-scan-refresh]").click()
            expect(scan_dialog).to_contain_text("7,8%", timeout=15000)
            scan_dialog.locator("[data-koc-scan-batch]").click()
            imported = page.locator(".koc-file-dialog")
            expect(imported.locator("[name=acknowledge]")).to_be_visible()
            assert app.state.koc_imports.list(identity, ImportQuery())["total"] == 0
            imported.locator("[name=acknowledge]").check()
            imported.locator("[data-koc-import-decision=commit]").click()
            expect(imported).to_contain_text("Đã nhập", timeout=15000)
            assert app.state.koc_imports.list(identity, ImportQuery())["total"] == 1
            imported.locator("[data-koc-import-close]").click()
            auth.profile.update(marketing)
            page.goto(base + "/app?qa-role=marketing#/kocs/discover")
            expect(
                page.locator(".directory-koc").filter(has_text="candidate.")
            ).to_have_count(1, timeout=15000)
            assert (
                page.request.get(base + "/api/v1/operations/koc-discovery").status
                == 403
            )
            assert not errors, errors
            browser.close()
        print(
            "Discovery browser QA passed: keyword search, dedup, saved selection, dismiss/restore, separate cost consent, lost-response retry without paid duplicates, reviewed import and Marketing; 1440/390/320, no real Apify/Supabase writes."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
