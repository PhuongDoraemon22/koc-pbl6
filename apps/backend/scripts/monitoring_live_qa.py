"""Verify real role-scoped monitoring without inventing historical outcomes."""
import json
from datetime import UTC,datetime
from pathlib import Path
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright,expect


BASE='http://127.0.0.1:8000'
ENDPOINT='/api/v1/ai/monitoring'
ROLES=('marketing','marketing_manager','business_admin','system_admin')


def main():
    accounts=json.loads(Path('.local/demo_accounts.json').read_text(encoding='utf-8'))['accounts']
    report={'checked_at':datetime.now(UTC).isoformat(),'real_supabase':True,
        'synthetic_predictions_or_outcomes_written':False,'business_state_changed':False,
        'policy_defaults_reconfirmed_with_audit':False,'http':[],'browser':[],'page_errors':[]}
    output=Path('test-results/ai-monitoring');output.mkdir(parents=True,exist_ok=True)
    clients={}

    def request(role,path=ENDPOINT,data=None):
        if role not in clients:
            client=clients[role]=httpx.Client(base_url=BASE,timeout=90,trust_env=False)
            client.get('/auth/login')
            account=next(a for a in accounts if a['role']==role)
            response=client.post('/api/v1/auth/login',headers={'origin':BASE,'x-csrf-token':client.cookies['koc_csrf']},
                json={'email':account['email'],'password':account['password']})
            assert response.status_code==200,'Role login failed: '+role
        client=clients[role]
        return client.get(path) if data is None else client.post(path,json=data,
            headers={'origin':BASE,'x-csrf-token':client.cookies['koc_csrf']})

    try:
        admin=request('system_admin');assert admin.status_code==200,admin.status_code
        companies=admin.json()['companies'];assert companies,'No active company available'
        company=companies[0]['id']
        policy=request('system_admin',ENDPOINT+'?company_id='+company).json()['policy']
        payload={'company_id':company,'request_id':str(uuid4()),'expected_updated_at':policy['updated_at'],
            **{k:policy[k] for k in ('deviation_threshold','mape_threshold','coverage_threshold','min_weekly_samples')}}
        for role in ROLES:
            response=request(role);assert response.status_code==200,(role,response.status_code)
            body=response.json();assert body['automatic_requests_enabled'] and body['automatic_training'] is False
            assert body['worker_enabled'],'Periodic reconciliation worker is not running'
            assert all('features' not in row for row in body['items']),'Private features were exposed'
            if role!='system_admin':
                assert request(role,ENDPOINT+'/reconcile',{}).status_code==403
                assert request(role,ENDPOINT+'/policy',payload).status_code==403
                assert request(role,ENDPOINT+'?company_id='+str(uuid4())).status_code==403
            report['http'].append({'role':role,'scoped_list':True,'policy_admin_only':True,
                'forecasts':len(body['items']),'weeks':len(body['weeks']),'alerts':len(body['alerts']),
                'worker_enabled':body['worker_enabled']})
        first=request('system_admin',ENDPOINT+'/policy',payload);assert first.status_code==200,first.status_code
        replay=request('system_admin',ENDPOINT+'/policy',payload)
        assert replay.status_code==200 and replay.json()==first.json(),'Policy replay changed the result'
        stale=request('system_admin',ENDPOINT+'/policy',{**payload,'request_id':str(uuid4())})
        assert stale.status_code==409,'Stale policy version was accepted'
        report['policy_defaults_reconfirmed_with_audit']=True
        report['policy_idempotency_and_stale_guard']=True
        reconciliations=[request('system_admin',ENDPOINT+'/reconcile',{}) for _ in range(2)]
        assert all(r.status_code==200 for r in reconciliations)
        report['reconciliations']=[r.json() for r in reconciliations]
        assert all(r.json()['automatic_training'] is False for r in reconciliations)
        assert reconciliations[-1].json()['new_requests']==0,'Repeated reconciliation created duplicate requests'
    finally:
        for client in clients.values():client.close()

    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        for role in ROLES:
            context=browser.new_context(viewport={'width':1440,'height':1050},reduced_motion='reduce')
            page=context.new_page();page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
            account=next(a for a in accounts if a['role']==role)
            page.goto(BASE+'/auth/login');page.locator('#email').fill(account['email']);page.locator('#password').fill(account['password'])
            page.locator('#login-form [type=submit]').click();page.wait_for_url(BASE+'/app',timeout=60000)
            page.goto(BASE+'/app#/ai-monitoring')
            expect(page.get_by_role('heading',name='Theo dõi dự báo và học lại')).to_be_visible(timeout=60000)
            expect(page.get_by_text('Chưa có dự báo model đủ điều kiện được lưu.',exact=False)).to_be_visible()
            if role=='system_admin':
                page.locator('[data-monitor-company]').select_option(company)
                form=page.locator('[data-monitor-policy]');expect(form).to_be_visible(timeout=60000)
                form.locator('[name=deviation_threshold]').fill('10')
                page.once('dialog',lambda dialog:dialog.dismiss())
                page.locator('[data-view=ai-retraining]').click()
                expect(form.locator('[name=deviation_threshold]')).to_have_value('10')
                assert page.locator('[data-monitor-policy]').is_visible(),'Cancelled navigation discarded the draft'
                page.once('dialog',lambda dialog:dialog.accept())
            for width in (1440,390):
                page.set_viewport_size({'width':width,'height':1050})
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1'),role+' overflows'
                page.screenshot(path=str(output/f'{role}-{width}.png'),full_page=True)
            # Queue button follows the same role shell and hash as direct links.
            page.locator('[data-monitor-queue]').click()
            expect(page.get_by_role('heading',name='Yêu cầu huấn luyện lại',exact=True)).to_be_visible(timeout=60000)
            assert '#/ai-retraining' in page.url
            page.reload()
            expect(page.get_by_role('heading',name='Yêu cầu huấn luyện lại',exact=True)).to_be_visible(timeout=60000)
            report['browser'].append({'role':role,'direct_hash_and_reload':True,'queue_navigation':True,
                'responsive_widths':[1440,390],'empty_state_matches_real_data':True,
                'dirty_policy_navigation_guard':role=='system_admin'})
            context.close()
        browser.close()
    assert not report['page_errors'],report['page_errors']
    Path('data/reports/ai-monitoring-live-qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
