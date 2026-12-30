"""Create/edit/cancel/conflict QA using a separate in-memory server, never Supabase."""
import socket
import threading
import time
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.scripts.browser_qa import BrowserDashboard, assert_no_overflow, screenshot
from apps.backend.tests.test_auth import FakeAuth, PROFILE
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.marketing_fixtures import FakeWorkbench


def review(page):
    for _ in range(4):
        page.locator('[data-wizard="next"]').click()
    expect(page.get_by_role('button', name='Lưu thay đổi', exact=True)).to_be_visible()


def assert_campaign(page, name):
    expect(page.locator('[data-wb="campaign"] option:checked')).to_have_text(name)


def main():
    expect.set_options(timeout=15000)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    app = create_app(Settings(public_url=base, session_secret='campaign-edit-browser-qa-only'))
    auth = FakeAuth()
    auth.profile['company_id'] = str(uuid4())
    studio = FakeStudio(auth.profile)
    workbench = FakeWorkbench(studio)
    app.state.auth, app.state.studio, app.state.workbench, app.state.dashboard = auth, studio, workbench, BrowserDashboard()
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started: break
        time.sleep(.05)
    output = ROOT / 'test-results'
    output.mkdir(exist_ok=True)
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='msedge', headless=True)
            context = browser.new_context(viewport={'width':1440, 'height':1000})
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base+'/auth/login')
            page.locator('#email').fill(PROFILE['email'])
            page.locator('#password').fill('Valid@123')
            page.get_by_role('button', name='Đăng nhập', exact=True).click()
            page.wait_for_url(base+'/app')
            page.goto(base+'/app#/new-campaign')
            expect(page.locator('#campaign-wizard')).to_be_visible()
            page.locator('[data-wizard="next"]').click()
            expect(page.locator('#wizard-error')).to_contain_text('Vui lòng nhập')
            page.locator('[name="name"]').fill('Chiến dịch sửa QA')
            page.locator('[name="product"]').fill('Sản phẩm ban đầu')
            page.locator('[name="industry"]').fill('Sáng tạo')
            page.locator('[name="brand_id"]').select_option(studio.brands[0]['id'])
            page.locator('[data-wizard="template"]').first.click()
            for _ in range(4): page.locator('[data-wizard="next"]').click()
            page.get_by_role('button', name='Tạo bản nháp', exact=True).click()
            assert_campaign(page, 'Chiến dịch sửa QA')
            row = workbench.created[0]
            cid = row['id']
            row['metadata']['keep_marker'] = 'do_not_lose'
            row['kpi']['custom_metric'] = 123
            detail = base+f'/app#/campaigns/{cid}/overview'
            edit = base+f'/app#/edit-campaign?campaign={cid}'
            page.goto(base+'/app#/campaigns')
            page.locator('#campaign-search').fill('Chiến dịch sửa QA')
            page.locator('#campaign-layout').select_option('gallery')
            expect(page.locator('.campaign-tile')).to_have_count(1)
            for mode in ('gallery', 'list', 'board'):
                page.locator('#campaign-layout').select_option(mode)
                expect(page.locator(f'#campaign-results a[href="#/edit-campaign?campaign={cid}"]')).to_be_visible()
            page.goto(detail)
            page.locator('.campaign-actions-menu > summary').click()
            page.locator('.workbench-context a[title="Sửa bản nháp"]').click()
            expect(page.get_by_role('heading', name='Chỉnh sửa bản nháp')).to_be_visible()
            expect(page.locator('[name="name"]')).to_have_value(row['name'])
            expect(page.locator('[name="product"]')).to_have_value('Sản phẩm ban đầu')
            page.locator('[name="name"]').fill('Chiến dịch đã sửa QA')
            page.locator('[name="product"]').fill('Sản phẩm đã chỉnh')
            page.locator('[data-wizard="next"]').click()
            page.locator('[name="objective"]').fill('Mục tiêu sau khi chỉnh sửa.')
            page.locator('[data-wizard="next"]').click()
            page.locator('[name="total_budget_million"]').fill('80')
            page.locator('[name="target_views"]').fill('0')
            page.locator('[name="target_engagements"]').fill('')
            page.locator('[data-wizard="next"]').click()
            page.locator('[name="brief"]').fill('Brief đã sửa.\nGiữ dữ liệu thật và công bố hợp tác.')
            page.locator('[data-wizard="next"]').click()
            workbench.update_delay = 1
            page.get_by_role('button', name='Lưu thay đổi', exact=True).click()
            expect(page.locator('#campaign-wizard')).to_have_attribute('inert', '')
            page.evaluate("location.hash='/campaigns'")
            expect(page).to_have_url(edit)
            assert_campaign(page, 'Chiến dịch đã sửa QA')
            workbench.update_delay = 0
            assert len(workbench.updated) == 1 and len(workbench.created) == 1
            assert row['metadata']['planning']['product'] == 'Sản phẩm đã chỉnh'
            assert row['kpi']['target_views'] == 0 and row['kpi']['target_engagements'] is None
            assert row['kpi']['custom_metric'] == 123 and row['metadata']['keep_marker'] == 'do_not_lose'
            assert float(row['reserve_budget_million']) == 12
            page.reload()
            assert_campaign(page, row['name'])

            page.goto(edit)
            expect(page.locator('[name="product"]')).to_have_value('Sản phẩm đã chỉnh')
            page.locator('[name="name"]').fill('Thay đổi sẽ hủy')
            page.once('dialog', lambda dialog: dialog.dismiss())
            page.locator('[data-wizard="cancel"]').click()
            expect(page.locator('[name="name"]')).to_have_value('Thay đổi sẽ hủy')
            page.once('dialog', lambda dialog: dialog.accept())
            page.locator('[data-wizard="cancel"]').click()
            expect(page).to_have_url(detail)
            assert len(workbench.updated) == 1

            page.locator('.campaign-actions-menu > summary').click()
            page.locator('.workbench-context a[title="Sửa bản nháp"]').click()
            expect(page.locator('[name="name"]')).to_have_value(row['name'])
            page.locator('[name="name"]').fill('Giữ khi bấm Back')
            page.once('dialog', lambda dialog: dialog.dismiss())
            page.go_back()
            expect(page).to_have_url(edit)
            expect(page.locator('[name="name"]')).to_have_value('Giữ khi bấm Back')
            page.once('dialog', lambda dialog: dialog.accept())
            page.go_back()
            expect(page).to_have_url(detail)
            page.go_forward()
            expect(page.locator('[name="name"]')).to_have_value(row['name'])
            page.locator('[name="name"]').fill('Giữ khi đổi mục')
            page.locator('.skip-link').focus()
            page.locator('.skip-link').press('Enter')
            expect(page.locator('#main')).to_be_focused()
            expect(page).to_have_url(edit)
            expect(page.locator('[name="name"]')).to_have_value('Giữ khi đổi mục')
            page.once('dialog', lambda dialog: dialog.dismiss())
            page.locator('[data-studio-tools]:visible').click()
            page.locator('#studio-tools a[href^="#/results/overview"]').click()
            expect(page).to_have_url(edit)
            expect(page.locator('[name="name"]')).to_have_value('Giữ khi đổi mục')
            page.once('dialog', lambda dialog: dialog.accept())
            page.locator('[data-wizard="cancel"]').click()

            page.goto(edit)
            expect(page.locator('[name="name"]')).to_have_value(row['name'])
            other = context.new_page()
            other.on('pageerror', lambda error: errors.append(str(error)))
            other.goto(edit)
            expect(other.locator('[name="name"]')).to_have_value(row['name'])
            page.locator('[name="name"]').fill('Thay đổi ở tab A')
            other.locator('[name="name"]').fill('Bản mới từ tab B')
            review(other)
            other.get_by_role('button', name='Lưu thay đổi', exact=True).click()
            assert_campaign(other, 'Bản mới từ tab B')
            page.bring_to_front()
            review(page)
            with page.expect_response(lambda response: response.request.method == 'PUT' and response.url.endswith('/'+cid)) as conflict_response:
                page.get_by_role('button', name='Lưu thay đổi', exact=True).click()
            assert conflict_response.value.status == 409
            expect(page.locator('#wizard-error')).to_contain_text('thay đổi mới')
            expect(page.get_by_role('button', name='Lưu thay đổi', exact=True)).to_be_disabled()
            page.locator('[data-wizard="goto"][data-step="0"]').click()
            expect(page.locator('[name="name"]')).to_have_value('Thay đổi ở tab A')
            assert row['name'] == 'Bản mới từ tab B' and len(workbench.updated) == 2
            screenshot(page, output/'campaign-edit-conflict.png')
            page.once('dialog', lambda dialog: dialog.dismiss())
            page.get_by_role('button', name='Tải bản mới', exact=True).click()
            expect(page.locator('[name="name"]')).to_have_value('Thay đổi ở tab A')
            page.once('dialog', lambda dialog: dialog.accept())
            page.get_by_role('button', name='Tải bản mới', exact=True).click()
            expect(page.locator('[name="name"]')).to_have_value('Bản mới từ tab B')
            other.close()

            workbench.fail_update = True
            page.locator('[name="name"]').fill('Thử lại sau lỗi mạng')
            review(page)
            page.get_by_role('button', name='Lưu thay đổi', exact=True).click()
            expect(page.locator('#wizard-error')).to_contain_text('Không kết nối')
            page.locator('[data-wizard="goto"][data-step="0"]').click()
            expect(page.locator('[name="name"]')).to_have_value('Thử lại sau lỗi mạng')
            workbench.fail_update = False
            review(page)
            page.get_by_role('button', name='Lưu thay đổi', exact=True).click()
            assert_campaign(page, 'Thử lại sau lỗi mạng')

            page.goto(edit)
            expect(page.locator('[name="name"]')).to_have_value(row['name'])
            page.locator('[name="name"]').fill('Chưa lưu trước reload')
            page.once('dialog', lambda dialog: dialog.accept())
            page.reload()
            expect(page.locator('[name="name"]')).to_have_value(row['name'])
            for step in range(5):
                for width in (1440, 768, 390, 320):
                    page.set_viewport_size({'width':width, 'height':900})
                    assert_no_overflow(page)
                    screenshot(page, output/f'campaign-edit-step{step}-{width}.png')
                if step < 4: page.locator('[data-wizard="next"]').click()
            expect(page.get_by_role('button', name='Lưu thay đổi', exact=True)).to_be_disabled()

            legacy = next(item for item in studio.rows if item['status'] == 'draft' and item['id'] != cid)
            page.goto(base+'/app#/edit-campaign?campaign='+legacy['id'])
            expect(page.locator('[name="name"]')).to_have_value(legacy['name'])
            page.locator('[name="product"]').fill('Sản phẩm của bản nháp cũ')
            page.locator('[data-wizard="next"]').click()
            expect(page.locator('[name="goal_type"][value="Nhận biết thương hiệu"]')).to_be_checked()
            page.locator('[data-wizard="next"]').click()
            expect(page.locator('[data-allocation-change]')).not_to_be_checked()
            expect(page.locator('[name="koc_percent"]')).to_be_disabled()
            page.locator('[name="total_budget_million"]').fill('40')
            page.locator('[data-wizard="next"]').click()
            expect(page.locator('#wizard-error')).to_contain_text('Cập nhật phân bổ')
            page.locator('[name="total_budget_million"]').fill(str(legacy['total_budget_million']))
            for _ in range(2): page.locator('[data-wizard="next"]').click()
            page.get_by_role('button', name='Lưu thay đổi', exact=True).click()
            assert_campaign(page, legacy['name'])
            assert float(legacy['reserve_budget_million']) == 6
            assert 'koc_percent' not in legacy['metadata']['planning']
            page.locator('.campaign-actions-menu > summary').click()
            page.locator('.workbench-context a[title="Sửa bản nháp"]').click()
            expect(page.locator('[name="name"]')).to_have_value(legacy['name'])
            for _ in range(2): page.locator('[data-wizard="next"]').click()
            page.locator('[data-allocation-change]').check()
            expect(page.locator('[name="koc_percent"]')).to_be_enabled()
            page.locator('[name="total_budget_million"]').fill('50')
            for _ in range(2): page.locator('[data-wizard="next"]').click()
            page.get_by_role('button', name='Lưu thay đổi', exact=True).click()
            assert_campaign(page, legacy['name'])
            assert float(legacy['reserve_budget_million']) == 7.5

            row['status'] = 'approved'
            page.goto(edit)
            expect(page.locator('#studio-content')).to_contain_text('Chỉ được sửa')
            assert page.locator('#campaign-wizard').count() == 0
            page.goto(detail)
            assert_campaign(page, row['name'])
            assert page.locator('.workbench-context a[title="Sửa bản nháp"]').count() == 0
            row.update(status='draft', owner_id=str(uuid4()))
            page.goto(edit)
            expect(page.locator('#studio-content')).to_contain_text('Marketing phụ trách')
            assert page.locator('#campaign-wizard').count() == 0
            assert not errors, errors
            browser.close()
        print('Campaign create/edit browser QA passed: round-trip, owner/status controls, cancel, Back/Forward, unsaved guards, reload, two-tab conflicts, retry, metadata preservation and responsive 5-step form. No real database writes.')
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == '__main__':
    main()
