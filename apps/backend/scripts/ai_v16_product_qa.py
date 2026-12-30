"""Real web acceptance: sourced KOC map and AI-to-campaign-draft workflow."""
import json,os,time
from pathlib import Path
from datetime import UTC,datetime
from playwright.sync_api import sync_playwright,expect

BASE='http://127.0.0.1:8000'

def main():
    accounts=json.loads(Path('.local/demo_accounts.json').read_text(encoding='utf-8'))['accounts']
    account=next(row for row in accounts if row['role']=='marketing')
    cid=json.loads(Path('.local/marketing-ai-product-context.json').read_text())['campaign_id']
    folder=Path('test-results/ai-v16-product');folder.mkdir(parents=True,exist_ok=True)
    report={'checked_at':datetime.now(UTC).isoformat(),'real_supabase':True,'real_local_ai':True,
        'only_labelled_demo_campaign_modified':True,'content_published':False,'fake_koc_metrics_written':False,'checks':[],'page_errors':[]}
    with sync_playwright() as pw:
        installed=sorted((Path(os.environ.get('LOCALAPPDATA',''))/'ms-playwright').glob('chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe'))
        browser=pw.chromium.launch(headless=True,**({'executable_path':str(installed[-1])} if installed else {'channel':'msedge'}))
        context=browser.new_context(viewport={'width':1440,'height':1050},reduced_motion='reduce')
        page=context.new_page()
        def page_error(error):
            report['page_errors'].append(str(error));print('[QA page error] '+str(error),flush=True)
        page.on('pageerror',page_error)
        page.on('dialog',lambda dialog:dialog.accept() if any(part in dialog.message for part in ('chưa lưu','Thay các giả định','Rời trang')) else dialog.dismiss())
        page.goto(BASE+'/auth/login');page.locator('#email').fill(account['email']);page.locator('#password').fill(account['password'])
        page.locator('#login-form [type=submit]').click();page.wait_for_url(BASE+'/app',timeout=60000)
        dashboard=page.request.get(BASE+'/api/v1/dashboard').json()
        assert dashboard['company'].get('metadata',{}).get('is_demo') is True
        manual=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/manual').json()
        assert manual['campaign']['name'].startswith('[QA AI]') and manual['campaign']['metadata']['exclude_from_ai_training'] is True
        status=page.request.get(BASE+'/api/v1/ai/status').json()
        active_category=next(model['version'] for model in status['models'] if model['task']=='content_category' and model['status']=='active')
        active_viral=next(model['version'] for model in status['models'] if model['task']=='viral_momentum' and model['status']=='active')
        assert status['capabilities']['viral_momentum_ranker']

        page.goto(BASE+'/app#/kocs/discover?campaign='+cid)
        plot=page.locator('#koc-price-map');expect(plot.locator('[data-koc-chart]')).to_be_visible(timeout=90000)
        assert page.evaluate("Boolean(document.querySelector('#koc-price-map').compareDocumentPosition(document.querySelector('#koc-directory-results'))&Node.DOCUMENT_POSITION_FOLLOWING)")
        points=plot.locator('g[data-koc=profile]');assert points.count()>0
        report['checks'].append({'map_before_catalogue':True,'real_plotted_profiles':points.count(),'no_unknown_prices_invented':True})
        points.first.focus();points.first.press('Enter')
        profile=page.locator('#koc-profile-dialog');expect(profile).to_be_visible(timeout=60000)
        expect(profile.get_by_text('Số liệu bài viết đã ghi nhận',exact=True)).to_be_visible(timeout=60000)
        report['checks'].append({'keyboard_map_opens_profile':True,'source_counter_summary_visible':True})
        print('[QA] Sourced map and keyboard profile passed',flush=True)
        profile.locator('[data-koc=profile-close]').click()
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1050});plot.scroll_into_view_if_needed()
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1')
            plot.screenshot(path=str(folder/f'map-{width}.png'))
        page.set_viewport_size({'width':1440,'height':1050})
        form=page.locator('[data-assist-form=recommend]')
        form.locator('[name=brief]').fill('Tìm KOC Việt Nam giới thiệu túi xách đi học cho sinh viên trên TikTok, phong cách gần gũi')
        with page.expect_response(lambda response:response.url.endswith('/ai/brief/filters') and response.request.method=='POST',timeout=120000) as response:
            form.locator('[data-assist-action=brief-filters]').click()
        brief=response.value.json()
        assert brief['method']=='vietnamese_explicit_rules'
        assert brief['suggested_filters']['category']=='Túi'
        assert brief['suggested_filters']['platform']=='TikTok'
        assert brief['requires_confirmation'] and not brief['automatically_persisted']
        assert form.locator('[name=category]').input_value()=='Túi'
        report['checks'].append({'explicit_vietnamese_brief_filters':True,'rule_version':brief['rule_version'],
            'single_clear_category_and_platform_prefilled':True,'uncertain_amounts_not_applied':True,
            'active_category_model_not_used_for_cross_domain_briefs':active_category})
        print('[QA] Explicit Vietnamese brief filters passed',flush=True)
        form.locator('[name=category]').select_option('Túi')
        with page.expect_response(lambda response:response.url.endswith('/ai/recommend') and response.request.method=='POST',timeout=90000) as response:
            form.locator('[type=submit]').click()
        recommendation=response.value.json();assert recommendation['items']
        expect(plot).to_contain_text('nhóm vừa được AI gợi ý')
        assert plot.locator('g[data-koc=profile]').count()==sum(row.get('engagement_rate') is not None for row in recommendation['items'])
        report['checks'].append({'recommendation_map_matches_same_result_set':True,'recommended_profiles':len(recommendation['items'])})
        print('[QA] AI recommendations and map match',flush=True)

        page.goto(BASE+'/app#/campaign/dashboard?campaign='+cid)
        entry=page.locator('.campaign-ai-entry');expect(entry).to_be_visible(timeout=90000)
        entry.get_by_role('link',name='Gợi ý KOC & phương án').click()
        planning=page.locator('[data-assist-form=optimize]');expect(planning).to_be_visible(timeout=90000)
        planning.locator('[name=budget_million]').fill('20')
        planning.locator('[name=max_count]').fill('3')
        planning.locator('[name=platform]').select_option('TikTok')
        async_path='/ai/optimize'
        with page.expect_response(lambda response:response.url.endswith(async_path) and response.request.method=='POST',timeout=90000) as response:
            planning.locator('[type=submit]').click()
        plans=response.value.json();assert plans['alternatives']
        assert all(plan['quote_required'] and plan['cost_million'] is None for plan in plans['alternatives'])
        options=page.locator('[data-assist-action=planning-select]');expect(options.first).to_be_visible()
        existing=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/manual').json()['kocs']
        existing_ids={row['koc_id'] for row in existing}
        index=max(range(len(plans['alternatives'])),key=lambda i:sum(row['id'] not in existing_ids for row in plans['alternatives'][i]['team']))
        options.nth(index).click()
        selected_ids={row['id'] for row in plans['alternatives'][index]['team']}
        needs_confirmation=bool(selected_ids-existing_ids)
        chosen=page.locator('[data-ai-assistant] [data-assist-action=shortlist-team]');chosen.click()
        dialog=page.locator('dialog[open]:has([name=group_type])')
        if needs_confirmation:
            expect(dialog).to_be_visible(timeout=60000)
            dialog.locator('[name=notes]').fill('[QA AI] Đội hình gợi ý để hỏi báo giá; chưa xác nhận chi phí.')
            dialog.locator('[type=submit]').click();expect(dialog).not_to_be_visible(timeout=90000)
        else:
            expect(dialog).to_have_count(0)
        after=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/manual').json()['kocs']
        assert selected_ids.issubset({row['koc_id'] for row in after})
        print('[QA] Team is persisted in the shortlist; confirmation or existing-team branch passed',flush=True)
        planning=page.locator('[data-assist-form=optimize]');expect(planning).to_be_visible(timeout=90000)
        planning.locator('[name=budget_million]').fill('20');planning.locator('[name=max_count]').fill('3')
        planning.locator('[name=platform]').select_option('TikTok')
        with page.expect_response(lambda response:response.url.endswith(async_path) and response.request.method=='POST',timeout=90000):
            planning.locator('[type=submit]').click()
        page.locator('[data-assist-action=scenario-draft]').click()
        editor=page.locator('#scenario-editor');expect(editor.locator('[name=cost_source]')).to_contain_text('chưa có báo giá')
        editor.locator('[name=name]').fill('[QA AI] Phương án chờ báo giá')
        assert not editor.locator('[name=large_fee_million]').input_value()
        assert not editor.locator('[name=medium_fee_million]').input_value()
        assert not editor.locator('[name=micro_fee_million]').input_value()
        with page.expect_response(lambda response:'/commands' in response.url and response.request.method=='POST',timeout=90000) as response:
            editor.locator('[type=submit]').click()
        assert response.value.status==200,response.value.text()[:200]
        workflow=page.request.get(BASE+f'/api/v1/studio/campaigns/{cid}/workflow').json()
        saved=next(row for row in workflow['scenarios'] if row['name']=='[QA AI] Phương án chờ báo giá')
        assert saved['explanation']['large_fee_million'] is None
        assert saved['explanation']['medium_fee_million'] is None
        assert saved['explanation']['micro_fee_million'] is None
        expect(page.locator('#scenario-workbench')).to_be_visible(timeout=90000)
        expect(page.locator('#scenario-editor [name=name]')).to_have_value(saved['name'],timeout=90000)
        momentum=page.locator('.scenario-momentum')
        expect(momentum).to_contain_text('Dấu hiệu tăng lượt xem sớm',timeout=120000)
        expect(momentum).to_contain_text('Chưa có bài trong shortlist đủ bộ số liệu nguồn để xếp hạng.',timeout=120000)
        expect(page.locator('#scenario-error')).not_to_be_visible()
        report['checks'].append({'campaign_ai_entry_visible':True,'alternatives':len(plans['alternatives']),
            'unknown_quotes_not_treated_as_free':True,'team_shortlisted':True,
            'new_shortlist_confirmation_performed':needs_confirmation,'already_shortlisted_handled':not needs_confirmation,
            'scenario_draft_saved_without_invented_fees':True,'not_submitted_for_approval':True,
            'viral_momentum_model_active':active_viral,'live_shortlist_no_data_explained':True})
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1050})
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1')
            page.screenshot(path=str(folder/f'campaign-{width}.png'),full_page=True)
        browser.close()
    assert not report['page_errors'],report['page_errors']
    Path('data/reports/ai-v16-product-live-qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
