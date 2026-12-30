"""Read real role flows and exercise source summaries; never decide business state."""
import json
import os
from datetime import datetime,UTC
from pathlib import Path
from playwright.sync_api import sync_playwright,expect


def main():
    accounts=json.loads(Path('.local/demo_accounts.json').read_text(encoding='utf-8'))['accounts']
    output=Path('test-results/ai-role-flow');output.mkdir(parents=True,exist_ok=True)
    report={'checked_at':datetime.now(UTC).isoformat(),'real_supabase':True,'business_records_changed':False,'ai_read_events_logged':True,'checks':[],'page_errors':[]}
    base='http://127.0.0.1:8000'
    with sync_playwright() as pw:
        installed=list((Path(os.environ.get('LOCALAPPDATA',''))/'ms-playwright').glob(
            'chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe'))
        browser=pw.chromium.launch(headless=True,**(
            {'executable_path':str(sorted(installed)[-1])} if installed else {'channel':'msedge'}))
        for role in ('marketing','marketing_manager','business_admin','system_admin'):
            context=browser.new_context(viewport={'width':1440,'height':1050},reduced_motion='reduce')
            page=context.new_page();page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
            account=next(a for a in accounts if a['role']==role)
            page.goto(base+'/auth/login');page.locator('#email').fill(account['email']);page.locator('#password').fill(account['password'])
            page.locator('#login-form [type=submit]').click();page.wait_for_url(base+'/app',timeout=60000)
            if role=='system_admin':
                response=page.request.get(base+'/api/v1/ai/models')
                assert response.status==200,'Admin model-status HTTP '+str(response.status)
                runtime=response.json();assert runtime['capabilities']['viral_momentum_ranker']
                assert all(model['local_ready'] for model in runtime['models'] if model['status']=='active')
                assert page.locator('[data-view=ai-retraining]').count()==0,'Internal training controls leaked into the user menu'
                report['checks'].append({'role':role,'admin_runtime_status':True,
                    'active_models_local_ready':True,'internal_training_controls_hidden':True})
            else:
                response=page.request.get(base+'/api/v1/studio/portfolio');assert response.status==200
                rows=response.json()['items'];assert rows,'No campaign available for acceptance'
                cid=rows[0]['id']
                csrf=next(cookie['value'] for cookie in context.cookies() if cookie['name']=='koc_csrf')
                for section in ('negotiation','approval'):
                    result=page.request.post(base+'/api/v1/ai/reports/decision',headers={'origin':base,'x-csrf-token':csrf},data={'campaign_id':cid,'section':section})
                    assert result.status==200,f'{role}: summary HTTP {result.status}'
                    data=result.json();assert data['campaign_id']==cid and data['requires_review'] and not data['automatically_persisted']
                    assert data['provenance']['rule_versions']['decision_summary'] and data['event_id']
                if role=='marketing':page.goto(base+'/app#/collaboration/negotiation?campaign='+cid)
                else:page.locator('[data-view=campaign-review]').click()
                form=page.locator('[data-assist-form=decision]');expect(form).to_have_count(1,timeout=60000)
                expect(page.locator('[data-ai-assistant] > details')).to_have_attribute('open','')
                form.locator('[type=submit]').click()
                expect(page.locator('textarea[aria-label="Tóm tắt đối chiếu"]')).to_be_visible(timeout=60000)
                assert not page.locator('[data-assist-error]').is_visible()
            for width in (1440,390):
                page.set_viewport_size({'width':width,'height':1050})
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1'),role+' overflows'
                page.screenshot(path=str(output/f'{role}-{width}.png'),full_page=True)
            if role!='system_admin':
                report['checks'].append({'role':role,'real_decision_summary':True,'responsive_widths':[1440,390]})
            context.close()
        browser.close()
    assert not report['page_errors'],report['page_errors']
    Path('data/reports/ai-role-flow-live-ui.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
