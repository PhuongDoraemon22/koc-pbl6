"""Use the real Marketing UI: recommend, shortlist, generate, edit and save."""
import json,os,time,httpx,re
from datetime import UTC,date,datetime,timedelta
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect

BASE='http://127.0.0.1:8000'


def main():
    for attempt in range(30):
        try:
            if httpx.get(BASE+'/auth/login',timeout=2,trust_env=False).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.5)
    accounts=json.loads(Path('.local/demo_accounts.json').read_text(encoding='utf-8'))['accounts']
    account=next(a for a in accounts if a['role']=='marketing')
    report={'checked_at':datetime.now(UTC).isoformat(),'real_supabase':True,'real_local_models':True,
        'only_labelled_demo_campaign_modified':True,'content_published':False,'checks':[],'page_errors':[]}
    folder=Path('test-results/marketing-ai-product');folder.mkdir(parents=True,exist_ok=True)
    context_path=Path('.local/marketing-ai-product-context.json')
    state=json.loads(context_path.read_text()) if context_path.exists() else {'campaign_id':str(uuid4())}
    context_path.write_text(json.dumps(state),encoding='utf-8')
    with sync_playwright() as pw:
        installed=list((Path(os.environ.get('LOCALAPPDATA',''))/'ms-playwright').glob('chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe'))
        browser=pw.chromium.launch(headless=True,**({'executable_path':str(sorted(installed)[-1])} if installed else {'channel':'msedge'}))
        context=browser.new_context(viewport={'width':1440,'height':1050},reduced_motion='reduce')
        page=context.new_page();page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
        page.goto(BASE+'/auth/login');page.locator('#email').fill(account['email']);page.locator('#password').fill(account['password'])
        page.locator('#login-form [type=submit]').click();page.wait_for_url(BASE+'/app',timeout=60000)
        print('[QA] Marketing login passed',flush=True)
        dashboard=page.request.get(BASE+'/api/v1/dashboard').json()
        assert dashboard['company'].get('metadata',{}).get('is_demo') is True,'QA writes require the explicitly demo company'
        csrf=next(c['value'] for c in context.cookies() if c['name']=='koc_csrf')
        headers={'origin':BASE,'x-csrf-token':csrf}
        payload={'request_id':state['campaign_id'],'name':'[QA AI] Túi vải sinh viên','product':'Túi vải đựng sách','industry':'Túi',
            'platform':'TikTok','objective':'Giới thiệu túi vải dành cho sinh viên Việt Nam','goal_type':'Nhận diện thương hiệu',
            'total_budget_million':20,'brief':'Túi vải đựng sách, có hai màu xanh và trắng. Dành cho sinh viên đi học. Chưa xác nhận giá hoặc ưu đãi.',
            'start_date':str(date.today()),'end_date':str(date.today()+timedelta(days=6))}
        response=page.request.post(BASE+'/api/v1/studio/campaigns',headers=headers,data=payload)
        assert response.status==200,('create QA campaign',response.status)
        campaign=response.json()['campaign'];cid=campaign['id'];report['campaign_id']=cid
        assert campaign['metadata']['exclude_from_ai_training'] is True
        print('[QA] Isolated demo campaign ready',flush=True)
        page.goto(BASE+'/app#/kocs/discover?campaign='+cid)
        form=page.locator('[data-assist-form=recommend]');expect(form).to_be_visible(timeout=90000)
        expect(page.get_by_text('AI gợi ý KOC',exact=True)).to_be_visible()
        form.locator('[name=brief]').fill('Tìm KOC Việt Nam giới thiệu túi đi học cho sinh viên, phong cách gần gũi')
        form.locator('[name=category]').select_option('Túi')
        form.locator('[type=submit]').click()
        candidates=page.locator('.ai-candidate');expect(candidates.first).to_be_visible(timeout=90000)
        assert not page.locator('[data-assist-error]').first.is_visible()
        report['checks'].append({'recommendations_visible_without_opening_a_panel':True,'candidates':candidates.count()})
        print('[QA] Real KOC recommendations displayed',flush=True)
        candidates.first.locator('[data-assist-action=profile]').click()
        expect(page.locator('#koc-profile-dialog [data-assist-form=analyze]')).to_be_visible(timeout=60000)
        page.locator('#koc-profile-dialog [data-koc=profile-close]').click()
        manual=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/manual').json()
        if not manual['kocs']:
            candidates.first.locator('[data-assist-action=shortlist]').click()
            dialog=page.locator('dialog[open]');expect(dialog).to_contain_text('shortlist')
            dialog.locator('[name=group_type]').select_option('main')
            dialog.locator('[type=submit]').click();expect(dialog).not_to_be_visible(timeout=60000)
        manual=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/manual').json()
        assert manual['kocs'],'AI shortlist selection was not persisted'
        report['checks'].append({'profile_analysis_tab_accessible':True,'shortlist_persisted_via_confirmation':True})
        print('[QA] Profile and shortlist confirmation passed',flush=True)
        cleaned=0
        for old in list(manual['content']):
            if old['status'] not in ('not_assigned','assigned','needs_revision'):continue
            if not any((old.get(key) or '').startswith('[QA AI – đã chỉnh sửa]') for key in ('brief','caption')):continue
            deletion=page.request.post(BASE+f'/api/v1/studio/campaigns/{cid}/commands',headers=headers,data={
                'action':'content_delete','request_id':str(uuid4()),'expected_updated_at':manual['campaign']['updated_at'],'payload':{'id':old['id']}})
            assert deletion.status==200,'Could not remove this script own old QA draft'
            manual=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/manual').json();cleaned+=1
        report['own_old_qa_drafts_removed']=cleaned
        expect(page.locator('[data-assist-form=recommend]')).to_be_visible(timeout=60000)
        expect(page.locator('#koc-directory-results .koc-result').first).to_be_visible(timeout=60000)
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1050})
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1'),'Discovery overflows'
            page.screenshot(path=str(folder/f'discovery-{width}.png'),full_page=True)
        page.set_viewport_size({'width':1440,'height':1050})
        page.goto(BASE+'/app#/content/posts?campaign='+cid)
        writer=page.locator('[data-assist-form=generate]');expect(writer).to_be_visible(timeout=60000)
        expect(writer.locator('[type=submit]')).to_be_enabled(timeout=600000)
        from packages.ai_core.content_writer import MODEL,REVISION
        status=page.request.get(BASE+'/api/v1/ai/content/writer').json()
        assert status['model']==MODEL and status['revision']==REVISION and status['loaded'],'Server is not serving the selected writer'
        report['writer']=status
        print('[QA] Local content writer ready',flush=True)
        for kind in ('caption','video_script'):
            writer.locator('[name=kind]').select_option(kind)
            writer.locator('[name=audience]').fill('Sinh viên Việt Nam')
            writer.locator('[name=instruction]').fill('Viết tự nhiên, giới thiệu hai màu xanh và trắng. Không tự thêm ưu đãi, giá hoặc trải nghiệm đã dùng.')
            writer.locator('[name=required_terms]').fill('túi vải')
            with page.expect_response(lambda response:response.url.endswith('/api/v1/ai/content/generate') and response.request.method=='POST',timeout=90000) as generated:
                writer.locator('[type=submit]').click()
            response=generated.value;assert response.status==200,('generation failed',response.status)
            generation=response.json();assert generation['model']==MODEL and generation['revision']==REVISION
            draft=page.locator('[data-generated-draft]');expect(draft).to_be_visible(timeout=90000)
            text=draft.input_value();assert len(text)>50 and '#QuangCao' in text
            assert re.search('[à-ỹÀ-ỸđĐ]',text) and not text.lower().startswith(('okay','let','first i','the user')),'Expected a Vietnamese draft, not analysis'
            assert 'túi' in text.lower() and ('xanh' in text.lower() or 'trắng' in text.lower()),'Draft lost the supplied product facts'
            if kind=='video_script':assert 'cảnh' in text.lower(),'Expected a scene-based video script'
            (folder/f'{kind}.txt').write_text(text,encoding='utf-8')
            edited='[QA AI – đã chỉnh sửa] '+text
            draft.fill(edited)
            if kind=='caption':
                page.locator('[data-assist-action=check-generated]').click()
                expect(page.locator('[data-generated-checks]')).to_contain_text('Điểm cần kiểm tra',timeout=90000)
                expect(draft).to_have_value(edited)
                report['edited_draft_brand_check']=True
            for width in (1440,390):
                page.set_viewport_size({'width':width,'height':1050})
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1'),'Content writer overflows'
                page.screenshot(path=str(folder/f'{kind}-{width}.png'),full_page=True)
            page.locator('[data-assist-action=content-draft]').click()
            dialog=page.locator('dialog[open]');expect(dialog.locator('[name=title]')).to_be_visible()
            field=dialog.locator('[name=caption]' if kind=='caption' else '[name=brief]')
            expect(field).to_have_value(edited)
            dialog.locator('[name=campaign_koc_id]').select_option(manual['kocs'][0]['id'])
            dialog.locator('[type=submit]').click();expect(dialog).not_to_be_visible(timeout=60000)
            manual=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/manual').json()
            assert any(row.get('caption' if kind=='caption' else 'brief')==edited for row in manual['content'])
            report['checks'].append({'kind':kind,'actual_local_generation':True,'vietnamese_and_product_facts_checked':True,
                'generation_seconds':generation['generation_seconds'],'edited_text_persisted':True,'not_published':True})
            print('[QA] Generated, edited and saved: '+kind,flush=True)
            writer=page.locator('[data-assist-form=generate]');expect(writer).to_be_visible(timeout=60000)
        context.close();browser.close()
    assert not report['page_errors'],report['page_errors']
    Path('data/reports/ai-marketing-product-live-qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
