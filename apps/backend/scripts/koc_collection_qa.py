"""Deep collection browser QA. Mocked Actors and PostgreSQL RAM only."""

import json
import socket
import threading
import time
from datetime import UTC, datetime, timedelta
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


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(
        Settings(
            public_url=base,
            session_secret="deep-browser-ram-only",
            supabase_url="https://unused.invalid",
            publishable_key="fake-key-never-sent",
            secret_key="fake-secret-never-sent",
            apify_enabled=True,
            apify_token="fake-token-only",
        )
    )
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    marketing = auth.profile.copy()
    studio = FakeStudio(auth.profile)
    bridge = PostgresBridge(auth, studio)
    fixtures = bridge.send({"prepare_manual": True})
    auth.profile.update(fixtures["system"])
    app.state.auth = auth
    app.state.dashboard = BrowserDashboard()
    app.state.studio = studio
    app.state.workbench = FakeWorkbench(studio)
    app.state.operations = OperationsService(bridge)
    app.state.campaign_workflows = CampaignService(bridge)
    app.state.kocs = KocService(bridge)
    app.state.koc_imports = KocImportService(bridge)
    calls = []
    recent = raw_post(collectCount=20)
    old = raw_post(
        id="720000000000000002",
        createTimeISO=(datetime.now(UTC) - timedelta(days=200)).isoformat(),
        webVideoUrl="https://www.tiktok.com/@test.only/video/720000000000000002",
    )
    stamp = datetime.now(UTC).isoformat()

    def provider_response(request):
        calls.append(request)
        path = request.url.path
        if request.method == "POST":
            payload = json.loads(request.content)
            if "comments-scraper" in path:
                assert payload["postURLs"] == [recent["webVideoUrl"]]
                run = "CommentBrowserRam"
            else:
                assert payload["oldestPostDateUnified"] == "365 days"
                run = "HistoryBrowserRam"
            return httpx.Response(201, json={"data": {"id": run}})
        if "/actor-runs/" in path:
            run = path.rsplit("/", 1)[-1]
            return httpx.Response(
                200,
                json={
                    "data": {
                        "id": run,
                        "status": "SUCCEEDED",
                        "finishedAt": stamp,
                        "defaultDatasetId": "HistoryDataRam"
                        if run.startswith("History")
                        else "CommentDataRam",
                    }
                },
            )
        if "HistoryDataRam" in path:
            return httpx.Response(200, json=[recent, old])
        return httpx.Response(
            200,
            json=[
                {
                    "cid": "730000000000000001",
                    "videoWebUrl": recent["webVideoUrl"],
                    "text": "Bình luận <img src=x onerror=alert(1)>",
                    "diggCount": 5,
                    "createTimeISO": (
                        datetime.now(UTC) - timedelta(days=1)
                    ).isoformat(),
                    "uid": "PRIVATE",
                    "uniqueId": "PRIVATE",
                }
            ],
        )

    provider = ApifyProvider(app.state.settings, httpx.MockTransport(provider_response))
    app.state.koc_scans = KocScanService(bridge, provider)
    app.state.koc_discovery = KocDiscoveryService(bridge, provider)
    app.state.koc_collections = KocCollectionService(bridge, provider)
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
            expect(page.locator("[data-collection-new]")).to_be_enabled()
            page.locator("[data-collection-new]").click()
            dialog = page.locator(".koc-collection-dialog")

            def screen(name):
                for width in (1440, 390, 320):
                    page.set_viewport_size({"width": width, "height": 960})
                    assert_no_overflow(page)
                    screenshot(page, output / f"koc-deep-{name}-{width}.png")
                page.set_viewport_size({"width": 1440, "height": 1000})

            dialog.locator("[name=username]").fill("@test.only")
            dialog.locator("[name=category]").fill("Ngành kiểm thử")
            dialog.locator("[name=acknowledge_cost]").check()
            expect(dialog.locator("[name=max_history_posts]")).to_have_value("50")
            expect(dialog.locator("[name=comment_posts]")).to_have_value("3")
            expect(dialog.locator("[name=comments_per_post]")).to_have_value("10")
            assert not calls
            screen("form")

            def lost(route):
                response = route.fetch()
                assert response.status == 200
                route.fulfill(
                    status=503,
                    content_type="application/json",
                    body='{"message":"Mất phản hồi QA"}',
                )

            create_pattern = "**/operations/koc-collections"

            def lost_create(route):
                if route.request.method == "POST":
                    lost(route)
                    page.unroute(create_pattern, lost_create)
                else:
                    route.continue_()

            page.route(create_pattern, lost_create)
            dialog.locator("[type=submit]").click()
            expect(dialog).to_contain_text("Mất phản hồi QA")
            expect(dialog.locator("[name=username]")).to_be_disabled()
            dialog.locator("[type=submit]").click()
            expect(dialog).to_contain_text("@test.only")
            expect(dialog).to_have_attribute("aria-busy", "false")
            dialog.locator("[data-collection-close]").click()
            expect(dialog).not_to_be_visible()
            expect(page.locator("[data-koc-collections]")).to_contain_text(
                "Chờ duyệt nguồn", timeout=45000
            )
            assert len([r for r in calls if r.method == "POST"]) == 2
            who = {"profile": auth.profile, "access_token": "qa-token"}
            assert app.state.koc_imports.list(who, ImportQuery())["total"] == 0
            page.locator("[data-collection-open]").first.click()
            expect(dialog).to_contain_text("Chờ duyệt nguồn")
            expect(dialog).to_contain_text("7,8%")
            expect(dialog).to_contain_text("Chờ dữ liệu / AI")
            expect(dialog).not_to_contain_text("PRIVATE")
            assert page.locator("img[src=x]").count() == 0
            screen("preview")
            dialog.locator("[data-collection-close]").click()
            current = app.state.koc_collections.list(who)["items"][0]
            delayed_job = app.state.koc_collections.detail(who, current["id"])
            delayed_job.update(
                status="running",
                stage="history_poll",
                report=None,
                created_at=(datetime.now(UTC) - timedelta(hours=3)).isoformat(),
                updated_at=(datetime.now(UTC) - timedelta(hours=3)).isoformat(),
                worker={"status": "error", "message": "Bộ xử lý bị gián đoạn (QA)."},
            )
            reads = 0

            def delayed_status(route):
                nonlocal reads
                reads += 1
                if reads == 1:
                    route.fulfill(status=200, json=delayed_job)
                elif reads == 2:
                    route.fulfill(
                        status=503, json={"message": "Mất kết nối tiến độ QA"}
                    )
                else:
                    route.continue_()

            page.route("**/operations/koc-collections/" + current["id"], delayed_status)
            page.locator("[data-collection-open]").first.click()
            expect(dialog.locator("[data-collection-progress]")).to_contain_text("180")
            expect(dialog.locator("[data-collection-stalled]")).to_be_visible()
            expect(dialog.locator("[data-collection-worker]")).to_contain_text(
                "gián đoạn"
            )
            screen("stalled")
            expect(dialog).to_contain_text("Mất kết nối tiến độ QA", timeout=10000)
            expect(dialog).to_contain_text("Chờ duyệt nguồn", timeout=10000)
            dialog.locator("[data-collection-decision=commit]").click()
            expect(dialog).to_contain_text("Cần xác nhận")
            dialog.locator("[name=collection_acknowledge]").check()
            page.route("**/operations/koc-collections/*/commands", lost, times=1)
            dialog.locator("[data-collection-decision=commit]").click()
            expect(dialog).to_contain_text("Mất phản hồi QA")
            dialog.locator("[data-collection-decision=commit]").click()
            expect(dialog).to_contain_text("Đã nhập")
            expect(dialog).to_have_attribute("aria-busy", "false")
            dialog.locator("[data-collection-close]").click()
            assert app.state.koc_imports.list(who, ImportQuery())["total"] == 1
            expect(page.locator("[data-koc-import-profiles]")).to_contain_text(
                "test.only"
            )
            expect(page.locator("[data-koc-import-batches]")).to_contain_text("Đã nhập")
            auth.profile.update(marketing)
            page.goto(base + "/app?qa-role=marketing#/kocs/discover")
            page.locator(".directory-koc").filter(has_text="test.only").locator(
                "[data-koc=profile]"
            ).click()
            profile = page.locator("#koc-profile-dialog")
            expect(profile).to_contain_text("Nguồn thu thập sâu đã duyệt")
            expect(profile).not_to_contain_text("HistoryBrowserRam")
            screen("marketing")
            assert not errors, errors
            browser.close()
        print(
            "Deep collection QA passed: automatic backend worker, live catalog polling, stalled-job warnings and recovery after a polling error, 50-post/30-comment defaults, 2 bounded mocked runs after closing browser view, retries, reviewed atomic publication, 90/365 separation, XSS and 1440/390/320. No paid calls or live DB writes."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
