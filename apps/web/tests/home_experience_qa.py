"""Read-only story/workshop checks against an isolated public server."""
import io
import json
import socket
import tempfile
import threading
import time
from contextlib import redirect_stdout
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.scripts import home_workshop_qa
from apps.backend.scripts.home_story_qa import go_to_scene
from apps.web.tests.artifacts import screenshot_policy, screenshots_enabled


def check_story(base):
    output = ROOT / 'test-results' / 'clay-ui' / 'story'
    output.mkdir(parents=True, exist_ok=True)
    errors, writes, captures = [], [], []
    with screenshot_policy(), sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge', headless=True)
        context = browser.new_context(viewport={'width': 1440, 'height': 900})
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('request', lambda request: writes.append(request.url) if request.method not in ('GET', 'HEAD') else None)

        def layout(current):
            current.evaluate("document.fonts.ready")
            assert current.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            frames = current.evaluate('''() => {
                const box = node => node.getBoundingClientRect();
                const frames = [...document.querySelectorAll('.home-header .home-frame, #main > .home-frame, .landing-footer')];
                const reference = box(frames[0]);
                const misaligned = frames.filter(node => {
                    const rect = box(node);
                    return Math.abs(rect.left - reference.left) > 1 || Math.abs(rect.width - reference.width) > 1;
                }).map(node => node.id || node.className);
                const sections = [...document.querySelectorAll('#main > .home-frame')];
                const touching = sections.slice(1).filter((node, index) => box(node).top - box(sections[index]).bottom < 20)
                    .map(node => node.id || node.className);
                const uneven = [...document.querySelectorAll('.home-studio-preview, .home-feature-grid, .public-roles, .home-journey-steps, .workshop-layout')]
                    .filter(node => {
                        const widths = [...node.children].map(child => box(child).width);
                        return Math.max(...widths) - Math.min(...widths) > 1;
                    }).map(node => node.className);
                return {misaligned, touching, uneven};
            }''')
            assert not any(frames.values()), f'Homepage frame layout at {current.viewport_size}: {frames}'
            if 1440 <= current.viewport_size['width'] <= 1920:
                coverage = current.locator('.home-story').bounding_box()['width'] / current.viewport_size['width']
                assert .75 <= coverage <= .95, 'The hero needs balanced desktop gutters'
            for line in current.locator('.hero-title-line').all():
                assert line.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), current.viewport_size
            assert current.locator('[data-story-scene]').count() == 4
            assert current.locator('.story-cast img').count() == 0, 'The story should use clay tokens rather than mismatched photos'
            assert current.locator('audio, video[autoplay]').count() == 0

        for width, height in ((1440, 900), (1920, 1080), (1280, 800), (1366, 768), (1024, 768)):
            page.set_viewport_size({'width': width, 'height': height})
            page.goto(base)
            expect(page.locator('[data-scroll-story]')).to_have_attribute('data-story-mode', 'pinned')
            page.evaluate("document.fonts.ready")
            positions = []
            for index in range(4):
                go_to_scene(page, index)
                layout(page)
                active = page.locator(f'[data-story-scene="{index}"]')
                expect(active).not_to_have_attribute('aria-hidden', 'true')
                assert not active.evaluate('el => el.inert')
                heading = active.locator('.marketing-headline, .story-scene-heading h2, .finale-copy h2').first
                bounds = heading.bounding_box()
                assert bounds['x'] >= 0 and bounds['x'] + bounds['width'] <= width + 1
                assert bounds['y'] >= 70 and bounds['y'] + bounds['height'] <= height
                positions.append(page.locator('[data-story-portrait]').first.bounding_box()['x'])
                if index == 0:
                    copy = page.locator('.marketing-copy').bounding_box()
                    art = page.locator('.story-creator-stage').bounding_box()
                    assert art['x'] >= copy['x'] + copy['width'] - 2, 'Clay artwork should not cover the headline'
                page.screenshot(path=str(output / f'scene-{index + 1}-{width}.png'))
                captures.append(f'{width}/{index}')
            assert max(positions) - min(positions) > 100, 'The same tokens should travel through the story'
            for index in (1, 2, 3):
                page.locator(f'[data-story-go="{index}"]').click()
                expect(page.locator('[data-scroll-story]')).to_have_attribute('data-active-scene', str(index))
            go_to_scene(page, 0)
            before = page.evaluate('scrollY')
            page.mouse.wheel(0, 450)
            page.wait_for_timeout(700)
            assert page.evaluate('scrollY') > before + 200
        context.close()

        for name, settings in (
            ('mobile', {'viewport': {'width': 390, 'height': 844}}),
            ('narrow', {'viewport': {'width': 320, 'height': 740}}),
            ('tablet', {'viewport': {'width': 768, 'height': 1024}}),
            ('reduced-motion', {'reduced_motion': 'reduce'}),
            ('no-javascript', {'java_script_enabled': False}),
            ('library-unavailable', {}),
            ('low-height', {'viewport': {'width': 1440, 'height': 720}}),
        ):
            fallback = browser.new_context(**{'viewport': {'width': 1440, 'height': 900}, **settings})
            current = fallback.new_page()
            current.on('pageerror', lambda error: errors.append(str(error)))
            if name == 'library-unavailable':
                current.route('**/vendor/gsap.min.js*', lambda route: route.abort())
            current.goto(base)
            current.evaluate("document.fonts.ready") if name != 'no-javascript' else None
            current.wait_for_timeout(250)
            assert current.locator('.home-story.is-pinned').count() == 0
            layout(current)
            for index, scene in enumerate(current.locator('[data-story-scene]').all()):
                assert not scene.evaluate('el => el.inert')
                assert scene.get_attribute('aria-hidden') != 'true'
                scene.scroll_into_view_if_needed()
                current.wait_for_timeout(350)
                layout(current)
                expect(scene.locator('.marketing-headline, .story-scene-heading h2, .finale-copy h2').first).to_be_visible()
                current.screenshot(path=str(output / f'{name}-{index + 1}.png'))
                captures.append(f'{name}/{index}')
            fallback.close()
        assert not errors, errors
        assert not writes, writes
        browser.close()
    print(json.dumps({'home_story': 'passed', 'layouts': len(captures), 'screenshots_saved': len(captures) if screenshots_enabled() else 0, 'fallbacks': True, 'real_database_changes': 0}))


def main(*, story=True, workshop=True):
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    app = create_app(Settings(public_url=base, session_secret='public-story-ui-only'))
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(.05)
    try:
        if story:
            check_story(base)
        if workshop:
            home_workshop_qa.BASE = base
            # Validate the actual download, then discard it with the browser run.
            with tempfile.TemporaryDirectory(prefix='koc-web-workshop-') as temporary:
                enabled = screenshots_enabled()
                home_workshop_qa.OUTPUT = ROOT / 'test-results' / 'clay-ui' / 'workshop' if enabled else Path(temporary)
                output = io.StringIO()
                with screenshot_policy(), redirect_stdout(output):
                    home_workshop_qa.main()
                report = json.loads(output.getvalue())
                report['layouts'] = report.pop('screenshots')
                report['screenshots_saved'] = report['layouts'] if enabled else 0
                print(json.dumps(report))
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == '__main__':
    main()
