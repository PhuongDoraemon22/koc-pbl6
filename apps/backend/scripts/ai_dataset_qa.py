"""Dataset browser flow against disposable SQL; no Supabase/provider/model calls."""

import json
import socket
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.ai_datasets import AIDatasetService
from apps.backend.app.modules.studio.koc_imports import (
    ImportDecision,
    ImportOptions,
    KocImportService,
)
from apps.backend.app.modules.studio.operations import OperationsService
from apps.backend.scripts.browser_qa import BrowserDashboard, assert_no_overflow
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth
from apps.backend.tests.test_koc_imports import raw_post


def resize(page, width):
    page.set_viewport_size({"width": width, "height": 1000})
    page.wait_for_function(
        "innerWidth > 860 || document.querySelector('#sidebar').getBoundingClientRect().right <= 1"
    )


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(Settings(public_url=base, session_secret="ai-dataset-ram-qa-only"))
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    studio = FakeStudio(auth.profile)
    bridge = PostgresBridge(auth, studio)
    fixtures = bridge.send({"prepare_manual": True})
    auth.profile.update(fixtures["system"])
    bridge.send({"prepare_ai_dataset": auth.profile["id"]})
    app.state.auth = auth
    app.state.dashboard = BrowserDashboard()
    app.state.operations = OperationsService(bridge)
    app.state.ai_datasets = AIDatasetService(bridge)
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
            page.locator('[data-view="ai-data"]').click()
            expect(page.locator(".ai-metrics strong").nth(1)).to_have_text("33")
            expect(page.locator(".ai-metrics strong").nth(2)).to_have_text("32")
            for width in (1440, 768, 390, 320):
                resize(page, width)
                assert_no_overflow(page)
                page.screenshot(
                    path=str(output / f"ai-dataset-audit-{width}.png"),
                    full_page=width in (1440, 390),
                )
            page.set_viewport_size({"width": 1440, "height": 1000})
            for checkbox in page.locator("[data-ai-select]:enabled").all():
                checkbox.check()
            expect(page.locator("[data-ai-selected]")).to_have_text("4")
            expect(page.locator("[data-ai-profile-labels]")).to_contain_text("Làm đẹp")
            expect(page.locator("[data-ai-profile-labels]")).to_contain_text(
                "Thời trang"
            )
            expect(page.locator('[data-ai-create] [name="labels"]')).not_to_be_visible()
            page.locator('[data-ai-create] button[type="submit"]').click()
            expect(page.locator(".ai-sample")).to_have_count(25)
            expect(page.locator("[data-ai-approve] button")).to_be_disabled()
            expect(
                page.get_by_text("Tự điền · Chờ kiểm tra", exact=True)
            ).to_have_count(25)
            assert all(
                select.input_value()
                for select in page.locator("[data-ai-labels] select").all()
            )
            for width in (1440, 390):
                resize(page, width)
                assert_no_overflow(page)
                page.locator(".ai-sample").first.scroll_into_view_if_needed()
                page.screenshot(path=str(output / f"ai-dataset-prefilled-{width}.png"))
            page.set_viewport_size({"width": 1440, "height": 1000})
            kept = changed = 0
            for select in page.locator("[data-ai-labels] select").all():
                caption = (
                    select.locator("xpath=ancestor::article")
                    .locator("summary")
                    .inner_text()
                )
                correct = "Làm đẹp" if "Chăm sóc" in caption else "Thời trang"
                if select.input_value() == correct:
                    kept += 1
                else:
                    select.select_option(correct)
                    changed += 1
            assert kept and changed
            original = page.locator("[data-ai-labels] select").first.input_value()
            page.route(
                "**/ai-datasets/*/commands",
                lambda route: route.fulfill(
                    status=409,
                    json={"message": "Lỗi kiểm thử: giữ nguyên nội dung nhập."},
                ),
                times=1,
            )
            page.locator('[data-ai-labels] button[type="submit"]').click()
            expect(page.locator("[data-ai-error]")).to_contain_text("Lỗi kiểm thử")
            expect(page.locator("[data-ai-labels] select").first).to_have_value(
                original
            )
            expect(page.locator("[data-ai-approve] button")).to_be_disabled()
            page.once("dialog", lambda dialog: dialog.dismiss())
            page.locator('[data-ai-action="audit"]').click()
            expect(page.locator(".ai-sample")).to_have_count(25)
            page.locator('[data-ai-labels] button[type="submit"]').click()
            expect(page.locator("[data-ai-error]")).to_be_hidden()
            expect(page.get_by_text("Đã kiểm tra", exact=True)).to_have_count(25)
            expect(page.locator("[data-ai-approve] button")).to_be_disabled()
            page.locator('[data-ai-action="page"][data-page="2"]').click()
            expect(page.locator(".ai-sample")).to_have_count(7)
            for select in page.locator("[data-ai-labels] select").all():
                caption = (
                    select.locator("xpath=ancestor::article")
                    .locator("summary")
                    .inner_text()
                )
                select.select_option(
                    "Làm đẹp" if "Chăm sóc" in caption else "Thời trang"
                )
            excluded_id = (
                page.locator("[data-ai-labels] select")
                .first.get_attribute("name")
                .removeprefix("label-")
            )
            page.locator('[data-ai-labels] input[type="checkbox"]').first.check()
            page.locator('[data-ai-labels] button[type="submit"]').click()
            expect(page.locator("[data-ai-approve] button")).to_be_enabled()
            expect(page.locator(".ai-sample")).to_have_count(7)
            expect(page.get_by_text("Đã loại", exact=True)).to_have_count(1)
            for width in (1440, 768, 390, 320):
                resize(page, width)
                assert_no_overflow(page)
                page.evaluate("scrollTo(0,0)")
                page.screenshot(
                    path=str(output / f"ai-dataset-labels-{width}.png"),
                    full_page=width in (1440, 390),
                )
            for theme in ("dark", "forest", "light"):
                page.evaluate(
                    "theme=>document.documentElement.dataset.theme=theme", theme
                )
                page.wait_for_timeout(350)
                assert_no_overflow(page)
                page.screenshot(path=str(output / f"ai-dataset-{theme}.png"))
            page.set_viewport_size({"width": 1440, "height": 1000})
            form = page.locator("[data-ai-approve]")
            form.locator('[name="rights_note"]').fill(
                "Đối chiếu phạm vi sử dụng của dữ liệu kiểm thử chỉ trong PostgreSQL RAM."
            )
            form.locator('[name="rights_reference"]').fill("QA-RAM-NOT-REAL-APPROVAL")
            form.locator('[name="acknowledge_rights"]').check()
            form.locator('[name="acknowledge_labels"]').check()
            form.locator('button[type="submit"]').click()
            expect(page.locator('[data-ai-action="export"]')).to_be_visible()
            expect(page.locator("[data-ai-labels] select").first).to_be_disabled()
            with page.expect_download() as download:
                page.locator('[data-ai-action="export"]').click()
            assert download.value.suggested_filename.endswith("-v1.jsonl")
            assert download.value.failure() is None
            records = [
                json.loads(line)
                for line in Path(download.value.path())
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            samples = [row for row in records if row["record_type"] == "sample"]
            assert len(samples) == 31 and all(
                row["id"] != excluded_id for row in samples
            )
            page.locator(".ai-revoke summary").click()
            page.locator("[data-ai-revoke] textarea").fill(
                "Thu hồi dataset kiểm thử trong RAM sau khi nghiệm thu."
            )
            page.locator("[data-ai-revoke] button").click()
            expect(page.locator('[data-ai-action="export"]')).to_have_count(0)
            expect(page.locator(".ai-detail-heading")).to_contain_text("Đã thu hồi")
            page.locator('[data-view="overview"]').click()
            expect(page.locator(".ai-data")).to_have_count(0)
            page.locator('[data-view="ai-data"]').click()
            expect(page.locator(".ai-metrics")).to_be_visible()
            page.locator('[data-ai-action="datasets"]').click()
            expect(page.locator(".ai-datasets")).to_contain_text("Đã thu hồi")
            # Exercise source selection across the fixed SQL 20-row boundary,
            # including drafts/checkboxes kept when navigating in either direction.
            page.locator('[data-ai-action="audit"]').click()
            expect(page.locator(".ai-koc-list")).to_be_visible()
            for checkbox in page.locator("[data-ai-select]").all():
                if checkbox.is_checked():
                    checkbox.uncheck()
            expect(page.locator("[data-ai-selected]")).to_have_text("0")
            posts = []
            for index in range(23):
                handle, key = (
                    f"pagination.ai.{index:02}",
                    str(790000000000000000 + index),
                )
                post = raw_post(
                    id=key,
                    text=f"Caption phân trang dữ liệu AI số {index} đủ điều kiện.",
                    webVideoUrl=f"https://www.tiktok.com/@{handle}/video/{key}",
                )
                post["authorMeta"].update(
                    id=str(780000000000000000 + index), name=handle
                )
                posts.append(post)
            imports = KocImportService(bridge)
            who = {"profile": auth.profile, "access_token": "qa-token"}
            prepared = imports.prepare(
                who,
                json.dumps(posts).encode(),
                "ai-pagination-ram-only.json",
                ImportOptions(
                    category="Làm đẹp",
                    observed_at=datetime.now(UTC),
                    request_id=uuid4(),
                ),
            )["batch"]
            imports.decide(
                who,
                prepared["id"],
                ImportDecision(
                    action="commit",
                    request_id=uuid4(),
                    expected_updated_at=prepared["updated_at"],
                    acknowledge_display_rights=True,
                ),
            )
            search = page.locator('[data-ai-form="search"] [name="search"]')
            search.fill("pagination.ai")
            page.locator('[data-ai-form="search"] button[type="submit"]').click()
            pager = page.get_by_role("navigation", name="Phân trang chọn nguồn KOC")
            choices = page.locator("[data-ai-select]")
            expect(pager).to_contain_text("Trang 1/3")
            expect(choices).to_have_count(10)
            expect(
                pager.get_by_role("button", name="Trước", exact=True)
            ).to_be_disabled()
            page.locator('[data-ai-create] [name="name"]').fill(
                "Bản nháp giữ khi chuyển trang"
            )
            page.locator('[data-ai-create] [name="version"]').fill("v2")
            page.locator("[data-ai-create] summary").click()
            page.locator('[data-ai-create] [name="labels"]').fill("Làm đẹp\nThời trang")
            first = choices.first.get_attribute("value")
            choices.first.check()
            pager.get_by_role("button", name="Sau", exact=True).click()
            expect(pager).to_contain_text("Trang 2/3")
            expect(choices).to_have_count(10)
            second = choices.first.get_attribute("value")
            assert first != second
            choices.first.check()
            pager.get_by_role("button", name="Sau", exact=True).click()
            expect(pager).to_contain_text("Trang 3/3")
            expect(choices).to_have_count(3)
            choices.first.check()
            expect(page.locator("[data-ai-selected]")).to_have_text("3")
            expect(pager.get_by_role("button", name="Sau", exact=True)).to_be_disabled()
            for width in (1440, 768, 390, 320):
                resize(page, width)
                assert_no_overflow(page)
                pager.scroll_into_view_if_needed()
                page.screenshot(
                    path=str(output / f"ai-dataset-source-pages-{width}.png")
                )
            resize(page, 1440)
            pager.get_by_role("button", name="Trước", exact=True).click()
            expect(pager).to_contain_text("Trang 2/3")
            expect(page.locator(f'[data-ai-select][value="{second}"]')).to_be_checked()
            pager.get_by_role("button", name="Trước", exact=True).click()
            expect(pager).to_contain_text("Trang 1/3")
            expect(page.locator(f'[data-ai-select][value="{first}"]')).to_be_checked()
            expect(page.locator('[data-ai-create] [name="name"]')).to_have_value(
                "Bản nháp giữ khi chuyển trang"
            )
            expect(page.locator('[data-ai-create] [name="version"]')).to_have_value(
                "v2"
            )
            expect(page.locator('[data-ai-create] [name="labels"]')).to_have_value(
                "Làm đẹp\nThời trang"
            )
            expect(page.locator("[data-ai-profile-labels]")).to_contain_text("Làm đẹp")
            page.get_by_role("combobox", name="KOC mỗi trang").select_option("20")
            expect(pager).to_contain_text("Trang 1/2")
            expect(choices).to_have_count(20)
            expect(page.locator("[data-ai-selected]")).to_have_text("3")
            pager.get_by_role("button", name="Sau", exact=True).click()
            expect(pager).to_contain_text("Trang 2/2")
            expect(choices).to_have_count(3)
            search.fill("pagination.ai.00")
            page.locator('[data-ai-form="search"] button[type="submit"]').click()
            expect(pager).to_contain_text("Trang 1/1")
            expect(choices).to_have_count(1)
            expect(page.locator("[data-ai-selected]")).to_have_text("3")
            search.fill("no-match-qa-only")
            page.locator('[data-ai-form="search"] button[type="submit"]').click()
            expect(pager).to_contain_text("0–0 / 0 KOC")
            expect(choices).to_have_count(0)
            expect(
                pager.get_by_role("button", name="Trước", exact=True)
            ).to_be_disabled()
            expect(pager.get_by_role("button", name="Sau", exact=True)).to_be_disabled()
            page.locator('[data-ai-form="search"] [name="days"]').select_option("90")
            search.fill("")
            page.locator('[data-ai-form="search"] button[type="submit"]').click()
            expect(page.locator("[data-ai-selected]")).to_have_text("0")
            assert not errors, errors
            browser.close()
        print(
            "AI dataset browser QA passed: source KOC pagination at 10/20 rows across SQL blocks, retained cross-page selections/drafts, search/empty results/history reset, automatic profile labels/taxonomy, keeping and correcting labels, page confirmation, exclusion, preserved error inputs, approval gates, JSONL export, revocation, four widths and three themes. RAM only."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
