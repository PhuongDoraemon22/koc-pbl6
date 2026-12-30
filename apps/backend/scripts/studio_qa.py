"""Isolated Marketing studio QA. Never writes Supabase or sends email."""
import socket
import threading
import time
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.scripts.browser_qa import BrowserDashboard, assert_no_overflow, screenshot
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import FakeAuth, PROFILE


def visual_signature(locator):
    return locator.evaluate("""element => {
        const style = getComputedStyle(element);
        return Object.fromEntries(['borderTopWidth', 'borderTopStyle', 'borderTopColor',
            'borderRadius', 'boxShadow'].map(key => [key, style[key]]));
    }""")


def prototype_styles(context):
    reference = context.new_page()
    try:
        reference.route('https://**/*', lambda route: route.abort())
        reference.goto(next(ROOT.glob('KOC.AI Studio*.html')).as_uri(), wait_until='domcontentloaded')
        reference.evaluate("""() => {
            document.documentElement.dataset.theme = 'light';
            for (const name of ['card', 'btn', 'chip']) {
                const element = document.createElement('div');
                element.className = name;
                element.id = 'reference-' + name;
                element.textContent = name;
                document.body.append(element);
            }
        }""")
        return {name: visual_signature(reference.locator('#reference-' + name))
                for name in ('card', 'btn', 'chip')}
    finally:
        reference.close()


def assert_prototype_style(page, reference, card_selector=None):
    assert page.evaluate("""() => {
        const style = getComputedStyle(document.body);
        return style.backgroundColor === 'rgb(241, 238, 248)'
            && style.fontFamily.includes('Be Vietnam Pro');
    }"""), 'Marketing must retain the original background and font'
    if card_selector:
        for card in page.locator(card_selector).all():
            assert visual_signature(card) == reference['card'], card_selector
    for chip in page.locator('#studio-content .studio-status').all():
        assert visual_signature(chip) == reference['chip'], 'Use the original status chips'
    assert page.locator('.card .card').count() == 0, 'Do not nest framed cards'


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(Settings(public_url=base, session_secret="studio-browser-only-secret"))
    auth = FakeAuth()
    auth.profile.update(company_id=str(uuid4()))
    studio = FakeStudio(auth.profile)
    app.state.auth, app.state.studio, app.state.dashboard = auth, studio, BrowserDashboard()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(.05)
    output = ROOT / 'test-results'
    output.mkdir(exist_ok=True)
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='msedge', headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            reference = prototype_styles(context)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base + '/auth/login')
            page.locator('#email').fill(PROFILE['email'])
            page.locator('#password').fill('Valid@123')
            page.get_by_role('button', name='Đăng nhập', exact=True).click()
            page.wait_for_url(base + '/app')
            expect(page.get_by_role('heading', name='Không gian của bạn')).to_be_visible()
            assert page.locator('#sidebar').count() == 0
            assert_prototype_style(page, reference, '.campaign-tile')
            for width in (1920, 1440, 1024, 768, 390, 320):
                page.set_viewport_size({"width": width, "height": 900})
                page.wait_for_timeout(200)
                assert_no_overflow(page)
                screenshot(page, output / f'studio-home-{width}.png')
                if width <= 800:
                    expect(page.locator('.studio-mobile-nav')).to_be_visible()
                else:
                    expect(page.locator('.studio-nav')).to_be_visible()
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.locator('[data-task-filter="overdue"]').click()
            assert page.locator('.studio-task').count() == 2
            page.locator('[data-task-filter="soon"]').click()
            assert page.locator('.studio-task').count() > 0
            page.locator('[data-action="search"]').click()
            expect(page.locator('#campaign-search')).to_be_focused()
            expect(page.locator('.campaign-tile')).to_have_count(12)
            assert visual_signature(page.locator('.studio-command')) == reference['btn']
            page.locator('[data-action="next"]').click()
            expect(page.locator('.campaign-tile')).to_have_count(2)
            page.locator('#campaign-search').fill('Một ngày xanh')
            expect(page.locator('.campaign-tile')).to_have_count(1)
            page.locator('#campaign-search').fill('không có tên này')
            expect(page.locator('#campaign-results')).to_contain_text('Chưa có chiến dịch phù hợp')
            page.locator('#campaign-search').fill('')
            page.locator('#campaign-status').select_option('running')
            expect(page.locator('.campaign-tile')).to_have_count(1)
            page.locator('#campaign-owned').check()
            expect(page.locator('.campaign-tile')).to_have_count(1)
            page.locator('#campaign-status').select_option('')
            page.locator('#campaign-owned').uncheck()
            expect(page.locator('.campaign-tile')).to_have_count(12)
            for mode in ('gallery', 'list', 'board'):
                page.locator(f'[data-layout="{mode}"]').click()
                assert_prototype_style(page, reference, '.studio-table-scroll' if mode == 'list' else '.campaign-tile')
                for width in (1440, 768, 390, 320):
                    page.set_viewport_size({"width": width, "height": 900})
                    assert_no_overflow(page)
                    screenshot(page, output / f'studio-{mode}-{width}.png')
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.locator('[data-layout="gallery"]').click()
            page.locator('.campaign-tile h3 a').first.click()
            expect(page.get_by_role('tab', name='Tổng quan', exact=True)).to_have_attribute('aria-selected', 'true')
            for name in ('Brief', 'KOC', 'Nội dung', 'Ngân sách', 'Phê duyệt', 'Tổng quan'):
                page.get_by_role('tab', name=name, exact=True).click()
                expect(page.get_by_role('tab', name=name, exact=True)).to_have_attribute('aria-selected', 'true')
                expect(page.locator('#campaign-panel')).to_be_visible()
                assert_prototype_style(page, reference, '#campaign-panel .card')
                assert page.locator('[role="tab"][aria-selected="true"]').evaluate(
                    "element => getComputedStyle(element).backgroundColor === 'rgb(255, 231, 163)'"
                )
                if name == 'Nội dung':
                    page.locator('.studio-content-item summary').click()
                    expect(page.locator('.studio-content-item')).to_have_attribute('open', '')
                assert_no_overflow(page)
                screenshot(page, output / f'studio-detail-{page.url.rsplit("/",1)[-1]}.png')
                for width in (390, 320):
                    page.set_viewport_size({"width": width, "height": 844})
                    assert_no_overflow(page)
                    screenshot(page, output / f'studio-detail-{page.url.rsplit("/",1)[-1]}-{width}.png')
                page.set_viewport_size({"width": 1440, "height": 1000})
            page.get_by_role('tab', name='Tổng quan', exact=True).press('ArrowRight')
            expect(page.get_by_role('tab', name='Brief', exact=True)).to_be_focused()
            page.reload()
            expect(page.get_by_role('tab', name='Brief', exact=True)).to_have_attribute('aria-selected', 'true')
            for width in (390, 320):
                page.set_viewport_size({"width": width, "height": 844})
                assert_no_overflow(page)
                screenshot(page, output / f'studio-detail-mobile-{width}.png')
            page.goto(base + '/app#/campaigns/' + str(uuid4()) + '/overview')
            expect(page.locator('#studio-content')).to_contain_text('Không tìm thấy chiến dịch')
            page.goto(base + '/app#/campaigns')
            expect(page.locator('.campaign-tile')).to_have_count(12)
            studio.rows[0]['name'] = '<img src=x onerror=alert(1)>'
            page.locator('[data-action="refresh"]').click()
            expect(page.locator('#campaign-results')).to_contain_text('<img src=x onerror=alert(1)>')
            assert page.locator('#campaign-results img[src="x"]').count() == 0
            studio.fail = True
            page.locator('[data-action="refresh"]').click()
            expect(page.locator('#studio-error')).to_contain_text('Không kết nối')
            studio.fail = False
            page.get_by_role('button', name='Thử lại', exact=True).click()
            expect(page.locator('.campaign-tile')).to_have_count(12)
            studio.rows = []
            page.locator('[data-action="refresh"]').click()
            expect(page.locator('#campaign-results')).to_contain_text('Chưa có chiến dịch phù hợp')
            page.goto(base + '/app#/overview')
            expect(page.locator('#studio-content')).to_contain_text('Chưa có chiến dịch.')
            page.locator('.studio-account summary').click()
            page.locator('[data-theme="dark"]').click()
            expect(page.locator('body')).to_have_css('background-color', 'rgb(27, 26, 51)')
            screenshot(page, output / 'studio-dark.png')
            page.locator('[data-theme="forest"]').click()
            expect(page.locator('html')).to_have_attribute('data-theme', 'forest')
            expect(page.locator('body')).to_have_css('background-color', 'rgb(237, 243, 236)')
            screenshot(page, output / 'studio-forest.png')
            page.locator('[data-theme="light"]').click()
            expect(page.locator('body')).to_have_css('background-color', 'rgb(241, 238, 248)')
            page.keyboard.press('Escape')
            expect(page.locator('.studio-account')).not_to_have_attribute('open', '')
            page.goto(base + '/app#/notifications')
            expect(page.locator('.studio-mail')).to_have_count(1)
            assert visual_signature(page.locator('.studio-mail')) == reference['card']
            screenshot(page, output / 'studio-notifications.png')
            for width in (390, 320):
                page.set_viewport_size({"width": width, "height": 844})
                assert_no_overflow(page)
            page.locator('.studio-account summary').click()
            page.locator('#logout').click()
            page.wait_for_url(base + '/auth/login')
            assert auth.revoked
            browser.close()
        assert not errors, errors
        print('Marketing studio browser QA passed: original prototype card/button/chip styles, responsive shell, images, task filters, gallery/list/board, pagination/search, all detail tabs desktop/mobile, routes, error/empty states, escaping and logout. No real database writes.')
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == '__main__':
    main()
