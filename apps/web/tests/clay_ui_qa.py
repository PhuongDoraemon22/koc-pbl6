"""Browser regression checks for the web redesign using disposable local fixtures.

Run from the repository root: python -m apps.web.tests.clay_ui_qa
Never connects to Supabase or a provider and never sends email.
"""

import json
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
from apps.backend.scripts.browser_qa import BrowserDashboard, assert_no_overflow
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.scripts.members_qa import BrowserMembers
from apps.backend.tests.marketing_fixtures import FakeWorkbench
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth
from apps.web.tests.artifacts import screenshot_policy, screenshots_enabled


def main():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    settings = Settings(public_url=base, session_secret='clay-web-disposable-qa')
    app = create_app(settings)
    auth = FakeAuth()
    auth.profile.update(company_id=str(uuid4()), full_name='Nguyễn Minh Anh')
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row['owner_id'] = auth.profile['id']
    bridge = PostgresBridge(auth, studio)
    actors = bridge.send({'prepare_manual': True})
    app.state.auth = auth
    app.state.dashboard = BrowserDashboard()
    app.state.studio = studio
    app.state.workbench = FakeWorkbench(studio)
    app.state.operations = OperationsService(bridge)
    app.state.campaign_workflows = CampaignService(bridge)
    app.state.kocs = KocService(bridge)
    app.state.members = BrowserMembers(settings, auth.profile)
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(.05)
    output = ROOT / 'test-results' / 'clay-ui'
    output.mkdir(exist_ok=True, parents=True)
    errors, checked = [], []
    try:
        with screenshot_policy(), sync_playwright() as pw:
            browser = pw.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            page.on('pageerror', lambda error: errors.append(str(error)))

            def capture(name, full=True):
                page.evaluate("document.activeElement?.blur(); document.querySelector('#studio-sidebar')?.scrollTo(0, 0)")
                try:
                    assert_no_overflow(page)
                except AssertionError:
                    print(json.dumps({'screen': name, 'url': page.url, 'viewport': page.viewport_size, 'overflow': page.evaluate("[...document.querySelectorAll('body *')].filter(el=>{let r=el.getBoundingClientRect();return r.width&&r.right>innerWidth+1&&getComputedStyle(el).position!=='fixed'}).slice(0,12).map(el=>({tag:el.tagName,cls:el.className,right:el.getBoundingClientRect().right}))")}, ensure_ascii=True), flush=True)
                    page.screenshot(path=str(output / 'layout-error.png'))
                    raise
                page.screenshot(path=str(output / (name + '.png')), full_page=full)
                checked.append(name)

            def scrolling_toolbar():
                toolbar = page.locator('.campaign-library .campaign-toolbar')
                toolbar_start = toolbar.evaluate('el => el.getBoundingClientRect().top + scrollY') if toolbar.count() else None
                for offset in (500, 900, 350):
                    page.evaluate('offset => scrollTo({top: offset, behavior: "instant"})', offset)
                    page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
                    result = page.locator('.studio-header').evaluate('''header => {
                        const box = header.getBoundingClientRect();
                        const uncovered = [.08, .5, .92].filter(fraction => {
                            const hit = document.elementFromPoint(box.left + box.width * fraction, 2);
                            return !hit || !header.contains(hit);
                        });
                        return {top: box.top, bottom: box.bottom, uncovered};
                    }''')
                    assert abs(result['top']) <= 1 and not result['uncovered'], f'Scrolling content leaks above the toolbar: {result}'
                    if toolbar_start is not None and page.evaluate('scrollY') >= toolbar_start - result['bottom'] and page.viewport_size['width'] > 800:
                        assert abs(toolbar.bounding_box()['y'] - result['bottom']) <= 1, 'Campaign filters must meet the pinned header'
                page.locator('#studio-account > summary').click()
                menu_link = page.locator('.studio-account-actions a').first
                assert menu_link.evaluate('''el => {
                    const r=el.getBoundingClientRect(), hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                    return !!hit && el.contains(hit);
                }'''), 'Clipping the frame must not hide the account menu'
                page.keyboard.press('Escape')
                page.evaluate('scrollTo({top: 0, behavior: "instant"})')

            def readable(selector):
                ratio = page.locator(selector).first.evaluate('''node => {
                    const context = document.createElement('canvas').getContext('2d');
                    const parse = value => { context.clearRect(0,0,1,1); context.fillStyle=value; context.fillRect(0,0,1,1); return [...context.getImageData(0,0,1,1).data].slice(0,3); };
                    const luminance = rgb => rgb.map(v => {
                        v /= 255;
                        return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
                    }).reduce((n, v, i) => n + v * [.2126, .7152, .0722][i], 0);
                    let background = node;
                    while (background.parentElement && ['rgba(0, 0, 0, 0)', 'transparent'].includes(getComputedStyle(background).backgroundColor)) background = background.parentElement;
                    const fg = luminance(parse(getComputedStyle(node).color));
                    const style = getComputedStyle(node);
                    const gradient = style.backgroundImage.match(/(?:rgba?|color)\\([^)]+\\)/g);
                    // The bright rounded rim sits outside the label; compare its actual face.
                    const face = style.getPropertyValue('--control-face').trim();
                    const colors = face ? [face] : gradient || [getComputedStyle(background).backgroundColor];
                    return Math.min(...colors.map(color => {
                        const bg = luminance(parse(color));
                        return (Math.max(fg, bg) + .05) / (Math.min(fg, bg) + .05);
                    }));
                }''')
                assert ratio >= 4.5, f'{selector}: contrast {ratio:.2f}'

            for width in (1440, 768, 390, 320):
                page.set_viewport_size({'width': width, 'height': 1000})
                for path, label in (('/', 'home'), ('/auth/login', 'login'), ('/auth/register', 'register'), ('/auth/activate', 'activate')):
                    page.goto(base + path)
                    page.evaluate('document.fonts.ready')
                    capture(f'{label}-{width}')
                    if label == 'home':
                        expect(page.locator('[data-workshop-download]')).to_be_enabled()
                        expect(page.locator('[data-story-scene]')).to_have_count(4)
                        if width == 1440:
                            expect(page.locator('[data-scroll-story]')).to_have_attribute('data-story-mode', 'pinned')
                            page.locator('[data-story-go="1"]').click()
                            expect(page.locator('[data-scroll-story]')).to_have_attribute('data-active-scene', '1')
                            page.locator('[data-story-go="3"]').click()
                            expect(page.locator('[data-scroll-story]')).to_have_attribute('data-active-scene', '3')
                            page.locator('.story-stage').screenshot(path=str(output / 'home-story-finale.png'))
                        page.locator('[data-clay-surprise]').click()
                        expect(page.locator('#clay-surprise-dialog')).to_be_visible()
                        before = page.locator('[data-surprise-idea]').inner_text()
                        page.locator('[data-surprise-shuffle]').click()
                        assert before != page.locator('[data-surprise-idea]').inner_text()
                        capture(f'surprise-{width}', full=False)
                        page.keyboard.press('Escape')
                        expect(page.locator('#clay-surprise-dialog')).not_to_be_visible()
                    if label == 'login':
                        page.locator('.clay-auth-showcase [data-character=man]').click()
                        expect(page.locator('html')).to_have_attribute('data-character', 'man')
                        expect(page.locator('.clay-auth-cast .clay-character-man')).to_be_visible()
                        capture(f'login-male-{width}')
                        page.locator('.clay-auth-showcase [data-character=woman]').click()
                page.goto(base + '/auth/login')
                page.locator('button[type=submit]').click()
                expect(page.locator('#email')).to_have_attribute('aria-invalid', 'true')
                page.locator('#email').fill(PROFILE['email'])
                page.locator('#password').fill('wrong')
                page.locator('button[type=submit]').click()
                expect(page.locator('#form-error')).to_contain_text('Email hoặc mật khẩu')
                page.locator('[data-password]').click()
                expect(page.locator('#password')).to_have_attribute('type', 'text')

            page.set_viewport_size({'width': 1440, 'height': 1000})
            page.goto(base + '/auth/register')
            for name, value in {'company_name': 'Công ty kiểm thử', 'tax_code': '0123456789', 'address': '123 Đường kiểm thử, Việt Nam', 'phone': '0901234567', 'company_email': 'contact@example.org'}.items():
                page.locator(f'[name={name}]').fill(value)
            page.locator('#next-step').click()
            expect(page.locator('[data-step="1"]')).to_be_visible()
            for name, value in {'full_name': 'Nguyễn Minh Anh', 'identity_number': '012345678901', 'email': PROFILE['email'], 'password': 'Valid@123', 'confirm_password': 'Valid@123'}.items():
                page.locator(f'[name={name}]').fill(value)
            for width in (1440, 390, 320):
                page.set_viewport_size({'width': width, 'height': 1000})
                capture(f'register-account-{width}')
            page.locator('#next-step').click()
            expect(page.locator('[data-step="2"]')).to_be_visible()
            capture('register-documents-320')
            for name in ('dkkd', 'cccd'):
                page.locator(f'[name={name}]').set_input_files({'name': name + '.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.7\nUI QA'})
            page.locator('#next-step').click()
            expect(page.locator('[data-step="3"]')).to_be_visible()
            page.locator('[data-open-policy]').click()
            expect(page.locator('#policy-dialog')).to_be_visible()
            page.keyboard.press('Escape')
            for width in (1440, 390, 320):
                page.set_viewport_size({'width': width, 'height': 1000})
                capture(f'register-verification-{width}')

            page.set_viewport_size({'width': 1440, 'height': 1000})
            page.goto(base + '/auth/login')
            page.locator('#email').fill(PROFILE['email'])
            page.locator('#password').fill('Valid@123')
            page.locator('button[type=submit]').click()
            page.wait_for_url(base + '/app')
            expect(page.locator('.clay-stat')).to_have_count(4)
            expect(page.locator('#home-chart-title')).to_be_visible()
            expect(page.locator('#home-performance-title')).to_be_visible()
            expect(page.locator('#home-welcome h2')).to_contain_text('Nguyễn Minh Anh')
            copy = page.locator('#home-welcome .home-welcome-copy').bounding_box()
            art = page.locator('#home-welcome .clay-hero-art').bounding_box()
            assert art['x'] > copy['x'], 'Welcome copy belongs on the left, character on the right'
            expect(page.locator('#studio-sidebar .studio-nav')).to_contain_text('Tổng quan')
            if not page.locator('#studio-sidebar').evaluate('el => el.scrollHeight <= el.clientHeight + 1'):
                page.screenshot(path=str(output / 'sidebar-layout-error.png'))
                print(page.locator('#studio-sidebar').evaluate('el => JSON.stringify({height:el.clientHeight, scroll:el.scrollHeight,children:[...el.children].map(c=>({cls:c.className,h:c.getBoundingClientRect().height}))})'), flush=True)
                raise AssertionError('Marketing navigation and theme controls should fit the desktop height')
            expect(page.locator('.clay-distribution')).to_contain_text('Các giai đoạn khác')
            page.locator('#studio-sidebar button[data-character=man]').click()
            expect(page.locator('#home-welcome .clay-character-man')).to_be_visible()
            expect(page.locator('#home-welcome .clay-character-woman')).not_to_be_visible()
            capture('marketing-male', full=False)
            page.reload()
            expect(page.locator('html')).to_have_attribute('data-character', 'man')
            expect(page.locator('.clay-stat')).to_have_count(4)
            page.locator('#studio-sidebar button[data-character=woman]').click()
            for theme in ('light', 'forest', 'dark'):
                page.locator(f'#studio-sidebar button[data-theme={theme}]').click()
                expect(page.locator('html')).to_have_attribute('data-theme', theme)
                expect(page.locator(f'#studio-sidebar button[data-theme={theme}]')).to_have_attribute('aria-pressed', 'true')
                page.wait_for_timeout(250)
                for selector in ('.home-metric strong', '.home-shortcuts .btn', '.clay-search-trigger', '.clay-donut strong'):
                    readable(selector)
                capture('marketing-' + theme, full=False)
            page.reload()
            expect(page.locator('html')).to_have_attribute('data-theme', 'dark')
            expect(page.locator('.clay-stat')).to_have_count(4)

            for width in (1920, 1440, 1024, 1000, 768, 390, 320):
                page.set_viewport_size({'width': width, 'height': 1000})
                page.evaluate('scrollTo(0,0)')
                capture(f'marketing-{width}')
                scrolling_toolbar()
                page.locator('#studio-account > summary').click()
                expect(page.locator('.studio-account-menu')).to_be_visible()
                assert page.locator('.studio-account-menu').evaluate('el => {const r=el.getBoundingClientRect(); return r.left>=0 && r.right<=innerWidth+1;}'), 'Account menu leaves the viewport'
                if width in (1440, 390):
                    capture(f'account-menu-{width}', full=False)
                page.keyboard.press('Escape')
                expect(page.locator('#studio-account')).not_to_have_attribute('open', '')
                if width <= 1000:
                    page.locator('[data-clay-menu]').click()
                    expect(page.locator('[data-clay-menu]')).to_have_attribute('aria-expanded', 'true')
                    expect(page.locator('#studio-sidebar')).to_have_class('clay-sidebar is-open')
                    page.keyboard.press('Escape')
                    expect(page.locator('[data-clay-menu]')).to_have_attribute('aria-expanded', 'false')

            campaign = studio.rows[0]['id']
            routes = [('campaigns', '.campaign-shelf'), ('kocs/discover', '#workbench-body'), ('campaign/dashboard?campaign=' + campaign, '.campaign-identity'), ('campaign/scenarios?campaign=' + campaign, '#scenario-workbench'), ('collaboration/dossiers', '#workbench-body'), ('content/calendar', '#workbench-body'), ('results/overview', '#workbench-body'), ('new-campaign', '#campaign-wizard'), ('notifications', '#studio-content h2'), ('account', '#workbench-body')]
            for route, selector in routes:
                for width in (1440, 390):
                    page.set_viewport_size({'width': width, 'height': 1000})
                    page.goto(base + '/app#/' + route)
                    expect(page.locator(selector).first).to_be_visible()
                    if route == 'campaigns':
                        expect(page.locator('.shelf-platform').first).to_be_visible()
                        expect(page.locator('.shelf-cover').first).not_to_have_css('transform', 'none')
                        scrolling_toolbar()
                    capture(route.split('?')[0].replace('/', '-') + f'-{width}', full=False)

            page.set_viewport_size({'width': 1440, 'height': 1000})
            page.locator('[data-studio-tools]').click()
            expect(page.locator('#studio-tools')).to_be_visible()
            page.locator('#studio-tools input').fill('báo cáo')
            expect(page.locator('.studio-tool-groups')).to_contain_text('Báo cáo')
            page.keyboard.press('Escape')

            company = auth.profile['company_id']
            for role in ('marketing_manager', 'business_admin', 'system_admin'):
                actor = actors['system'] if role == 'system_admin' else next(row for row in bridge.actors if row['role'] == role)
                auth.profile.update({**actor, 'company_id': None if role == 'system_admin' else company, 'is_active': True})
                auth.profile['full_name'] = 'Nguyễn Minh Anh'
                for width in (1440, 768, 390, 320):
                    page.set_viewport_size({'width': width, 'height': 1000})
                    page.goto(base + '/app')
                    expect(page.locator('#workspace-content .dashboard-welcome h1')).to_be_visible()
                    expect(page.locator('[data-role-overview-body]')).to_have_attribute('aria-busy', 'false')
                    expect(page.locator('.dashboard-source-error')).to_have_count(0)
                    expect(page.locator('.dashboard-metric')).to_have_count(4)
                    assert page.locator('.dashboard-panel').count() >= 5
                    source = page.evaluate("fetch('/api/v1/operations').then(r=>r.json())") if role == 'system_admin' else page.evaluate("fetch('/api/v1/studio/portfolio').then(r=>r.json())")
                    expected = len(source['companies'] if role == 'system_admin' else source['items'])
                    expect(page.locator('.dashboard-donut strong').first).to_have_text(str(expected))
                    page.locator('#sidebar [data-theme=light]').evaluate('el => el.click()')
                    capture(f'{role}-{width}')
                    if width <= 860:
                        page.locator('#menu-toggle').click()
                    page.locator('#sidebar [data-view=notifications]').click()
                    expect(page.locator('#workspace-content')).to_contain_text('Chưa có thông báo')
                page.set_viewport_size({'width': 1440, 'height': 1000})
                page.locator('#sidebar [data-view=overview]').click(force=True)
                expect(page.locator('[data-role-overview-body]')).to_have_attribute('aria-busy', 'false')
                for theme in ('forest', 'dark'):
                    page.locator(f'#sidebar [data-theme={theme}]').click(force=True)
                    capture(f'{role}-{theme}', full=False)
                page.locator('#sidebar [data-theme=light]').click(force=True)
                page.locator('.dashboard-chart-grid').first.scroll_into_view_if_needed()
                capture(f'{role}-charts', full=False)
                page.locator('.dashboard-shortcuts button').first.click()
                expect(page.locator('#sidebar [data-view=overview]')).not_to_have_class('nv on')
                if role == 'business_admin':
                    page.locator('[data-view=members]').click()
                    expect(page.locator('#people-title')).to_be_visible()
                    capture('members-desktop', full=False)
            assert not errors, errors
            browser.close()
        result = {'status': 'passed', 'screens': len(checked), 'screenshots_saved': len(checked) if screenshots_enabled() else 0, 'themes': ['light', 'forest', 'dark'], 'roles': 4, 'viewports': [320, 390, 768, 1000, 1024, 1440, 1920], 'real_database_changes': 0, 'console_errors': errors}
        (output / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(result))
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == '__main__':
    main()
