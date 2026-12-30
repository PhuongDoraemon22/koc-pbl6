"""Browser/API/RPC QA against disposable PostgreSQL, with explicitly synthetic models.

Never connects to Supabase, downloads a model, or reports these fixtures as real
training quality. The real training report is a separate artifact in data/reports.
"""

import json
import socket
import tempfile
import threading
import time
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from apps.web.tests import role_page_audit as qa
from apps.backend.app.modules.studio.ai import AIAssistanceService
from packages.ai_core.portable import export_pipeline, write_bundle
from packages.ai_core.runtime import ModelStore
from packages.ai_core.vietnamese import normalize_text


class FixtureEncoder:
    model_name = "deterministic-qa-fixture-not-real-embedding"

    def status(self):
        return {"model": self.model_name, "ready": True}

    def similarities(self, query, documents):
        return [0.82 if "da" in text else 0.45 for text in documents]


def model_fixture(directory):
    rows = [(text + f" ví dụ {i}", label) for i in range(3) for label, text in (
        ('negative','Sản phẩm tệ không thích'),('neutral','Mình muốn biết thêm thông tin'),('positive','Rất tốt mình thích lắm'))]
    model = Pipeline([('tfidf',TfidfVectorizer(preprocessor=normalize_text,analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True)),
                      ('classifier',LogisticRegression(max_iter=1000))]).fit([text for text,_ in rows],[label for _,label in rows])
    metadata = {'runtime':'koc-ai-v1','task':'sentiment','run_id':'disposable-qa-' + uuid4().hex[:10],'algorithm':'tfidf_char_logistic_regression',
                'trained_at':datetime.now(UTC).isoformat(),'data_kind':'public_research_dataset','quality_tier':'pilot',
                'datasets':[{'kind':'public_research_dataset','source_url':'https://example.invalid/disposable-fixture',
                             'license_note':'Synthetic browser fixture only; never deployed or used as real training quality.'}],
                'evaluation':{},'training_environment':'synthetic_browser_test',
                'limitations':['Dữ liệu mô phỏng dành riêng cho kiểm thử giao diện. Không phải kết quả train thật.']}
    return write_bundle([export_pipeline(model,metadata)],directory/'fixture-models.zip')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0)); port=probe.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    settings=qa.Settings(public_url=base,session_secret='isolated-ai-browser-qa')
    app=qa.create_app(settings)
    auth=qa.FakeAuth(); auth.profile.update(company_id=str(uuid4()),full_name='AI browser QA')
    marketing=auth.profile.copy()
    studio=qa.FakeStudio(auth.profile)
    for row in studio.rows: row['owner_id']=auth.profile['id']
    bridge=qa.PostgresBridge(auth,studio)
    actors=bridge.send({'prepare_manual':True})
    auth.profile.update(actors['system'],company_id=None,is_active=True)
    bridge.send({'prepare_ai_dataset':auth.profile['id']})
    sources=bridge.send({'prepare_ai_runtime':auth.profile['id']})
    output=qa.ROOT/'test-results/ai-runtime-browser'; output.mkdir(parents=True,exist_ok=True)
    encoder=FixtureEncoder()
    app.state.ai=AIAssistanceService(bridge,ModelStore(output/'models'),encoder)
    fixture=model_fixture(output)
    app.state.auth,app.state.studio=auth,studio
    app.state.dashboard=qa.BrowserDashboard(); app.state.workbench=qa.FakeWorkbench(studio)
    app.state.operations=qa.OperationsService(bridge); app.state.campaign_workflows=qa.CampaignService(bridge)
    app.state.kocs=qa.KocService(bridge); app.state.ai_datasets=qa.AIDatasetService(bridge)
    app.state.members=qa.BrowserMembers(settings,auth.profile)
    provider=qa.ApifyProvider(settings,httpx.MockTransport(lambda request:httpx.Response(503)))
    app.state.koc_imports=qa.KocImportService(bridge)
    app.state.koc_scans=qa.KocScanService(bridge,provider)
    app.state.koc_discovery=qa.KocDiscoveryService(bridge,provider)
    app.state.koc_collections=qa.KocCollectionService(bridge,provider)
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True); thread.start()
    for _ in range(100):
        if server.started: break
        time.sleep(.05)
    errors=[]; checks=[]
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':1440,'height':1100},reduced_motion='reduce')
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(base+'/auth/login')
            page.locator('#email').fill(qa.PROFILE['email']); page.locator('#password').fill('Valid@123')
            page.locator('#login-form [type=submit]').click(); page.wait_for_url(base+'/app')
            page.locator('[data-view=ai-data]').evaluate('el=>el.click()')
            page.locator('[data-ai-action=models]').click()
            expect(page.locator('[data-model-import]')).to_be_visible()
            page.locator('[data-model-import] input[type=file]').set_input_files(str(fixture))
            page.locator('[data-model-import] [type=submit]').click()
            expect(page.locator('[data-model-action=activate]')).to_be_visible()
            page.locator('[data-model-pilot]').check()
            page.locator('[data-model-action=activate]').click()
            expect(page.locator('[data-model-action=activate]')).to_have_text('Tắt model')
            checks.append('Admin imports a safe model bundle and activates pilot explicitly')
            for width in (1440,390,320):
                page.set_viewport_size({'width':width,'height':1100})
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                page.screenshot(path=str(output/f'models-{width}.png'),full_page=True)
            auth.profile.update(marketing)
            page.set_viewport_size({'width':1440,'height':1100})
            page.goto(base+'/app?fixture=marketing#/kocs/discover')
            panel=page.locator('[data-ai-assistant]').first
            expect(panel).to_be_visible(); panel.locator('summary').click()
            panel.locator('[name=brief]').fill('Chăm sóc da nhạy cảm tại Việt Nam')
            panel.locator('form [type=submit]').click()
            expect(panel.locator('.ai-candidate').first).to_be_visible(timeout=20000)
            checks.append('Brief retrieval returns linked source evidence')
            panel.locator('[data-assist-action=shortlist]').first.click()
            shortlist_dialog=page.locator('dialog[open]').filter(has_text='Xác nhận thêm shortlist')
            expect(shortlist_dialog).to_be_visible()
            shortlist_dialog.locator('[name=group_type]').select_option('backup')
            shortlist_dialog.locator('[type=submit]').click()
            expect(shortlist_dialog).not_to_be_visible(timeout=20000)
            checks.append('User confirms AI candidate into shortlist through transactional bulk command')
            panel=page.locator('[data-ai-assistant]').first
            expect(panel.locator('[data-assist-result]')).to_be_empty(timeout=20000)
            expect(panel.locator('[data-assist-result]')).to_be_empty(timeout=20000)
            panel.locator('summary').click()
            panel.locator('[name=brief]').fill('Chăm sóc da nhạy cảm tại Việt Nam')
            panel.locator('form [type=submit]').click()
            expect(panel.locator('.ai-candidate').first).to_be_visible(timeout=20000)
            page.screenshot(path=str(output/'recommend-1440.png'),full_page=True)
            for width in (390,320):
                page.set_viewport_size({'width':width,'height':1100})
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                page.screenshot(path=str(output/f'recommend-{width}.png'),full_page=True)
            panel.locator('[data-assist-action=analyze]').first.click()
            expect(panel.locator('.koc-metrics')).to_be_visible(timeout=20000)
            expect(panel.locator('.ai-observed-facts')).to_contain_text('12 bình luận')
            checks.append('KOC analysis combines source metrics and sampled comment sentiment')
            page.goto(base+'/app#/content/posts')
            panel=page.locator('[data-ai-assistant]').first
            panel.locator('summary').click()
            panel.locator('[name=text]').fill('Chất lượng rất tốt, hiệu quả 100% cho da nhạy cảm')
            panel.locator('[name=required_terms]').fill('thử trên vùng nhỏ')
            panel.locator('form [type=submit]').click()
            expect(panel.locator('[data-assist-result]')).to_contain_text('Thiếu ý bắt buộc')
            expect(panel.locator('[data-assist-result]')).to_contain_text('nhãn quảng cáo')
            checks.append('Content checks detect missing disclosure, brief terms and absolute claims')
            panel.locator('[data-assist-action=brief]').click()
            expect(panel.locator('.ai-brief-output')).to_be_visible()
            checks.append('Brief assistant uses authorized campaign facts')
            panel.locator('[data-assist-action=content-draft]').click()
            content_dialog=page.locator('dialog[open]').filter(has=page.locator('[name=caption]'))
            expect(content_dialog.locator('[name=brief]')).not_to_have_value('')
            content_dialog.locator('[name=title]').fill('Bản nháp từ khung brief AI')
            content_dialog.locator('[type=submit]').click()
            expect(content_dialog).not_to_be_visible(timeout=20000)
            expect(page.locator('#workbench-body')).to_contain_text('Bản nháp từ khung brief AI', timeout=20000)
            checks.append('AI brief becomes a persisted content draft after user confirmation')
            page.goto(base+'/app#/results/reports')
            if not page.locator('[data-ai-assistant] [name=question]').count():
                page.screenshot(path=str(output/'results-loading-debug.png'),full_page=True)
            panel=page.locator('[data-ai-assistant]').first
            panel.locator('summary').click()
            panel.locator('[name=question]').fill('Chiến dịch chăm sóc da')
            panel.locator('[data-assist-form=memory] [type=submit]').click()
            expect(panel.locator('.ai-memory-source').first).to_be_visible()
            checks.append('Company memory retrieves tenant-scoped campaign sources')
            panel.locator('[data-assist-form=forecast] [type=submit]').click()
            expect(panel.locator('[data-assist-result]')).to_contain_text('ER lịch sử')
            checks.append('Forecast readiness does not fabricate an untrained PF')
            page.goto(base+f'/app#/campaign/scenarios?campaign={studio.rows[0]["id"]}')
            panel=page.locator('[data-ai-assistant]').first
            panel.locator('summary').click()
            panel.locator('[name=brief]').fill('Chăm sóc da nhạy cảm')
            panel.locator('[name=budget_million]').fill('10')
            panel.locator('form [type=submit]').click()
            expect(panel.locator('[data-assist-result]')).to_contain_text('Đội hình gợi ý')
            checks.append('Budget optimization returns a feasible team with known fees')
            panel.locator('[data-assist-action=scenario-draft]').click()
            expect(page.locator('#scenario-editor [name=cost_source]')).to_contain_text('Phí tham chiếu')
            page.locator('#scenario-editor [name=production_cost_million]').fill('0')
            page.locator('#scenario-editor [type=submit]').click()
            expect(page.locator('[data-scenario-action=select]')).to_be_enabled(timeout=20000)
            page.locator('[data-scenario-action=select]').click()
            expect(page.locator('#scenario-selection')).to_contain_text('được chọn')
            checks.append('AI team assumptions are reviewed, saved and selected as a real scenario')
            page.goto(base+'/app#/campaign/dashboard')
            expect(page.locator('[data-marketing-lifecycle]')).to_be_visible(timeout=20000)
            for width in (1440,390,320):
                page.set_viewport_size({'width':width,'height':1100})
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                page.screenshot(path=str(output/f'lifecycle-{width}.png'),full_page=True)
            page.goto(base+'/app#/collaboration/negotiation')
            expect(page.locator('[data-invitation-text]')).to_be_visible(timeout=20000)
            expect(page.locator('[data-invitation-text]')).not_to_have_value('')
            page.goto(base+'/app#/content/calendar')
            page.locator('[data-calendar-view=week]').click()
            expect(page.locator('[data-calendar-day]')).to_have_count(7)
            page.locator('[data-calendar-step="1"]').click()
            expect(page.locator('[data-calendar-day]')).to_have_count(7)
            page.screenshot(path=str(output/'calendar-week-320.png'),full_page=True)
            checks.append('Lifecycle guidance, invitation drafts and week calendar are available')
            assert not errors,errors
            browser.close()
        (output/'report.json').write_text(json.dumps({'fixture_only':True,'checks':checks,'console_errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'checks_passed':len(checks),'console_errors':len(errors),'output':str(output)},ensure_ascii=True),flush=True)
    finally:
        server.should_exit=True; thread.join(timeout=10); bridge.close()


if __name__=='__main__': main()
