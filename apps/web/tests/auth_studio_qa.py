"""Public account layouts across all three reference palettes. No external writes."""
import json
import socket
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.scripts.browser_qa import assert_no_overflow
from apps.web.tests.artifacts import screenshot_policy, screenshots_enabled


def main():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    server = uvicorn.Server(uvicorn.Config(create_app(Settings(public_url=base, session_secret='auth-public-layout-only')), host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(.05)
    output = ROOT / 'test-results/clay-ui/auth-studio'
    output.mkdir(parents=True, exist_ok=True)
    errors, writes = [], []
    try:
        with screenshot_policy(), sync_playwright() as pw:
            browser = pw.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', lambda request: writes.append(request.url) if request.method not in ('GET', 'HEAD') else None)
            count = 0
            for theme in ('light', 'forest', 'dark'):
                page.goto(base + '/auth/login')
                page.evaluate('(theme) => localStorage.setItem("koc-theme",theme)', theme)
                for width in (1440, 1024, 768, 390, 320):
                    page.set_viewport_size({'width': width, 'height': 1000})
                    for mode in ('login', 'register'):
                        page.goto(base + '/auth/' + mode)
                        page.evaluate('document.fonts.ready')
                        expect(page.locator('html')).to_have_attribute('data-theme', theme)
                        assert_no_overflow(page)
                        expect(page.locator('h1')).to_be_visible()
                        if mode == 'login':
                            expect(page.locator('.auth-invitation')).to_have_attribute('href', '/auth/activate')
                            page.locator('#password').fill('UI-only')
                            page.locator('[data-password]').click()
                            expect(page.locator('#password')).to_have_attribute('type', 'text')
                        else:
                            expect(page.locator('[data-step-indicator]')).to_have_count(4)
                            assert page.locator('#company_email').evaluate('el => parseFloat(getComputedStyle(el).paddingLeft) >= 40'), 'Email text must clear its icon'
                            if width <= 800:
                                assert page.locator('.signup-steps').evaluate('el => getComputedStyle(el).gridTemplateColumns.split(" ").length === 4')
                                assert page.locator('#company_name').bounding_box()['y'] < 850
                        page.screenshot(path=str(output / f'{mode}-{theme}-{width}.png'), full_page=True)
                        count += 1
            assert not errors, errors
            assert not writes, writes
            browser.close()
        report = {'status': 'passed', 'screens': count, 'screenshots_saved': count if screenshots_enabled() else 0, 'themes': 3, 'viewports': [320, 390, 768, 1024, 1440], 'external_writes': 0}
        (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps(report))
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == '__main__':
    main()
