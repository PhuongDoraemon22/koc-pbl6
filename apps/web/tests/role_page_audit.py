"""Visit every role menu and Marketing tab with disposable PostgreSQL fixtures."""
import html
import json
import re
import socket
import subprocess
import threading
import time
from datetime import date
from uuid import uuid4

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.ai_datasets import AIDatasetService
from apps.backend.app.modules.studio.campaigns import CampaignService
from apps.backend.app.modules.studio.koc_collections import KocCollectionService
from apps.backend.app.modules.studio.koc_imports import KocImportService
from apps.backend.app.modules.studio.koc_scans import (
    KocDiscoveryService,
    KocScanService,
)
from apps.backend.app.modules.studio.kocs import KocService
from apps.backend.app.modules.studio.operations import OperationsService
from apps.backend.app.services.apify import ApifyProvider
from apps.backend.scripts.browser_qa import BrowserDashboard
from apps.backend.scripts.campaign_workflow_qa import PostgresBridge
from apps.backend.scripts.members_qa import BrowserMembers
from apps.backend.tests.marketing_fixtures import FakeWorkbench
from apps.backend.tests.studio_fixtures import FakeStudio
from apps.backend.tests.test_auth import PROFILE, FakeAuth
from apps.web.tests.artifacts import screenshot_policy, screenshots_enabled
from apps.web.tests.layout_checks import table_layout_findings, workspace_theme_findings

LAYOUTS = [(1440, 'light'), (1024, 'forest'), (390, 'light'), (320, 'dark')]


def campaign_menus(page):
    """Open native menus and verify that every action remains reachable."""
    for summary in page.locator('.campaign-workspace details[data-workbench-menu] > summary').all():
        if not summary.is_visible():
            continue
        summary.click()
        popup = summary.locator('..').locator('.campaign-menu-content')
        expect(popup).to_be_visible()
        assert popup.evaluate('''el => {
            const r=el.getBoundingClientRect(), frame=el.closest('.clay-workspace-body').getBoundingClientRect();
            return r.left>=Math.max(0,frame.left)-1 && r.right<=Math.min(innerWidth,frame.right)+1;
        }'''), 'Campaign menu leaves the visible frame'
        target = popup.locator('a, button, select').first
        if target.count() and target.is_enabled():
            target.click(trial=True)
        summary.click()


def campaign_scroll(page):
    for offset in (600, 350):
        page.evaluate('offset => scrollTo({top:offset,behavior:"instant"})', offset)
        page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
        assert page.locator('.studio-header').evaluate('''header => {
            const r=header.getBoundingClientRect();
            return Math.abs(r.top)<=1 && [.1,.5,.9].every(fraction=>header.contains(document.elementFromPoint(r.left+r.width*fraction,2)));
        }'''), 'Campaign content leaks above the pinned toolbar'
        if page.viewport_size['width'] > 800:
            assert page.evaluate('''() => Math.abs(document.querySelector('.campaign-toolbar').getBoundingClientRect().top-document.querySelector('.studio-header').getBoundingClientRect().bottom)<=1'''), 'Campaign filters leave a gap below the header'
    page.evaluate('scrollTo({top:0,behavior:"instant"})')


class PopulatedReviewService(CampaignService):
    """Read-only layout fixtures; synthetic approval history never written to SQL."""
    def load(self, identity, campaign_id):
        flow = super().load(identity, campaign_id)
        if identity['profile']['role'] not in ('marketing_manager', 'business_admin'):
            return flow
        packet = str(uuid4())
        flow['approvals'] = [{
            'id': packet, 'packet_no': 1, 'status': 'waiting_high_approval',
            'current_level': 'high_level', 'submitted_at': '2026-10-13T08:00:00Z',
            'resolved_at': None, 'snapshot': {'campaign': dict(flow['campaign']), 'kocs': []},
        }]
        flow['sla'] = [{'packet_id': packet, 'due_at': '2026-10-15T08:00:00Z', 'reminder_count': 1}]
        flow['decisions'] = [{
            'packet_id': packet, 'decision': 'approve', 'level': 'level_1',
            'reason': 'Dữ liệu bố cục tạm, không phải quyết định phê duyệt thực tế.',
            'decided_at': '2026-10-14T08:00:00Z',
        }]
        return flow

    def manual(self, identity, campaign_id):
        flow = super().manual(identity, campaign_id)
        flow['milestones'] = [
            {'id': str(uuid4()), 'title': title, 'due_date': date.today().isoformat(), 'completed_at': None}
            for title in ('Kiểm tra hồ sơ và quyền sử dụng nội dung trước khi triển khai chiến dịch',
                          'Đối soát và tổng kết kết quả có nguồn của chiến dịch')
        ]
        return flow


class PopulatedLayoutOperations(OperationsService):
    """Read-only text fixtures for expanded lists; no writes to any database."""

    def rpc(self, identity, name, params):
        result = super().rpc(identity, name, params)
        if name == 'marketing_home':
            for index, quest in enumerate(result['quests']):
                quest.update(total=22 - index * 3, done=index)
            result['activity'] = [
                {'action': action, 'created_at': '2026-11-04T08:00:00Z'}
                for action in ('task_save', 'milestone_save', 'task_save', 'task_save', 'milestone_save', 'task_save')
            ]
        elif name == 'role_workspace':
            result['notifications'] = [
                {'id': str(uuid4()), 'title': title,
                 'body': 'Thông báo mẫu kiểm tra bố cục có nhiều dòng; chỉ hiển thị trong đợt kiểm thử giao diện.',
                 'created_at': '2026-11-04T08:00:00Z', 'is_read': False}
                for title in ('Brief chiến dịch đã sẵn sàng', 'Có công việc đang chờ xử lý', 'Nhắc lịch đối soát nội bộ')
            ]
        return result


def write_gallery(output, screens):
    roles = {
        'marketing': 'Marketing',
        'marketing_manager': 'Quản lý Marketing',
        'business_admin': 'Quản trị doanh nghiệp',
        'system_admin': 'Admin hệ thống',
    }
    tiles = ''.join(
        f'<article data-role="{row["role"]}" data-theme="{row["theme"]}" '
        f'data-width="{row["width"]}" data-view="{html.escape(row["view"], quote=True)}">'
        f'<a href="{html.escape(row["image"])}"><img loading="lazy" '
        f'src="{html.escape(row["image"])}" alt="{html.escape(roles[row["role"]] + "/" + row["view"])}">'
        f'<b>{html.escape(roles[row["role"]] + " / " + row["view"])}</b>'
        f'<small>{row["width"]} px · {row["theme"]} · {len(row["findings"])} lỗi bố cục</small></a></article>'
        for row in screens
    )
    options = ''.join(f'<option value="{key}">{label}</option>' for key, label in roles.items())
    document = '''<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rà soát giao diện theo vai trò</title>
<style>
*{box-sizing:border-box}body{font:14px/1.6 system-ui;background:#eee6f2;color:#43364f;margin:0;padding:clamp(16px,3vw,40px)}
h1{font-size:clamp(22px,3vw,32px);margin:0}p{max-width:820px}nav{display:flex;flex-wrap:wrap;gap:14px;background:#fff8ef;border-radius:20px;padding:18px;margin:24px 0}
label{display:grid;gap:5px;font-size:12px}select,input{font:inherit;background:#f4edf5;color:inherit;border:1px solid #d6c5df;border-radius:12px;padding:10px;min-height:42px;max-width:100%}
label:last-child{flex:1;min-width:200px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:22px}
article{border-radius:20px;padding:14px;background:#fff8ef;box-shadow:2px 4px 8px #70438f20}a{color:inherit;text-decoration:none}a:focus-visible{outline:3px solid #7a54ae;outline-offset:4px;border-radius:12px}
img{width:100%;height:270px;object-fit:cover;object-position:top;border-radius:12px}b,small{display:block;margin-top:10px;overflow-wrap:anywhere}[hidden]{display:none!important}
</style><h1>Rà soát giao diện theo vai trò</h1>
<p>Ảnh chụp từ trình duyệt với dữ liệu tạm, không kết nối Supabase. Bao gồm các mục menu, tab con và biểu mẫu mở được trong dữ liệu kiểm thử; không đại diện cho mọi trạng thái dữ liệu thực tế. Chọn ảnh để xem đầy đủ.</p>
<nav aria-label="Lọc ảnh kiểm tra"><label>Vai trò<select id="role"><option value="">Tất cả</option>ROLE_OPTIONS</select></label>
<label>Chiều rộng<select id="width"><option value="">Tất cả</option><option>1440</option><option>1024</option><option>390</option><option>320</option></select></label>
<label>Bảng màu<select id="theme"><option value="">Tất cả</option><option value="light">Tím pastel</option><option value="forest">Xanh kem</option><option value="dark">Xanh đêm</option></select></label>
<label>Tìm trang hoặc chức năng<input id="query" type="search" placeholder="Ví dụ: overview, calendar, form"></label></nav>
<p id="count" role="status"></p><main>TILES</main>
<script>
const controls=['role','width','theme','query'].map(id=>document.getElementById(id));
const cards=[...document.querySelectorAll('article')];
function filter(){const [role,width,theme,query]=controls.map(el=>el.value.toLowerCase());let count=0;for(const card of cards){card.hidden=!!((role&&card.dataset.role!==role)||(width&&card.dataset.width!==width)||(theme&&card.dataset.theme!==theme)||(query&&!card.textContent.toLowerCase().includes(query)));if(!card.hidden)count++;}document.getElementById('count').textContent=count+' / '+cards.length+' ảnh';}
controls.forEach(el=>el.addEventListener('input',filter));filter();
</script></html>'''
    (output / 'index.html').write_text(document.replace('ROLE_OPTIONS', options).replace('TILES', tiles), encoding='utf-8')


def main(*, layouts=None, only=None, roles=None, dialogs=True, output_dir=None, populated=False):
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    settings = Settings(public_url=base, session_secret='all-role-layout-audit')
    app = create_app(settings)
    auth = FakeAuth()
    auth.profile.update(company_id=str(uuid4()), full_name='Nguyễn Minh Anh')
    marketing = auth.profile.copy()
    studio = FakeStudio(auth.profile)
    for row in studio.rows:
        row['owner_id'] = auth.profile['id']
    bridge = PostgresBridge(auth, studio)
    actors = bridge.send({'prepare_manual': True})
    auth.profile.update(actors['system'])
    bridge.send({'prepare_ai_dataset': auth.profile['id']})
    auth.profile.update(marketing)
    app.state.auth, app.state.studio = auth, studio
    app.state.dashboard = BrowserDashboard()
    app.state.workbench = FakeWorkbench(studio)
    app.state.operations = (PopulatedLayoutOperations if populated else OperationsService)(bridge)
    app.state.campaign_workflows = (PopulatedReviewService if populated else CampaignService)(bridge)
    app.state.kocs = KocService(bridge)
    app.state.members = BrowserMembers(settings, auth.profile)
    app.state.ai_datasets = AIDatasetService(bridge)
    provider = ApifyProvider(settings, httpx.MockTransport(lambda request: httpx.Response(503, json={'error': 'External calls are disabled in layout QA'})))
    app.state.koc_imports = KocImportService(bridge)
    app.state.koc_scans = KocScanService(bridge, provider)
    app.state.koc_discovery = KocDiscoveryService(bridge, provider)
    app.state.koc_collections = KocCollectionService(bridge, provider)
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(.05)
    output = output_dir or ROOT / 'test-results/clay-audit'
    output.mkdir(parents=True, exist_ok=True)
    screens, failures, errors, requests, network, timings = [], [], [], [], [], []
    seen_dialogs = set()
    try:
        with screenshot_policy(), sync_playwright() as pw:
            browser = pw.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', lambda request: network.append(request.url) if '/api/v1/' in request.url else None)
            page.on('response', lambda response: requests.append({'status': response.status, 'url': response.url}) if response.status >= 400 and '/api/v1/' in response.url else None)
            page.goto(base + '/auth/login')
            page.locator('#email').fill(PROFILE['email'])
            page.locator('#password').fill('Valid@123')
            page.locator('#login-form [type=submit]').click()
            page.wait_for_url(base + '/app')

            def ready():
                page.wait_for_timeout(60)
                expect(page.locator('.studio-loading:visible, .loading-state:visible')).to_have_count(0, timeout=20000)
                expect(page.locator('[data-role-overview-body][aria-busy=true]')).to_have_count(0, timeout=20000)
                page.evaluate('document.fonts.ready')
                page.evaluate("async () => { await Promise.all([...document.images].map(img => {img.loading='eager';return img.decode().catch(()=>{});})); }")

            def capture(role, view, width, theme, dialog=False):
                ready()
                if not dialog:
                    page.evaluate('document.activeElement?.blur();scrollTo({top:0,behavior:"instant"})')
                    page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
                filename = re.sub(r'[^a-zA-Z0-9_-]', '-', f'{role}-{view}-{width}-{theme}') + '.png'
                findings = page.evaluate('''() => {
                  const main=document.querySelector('dialog[open]') || document.querySelector('#studio-content,#workspace-content');
                  const visible=el=>{const r=el.getBoundingClientRect();if(!r.width||!r.height||getComputedStyle(el).visibility==='hidden')return false;for(let p=el.parentElement;p;p=p.parentElement){if(p.matches('details:not([open])')&&!p.querySelector(':scope>summary')?.contains(el))return false;}return true;};
                  const issues=[];
                  for(const group of main.querySelectorAll('.campaign-group-filters')) {
                    const buttons=[...group.querySelectorAll('button')];
                    for(let i=0;i<buttons.length;i++)for(let j=i+1;j<buttons.length;j++){
                      const a=buttons[i].getBoundingClientRect(),b=buttons[j].getBoundingClientRect();
                      if(Math.min(a.right,b.right)+10>Math.max(a.left,b.left)&&Math.min(a.bottom,b.bottom)+10>Math.max(a.top,b.top))issues.push({kind:'touching-campaign-filters'});
                    }
                  }
                  if(document.documentElement.scrollWidth>innerWidth+1) issues.push({kind:'page-overflow',width:document.documentElement.scrollWidth});
                  for(const img of document.images)if(!img.complete||!img.naturalWidth)issues.push({kind:'missing-image',src:img.getAttribute('src')});
                  for(const el of main.querySelectorAll('button,.btn,h1,h2,h3,label,.dashboard-metric,.clay-stat')) {
                    if(!visible(el)||el.closest('[hidden],.sr-only'))continue;
                    const style=getComputedStyle(el);
                    if(el.scrollWidth>el.clientWidth+3 && !['auto','scroll'].includes(style.overflowX) && style.textOverflow!=='ellipsis' && style.webkitLineClamp==='none') issues.push({kind:'clipped',tag:el.tagName,cls:el.className,text:el.textContent.trim().slice(0,100),width:el.clientWidth,scroll:el.scrollWidth});
                  }
                  const popup=document.querySelector('dialog[open]');
                  if(popup){const r=popup.getBoundingClientRect();if(r.left<0||r.right>innerWidth+1)issues.push({kind:'dialog-overflow'});}
                  const retry=main.querySelector('[data-operations-retry],[data-workbench-retry],[data-ai-retry]');
                  if(retry)issues.push({kind:'load-error',text:main.textContent.slice(0,180)});
                  const controls=[...main.querySelectorAll('button,a.btn,input:not([type=hidden]),select,textarea')].filter(visible);
                  const rect=el=>{const r=el.getBoundingClientRect();let box={left:r.left,right:r.right,top:r.top,bottom:r.bottom};for(let p=el.parentElement;p&&p!==main;p=p.parentElement){const s=getComputedStyle(p),b=p.getBoundingClientRect();if(['auto','scroll','hidden','clip'].includes(s.overflowX)){box.left=Math.max(box.left,b.left);box.right=Math.min(box.right,b.right);}if(['auto','scroll','hidden','clip'].includes(s.overflowY)){box.top=Math.max(box.top,b.top);box.bottom=Math.min(box.bottom,b.bottom);}}return box;};
                  for(let i=0;i<controls.length;i++)for(let j=i+1;j<controls.length;j++){
                    const a=controls[i],b=controls[j];if(a.contains(b)||b.contains(a)||a.closest('.password-field,.clay-auth-input')?.contains(b))continue;
                    // The bookmark is deliberately overlaid on its own photo/video card.
                    if((a.dataset.inspirationOpen&&a.dataset.inspirationOpen===b.dataset.inspirationPin)||(b.dataset.inspirationOpen&&b.dataset.inspirationOpen===a.dataset.inspirationPin))continue;
                    const x=rect(a),y=rect(b);
                    if(Math.min(x.right,y.right)-Math.max(x.left,y.left)>3&&Math.min(x.bottom,y.bottom)-Math.max(x.top,y.top)>3)issues.push({kind:'overlapping-controls',a:(a.textContent||a.getAttribute('aria-label')||a.name).trim().slice(0,60),b:(b.textContent||b.getAttribute('aria-label')||b.name).trim().slice(0,60)});
                  }
                  for(const nav of main.querySelectorAll('.campaign-review-shell>.tabs')){const next=nav.nextElementSibling?.querySelector('h2');if(next&&next.getBoundingClientRect().top-nav.getBoundingClientRect().bottom<12)issues.push({kind:'tabs-heading-gap'});}
                  const gap=(name,value,min=20)=>{if(value<min-.5)issues.push({kind:'insufficient-spacing',name,pixels:Math.round(value*10)/10,minimum:min});};
                  for(const details of main.querySelectorAll('.workbench-packet>.campaign-row-actions+details')){
                    const actions=details.previousElementSibling;if(visible(actions))gap('packet actions / snapshot',details.getBoundingClientRect().top-actions.getBoundingClientRect().bottom);
                  }
                  for(const context of main.querySelectorAll('.studio-table-scroll+.workbench-context'))gap('table / campaign selector',context.getBoundingClientRect().top-context.previousElementSibling.getBoundingClientRect().bottom);
                  for(const visuals of main.querySelectorAll('.report-visuals')){
                    const [a,b]=[...visuals.children].map(el=>el.getBoundingClientRect());
                    if(getComputedStyle(visuals).display!=='grid')issues.push({kind:'missing-report-layout'});
                    gap('money chart / funnel',b.left>=a.right?b.left-a.right:b.top-a.bottom);
                  }
                  for(const form of main.querySelectorAll('[data-legal-upload]')){const next=form.nextElementSibling;if(next)gap('legal upload / table',next.getBoundingClientRect().top-form.getBoundingClientRect().bottom);}
                  for(const label of main.querySelectorAll('.operation-search')){const next=label.nextElementSibling;if(next)gap('search / table',next.getBoundingClientRect().top-label.getBoundingClientRect().bottom);}
                  for(const controls of main.querySelectorAll('.ai-sample-controls')){
                    const s=controls.querySelector('select').getBoundingClientRect(),c=controls.querySelector('[type=checkbox]').getBoundingClientRect();
                    const delta=Math.abs((s.top+s.bottom-c.top-c.bottom)/2);
                    if(delta>2)issues.push({kind:'sample-control-alignment',pixels:Math.round(delta*10)/10});
                  }
                  for(const panel of main.querySelectorAll('.home-review-fold[open] .home-two-columns > .home-section')){
                    const s=getComputedStyle(panel);
                    if(Math.min(parseFloat(s.paddingLeft),parseFloat(s.paddingRight))<16)issues.push({kind:'activity-panel-padding'});
                  }
                  const context=document.createElement('canvas').getContext('2d');
                  const luminance=color=>{
                    context.clearRect(0,0,1,1);context.fillStyle=color;context.fillRect(0,0,1,1);
                    return [...context.getImageData(0,0,1,1).data].slice(0,3).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
                  };
                  const contrast=(foreground,background)=>{const a=luminance(foreground),b=luminance(background);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);};
                  for(const panel of main.querySelectorAll('.dashboard-focus,.dashboard-attention')){
                    const background=getComputedStyle(panel).backgroundColor;
                    for(const text of panel.querySelectorAll('h2,p,.dashboard-overline')){
                      const ratio=contrast(getComputedStyle(text).color,background);
                      if(ratio<4.5)issues.push({kind:'panel-text-contrast',ratio:Math.round(ratio*100)/100,text:text.textContent.trim().slice(0,60)});
                    }
                  }
                  for(const table of main.querySelectorAll('table')){
                    if(!visible(table))continue;
                    const headers=[...table.querySelectorAll('thead tr:first-child > th')];
                    for(const header of headers){
                      const s=getComputedStyle(header);
                      if(s.backgroundColor==='rgba(0, 0, 0, 0)')continue;
                      const ratio=contrast(s.color,s.backgroundColor);
                      if(ratio<4.5)issues.push({kind:'table-header-contrast',ratio:Math.round(ratio*100)/100,text:header.textContent.trim().slice(0,60)});
                    }
                    for(const cell of table.querySelectorAll('th,td')){
                      if(!visible(cell)||!cell.textContent.trim())continue;
                      const s=getComputedStyle(cell);
                      if(Math.min(parseFloat(s.paddingLeft),parseFloat(s.paddingRight))<12)issues.push({kind:'cell-padding',text:cell.textContent.trim().slice(0,60)});
                      if(cell.scrollWidth>cell.clientWidth+3&&s.textOverflow!=='ellipsis'&&!['auto','scroll'].includes(s.overflowX))issues.push({kind:'clipped-cell',text:cell.textContent.trim().slice(0,60)});
                    }
                    if(headers.some(cell=>cell.colSpan!==1))continue;
                    for(const row of table.querySelectorAll('tbody > tr')){
                      const cells=[...row.cells];
                      if(cells.length!==headers.length||cells.some(cell=>cell.colSpan!==1||cell.rowSpan!==1))continue;
                      cells.forEach((cell,index)=>{
                        const a=cell.getBoundingClientRect(),b=headers[index].getBoundingClientRect();
                        if(Math.abs(a.left-b.left)>1||Math.abs(a.right-b.right)>1)issues.push({kind:'column-alignment',column:index+1});
                      });
                    }
                  }
                  return issues;
                }''')
                findings.extend(table_layout_findings(page))
                findings.extend(workspace_theme_findings(page))
                if view in ('overview-activity', 'overview-progress'):
                    page.locator('.home-review-fold' if view == 'overview-activity' else '.home-progress-fold').screenshot(path=str(output / filename))
                else:
                    page.screenshot(path=str(output / filename), full_page=not dialog)
                entry = {'role': role, 'view': view, 'width': width, 'theme': theme, 'image': filename if screenshots_enabled() else None, 'findings': findings}
                screens.append(entry)
                if findings:
                    failures.append(entry)
                    print(json.dumps({'finding': entry}, ensure_ascii=True), flush=True)

            groups = json.loads(subprocess.check_output(['node', '--input-type=module', '-e', "import {groups} from './apps/web/static/js/marketing/navigation.js'; process.stdout.write(JSON.stringify(groups));"], cwd=ROOT, text=True, encoding='utf-8'))
            campaign = studio.rows[2 if populated else 0]['id']
            marketing_routes = ['overview', 'campaigns', 'new-campaign', 'edit-campaign', 'notifications', 'account']
            marketing_routes += [f'{group}/{tab}' for group, definition in groups.items() for tab in definition['tabs']]
            marketing_routes += [f'campaign/dashboard?panel={panel}' for panel in ('expenses', 'targets', 'notes')]
            for role in roles or ('marketing', 'marketing_manager', 'business_admin', 'system_admin'):
                actor = marketing if role == 'marketing' else actors['system'] if role == 'system_admin' else next(row for row in bridge.actors if row['role'] == role)
                auth.profile.clear()
                auth.profile.update({**actor, 'company_id': None if role == 'system_admin' else marketing['company_id'], 'full_name': 'Nguyễn Minh Anh', 'is_active': True})
                page.goto(base + '/app')
                ready()
                views = marketing_routes if role == 'marketing' else page.locator('.workspace-nav [data-view]').evaluate_all('nodes=>nodes.map(el=>el.dataset.view)')
                if role == 'marketing_manager':
                    views += ['manual@' + tab for tab in ('content/posts', 'content/briefs', 'content/calendar', 'collaboration/dossiers', 'collaboration/negotiation', 'collaboration/contracts', 'results/performance', 'results/reviews', 'kocs/shortlist', 'kocs/decisions', 'kocs/relationships')]
                if role == 'system_admin':
                    views.append('ai-data@datasets')
                if only:
                    views = [view for view in views if f'{role}/{view}' in only or view in only]
                for view in views:
                    for width, theme in layouts or LAYOUTS:
                        page.set_viewport_size({'width': width, 'height': 1000})
                        page.evaluate('theme=>localStorage.setItem("koc-theme",theme)', theme)
                        if role == 'marketing':
                            query = '&' if '?' in view else '?'
                            current_campaign = studio.rows[0]['id'] if view == 'edit-campaign' else campaign
                            suffix = '' if view in ('overview', 'campaigns', 'new-campaign', 'notifications', 'account') else query + 'campaign=' + current_campaign
                            page.evaluate('path=>{location.hash=path;}', '#/' + view + suffix)
                        else:
                            parent, _, tab = view.partition('@')
                            page.locator(f'.workspace-nav [data-view="{parent}"]').evaluate('el=>el.click()')
                            ready()
                            if tab:
                                selector = f'[data-manual-tab="{tab}"]' if parent == 'manual' else f'[data-ai-action="{tab}"]'
                                page.locator(selector).click()
                        ready()
                        if view == 'kocs/discover':
                            expect(page.locator('button[data-koc="profile"]').first).to_be_visible()
                        page.locator(f'button[data-theme="{theme}"]').first.evaluate('el=>el.click()')
                        expect(page.locator('html')).to_have_attribute('data-theme', theme)
                        # Finish color transitions before comparing or photographing palettes.
                        page.wait_for_timeout(350)
                        if populated and view == 'ai-data':
                            expect(page.locator('[data-ai-select]:enabled').first).to_be_visible()
                            for checkbox in page.locator('[data-ai-select]:enabled').all():
                                checkbox.check()
                            page.locator('[data-ai-create] [name=name]').fill(f'Spacing QA {width} {theme}')
                            page.locator('[data-ai-create] [type=submit]').click()
                            expect(page.locator('.ai-sample')).to_have_count(25)
                            page.locator('.ai-sample [type=checkbox]').first.check()
                            page.locator('[data-ai-labels] [type=submit]').click()
                            expect(page.locator('.ai-sample [type=checkbox]').first).to_be_checked()
                            ready()
                        if populated and view == 'campaign-review':
                            expect(page.locator('.workbench-packet [data-campaign-form="question_add"]')).to_have_count(1)
                            expect(page.locator('.workbench-packet')).to_have_count(1)
                        capture(role, view, width, theme)
                        if role == 'marketing' and view == 'overview':
                            review = page.locator('.home-review-fold')
                            was_open = review.get_attribute('open') is not None
                            if not was_open:
                                review.locator(':scope > summary').click()
                            progress = page.locator('.home-progress-fold')
                            was_progress_open = progress.get_attribute('open') is not None
                            if not was_progress_open:
                                progress.locator(':scope > summary').click()
                            capture(role, 'overview-progress', width, theme)
                            if not was_progress_open:
                                progress.locator(':scope > summary').click()
                            capture(role, 'overview-activity', width, theme)
                            if not was_open:
                                review.locator(':scope > summary').click()
                        if role == 'marketing' and view.startswith('campaign/'):
                            campaign_menus(page)
                        if role == 'marketing' and view == 'campaigns':
                            for mode in ('gallery', 'list', 'board', 'timeline'):
                                page.locator('#campaign-layout').select_option(mode)
                                expect(page.locator('#campaign-results[aria-busy=true]')).to_have_count(0)
                                ready()
                                capture(role, view + '-' + mode, width, theme)
                            page.locator('#campaign-layout').select_option('shelf')
                            expect(page.locator('#campaign-results[aria-busy=true]')).to_have_count(0)
                            page.locator('.campaign-filter-details > summary').click()
                            capture(role, view + '-filters', width, theme)
                            page.locator('.campaign-filter-details > summary').click()
                            campaign_scroll(page)
                        if view == 'campaign-review':
                            for tab in ('budget', 'questions', 'packets'):
                                start, count = time.perf_counter(), len(network)
                                page.locator(f'[data-review-tab="{tab}"]').click()
                                expect(page.locator(f'[data-review-tab="{tab}"]')).to_have_attribute('aria-pressed', 'true')
                                ready()
                                timings.append({'role': role, 'tab': tab, 'width': width, 'milliseconds': round((time.perf_counter()-start)*1000), 'requests': len(network)-count})
                                assert len(network) == count, 'Review tabs must not reload unchanged workflow data'
                                capture(role, view + '-tab-' + tab, width, theme)
                        if view == 'kocs/discover' and page.locator('button[data-koc="profile"]').count():
                            page.locator('button[data-koc="profile"]').first.click()
                            expect(page.locator('#koc-profile-dialog')).to_be_visible()
                            expect(page.locator('#koc-profile-dialog [data-koc="profile-tab"]')).to_have_count(5)
                            ready()
                            capture(role, view + '-profile', width, theme, True)
                            tabs = page.locator('#koc-profile-dialog [data-koc="profile-tab"]').evaluate_all('nodes=>nodes.map(el=>el.dataset.id)')
                            for profile_tab in tabs:
                                page.locator(f'#koc-profile-dialog [data-koc="profile-tab"][data-id="{profile_tab}"]').click()
                                ready()
                                capture(role, view + '-profile-' + profile_tab, width, theme, True)
                            page.keyboard.press('Escape')
                        if view == 'koc-data' and page.locator('[data-koc-import-new]').count():
                            page.locator('[data-koc-import-new]').first.click()
                            expect(page.locator('dialog[open]')).to_be_visible()
                            capture(role, view + '-import', width, theme, True)
                            page.locator('dialog[open] [data-koc-import-close]').first.click()
                        if dialogs and width in (1440, 390):
                            candidates = page.locator('#studio-content [data-operation], #workspace-content [data-operation], #studio-content [data-campaign-form], #workspace-content [data-campaign-form]')
                            for button in candidates.all():
                                action = button.get_attribute('data-operation') or button.get_attribute('data-campaign-form')
                                key = (role, action, width, theme)
                                if key in seen_dialogs or not button.is_visible() or not button.is_enabled():
                                    continue
                                seen_dialogs.add(key)
                                button.click()
                                popup = page.locator('dialog[open]')
                                if popup.count():
                                    footer = popup.locator('.campaign-dialog-footer')
                                    if footer.count():
                                        footer.scroll_into_view_if_needed()
                                    capture(role, view + '-form-' + action, width, theme, True)
                                    page.keyboard.press('Escape')
                                    expect(popup).to_have_count(0)
                                ready()
                    print(json.dumps({'checked': role + '/' + view, 'screens': len(screens)}), flush=True)
            browser.close()
        result = {'status': 'passed' if not failures and not errors and not requests else 'findings', 'screens': screens, 'screenshots_saved': len(screens) if screenshots_enabled() else 0, 'failures': failures, 'console_errors': errors, 'api_errors': requests, 'review_tab_timings': timings, 'populated_fixtures': populated, 'external_database_changes': 0}
        (output / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        if screenshots_enabled():
            write_gallery(output, screens)
        print(json.dumps({'status': result['status'], 'screens': len(screens), 'findings': len(failures), 'console_errors': errors, 'api_errors': requests}, ensure_ascii=True), flush=True)
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        bridge.close()


if __name__ == '__main__':
    main()
