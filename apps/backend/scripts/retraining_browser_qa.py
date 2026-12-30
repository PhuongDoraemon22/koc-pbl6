"""Real role shells plus explicit API fixtures for the new queue UI.

Does not claim live database deployment or write business records.
"""
import json,sys
from pathlib import Path
from datetime import datetime,UTC
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
sys.stdout.reconfigure(encoding='utf-8')
accounts=json.loads(Path('.local/demo_accounts.json').read_text(encoding='utf-8'))['accounts']
root=Path('test-results/retraining-ui');root.mkdir(parents=True,exist_ok=True)
checks={'tested_at':datetime.now(UTC).isoformat(),'real_role_shell':True,'queue_api':'explicit browser fixture; not live Supabase','business_records_changed':False,'checks':[],'page_errors':[]}
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    for role in ('marketing','marketing_manager','business_admin','system_admin'):
        account=next(a for a in accounts if a['role']==role)
        context=browser.new_context(viewport={'width':1440,'height':1100},reduced_motion='reduce')
        page=context.new_page();page.on('pageerror',lambda error:checks['page_errors'].append(str(error)))
        row={'id':str(uuid4()),'task':'content_category','reason':'Caption kiểm thử <img src=x onerror=alert(1)> cần đối chiếu nguồn.',
             'status':'in_review' if role=='system_admin' else 'requested','created_at':'2026-12-16T13:00:00Z','updated_at':'2026-12-16T13:00:00Z',
             'campaign_name':None,'company_name':'Browser fixture','base_model_version':'fixture-base','new_model_version':None,
             'requested_by_name':'Người gửi kiểm thử','can_cancel':role=='marketing','history':[]}
        commands=[]
        def queue(route):
            request=route.request
            if request.method=='GET':route.fulfill(json={'items':[row],'total':1,'page':1,'page_size':20,'automatic_requests_enabled':False});return
            body=request.post_data_json
            commands.append(body)
            if request.url.endswith('/commands') and len(commands)==1:
                row['updated_at']='2026-12-16T13:01:00Z'
                route.fulfill(status=409,json={'message':'Bản ghi đã thay đổi. Vui lòng tải lại trước khi xử lý.'});return
            route.fulfill(json=row)
        page.route('**/api/v1/ai/retraining**',queue)
        page.goto('http://127.0.0.1:8000/auth/login')
        page.locator('#email').fill(account['email']);page.locator('#password').fill(account['password'])
        page.locator('#login-form [type=submit]').click();page.wait_for_url('http://127.0.0.1:8000/app',timeout=60000)
        nav=page.locator('[data-studio-view=ai-retraining]') if role=='marketing' else page.locator('[data-view=ai-retraining]')
        nav.click();expect(page.locator('[data-retraining-list]')).to_contain_text('Caption kiểm thử',timeout=60000)
        assert page.locator('[data-retraining-list] img').count()==0
        if role in ('marketing','marketing_manager'):
            expect(page.locator('[data-retraining-create]')).to_be_visible()
            reason=page.locator('[data-retraining-create] [name=reason]');reason.fill('Bản nháp cần giữ lại khi tải danh sách.')
            page.locator('[data-retraining-refresh]').click()
            expect(reason).to_have_value('Bản nháp cần giữ lại khi tải danh sách.')
            reason.fill('')
        else:assert page.locator('[data-retraining-create]').count()==0
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1100})
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'),role+' overflows'
            page.screenshot(path=str(root/f'{role}-{width}.png'),full_page=True)
        if role=='system_admin':
            page.locator('[data-retraining-open]').click()
            dataset=page.locator('dialog[open] select[name=dataset_id]')
            expect(dataset).to_be_visible();assert dataset.locator('option').count()>1
            dataset.select_option(index=1)
            note=page.locator('dialog[open] [name=note]');note.fill('Ghi chú cần được giữ khi bản ghi thay đổi.')
            page.locator('dialog[open] [type=submit]').click()
            expect(page.locator('[data-retraining-dialog-error]')).to_be_visible()
            expect(note).to_have_value('Ghi chú cần được giữ khi bản ghi thay đổi.')
            page.locator('[data-retraining-reload]').click()
            expect(page.locator('[data-retraining-reload]')).to_be_enabled(timeout=60000)
            expect(page.locator('dialog[open] [name=note]')).to_have_value('Ghi chú cần được giữ khi bản ghi thay đổi.')
            page.locator('dialog[open] select[name=dataset_id]').select_option(index=1)
            page.locator('dialog[open] [type=submit]').click()
            expect(page.locator('dialog[open]')).to_have_count(0)
            assert len(commands)==2 and commands[0]['expected_updated_at']!=commands[1]['expected_updated_at']
            checks['checks'].append('Admin stale version keeps note; explicit reload uses refreshed version')
            checks['checks'].append('Admin selects an approved dataset by name/version before marking training; no UUID entry')
        checks['checks'].append(role+': shell navigation, escaped evidence, create/review role controls and 1440/390px')
        context.close()
    browser.close()
assert not checks['page_errors'],checks['page_errors']
Path('data/reports/ai-retraining-browser-fixture.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(checks,ensure_ascii=False,indent=2))
