"""Marketing layout, campaign shelf and real media, on disposable SQL only."""

import socket
import threading
import time
from datetime import date, timedelta
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService
from apps.backend.app.modules.studio.kocs import KocService
from apps.backend.app.modules.studio.operations import OperationsService
from apps.backend.scripts.browser_qa import BrowserDashboard, assert_no_overflow
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.scripts.studio_qa import (
    assert_prototype_style,
    prototype_styles,
    visual_signature,
)
from apps.backend.tests.marketing_fixtures import FakeWorkbench
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth


def assert_readable(locator):
    contrast = locator.evaluate("""node => {
        const context = document.createElement('canvas').getContext('2d');
        const rgb = value => {
            context.fillStyle = value;
            context.fillRect(0, 0, 1, 1);
            return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3);
        };
        const luminance = color => rgb(color).map(v => {
            v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
        }).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
        let parent = node;
        while (parent && ['rgba(0, 0, 0, 0)', 'transparent'].includes(getComputedStyle(parent).backgroundColor)) parent = parent.parentElement;
        const fg = luminance(getComputedStyle(node).color);
        const bg = luminance(getComputedStyle(parent).backgroundColor);
        return (Math.max(fg, bg) + .05) / (Math.min(fg, bg) + .05);
    }""")
    assert contrast >= 4.5, f"Text contrast is too low: {contrast:.2f}"


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(
        Settings(public_url=base, session_secret="creative-design-ram-only")
    )
    auth = FakeAuth()
    auth.profile["company_id"] = str(uuid4())
    studio = FakeStudio(auth.profile)
    studio.rows[11]["name"] = "Chạm tới mùa sáng tạo với những câu chuyện của riêng bạn"
    for row in studio.rows:
        row["owner_id"] = auth.profile["id"]
    bridge = PostgresBridge(auth, studio)
    fixtures = bridge.send({"prepare_manual": True})
    service = CampaignService(bridge)
    who = {"profile": auth.profile, "access_token": "qa-token"}
    campaign = studio.rows[0]["id"]
    flow = service.load(who, campaign)
    service.command(
        who,
        campaign,
        CampaignCommand(
            request_id=uuid4(),
            expected_updated_at=flow["campaign"]["updated_at"],
            action="task_save",
            payload={
                "title": "Hoàn thiện brief cho ý tưởng mới",
                "assigned_to": auth.profile["id"],
                "due_date": (date.today() + timedelta(days=1)).isoformat(),
            },
        ),
    )
    app.state.auth = auth
    app.state.dashboard = BrowserDashboard()
    app.state.studio = studio
    app.state.workbench = FakeWorkbench(studio)
    app.state.operations = OperationsService(bridge)
    app.state.campaign_workflows = service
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
    errors, media_requests = [], []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(
                viewport={"width": 1440, "height": 1000},
                permissions=["clipboard-read", "clipboard-write"],
            )
            reference = prototype_styles(context)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "request",
                lambda request: (
                    media_requests.append(request.url)
                    if "/static/videos/" in request.url
                    else None
                ),
            )
            page.goto(base + "/auth/login")
            page.locator("#email").fill(PROFILE["email"])
            page.locator("#password").fill("Valid@123")
            page.get_by_role("button", name="Đăng nhập", exact=True).click()
            page.wait_for_url(base + "/app")
            expect(page.locator("#home-inbox-title")).to_be_visible(timeout=15000)
            expect(page.locator(".home-progress-fold")).not_to_have_attribute(
                "open", ""
            )
            expect(page.locator(".home-review-fold")).not_to_have_attribute("open", "")
            expect(page.locator(".campaign-shelf--home .shelf-item")).to_have_count(6)
            home_art = page.locator(".shelf-cover").evaluate_all(
                "nodes => Object.fromEntries(nodes.map(el => [el.getAttribute('href'), el.querySelector('img').getAttribute('src')]))"
            )
            assert page.locator(".home-workday").evaluate(
                "el => el.compareDocumentPosition(document.querySelector('.home-inspiration')) & Node.DOCUMENT_POSITION_FOLLOWING"
            )
            expect(page.locator("#home-queue")).to_contain_text(
                "Hoàn thiện brief cho ý tưởng mới"
            )
            expect(page.locator(".home-quest")).to_have_count(5)
            page.locator(".home-progress-fold > summary").click()
            expect(page.locator("#home-quests-title")).to_be_visible()
            page.locator(".home-progress-fold > summary").click()
            page.locator(".home-review-fold > summary").click()
            expect(page.locator(".home-metric strong").first).to_have_text("Chưa có")
            expect(page.locator(".home-metric strong").first).to_be_visible()
            page.locator(".home-review-fold > summary").click()
            assert_prototype_style(page, reference, ".inspiration-tile")
            assert (
                visual_signature(page.locator(".home-shortcuts .btn"))
                == reference["btn"]
            )
            expect(page.locator(".studio-header")).to_have_css(
                "background-color", "rgb(55, 52, 95)"
            )
            expect(page.locator("#home-welcome h2")).to_contain_text(
                auth.profile["full_name"]
            )
            expect(page.locator(".inspiration-tile")).to_have_count(3)
            assert not media_requests, "Video must not download on initial page load"
            for width in (1920, 1440, 1024, 768, 390, 320):
                page.set_viewport_size({"width": width, "height": 1000})
                page.wait_for_timeout(200)
                assert_no_overflow(page)
                if width > 540:
                    expect(page.locator(".home-collage")).to_be_visible()
                else:
                    expect(page.locator(".home-collage")).not_to_be_visible()
                assert_readable(page.locator("#home-idea"))
                assert_readable(page.locator(".home-companion p"))
                for img in page.locator(
                    ".home-collage img, .inspiration-image img"
                ).all():
                    if img.is_visible():
                        img.scroll_into_view_if_needed()
                    expect(img).to_have_js_property("complete", True)
                    assert img.evaluate("img => img.naturalWidth > 0")
                for caption in page.locator(".inspiration-caption").all():
                    assert_readable(caption)
                page.locator(".inspiration-grid").evaluate("el => el.scrollLeft = 0")
                page.evaluate("scrollTo(0, 0)")
                page.screenshot(
                    path=str(output / f"marketing-workspace-overview-{width}.png"),
                    full_page=False,
                )
                if width in (1440, 390):
                    page.screenshot(
                        path=str(output / f"marketing-workspace-full-{width}.png"),
                        full_page=True,
                    )
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.locator(".home-review-fold > summary").click()
            page.reload()
            expect(page.locator(".home-review-fold")).to_have_attribute("open", "")
            expect(page.locator(".home-metric").first).to_be_visible()
            page.locator(".home-review-fold > summary").click()
            for mood in ("burst", "gentle", "focus", "creative"):
                page.locator(f'[data-home-mood="{mood}"]').click()
                expect(page.locator("#home-welcome")).to_have_attribute(
                    "data-mood", mood
                )
            page.locator('[data-inspiration-filter="photo"]').click()
            expect(page.locator(".inspiration-tile")).to_have_count(2)
            page.locator('[data-inspiration-pin="behind-scenes"]').click()
            page.locator('[data-inspiration-filter="saved"]').click()
            expect(page.locator(".inspiration-tile")).to_have_count(1)
            page.locator('[data-inspiration-open="behind-scenes"]').press("Enter")
            dialog = page.locator(".inspiration-dialog")
            expect(dialog).to_be_visible()
            expect(dialog.locator("img")).to_have_js_property("complete", True)
            assert dialog.locator("img").evaluate("img => img.naturalWidth > 0")
            page.locator("[data-inspiration-copy]").click()
            assert "Quay lại một khoảnh khắc" in page.evaluate(
                "navigator.clipboard.readText()"
            )
            page.keyboard.press("Escape")
            expect(dialog).not_to_be_visible()
            expect(
                page.locator('[data-inspiration-open="behind-scenes"]')
            ).to_be_focused()
            page.locator(".inspiration-shelf > summary").click()
            expect(page.locator(".inspiration-grid")).not_to_be_visible()
            page.reload()
            expect(page.locator(".inspiration-grid")).not_to_be_visible()
            page.locator(".inspiration-shelf > summary").press("Enter")
            page.locator('[data-inspiration-filter="saved"]').click()
            expect(page.locator(".inspiration-tile")).to_have_count(1)
            page.locator('[data-inspiration-pin="behind-scenes"]').click()
            expect(page.locator(".inspiration-empty")).to_be_visible()
            page.locator('[data-inspiration-filter="video"]').click()
            expect(page.locator(".inspiration-tile")).to_have_count(1)
            assert not media_requests
            page.locator('[data-inspiration-open="moodboard"]').click()
            video = dialog.locator("video")
            expect(video).to_be_visible()
            assert video.evaluate(
                "v => v.paused && !v.autoplay && v.preload === 'none'"
            )
            assert not media_requests, "Opening preview must not download the video"
            video.evaluate("async v => { window.qaVideo = v; await v.play(); }")
            page.wait_for_function("window.qaVideo.currentTime > .25")
            assert media_requests
            assert video.evaluate("v => v.videoWidth > 0 && v.duration > 0")
            page.screenshot(path=str(output / "marketing-workspace-video.png"))
            page.keyboard.press("Escape")
            expect(dialog).not_to_be_visible()
            page.wait_for_function(
                "window.qaVideo.paused && window.qaVideo.networkState === 0 && !window.qaVideo.querySelector('source')"
            )
            expect(dialog).not_to_be_visible()
            for width in (390, 320):
                page.set_viewport_size({"width": width, "height": 850})
                page.locator('[data-inspiration-open="moodboard"]').click()
                expect(dialog).to_be_visible()
                assert_no_overflow(page)
                assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
                page.screenshot(
                    path=str(output / f"marketing-workspace-preview-{width}.png")
                )
                page.locator("[data-inspiration-close]").click()
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.locator('[data-inspiration-filter="all"]').click()
            expect(page.locator('[data-home-mood="creative"]')).to_have_attribute(
                "aria-pressed", "true"
            )
            page.emulate_media(reduced_motion="reduce")
            expect(page.locator(".inspiration-image img").first).to_have_css(
                "transition-duration", "0s"
            )
            page.emulate_media(reduced_motion="no-preference")
            for theme, color in (
                ("dark", "rgb(27, 26, 51)"),
                ("forest", "rgb(237, 243, 236)"),
                ("light", "rgb(241, 238, 248)"),
            ):
                page.locator(".studio-account summary").click()
                page.locator(f'.studio-account [data-theme="{theme}"]').click()
                expect(page.locator("body")).to_have_css("background-color", color)
                for caption in page.locator(".inspiration-caption").all():
                    assert_readable(caption)
                assert_readable(page.locator(".home-collage-note"))
                page.keyboard.press("Escape")
                page.evaluate("scrollTo(0, 0)")
                page.screenshot(path=str(output / f"marketing-workspace-{theme}.png"))
            # Navigate away while playback is active; the old player must stop.
            page.locator('[data-inspiration-open="moodboard"]').click()
            dialog.locator("video").evaluate(
                "async v => { window.qaVideo = v; await v.play(); }"
            )
            dialog.locator('a[href="#/new-campaign"]').click()
            page.wait_for_function("window.qaVideo.paused")
            # Every tool remains reachable, including with an unaccented search.
            for width in (1440, 390, 320):
                page.set_viewport_size({"width": width, "height": 1000})
                page.locator("[data-studio-tools]:visible").click()
                tools = page.locator("#studio-tools")
                expect(tools).to_be_visible()
                expect(tools.locator(".studio-tool-group")).to_have_count(5)
                expect(tools.locator("nav a")).to_have_count(23)
                assert tools.locator(".studio-search input").evaluate(
                    "el => { const input = el.getBoundingClientRect(), frame = el.closest('label').getBoundingClientRect(); return input.top >= frame.top && input.bottom <= frame.bottom && input.right <= frame.right; }"
                )
                assert_no_overflow(page)
                page.screenshot(
                    path=str(output / f"marketing-workspace-tools-{width}.png")
                )
                tools.locator("input").fill("HOP DONG")
                expect(tools.locator("nav a")).to_have_count(1)
                expect(tools.locator("nav a")).to_contain_text("Hợp đồng")
                tools.locator("input").fill("khongtimthaycongcu")
                expect(tools.get_by_role("status")).to_be_visible()
                page.keyboard.press("Escape")
                expect(tools).not_to_be_visible()
                expect(page.locator("[data-studio-tools]:visible")).to_be_focused()
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.goto(base + "/app#/campaigns")
            expect(page.locator(".shelf-item")).to_have_count(12)
            expect(page.locator("#campaign-layout")).to_have_value("shelf")
            library_art = page.locator(".shelf-cover").evaluate_all(
                "nodes => Object.fromEntries(nodes.map(el => [el.getAttribute('href'), el.querySelector('img').getAttribute('src')]))"
            )
            assert len(set(library_art.values())) == 12
            for href, image in home_art.items():
                if href not in library_art:
                    continue  # Recent work may be on another catalogue page.
                assert library_art[href] == image
            expect(page.locator('.shelf-item[data-title-size="long"]')).to_have_count(1)
            page.mouse.move(0, 0)
            for width in (1920, 1440, 1024, 768, 390, 320):
                page.set_viewport_size({"width": width, "height": 1000})
                expected_first = 4 if width >= 1024 else 3 if width >= 768 else 2
                page.wait_for_function(
                    """expected => {
                    const shelf = document.querySelector('.campaign-shelf');
                    const row = shelf?.querySelector('.shelf-row');
                    if (!row || Number(row.dataset.count) !== expected) return false;
                    const bounds = shelf.getBoundingClientRect();
                    return [...shelf.querySelectorAll('.shelf-cover')].every(el => {
                        const cover = el.getBoundingClientRect();
                        return cover.left >= bounds.left && cover.right <= bounds.right;
                    });
                }""",
                    arg=expected_first,
                )
                assert_no_overflow(page)
                assert (
                    page.locator(".shelf-row").count()
                    == page.locator(".shelf-platform").count()
                )
                assert page.locator(".shelf-row .shelf-item").count() == 12
                for cover in page.locator(".shelf-cover").all():
                    assert cover.evaluate(
                        "el => el.clientWidth > 70 && el.clientHeight > 70"
                    )
                    img = cover.locator("img")
                    img.scroll_into_view_if_needed()
                    expect(img).to_have_js_property("complete", True)
                    assert img.evaluate("el => el.naturalWidth > 0")
                page.evaluate("scrollTo(0, 0)")
                page.screenshot(
                    path=str(output / f"marketing-workspace-shelf-{width}.png")
                )
                if width in (1440, 390):
                    page.screenshot(
                        path=str(
                            output / f"marketing-workspace-shelf-full-{width}.png"
                        ),
                        full_page=True,
                    )
                if width in (1440, 390):
                    page.locator(".campaign-shelf").screenshot(
                        path=str(output / f"campaign-shelf-gallery-{width}.png"),
                        style=".studio-header, .studio-mobile-nav, .campaign-toolbar { visibility: hidden !important; }",
                    )
            # Moving existing book nodes between rows must preserve keyboard focus.
            book = page.locator(".shelf-cover").first
            book.focus()
            for width, count in ((768, 3), (1440, 4)):
                page.set_viewport_size({"width": width, "height": 1000})
                expect(page.locator(".shelf-row").first).to_have_attribute(
                    "data-count", str(count)
                )
                expect(book).to_be_focused()
            book.evaluate("el => el.blur()")
            page.emulate_media(reduced_motion="reduce")
            expect(book).to_have_css("transition-duration", "0s")
            page.emulate_media(reduced_motion="no-preference")
            for theme in ("dark", "forest", "light"):
                page.evaluate(
                    "theme => document.documentElement.dataset.theme = theme", theme
                )
                for status in page.locator(".shelf-caption .studio-status").all():
                    assert_readable(status)
                page.locator(".campaign-shelf").screenshot(
                    path=str(output / f"campaign-shelf-gallery-{theme}.png"),
                    style=".studio-header, .studio-mobile-nav, .campaign-toolbar { visibility: hidden !important; }",
                )
            # Desktop hover and keyboard access reveal the existing edit/clone actions.
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.locator('[data-campaign-group="pending"]').click()
            expect(page.locator(".shelf-item")).to_have_count(2)
            page.locator('[data-campaign-group=""]').click()
            expect(page.locator(".shelf-item")).to_have_count(12)
            page.locator('[data-action="next"]').click()
            expect(page.locator(".shelf-item")).to_have_count(2)
            next_art = page.locator(".shelf-cover").evaluate_all(
                "nodes => Object.fromEntries(nodes.map(el => [el.getAttribute('href'), el.querySelector('img').getAttribute('src')]))"
            )
            assert not set(next_art.values()) & set(library_art.values())
            all_art = {**library_art, **next_art}
            for href, image in home_art.items():
                assert all_art[href] == image
            page.locator('[data-action="previous"]').click()
            expect(page.locator(".shelf-item")).to_have_count(12)
            page.locator("#campaign-search").fill("Một ngày xanh")
            expect(page.locator(".shelf-item")).to_have_count(1)
            expect(page.locator(".shelf-cover-title")).to_have_text("Một ngày xanh")
            target = page.locator(".shelf-cover").get_attribute("href")
            expect(page.locator(".shelf-cover img")).to_have_attribute(
                "src", library_art[target]
            )
            page.locator(".shelf-cover").press("Enter")
            page.wait_for_url(base + "/app" + target)
            expect(page.locator("#workbench-body")).to_be_visible()
            page.locator("[data-studio-tools]:visible").click()
            tools.locator("input").fill("lich")
            expect(tools.locator("nav a")).to_have_count(1)
            expect(tools.locator("nav a")).to_have_attribute(
                "href", f"#/content/calendar?campaign={campaign}"
            )
            tools.locator("nav a").click()
            expect(page.locator("#workbench-body")).to_be_visible()
            expect(page.locator("[data-studio-tools]:visible")).to_have_class(
                "is-current"
            )
            page.goto(base + "/app#/campaigns")
            page.locator(".campaign-filter-details > summary").click()
            page.locator('[data-action="clear-campaign-filters"]').click()
            expect(page.locator(".shelf-item")).to_have_count(12)
            page.locator("#campaign-status").select_option("running")
            expect(page.locator(".shelf-item")).to_have_count(1)
            page.locator('[data-action="clear-campaign-filters"]').click()
            for mode, selector in (
                ("list", ".studio-table"),
                ("board", ".studio-board"),
                ("timeline", ".campaign-gantt"),
                ("gallery", ".campaign-tile"),
            ):
                page.locator("#campaign-layout").select_option(mode)
                expect(page.locator(selector).first).to_be_visible()
            assert_prototype_style(page, reference, ".campaign-tile")
            page.locator("#campaign-layout").select_option("shelf")
            page.reload()
            expect(page.locator("#campaign-layout")).to_have_value("shelf")
            expect(page.locator(".shelf-item")).to_have_count(12)
            assert (
                page.locator(".shelf-cover").evaluate_all(
                    "nodes => Object.fromEntries(nodes.map(el => [el.getAttribute('href'), el.querySelector('img').getAttribute('src')]))"
                )
                == library_art
            )
            page.locator("#campaign-search").fill("khongtimthaychiendich")
            expect(page.locator("#campaign-results .studio-empty")).to_be_visible()
            expect(page.locator(".shelf-item")).to_have_count(0)
            page.locator("#campaign-search").fill("")
            expect(page.locator(".shelf-item")).to_have_count(12)
            # Original quick actions are now available directly on the shelf.
            page.locator(f'.shelf-item:has(a.shelf-cover[href*="{campaign}"])').hover()
            page.locator(
                f'.shelf-quick-actions a[href="#/edit-campaign?campaign={campaign}"]'
            ).click()
            expect(page.locator("#campaign-wizard")).to_be_visible()
            expect(page.locator('[name="name"]')).to_have_value("Một ngày xanh")
            page.locator('[data-wizard="cancel"]').click()
            expect(page.locator("#workbench-body")).to_be_visible()
            expect(page.locator(".workbench-breadcrumb")).to_contain_text(
                "Kệ chiến dịch"
            )
            page.locator("[data-studio-tools]:visible").click()
            tools.locator("input").fill("Lịch chiến dịch")
            expect(tools.locator(".studio-tool-shortcuts a")).to_have_count(1)
            tools.locator(".studio-tool-shortcuts a").press("Enter")
            expect(page.locator("#campaign-layout")).to_have_value("timeline")
            expect(page.locator(".campaign-gantt")).to_be_visible()
            page.goto(base + "/app#/campaigns?view=shelf")
            expect(page.locator(".shelf-item")).to_have_count(12)
            page.locator(f'.shelf-item:has(a.shelf-cover[href*="{campaign}"])').hover()
            page.locator(
                f'.shelf-quick-actions a[href="#/new-campaign?source={campaign}"]'
            ).click()
            expect(page.locator("#campaign-wizard")).to_be_visible()
            expect(page.locator('[name="name"]')).to_have_value(
                "Một ngày xanh (bản sao)"
            )
            page.locator('[data-wizard="cancel"]').click()
            # All 23 tool destinations render their actual workspace.
            routes = page.evaluate("""async () => {
                const {groups} = await import('/static/js/marketing/navigation.js');
                return Object.entries(groups).flatMap(([view, group]) => Object.keys(group.tabs).map(tab => `${view}/${tab}`));
            }""")
            assert len(routes) == 23
            for destination in routes:
                page.goto(base + f"/app#/{destination}?campaign={campaign}")
                expect(page.locator("#workbench-body")).to_be_visible(timeout=15000)
                expect(page.locator("#studio-error")).not_to_be_visible()
                assert page.locator("#workbench-body").inner_text().strip(), destination
            # Add sourced measurements in the disposable DB only.
            measurement = {
                "source": "Bản đo biểu đồ QA",
                "measured_from": "2020-01-01",
                "measured_to": "2020-01-02",
                "views": 1000,
                "engagements": 100,
                "clicks": 100,
                "orders": 5,
                "cost_million": 2,
                "revenue_million": 6,
                "attribution_method": "utm",
            }
            catalogue = bridge.send({"prepare_kocs": True})
            for koc_id in (fixtures["koc"], catalogue[0]["id"]):
                flow = service.load(who, campaign)
                service.command(
                    who,
                    campaign,
                    CampaignCommand(
                        request_id=uuid4(),
                        expected_updated_at=flow["campaign"]["updated_at"],
                        action="shortlist_save",
                        payload={"koc_id": koc_id, "group_type": "main"},
                    ),
                )
            manual = service.manual(who, campaign)
            for action, payload in (
                (
                    "content_save",
                    {
                        "title": "Brief kiểm thử",
                        "platform": "TikTok",
                        "brief": "Gợi ý nội dung từ hồ sơ đã lưu.",
                        "caption": "#QuangCao",
                    },
                ),
                ("actual_save", measurement),
                (
                    "performance_add",
                    {**measurement, "campaign_koc_id": manual["kocs"][0]["id"]},
                ),
            ):
                flow = service.load(who, campaign)
                service.command(
                    who,
                    campaign,
                    CampaignCommand(
                        request_id=uuid4(),
                        expected_updated_at=flow["campaign"]["updated_at"],
                        action=action,
                        payload=payload,
                    ),
                )
            page.goto(base + f"/app#/content/briefs?campaign={campaign}")
            page.locator("[data-brief-copy]").click()
            assert (
                page.evaluate("navigator.clipboard.readText()")
                == "Gợi ý nội dung từ hồ sơ đã lưu."
            )
            page.goto(base + f"/app#/results/reports?campaign={campaign}")
            expect(
                page.locator('.report-funnel [data-measure="views"]')
            ).to_contain_text("1.000")
            expect(
                page.locator('.report-funnel [data-measure="clicks"]')
            ).to_contain_text("100")
            expect(
                page.locator('.report-bar-row[data-kind="revenue"]')
            ).to_contain_text("6 triệu")
            for width in (1440, 768, 390, 320):
                page.set_viewport_size({"width": width, "height": 1000})
                assert_no_overflow(page)
                page.locator(".report-visuals").scroll_into_view_if_needed()
                page.screenshot(
                    path=str(output / f"marketing-workspace-report-{width}.png")
                )
            for theme in ("dark", "forest", "light"):
                page.evaluate(
                    "(theme) => document.documentElement.dataset.theme = theme", theme
                )
                assert_readable(page.locator(".report-visual-heading h3").first)
            page.goto(base + f"/app#/collaboration/dossiers?campaign={campaign}")
            expect(page.locator(".dossier-steps > li")).to_have_count(7)
            expect(page.locator("[data-dossier-koc] option")).to_have_count(2)
            for person in manual["kocs"]:
                page.locator("[data-dossier-koc]").select_option(person["id"])
                expect(page.locator(".dossier-person h3")).to_have_text(
                    person["display_name"]
                )
            assert page.locator(".card .card").count() == 0
            for width in (1440, 768, 390, 320):
                page.set_viewport_size({"width": width, "height": 1000})
                assert_no_overflow(page)
                page.evaluate("scrollTo(0, 0)")
                page.screenshot(
                    path=str(output / f"marketing-workspace-dossiers-{width}.png")
                )
            for route, name in (
                ("campaigns", "campaigns"),
                ("kocs/discover", "kocs"),
                ("content/calendar", "calendar"),
                ("results/overview", "results"),
                ("new-campaign", "wizard"),
            ):
                page.goto(base + "/app#/" + route)
                expect(page.locator(".studio-loading")).to_have_count(0, timeout=15000)
                expect(page.locator("#studio-error")).not_to_be_visible()
                page.mouse.move(0, 0)
                page.wait_for_timeout(200)
                assert_prototype_style(
                    page, reference, ".campaign-tile" if route == "campaigns" else None
                )
                for width in (1440, 390, 320):
                    page.set_viewport_size({"width": width, "height": 1000})
                    assert_no_overflow(page)
                    page.screenshot(
                        path=str(output / f"marketing-workspace-{name}-{width}.png")
                    )
            auth.profile.update(fixtures["system"])
            page.goto(base + "/app")
            expect(page.locator("#sidebar")).to_be_visible()
            assert page.locator('link[href*="marketing-inspiration.css"]').count() == 0
            expect(page.locator("body")).to_have_css(
                "background-color", "rgb(241, 238, 248)"
            )
            assert not errors, errors
            browser.close()
        print(
            "Marketing workspace QA passed: original identity, work-first home, six responsive widths, campaign shelves/search/filters/pagination/all views, 23 tools with search/context/keyboard, real media, saved pins, original themes and business navigation. PostgreSQL RAM only."
        )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == "__main__":
    main()
