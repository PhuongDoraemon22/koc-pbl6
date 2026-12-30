"""Admin import -> real FastAPI/PostgreSQL -> Marketing discovery. RAM data only."""

import json
import socket
import threading
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignService
from apps.backend.app.modules.studio.koc_collections import KocCollectionService
from apps.backend.app.modules.studio.koc_imports import (
    ImportDecision,
    ImportOptions,
    ImportQuery,
    KocImportService,
)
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


def main(*, layout_only=False):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(
        Settings(
            public_url=base,
            session_secret="koc-import-browser-qa-only",
            apify_enabled=True,
            apify_token="mock-provider-qa-only",
        )
    )
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    marketing = auth.profile.copy()
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row["owner_id"] = auth.profile["id"]
    bridge = PostgresBridge(auth, studio)
    fixtures = bridge.send({"prepare_manual": True})
    app.state.auth = auth
    app.state.dashboard = BrowserDashboard()
    app.state.studio = studio
    app.state.workbench = FakeWorkbench(studio)
    app.state.operations = OperationsService(bridge)
    app.state.campaign_workflows = CampaignService(bridge)
    app.state.kocs = KocService(bridge)
    app.state.koc_imports = KocImportService(bridge)
    provider_calls = []
    scan_ready = False
    reject_next_scan = True

    def provider_response(request):
        nonlocal reject_next_scan
        provider_calls.append(request)
        if request.method == "POST":
            assert json.loads(request.content)["oldestPostDateUnified"] == "90 days"
            if reject_next_scan:
                reject_next_scan = False
                return httpx.Response(
                    400,
                    json={
                        "error": {
                            "type": "invalid-input",
                            "message": "Field input.oldestPostDateUnified SECRET",
                        }
                    },
                )
            return httpx.Response(201, json={"data": {"id": "RunForBrowserQa"}})
        if "/actor-runs/" in request.url.path:
            return httpx.Response(
                200,
                json={
                    "data": {
                        "id": "RunForBrowserQa",
                        "status": "SUCCEEDED" if scan_ready else "RUNNING",
                        "defaultDatasetId": "DataForBrowserQa",
                        "finishedAt": datetime.now(UTC).isoformat(),
                    }
                },
            )
        row = raw_post(
            id="720000000000000003",
            webVideoUrl="https://www.tiktok.com/@scan.only/video/720000000000000003",
            collectCount=20,
        )
        row["authorMeta"].update(id="710000000000000003", name="scan.only")
        return httpx.Response(200, json=[row])

    app.state.koc_scans = KocScanService(
        bridge,
        ApifyProvider(app.state.settings, httpx.MockTransport(provider_response)),
    )
    app.state.koc_discovery = KocDiscoveryService(bridge, app.state.koc_scans.provider)
    app.state.koc_collections = KocCollectionService(
        bridge, app.state.koc_scans.provider
    )
    auth.profile.update(fixtures["system"])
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
            context = browser.new_context(
                viewport={"width": 1440, "height": 1000}, timezone_id="Asia/Ho_Chi_Minh"
            )
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/auth/login")
            page.locator("#email").fill(PROFILE["email"])
            page.locator("#password").fill("Valid@123")
            page.get_by_role("button", name="Đăng nhập", exact=True).click()
            page.wait_for_url(base + "/app")
            page.locator("[data-view=koc-data]").click()
            expect(
                page.get_by_role("heading", name="Kho dữ liệu KOC", exact=True)
            ).to_be_visible()
            dialog = page.locator(".koc-file-dialog")

            def screen(name):
                for width in (1440, 390, 320):
                    page.set_viewport_size({"width": width, "height": 960})
                    assert_no_overflow(page)
                    consent = dialog.locator(".koc-import-consent span")
                    if consent.count():
                        assert consent.evaluate(
                            "el => el.scrollWidth <= el.clientWidth + 1"
                        ), f"Consent text overflows at {width}px"
                    scan_table = page.locator(
                        ".koc-scan-dialog[open] .studio-table"
                    ).first
                    if scan_table.count() and width <= 600:
                        assert scan_table.evaluate(
                            "el => el.getBoundingClientRect().right <= window.innerWidth"
                        ), "Scan metric values must fit on mobile"
                    screenshot(page, output / f"koc-import-{name}-{width}.png")
                    assert_table_layout(page)
                    assert_dialog_header(page)
                page.set_viewport_size({"width": 1440, "height": 1000})

            def long_caption_layout(who):
                # Reproduce the user's 20/26 batch without production data.
                long_posts = []
                for index in range(26):
                    post_id = str(790000000000000000 + index)
                    long_posts.append(raw_post(
                        id=post_id,
                        text=("Giỏ hàng đã cập nhật xu hướng thời trang mới, mời bạn tham khảo. " * 5)
                        + "#" + "thoitrang" * 18 + " <img src=x onerror=alert(1)>",
                        webVideoUrl=f"https://www.tiktok.com/@test.only/video/{post_id}",
                    ))
                batch = app.state.koc_imports.prepare(
                    who, json.dumps(long_posts).encode(), 'long-caption-layout-qa.json',
                    ImportOptions(category='Kiểm tra chữ dài', observed_at=datetime.now(UTC), request_id=uuid4()),
                )['batch']
                expect(page.locator(f'[data-koc-import-batch="{batch["id"]}"]')).to_be_visible(timeout=12000)
                page.locator(f'[data-koc-import-batch="{batch["id"]}"]').click()
                expect(dialog).to_contain_text('Bài đăng (20/26)')
                for theme in ('light', 'forest', 'dark'):
                    page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
                    page.wait_for_timeout(250)
                    screen('long-captions-' + theme)
                    for width in (1440, 390, 320):
                        page.set_viewport_size({'width': width, 'height': 960})
                        dialog.evaluate('''dialog => {
                            const table=dialog.querySelector('.koc-import-posts-table');
                            const header=dialog.querySelector('.dialog-title');
                            dialog.scrollTop+=table.getBoundingClientRect().top-header.getBoundingClientRect().bottom-12;
                            table.parentElement.scrollLeft=0;
                        }''')
                        assert_table_layout(page)
                        assert_dialog_header(page)
                        page.screenshot(path=str(output / f'koc-import-long-caption-rows-{width}-{theme}.png'))
                        dialog.locator('.koc-import-posts-table').evaluate('table => table.parentElement.scrollLeft=table.parentElement.scrollWidth')
                        assert_table_layout(page)
                        page.screenshot(path=str(output / f'koc-import-long-caption-columns-end-{width}-{theme}.png'))
                    page.set_viewport_size({'width': 1440, 'height': 1000})
                dialog.locator('[data-koc-import-expand=posts]').click()
                expect(dialog).to_contain_text('Bài đăng (26/26)')
                screen('long-captions-expanded')
                assert dialog.locator('img[src=x]').count() == 0

            if layout_only:
                long_caption_layout({'profile': auth.profile, 'access_token': 'qa-token'})
                assert not errors, errors
                browser.close()
                print('Long-caption layout QA passed: 20/26 and 26/26 posts, left/right columns, sticky header and 1440/390/320 in all three themes; RAM/mock only.')
                return

            screen("empty")
            page.locator("[data-koc-import-new]").click()
            dialog.locator("[name=category]").fill("Ngành kiểm thử")
            observed = datetime.now(UTC) - timedelta(hours=1)
            dialog.locator("[name=observed_at]").fill(
                observed.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).strftime(
                    "%Y-%m-%dT%H:%M:%S"
                )
            )
            dialog.locator("[name=source_url]").fill(
                "https://console.apify.com/actors/runs/ram-only"
            )
            with page.expect_file_chooser() as chooser:
                dialog.locator("[data-koc-import-choose]").click()
            chooser.value.set_files(
                {
                    "name": "invalid.json",
                    "mimeType": "application/json",
                    "buffer": json.dumps([raw_post(playCount=-1)]).encode(),
                }
            )
            dialog.locator("[type=submit]").click()
            expect(dialog.locator("[data-koc-import-issues]")).to_contain_text(
                "Dữ liệu chưa hợp lệ"
            )
            screen("invalid")
            known = raw_post()
            unknown = raw_post(
                id="720000000000000002",
                webVideoUrl="https://www.tiktok.com/@unknown.only/video/720000000000000002",
            )
            unknown["authorMeta"] = {
                "id": "710000000000000002",
                "name": "unknown.only",
                "nickName": "KOC chưa có followers",
            }
            dialog.locator("[name=file]").set_input_files(
                {
                    "name": "source-qa.json",
                    "mimeType": "application/json",
                    "buffer": json.dumps([known, unknown]).encode(),
                }
            )
            dialog.locator("[type=submit]").click()
            expect(dialog.locator("[data-koc-import-decision=commit]")).to_be_visible(
                timeout=15000
            )
            expect(dialog).to_contain_text("2 hồ sơ · 2 bài đăng")
            expect(dialog).to_contain_text("Chưa có")
            assert page.locator("img[src=x]").count() == 0
            assert (
                app.state.koc_imports.list(
                    {"profile": auth.profile, "access_token": "qa-token"}, ImportQuery()
                )["total"]
                == 0
            )
            dialog.locator("[data-koc-import-decision=commit]").click()
            expect(dialog.locator("[data-koc-import-error]")).to_contain_text(
                "Cần xác nhận"
            )
            screen("preview")
            dialog.locator("[name=acknowledge]").check()

            def lost_response(route):
                upstream = route.fetch()
                assert upstream.status == 200
                route.fulfill(
                    status=503,
                    content_type="application/json",
                    body='{"message":"Mất phản hồi sau khi lưu, chỉ trong QA"}',
                )

            page.route("**/operations/koc-imports/*/commands", lost_response, times=1)
            dialog.locator("[data-koc-import-decision=commit]").click()
            expect(dialog.locator("[data-koc-import-error]")).to_contain_text(
                "Mất phản hồi"
            )
            dialog.locator("[data-koc-import-decision=commit]").click()
            expect(dialog).to_contain_text("Đã nhập", timeout=15000)
            expect(dialog).to_contain_text("2 hồ sơ mới")
            expect(dialog).to_have_attribute("aria-busy", "false")
            dialog.locator("[data-koc-import-close]").click()
            expect(dialog).not_to_be_visible()
            expect(page.locator("#workspace-content")).to_contain_text("test.only")
            screen("catalog")
            page.locator("[data-koc-import-batch]").first.click()
            expect(dialog).to_contain_text("Đã nhập")
            expect(dialog.locator("[data-koc-import-decision=commit]")).to_have_count(0)
            dialog.locator("[data-koc-import-close]").click()
            # A separate writer changes the warehouse while the page/form stay open.
            search = page.locator("[data-koc-import-search] [name=search]")
            search.fill("Nội dung tìm kiếm đang gõ")
            page.locator("[data-koc-import-new]").click()
            dialog.locator("[name=category]").fill("Nội dung chưa gửi")
            incoming = raw_post(
                id="720000000000000009",
                webVideoUrl="https://www.tiktok.com/@realtime.only/video/720000000000000009",
            )
            incoming["authorMeta"].update(id="710000000000000009", name="realtime.only")
            who = {"profile": auth.profile, "access_token": "qa-token"}
            prepared = app.state.koc_imports.prepare(
                who,
                json.dumps([incoming]).encode(),
                "external-update-qa.json",
                ImportOptions(
                    category="Ngành kiểm thử",
                    observed_at=datetime.now(UTC),
                    request_id=uuid4(),
                ),
            )["batch"]
            expect(page.locator("[data-koc-import-batches]")).to_contain_text(
                "external-update-qa.json",
                timeout=12000,
            )
            app.state.koc_imports.decide(
                who,
                prepared["id"],
                ImportDecision(
                    action="commit",
                    request_id=uuid4(),
                    expected_updated_at=prepared["updated_at"],
                    acknowledge_display_rights=True,
                ),
            )
            expect(page.locator("[data-koc-import-profiles]")).to_contain_text(
                "realtime.only",
                timeout=12000,
            )
            expect(dialog.locator("[name=category]")).to_have_value("Nội dung chưa gửi")
            expect(search).to_have_value("Nội dung tìm kiếm đang gõ")
            page.once("dialog", lambda confirmation: confirmation.accept())
            dialog.locator("[data-koc-import-close]").click()
            search.fill("")
            # A failed poll keeps the visible rows and the next cycle recovers.
            page.route(
                "**/operations/koc-imports?*",
                lambda route: route.fulfill(
                    status=503,
                    json={"message": "Mất kết nối kho QA"},
                ),
                times=1,
            )
            expect(page.locator("[data-koc-import-sync]")).to_contain_text(
                "Kết nối tạm gián đoạn",
                timeout=12000,
            )
            expect(page.locator("[data-koc-import-profiles]")).to_contain_text(
                "realtime.only"
            )
            expect(page.locator("[data-koc-import-sync]")).to_contain_text(
                "Dữ liệu tự cập nhật",
                timeout=12000,
            )
            search.fill("realtime.only")
            page.locator("[data-koc-import-search] [type=submit]").click()
            expect(page.locator("[data-koc-import-total]")).to_have_text("1 hồ sơ")
            incoming["authorMeta"]["fans"] = 23456
            updated = app.state.koc_imports.prepare(
                who,
                json.dumps([incoming]).encode(),
                "external-snapshot-qa.json",
                ImportOptions(
                    category="Ngành kiểm thử",
                    observed_at=datetime.now(UTC),
                    request_id=uuid4(),
                ),
            )["batch"]
            app.state.koc_imports.decide(
                who,
                updated["id"],
                ImportDecision(
                    action="commit",
                    request_id=uuid4(),
                    expected_updated_at=updated["updated_at"],
                    acknowledge_display_rights=True,
                ),
            )
            expect(page.locator("[data-koc-import-profiles]")).to_contain_text(
                "23.456", timeout=12000
            )
            expect(search).to_have_value("realtime.only")
            expect(page.locator("[data-koc-import-total]")).to_have_text("1 hồ sơ")
            catalog_reads = []
            page.on(
                "request",
                lambda request: (
                    catalog_reads.append(request.url)
                    if "/api/v1/operations/koc-" in request.url
                    else None
                ),
            )
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            page.wait_for_timeout(500)
            before = len(catalog_reads)
            page.wait_for_timeout(5500)
            assert len(catalog_reads) == before, (
                "Hidden tabs must pause warehouse polling"
            )
            with page.expect_request("**/operations/koc-imports?*"):
                page.evaluate("""() => {
                    Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});
                    document.dispatchEvent(new Event('visibilitychange'));
                }""")
            page.locator("[data-view=applications]").click()
            page.wait_for_timeout(500)
            before = len(catalog_reads)
            page.wait_for_timeout(5500)
            assert len(catalog_reads) == before, (
                "Leaving the warehouse must stop polling"
            )
            page.locator("[data-view=koc-data]").click()
            expect(page.locator("[data-koc-import-total]")).to_have_text("1 hồ sơ")
            search.fill("")
            page.locator("[data-koc-import-search] [type=submit]").click()
            expect(page.locator("[data-koc-import-total]")).to_have_text("3 hồ sơ")
            expect(page.locator("[data-koc-scan-new]")).to_be_enabled()
            scan_dialog = page.locator(".koc-scan-dialog")
            for attempt in range(2):
                page.locator("[data-koc-scan-new]").click()
                scan_dialog.locator("[name=username]").fill("@scan.only")
                scan_dialog.locator("[name=category]").fill("Ngành kiểm thử")
                scan_dialog.locator("[name=max_posts]").fill("20")
                scan_dialog.locator("[name=max_charge_usd]").fill("0.50")
                scan_dialog.locator("[name=acknowledge_cost]").check()
                scan_dialog.locator("[type=submit]").click()
                if attempt == 0:
                    expect(scan_dialog).to_contain_text("HTTP 400, invalid-input")
                    expect(scan_dialog).to_contain_text("Chưa hoàn tất")
                    expect(scan_dialog).not_to_contain_text("SECRET")
                    expect(
                        scan_dialog.locator("[data-koc-scan-refresh]")
                    ).to_have_count(0)
                    expect(scan_dialog).to_have_attribute("aria-busy", "false")
                    assert len([r for r in provider_calls if r.method == "POST"]) == 1
                    screen("scan-rejected")
                    scan_dialog.locator("[data-koc-scan-close]").click()
                    expect(scan_dialog).not_to_be_visible()
            expect(scan_dialog).to_contain_text("Đang quét")
            screen("scan-running")
            scan_dialog.locator("[data-koc-scan-close]").click()
            scan_ready = True
            row = (
                page.locator("[data-koc-scans] tr")
                .filter(has_text="@scan.only")
                .filter(has_text="Đã có dữ liệu")
            )
            expect(row).to_have_count(1, timeout=15000)
            row.locator("[data-koc-scan-open]").click()
            expect(scan_dialog).to_contain_text("Đã có dữ liệu", timeout=15000)
            expect(scan_dialog).to_contain_text("7,8%")
            expect(scan_dialog).to_contain_text("Đầu vào còn thiếu")
            assert (
                len([request for request in provider_calls if request.method == "POST"])
                == 2
            )
            screen("scan-report")
            scan_dialog.locator("[data-koc-scan-batch]").click()
            expect(dialog.locator("[data-koc-import-decision=commit]")).to_be_visible()
            dialog.locator("[name=acknowledge]").check()
            dialog.locator("[data-koc-import-decision=commit]").click()
            expect(dialog).to_contain_text("Đã nhập", timeout=15000)
            expect(dialog).to_have_attribute("aria-busy", "false")
            dialog.locator("[data-koc-import-close]").click()
            expect(dialog).not_to_be_visible()
            expect(page.locator("#workspace-content")).to_contain_text("scan.only")
            auth.profile.update(marketing)
            page.goto(base + "/app?qa-role=marketing#/kocs/discover")
            expect(
                page.locator(".directory-koc").filter(has_text="test.only")
            ).to_be_visible(timeout=15000)
            expect(page.locator("[data-view=koc-data]")).to_have_count(0)
            response = page.request.get(base + "/api/v1/operations/koc-imports")
            assert response.status == 403
            page.locator(".directory-koc").filter(has_text="test.only").locator(
                "[data-koc=profile]"
            ).click()
            profile = page.locator("#koc-profile-dialog")
            expect(profile).to_contain_text("Bio thật trong fixture RAM")
            profile.locator("[data-koc=profile-tab][data-id=content]").click()
            expect(profile).to_contain_text("Caption <img src=x onerror=alert(1)>")
            assert profile.locator("img[src=x]").count() == 0
            screen("marketing-profile")
            # Reproduce a 16-profile warehouse: 10 rows per page must make both
            # directions usable without replacing the existing 20-row SQL RPC.
            auth.profile.update(fixtures["system"])
            initial_total = app.state.koc_imports.list(who, ImportQuery())["total"]
            additional_profiles = 16 - initial_total
            assert additional_profiles > 10
            pagination_posts = []
            for index in range(additional_profiles):
                handle = f"pagination.only.{index}"
                post_id = str(770000000000000000 + index)
                post = raw_post(
                    id=post_id,
                    webVideoUrl=f"https://www.tiktok.com/@{handle}/video/{post_id}",
                )
                post["authorMeta"].update(
                    id=str(780000000000000000 + index), name=handle
                )
                pagination_posts.append(post)
            prepared = app.state.koc_imports.prepare(
                who,
                json.dumps(pagination_posts).encode(),
                "pagination-qa.json",
                ImportOptions(
                    category="Phân trang kiểm thử",
                    observed_at=datetime.now(UTC),
                    request_id=uuid4(),
                ),
            )["batch"]
            app.state.koc_imports.decide(
                who,
                prepared["id"],
                ImportDecision(
                    action="commit",
                    request_id=uuid4(),
                    expected_updated_at=prepared["updated_at"],
                    acknowledge_display_rights=True,
                ),
            )
            page.goto(base + "/app?qa-role=system_admin")
            page.locator("[data-view=koc-data]").click()
            pager = page.get_by_role("navigation", name="Phân trang hồ sơ KOC")
            rows = page.locator("[data-koc-import-profiles] tbody tr")
            expect(pager).to_contain_text("Trang 1/2")
            expect(rows).to_have_count(10)
            expect(
                pager.get_by_role("button", name="Trang trước", exact=True)
            ).to_be_disabled()
            first_page = rows.all_text_contents()
            pager.get_by_role("button", name="Trang sau", exact=True).click()
            expect(pager).to_contain_text("Trang 2/2")
            expect(rows).to_have_count(6)
            assert set(first_page).isdisjoint(rows.all_text_contents())
            expect(
                pager.get_by_role("button", name="Trang sau", exact=True)
            ).to_be_disabled()
            with page.expect_response(
                lambda response: (
                    "/operations/koc-imports?" in response.url
                    and "page=2" in response.url
                )
            ):
                page.evaluate("window.dispatchEvent(new Event('focus'))")
            expect(pager).to_contain_text("Trang 2/2")
            screen("pagination-page-2")
            pager.get_by_role("button", name="Trang trước", exact=True).click()
            expect(pager).to_contain_text("Trang 1/2")
            expect(rows).to_have_count(10)
            page.get_by_role("combobox", name="Hồ sơ mỗi trang").select_option("20")
            expect(pager).to_contain_text("Trang 1/1")
            expect(rows).to_have_count(16)
            expect(
                pager.get_by_role("button", name="Trang sau", exact=True)
            ).to_be_disabled()
            page.locator("[data-koc-import-search] [name=search]").fill(
                "pagination.only"
            )
            page.locator("[data-koc-import-search] [type=submit]").click()
            expect(rows).to_have_count(additional_profiles)
            page.get_by_role("combobox", name="Hồ sơ mỗi trang").select_option("10")
            expect(pager).to_contain_text("Trang 1/2")
            expect(rows).to_have_count(10)
            screen("pagination-filtered")
            long_caption_layout(who)
            assert not errors, errors
            browser.close()
        print(
            "KOC import/scan browser QA passed: 10/20-row pagination, previous/next boundaries and filtering, live warehouse/profile/batch updates from another writer, preserved drafts/applied search, hidden-tab pause and navigation cleanup, polling error recovery, closed-dialog scan completion, upload, reviewed imports, retries, Marketing profiles, XSS and 1440/390/320. No real Apify calls or Supabase writes."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
