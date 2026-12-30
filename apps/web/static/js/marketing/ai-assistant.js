import { api, escape as e, icons, toast } from '../ui.js';
import { money, number, safeLink } from './components.js';
import { avatar, metricPanel } from './koc-views.js';
import { planningStates } from './campaign-insights.js';
import {writerForm,writerOutput} from './content-writer.js';

const formField = (label, name, value = '', extra = '') => `<label>${label}<input class="inp" name="${name}" value="${e(value)}" ${extra}></label>`;
const similarity = value => new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 }).format(value);
const source = row => `<blockquote>${e(row.text || '')}${safeLink(row.source_url, 'Xem bài gốc')}</blockquote>`;
const sentimentNames = { negative: 'Tiêu cực', neutral: 'Trung tính', positive: 'Tích cực' };
const decisionFields = { name:'KOC',from_party:'Bên báo giá',amount_million:'Báo giá (triệu đồng)',deliverables:'Yêu cầu',deadline:'Thời hạn',note:'Ghi chú',quoted_fee_million:'Giá KOC đưa (triệu đồng)',offered_fee_million:'Giá đề xuất (triệu đồng)',final_fee_million:'Giá chốt (triệu đồng)',negotiation_status:'Trạng thái thương lượng',packet_no:'Số hồ sơ',status:'Trạng thái',total_budget_million:'Ngân sách (triệu đồng)',scenario_name:'Kịch bản',estimated_cost_million:'Dự toán (triệu đồng)',snapshot_koc_count:'Số KOC trong hồ sơ',submitted_at:'Gửi lúc',decision:'Quyết định',reason:'Lý do',question:'Câu hỏi',answer:'Trả lời',content:'Điều kiện',title:'Cảnh báo',level:'Mức độ',evidence:'Bằng chứng' };
const decisionKinds = {negotiation_offer:'Vòng thương lượng',campaign_koc:'Hợp tác KOC',approval_packet:'Hồ sơ phê duyệt',approval_decision:'Quyết định đã lưu',approval_question:'Câu hỏi hồ sơ',approval_condition:'Điều kiện',current_risk:'Rủi ro hiện tại'};
const platformField = () => `<label>Nền tảng<select class="inp" name="platform"><option value="">Tất cả nền tảng</option>${['TikTok', 'YouTube', 'Facebook', 'Instagram'].map(name => `<option>${name}</option>`).join('')}</select></label>`;
const profileAudienceRows = profile => {
  const audience = profile?.audience;
  if (!audience || typeof audience !== 'object' || Array.isArray(audience)) return [];
  const rows = [];
  for (const [dimension, values] of Object.entries(audience)) {
    const entries = values && typeof values === 'object' && !Array.isArray(values)
      ? Object.entries(values).map(([label, value]) => [`${dimension}: ${label}`, value])
      : [[dimension, values]];
    for (const [label, raw] of entries) {
      const value = typeof raw === 'number' || (typeof raw === 'string' && raw.trim()) ? Number(raw) : NaN;
      if (Number.isFinite(value) && value >= 0 && value <= 100) rows.push([label, value]);
    }
  }
  return rows.slice(0, 12);
};

export class AIAssistant {
  constructor(main, bridge = {}) {
    this.main = main;
    this.bridge = bridge;
    this.results = new WeakMap();
    this.dialog = document.createElement('dialog');
    this.dialog.className = 'workbench-dialog operation-dialog';
    document.body.append(this.dialog);
    this.dialog.addEventListener('cancel', event => { event.preventDefault(); this.canLeave(); });
    this.dialog.addEventListener('click', event => { if (event.target.closest('[data-ai-close]')) this.canLeave(); });
    this.dialog.addEventListener('submit', event => { event.preventDefault(); this.saveShortlist(); });
    window.addEventListener('beforeunload', event => {
      if (this.saving || this.dialogDirty() || this.draftSection?.isConnected) { event.preventDefault(); event.returnValue = ''; }
    });
    this.sequence = 0;
    main.addEventListener('submit', event => {
      const form = event.target.closest('[data-assist-form]');
      if (!form) return;
      event.preventDefault();
      this.submit(form);
    });
    main.addEventListener('click', event => {
      const button = event.target.closest('[data-assist-action]');
      if (button) this.action(button);
    });
    main.addEventListener('input', event => this.syncShotlist(event));
  }
  syncShotlist(event) {
    const section = event.target.closest('[data-ai-assistant]');
    const draft = section?.querySelector('[data-generated-draft]');
    if (!section || !draft) return;
    const headingPattern = /^\s*Cảnh\s+(\d+)\s*(?:[—–:-])[^\n]*/gim;
    const headings = [...draft.value.matchAll(headingPattern)];
    if (event.target.matches('[data-shotlist-scene]')) {
      const index = headings.findIndex(row => row[1] === event.target.dataset.shotlistScene);
      if (index < 0) return;
      const start = headings[index].index;
      const end = headings[index + 1]?.index ?? draft.value.length;
      const replacement = event.target.value.trimEnd() + '\n\n';
      draft.value = draft.value.slice(0, start) + replacement + draft.value.slice(end);
    } else if (event.target === draft) {
      section.querySelectorAll('[data-shotlist-scene]').forEach(editor => {
        const index = headings.findIndex(row => row[1] === editor.dataset.shotlistScene);
        if (index < 0) return;
        const start = headings[index].index;
        const end = headings[index + 1]?.index ?? draft.value.length;
        editor.value = draft.value.slice(start, end).trim();
      });
    } else return;
    const proposal = this.results.get(section);
    if (proposal) proposal.text = draft.value;
  }
  dialogDirty() {
    return this.dialog.open && this.dialogBaseline !== JSON.stringify([...new FormData(this.dialog.querySelector('form'))]);
  }
  canLeave() {
    if(this.main.querySelector('[data-ai-assistant][aria-busy="true"]')){toast('AI đang xử lý. Bạn chờ kết quả một chút nhé.');return false;}
    if (this.saving || (this.dialogDirty() && !confirm('Bỏ thay đổi danh sách KOC chưa lưu?'))) return false;
    if(this.draftSection?.isConnected&&!confirm('Bản nháp AI chưa được đưa vào nội dung. Rời trang và bỏ bản nháp?'))return false;
    this.draftSection=null;
    this.dialog.close();
    return true;
  }
  async openShortlist(section, rows) {
    const campaignId = section.dataset.aiCampaign;
    if (!campaignId) { toast('Chọn chiến dịch trước khi thêm KOC vào danh sách.'); return; }
    if (!this.canLeave()) return;
    if(this.bridge.beforeChange&&!this.bridge.beforeChange())return;
    const data = await api(`/api/v1/studio/campaigns/${encodeURIComponent(campaignId)}/manual`);
    const context = this.bridge.context?.();
    if (context?.campaign?.id !== campaignId || context.profile?.id !== data.campaign.owner_id || context.profile?.role !== 'marketing' || !planningStates.includes(data.campaign.status)) {
      throw new Error('Chỉ người phụ trách Marketing mới có thể sửa danh sách KOC trong giai đoạn lập kế hoạch.');
    }
    const existing = new Set(data.kocs.map(row => row.koc_id));
    const additions = rows.filter(row => !existing.has(row.id));
    if (!additions.length) { toast('Các KOC này đã có trong danh sách.'); return; }
    this.shortlistDraft = { campaignId, version: data.campaign.updated_at, rows: additions };
    this.pendingShortlist = null;
    this.dialog.innerHTML = `<div class="dialog-title"><h2>Thêm ${additions.length} KOC vào danh sách</h2><button class="icon-btn" type="button" data-ai-close aria-label="Đóng"><i data-lucide="x"></i></button></div><p>${additions.map(row => e(row.display_name)).join(' · ')}</p>${rows.length !== additions.length ? '<p>Các KOC đã có trong danh sách được giữ nguyên nhóm và ghi chú.</p>' : ''}<form class="workbench-form"><label>Nhóm KOC<select class="inp" name="group_type"><option value="backup">Dự phòng</option><option value="main">Nhóm chính</option><option value="risky">Cần theo dõi</option></select></label><label>Ghi chú / lý do chọn<textarea class="inp" name="notes" maxlength="3000" rows="3">Gợi ý từ đối chiếu nội dung AI; cần xác minh báo giá và điều kiện hợp tác.</textarea></label><p class="studio-muted">Phí tham chiếu chưa phải giá đã chốt. Sau bước này, tiếp tục đàm phán và gửi duyệt theo quy trình.</p><p class="form-error" role="alert" hidden></p><div class="campaign-row-actions"><button class="btn" type="submit">Xác nhận thêm KOC</button><button class="btn o" type="button" data-ai-close>Hủy</button></div></form>`;
    this.dialogBaseline = JSON.stringify([...new FormData(this.dialog.querySelector('form'))]);
    this.dialog.showModal();
    icons();
  }
  async saveShortlist() {
    if (this.saving) return;
    const form = this.dialog.querySelector('form');
    if (!form.reportValidity()) return;
    const draft = this.shortlistDraft;
    const payload = { ids: draft.rows.map(row => row.id), ...Object.fromEntries(new FormData(form)) };
    const key = JSON.stringify(payload);
    if (this.pendingShortlist?.key !== key) this.pendingShortlist = { key, id: crypto.randomUUID() };
    this.saving = true;
    form.inert = true;
    const error = form.querySelector('.form-error');
    error.hidden = true;
    try {
      await api('/api/v1/studio/kocs/commands', { method: 'POST', data: { action: 'shortlist_bulk', request_id: this.pendingShortlist.id, campaign_id: draft.campaignId, expected_updated_at: draft.version, payload } });
      await this.bridge.changed?.();
      this.dialog.close();
      toast(`Đã thêm ${draft.rows.length} KOC. Tiếp tục chốt phí trong Đàm phán.`);
    } catch (failure) {
      error.textContent = failure.message;
      error.hidden = false;
    } finally { this.saving = false; form.inert = false; }
  }
  mount(target, { mode, campaign = null, category = '' }) {
    if (!target || target.querySelector('[data-ai-assistant]')) return;
    const titles = { discover: 'AI gợi ý KOC', planning: 'AI gợi ý đội hình trong ngân sách', content: 'AI viết nội dung & kịch bản', results: 'Trợ lý AI cho kết quả chiến dịch', negotiation: 'AI hỗ trợ thương lượng', approval: 'AI hỗ trợ duyệt hồ sơ' };
    const intro = { discover: 'Mô tả sản phẩm, tệp khách hàng và phong cách bạn cần. AI đối chiếu với các bài viết có nguồn trong kho KOC.', planning: 'Chọn ngân sách thuê KOC và số người cần hợp tác. Phương án chỉ dùng hồ sơ có phí được ghi nhận.', content: 'Đối chiếu bản nháp với brief và các quy tắc thương hiệu trước khi gửi duyệt.', results: 'Tìm lại brief và số liệu đã đo từ các chiến dịch mà tài khoản của bạn được phép xem.' };
    const brief = campaign?.brief || campaign?.objective || '';
    if (mode !== 'discover') category = category || campaign?.metadata?.planning?.industry || '';
    let form;
    if (['negotiation','approval'].includes(mode)) {
      const description=mode==='negotiation'?'Tổng hợp từng vòng báo giá, giá chốt và điều kiện đã lưu.':'Đọc snapshot hồ sơ, câu hỏi, điều kiện và rủi ro hiện tại; người có thẩm quyền quyết định.';
      target.insertAdjacentHTML('afterbegin', `<section class="card ai-assistant" data-ai-assistant data-ai-campaign="${e(campaign?.id || '')}"><details><summary><span class="ai-assistant-symbol"><i data-lucide="sparkles"></i></span><span><b>${titles[mode]}</b><small>${description}</small></span><i data-lucide="chevron-down"></i></summary><div class="ai-assistant-body"><form data-assist-form="decision" data-decision-section="${mode}"><button class="btn o s" type="submit">Tạo bản tóm tắt có nguồn</button></form><p class="form-error" role="alert" data-assist-error hidden></p><div data-assist-result aria-live="polite"></div></div></details></section>`);
      target.querySelector('[data-ai-assistant] > details').open=true;
      icons();return;
    }
    if (mode === 'results') form = `<form data-assist-form="memory">${formField('Bạn muốn tìm lại điều gì?', 'question', '', 'required minlength="5" maxlength="1000" placeholder="Ví dụ: Chiến dịch mỹ phẩm dành cho da nhạy cảm"')}<button class="btn s" type="submit"><i data-lucide="search"></i>Tra cứu</button></form>`;
    else if (mode === 'content') form = `<form data-assist-form="content"><label>Bản nháp nội dung<textarea class="inp" name="text" rows="5" required minlength="5" maxlength="12000" placeholder="Dán caption hoặc kịch bản cần kiểm tra..."></textarea></label>${formField('Hashtag, mention, CTA hoặc ý bắt buộc (phân cách bằng dấu phẩy)', 'required_terms', '', 'maxlength="2000" placeholder="#QuangCao, @thuonghieu, mua ngay"')}<div class="campaign-row-actions"><button class="btn s" type="submit"><i data-lucide="scan-text"></i>Phân tích bản nháp</button>${campaign ? '<button class="btn o s" type="button" data-assist-action="brief"><i data-lucide="file-pen-line"></i>Gợi ý khung brief</button>' : ''}</div></form>`;
    else form = `<form data-assist-form="${mode === 'planning' ? 'optimize' : 'recommend'}"><label>Bạn đang tìm KOC như thế nào?<textarea class="inp" name="brief" rows="3" minlength="5" maxlength="6000" required placeholder="Nêu sản phẩm, khách hàng bạn muốn tiếp cận và phong cách nội dung mong muốn…">${e(brief)}</textarea><small>Viết tự nhiên, ví dụ: KOC Việt Nam chia sẻ trải nghiệm chăm sóc da nhạy cảm, giọng gần gũi.</small></label><div class="ai-assist-fields">${formField('Ngành hàng (có thể để trống)', 'category', category, 'maxlength="100"')}${platformField()}${mode === 'planning' ? `${formField('Ngân sách thuê KOC (triệu đồng)', 'budget_million', campaign?.total_budget_million || '', 'type="number" min="0.01" max="100000000" step="0.01" required')}${formField('Số KOC tối đa', 'max_count', 5, 'type="number" min="1" max="20" required')}${formField('Tỷ trọng phí tối đa mỗi KOC (%)', 'max_fee_share', 40, 'type="number" min="1" max="100" required')}` : ''}</div><div class="ai-assist-actions"><button class="btn o s" type="button" data-assist-action="brief-filters">Gợi ý bộ lọc từ mô tả</button><button class="btn s" type="submit"><i data-lucide="sparkles"></i>${mode === 'planning' ? 'Lập phương án gợi ý' : 'Tìm KOC phù hợp'}</button></div></form>`;
    if (mode === 'results' && campaign) form += '<form class="ai-forecast-form" data-assist-form="forecast"><div><b>Tham chiếu hiệu quả KOC</b><p class="studio-muted">Xem tỷ lệ tương tác từ bài viết đã ghi nhận của KOC trong danh sách. Số dự kiến của chiến dịch chỉ hiển thị khi có kết quả thực tế tương tự để đối chiếu.</p></div><button class="btn o s" type="submit"><i data-lucide="chart-no-axes-combined"></i>Xem số liệu tương tác</button></form>';
    if (mode === 'results' && campaign) form += '<form class="ai-forecast-form" data-assist-form="report"><div><b>Tóm tắt kết quả có nguồn</b><p class="studio-muted">Tổng hợp từng bản đo và đối chiếu kịch bản đã duyệt khi cùng kỳ.</p></div><button class="btn o s" type="submit"><i data-lucide="file-text"></i>Tạo bản tóm tắt</button></form>';
    target.insertAdjacentHTML('afterbegin', `<section class="card ai-assistant" data-ai-assistant data-ai-campaign="${e(campaign?.id || '')}"><details><summary><span class="ai-assistant-symbol"><i data-lucide="sparkles"></i></span><span><b>${titles[mode]}</b><small>${intro[mode]}</small></span><i data-lucide="chevron-down"></i></summary><div class="ai-assistant-body">${form}<p class="form-error" role="alert" data-assist-error hidden></p><div data-assist-result aria-live="polite"></div></div></details></section>`);
    const panel=target.querySelector('[data-ai-assistant]');
    panel.dataset.aiMode=mode;
    panel.querySelector(':scope > details').open=true;
    if(mode==='discover'){
      panel.querySelector('summary b').textContent='AI gợi ý KOC';
      panel.querySelector('[type=submit]').innerHTML='<i data-lucide="sparkles"></i>Gợi ý KOC phù hợp';
      const fields=panel.querySelector('.ai-assist-fields');
      fields.insertAdjacentHTML('beforeend',formField('Phí tối đa mỗi KOC (triệu, không bắt buộc)','max_fee_million','','type="number" min="0" max="100000000" step="0.01" placeholder="Chưa giới hạn"'));
      const input=fields.querySelector('[name=category]'),select=document.createElement('select');select.className='inp';select.name='category';
      const categories=[...new Set([input.value,...[...this.main.querySelectorAll('#koc-search-form input[name=categories]')].map(el=>el.value)].filter(Boolean))];
      select.innerHTML='<option value="">Tất cả ngành hàng</option>'+categories.map(value=>`<option value="${e(value)}" ${value===input.value?'selected':''}>${e(value)}</option>`).join('');input.replaceWith(select);
      fields.insertAdjacentHTML('afterend', '<label class="koc-recent-filter"><input type="checkbox" name="recent_only">Chỉ gợi ý KOC có ít nhất 10 bài đủ số liệu tương tác trong 90 ngày</label>');
      const searchForm = panel.querySelector('[data-assist-form=recommend]');
      searchForm.addEventListener('change', event => {
        delete event.target.dataset.fromBrief;
      });
      searchForm.elements.brief.addEventListener('input', () => {
        for (const field of searchForm.querySelectorAll('[data-from-brief]')) {
          field.value = '';
          delete field.dataset.fromBrief;
        }
      });
      if(campaign?.brand_id)panel.querySelector('[data-assist-form=recommend] [type=submit]').insertAdjacentHTML('afterend','<button class="btn o s" type="button" data-assist-action="brand-recommend"><i data-lucide="heart-handshake"></i>Gợi ý theo lịch sử thương hiệu</button>');
    }
    if(mode==='planning'){
      panel.querySelector('summary b').textContent='AI gợi ý KOC & phương án chiến dịch';
      panel.querySelector('summary small').textContent='So sánh đội hình phù hợp brief. Chưa có báo giá vẫn có thể thêm KOC vào danh sách để hỏi giá.';
      panel.querySelector('[type=submit]').innerHTML='<i data-lucide="sparkles"></i>Gợi ý phương án';
      const platform=campaign?.metadata?.planning?.platform;
      if(platform)panel.querySelector('[name=platform]').value=platform;
    }
    if(mode==='content'){
      panel.querySelector('summary b').textContent='AI viết nội dung & kịch bản';
      panel.querySelector('summary small').textContent='Tạo caption hoặc kịch bản video theo brief, chỉnh sửa rồi đưa vào bản nháp nội dung.';
      const check=panel.querySelector('[data-assist-form=content]');
      const checkArea=document.createElement('details');checkArea.className='ai-content-check';
      checkArea.innerHTML='<summary>Kiểm tra bản nháp có sẵn / gợi ý khung brief</summary>';
      check.replaceWith(checkArea);checkArea.append(check);
      const kocOptions=this.bridge.context?.()?.kocOptions||[];
      panel.querySelector('.ai-assistant-body').insertAdjacentHTML('afterbegin',writerForm(campaign,kocOptions));
      this.writerAvailability(panel);
    }
    icons();
  }
  async writerAvailability(section){
    const button=section.querySelector('[data-assist-form=generate] [type=submit]');if(!button)return;
    let status=section.querySelector('[data-writer-status]');
    if(!status){status=document.createElement('p');status.dataset.writerStatus='';status.className='studio-muted';status.setAttribute('role','status');button.before(status);}
    let retry=section.querySelector('[data-writer-retry]');
    if(!retry){retry=document.createElement('button');retry.type='button';retry.className='btn o s';retry.dataset.assistAction='writer-refresh';retry.dataset.writerRetry='';retry.textContent='Kiểm tra lại';status.after(retry);}
    retry.hidden=true;
    button.disabled=true;
    for(let attempt=0;attempt<20&&section.isConnected;attempt++){
      try{
        const result=await api('/api/v1/ai/content/writer');if(!section.isConnected)return;
        if(result.loaded){status.textContent='AI đã sẵn sàng viết theo brief của bạn.';button.disabled=false;retry.hidden=true;return;}
        if(['error','unavailable'].includes(result.state)){status.textContent='Trợ lý viết nội dung chưa sẵn sàng. Bạn có thể kiểm tra bản nháp có sẵn bên dưới.';return;}
        status.textContent='Đang chuẩn bị công cụ viết nội dung...';
      }catch(error){status.textContent=error.message;return;}
      await new Promise(resolve=>setTimeout(resolve,1000));
    }
    if(section.isConnected){status.textContent='Công cụ đang chuẩn bị lâu hơn dự kiến. Bạn có thể tiếp tục phần khác rồi kiểm tra lại sau.';retry.hidden=false;}
  }
  async run(section, operation, output=null) {
    if (section.getAttribute('aria-busy') === 'true') return;
    section.setAttribute('aria-busy', 'true');
    const error = section.querySelector('[data-assist-error]'), target = output||section.querySelector('[data-assist-result]');
    error.hidden = true;
    const previous=[...target.childNodes],buttons=[...section.querySelectorAll('button')].map(button=>[button,button.disabled]);
    target.innerHTML = '<p class="studio-loading" role="status">'+(section.dataset.aiMode==='content'?'AI đang xử lý bản nháp, bạn chờ một chút nhé...':'AI đang tìm và đối chiếu nội dung KOC...')+'</p>';
    buttons.forEach(([button]) => button.disabled = true);
    try {
      const html = await operation();
      if (section.isConnected) { target.innerHTML = html; icons(); }
    } catch (failure) {
      if (section.isConnected) { target.replaceChildren(...previous); error.textContent = failure.message; error.hidden = false; }
    } finally {
      section.setAttribute('aria-busy', 'false');
      buttons.forEach(([button,disabled]) => button.disabled = disabled);
    }
  }
  mountProfile(target, { profile, campaign = null, context = null }) {
    if (!target) return;
    const audience = profileAudienceRows(profile);
    const audiencePanel = audience.length
      ? `<details class="ai-observed-facts ai-profile-audience"><summary>Khán giả theo dữ liệu đã lưu trong hồ sơ</summary><ul>${audience.map(([label, value]) => `<li>${e(label)}: <b>${number(value)}%</b></li>`).join('')}</ul><p class="studio-muted">Đây là tỷ lệ được lưu trong hồ sơ KOC, không phải suy luận từ bài đăng.</p></details>`
      : '<p class="studio-muted ai-profile-audience">Hồ sơ chưa có tỷ lệ khán giả từ nguồn. Cần số liệu do nhà sáng tạo cung cấp hoặc nguồn phân tích được phép dùng, kèm thời điểm ghi nhận; AI không suy đoán từ caption hay follower.</p>';
    target.insertAdjacentHTML('beforeend', `<section class="card ai-assistant" data-ai-assistant data-ai-campaign="${e(campaign?.id || '')}" data-ai-koc="${e(profile.id)}"><details><summary><span class="ai-assistant-symbol"><i data-lucide="sparkles"></i></span><span><b>Phân tích KOC bằng AI</b><small>Đối chiếu nội dung, cảm xúc bình luận và các chỉ số có đủ nguồn.</small></span><i data-lucide="chevron-down"></i></summary><div class="ai-assistant-body">${audiencePanel}<form data-assist-form="analyze"><label>Brief hoặc mục tiêu so sánh<textarea class="inp" name="brief" rows="3" minlength="5" maxlength="6000" required>${e(context?.brief || campaign?.brief || campaign?.objective || '')}</textarea></label>${formField('Ngành mục tiêu', 'category', context?.category || campaign?.metadata?.planning?.industry || (profile.categories?.length === 1 ? profile.categories[0] : ''), 'maxlength="100" placeholder="Nhập ngành cần đối chiếu"')}<button class="btn s" type="submit"><i data-lucide="sparkles"></i>Phân tích hồ sơ này</button></form><p class="form-error" role="alert" data-assist-error hidden></p><div data-assist-result aria-live="polite"></div></div></details></section>`);
    icons();
  }
  analysis(result) {
    const intent = result.purchase_signals;
    const risks = result.content_risks;
    const coverage = result.data_coverage || {};
    const missingScores = Object.entries(result.score_reasons || {})
      .filter(([, reason]) => reason)
      .map(([key, reason]) => `<li><b>${e(({af:'Khả năng khuếch đại (AF)',pp:'Độ phù hợp chủ đề (PP)',ces:'Chất lượng nội dung (CES)',pf:'Hiệu quả ước tính (PF)',fit:'Mức phù hợp chiến dịch (Fit)'})[key] || key)}:</b> ${e(reason)}</li>`)
      .join('');
    const coveragePanel = `<details class="ai-observed-facts"><summary>Phạm vi dữ liệu đã đối chiếu</summary><ul><li>${number(coverage.posts_with_source)} / ${number(coverage.posts_observed)} bài có nguồn</li><li>${number(coverage.er_sample_count)} bài đủ số tương tác công khai · ${number(coverage.af_sample_count)} bài đủ dữ liệu AF</li><li>${number(coverage.comments_with_text)} bình luận có nội dung${coverage.comments_with_source ? ` · ${number(coverage.comments_with_source)} có URL nguồn` : ''}</li><li>Mốc dữ liệu: ${e(coverage.as_of || result.as_of || 'Chưa rõ')}${coverage.history_fallback ? ' · mẫu lịch sử do chưa đủ bài mới' : ''}</li></ul></details>`;
    const missingScorePanel = missingScores
      ? `<details class="ai-observed-facts"><summary>Vì sao một số điểm chưa có</summary><ul>${missingScores}</ul></details>`
      : '';
    const intentPanel = intent ? `<details class="ai-observed-facts"><summary>Dấu hiệu mua sắm trong ${number(intent.sample_count)} bình luận</summary><p>${Object.entries(intent.counts).map(([label, count]) => `${e(intent.label_names[label] || label)}: ${number(count)}`).join(' · ') || 'Chưa có bình luận để đối chiếu.'}</p><p class="studio-muted">Dấu hiệu ngôn ngữ trong mẫu bình luận chưa xác nhận giao dịch và không phải tỷ lệ chuyển đổi.</p>${intent.examples.map(row => `<p><b>${e(intent.label_names[row.label])}</b></p>${source(row)}`).join('')}</details>` : '';
    const riskPanel = risks ? `<details class="ai-observed-facts"><summary>Điểm cần xem lại: ${number(risks.flags.length)}</summary>${risks.flags.map(flag => `<article><p>${e(flag.message)}</p>${flag.evidence.map(source).join('')}</article>`).join('') || '<p>Chưa có cảnh báo khớp với các kiểm tra trên mẫu hiện có.</p>'}<p class="studio-muted">Người phụ trách đối chiếu nguồn trước khi ghi nhận hoặc xử lý rủi ro.</p></details>` : '';
    const pillars = result.content_pillars || [];
    const pillarPanel = pillars.length
      ? `<details class="ai-observed-facts" open><summary>Trụ cột nội dung trong ${number(result.components.observed_posts)} bài</summary><ul>${pillars.map(row => `<li>${e(row.label)}: ${number(row.post_count)} bài (${number(row.share_percent)}%)</li>`).join('')}</ul><p class="studio-muted">Tỷ trọng tính trên mẫu bài đã ghi nhận; hãy đối chiếu với nội dung gốc trước khi dùng.</p></details>`
      : '<p class="studio-muted ai-observed-facts">Chưa đủ bài có nội dung để tóm tắt trụ cột.</p>';
    const trendPanel = result.content_trend?.length
      ? `<details class="ai-observed-facts"><summary>Chủ đề theo tháng đăng</summary>${result.content_trend.map(row => `<p><b>${e(row.month)}</b> · ${number(row.post_count)} bài · ${row.pillars.map(pillar => `${e(pillar.label)} (${number(pillar.post_count)})`).join(' · ')}</p>`).join('')}<p class="studio-muted">Đây là phân bố chủ đề trong mẫu có ngày đăng, không phải dự báo xu hướng toàn nền tảng.</p></details>`
      : '';
    const erReference = result.forecast?.historical_er_percent == null
      ? ''
      : `<p class="wb tint-b">Tỷ lệ tương tác lịch sử tham khảo: <b>${number(result.forecast.historical_er_percent)}%</b> trên ${number(result.forecast.historical_post_count)} bài có nguồn. Số này mô tả bài đã ghi nhận, không phải dự báo chiến dịch.</p>`;
    return `<h3>Phân tích ${e(result.profile.display_name)}</h3>
      ${result.components.similarity == null ? '' : `<p class="wb tint-c">Độ tương đồng với brief <b>${similarity(result.components.similarity)} / 1</b> · ${Math.min(3,result.components.observed_posts)} bài gần nghĩa nhất.${result.components.consistency == null ? '' : ' Tỷ lệ bài thuộc ngành mục tiêu ' + number(100 * result.components.consistency) + '%.'}</p>`}
      ${metricPanel(result.metrics)}${erReference}${coveragePanel}${missingScorePanel}<div class="ai-observed-facts"><p>Ngành mục tiêu: <b>${e(result.target_category || 'Chưa chọn')}</b> · ${number(result.components.observed_posts)} bài quan sát</p><p>Cảm xúc trên ${number(result.sentiment.sample_count)} bình luận đã thu thập: ${Object.entries(result.sentiment.counts).map(([key, count]) => `${e(sentimentNames[key])}: ${number(count)}`).join(' · ') || 'Chưa đủ dữ liệu'}</p><p>Phân bố ngành gợi ý: ${Object.entries(result.category_distribution).map(([key, count]) => `${e(key)} (${number(count)})`).join(' · ') || 'Chưa nhận diện được chủ đề từ bài hiện có'}</p></div>${pillarPanel}${trendPanel}${intentPanel}${riskPanel}${result.evidence.map(source).join('')}<ul class="studio-muted">${result.limitations.map(text => `<li>${e(text)}</li>`).join('')}</ul>`;
  }
  async submit(form) {
    if (!form.reportValidity()) return;
    const section = form.closest('[data-ai-assistant]'), values = Object.fromEntries(new FormData(form));
    const campaign_id = section.dataset.aiCampaign || null;
    return this.run(section, async () => {
      let result;
      if(form.dataset.assistForm==='generate'){
        const required_terms=values.required_terms.split(',').map(t=>t.trim()).filter(Boolean);
        if(required_terms.length>15||required_terms.some(t=>t.length>100))throw new Error('Tối đa 15 ý bắt buộc, mỗi ý tối đa 100 ký tự.');
        result=await api('/api/v1/ai/content/generate',{method:'POST',data:{campaign_id,koc_id:values.koc_id||null,kind:values.kind,instruction:values.instruction,
          audience:values.audience,tone:values.tone,platform:values.platform,duration_seconds:Number(values.duration_seconds),required_terms}});
        if(section.isConnected){this.results.set(section,result);this.draftSection=section;}
        return writerOutput(result,!!this.bridge.content&&!!this.bridge.context?.().canManageContent)+ '<div data-generated-checks aria-live="polite"></div>';
      }
      if (form.dataset.assistForm === 'decision') {
        result=await api('/api/v1/ai/reports/decision',{method:'POST',data:{campaign_id,section:form.dataset.decisionSection}});
        return `<h3>${e(result.title)}${result.is_demo?' · Dữ liệu minh họa':''}</h3><textarea class="inp ai-brief-output" rows="12" readonly aria-label="Tóm tắt đối chiếu">${e(result.text)}</textarea><details><summary>${number(result.evidence.length)} bản ghi nguồn</summary>${result.evidence.map(row=>`<article><b>${e(decisionKinds[row.kind]||'Bản ghi nguồn')} · ${e(row.id)}</b><p>${row.frozen_snapshot?'Snapshot hồ sơ đã lưu':'Bản ghi hiện tại'}</p><dl>${Object.entries(row.facts).filter(([key])=>decisionFields[key]).map(([key,value])=>`<dt>${e(decisionFields[key])}</dt><dd>${e(value==null?'Chưa có':String(value))}</dd>`).join('')}</dl></article>`).join('')}</details><p class="studio-muted">Tóm tắt theo mẫu có kiểm soát; dữ liệu thiếu giữ trống. Người phụ trách đối chiếu trước khi quyết định.</p>`;
      }
      if (form.dataset.assistForm === 'report') {
        result = await api('/api/v1/ai/reports/campaign', { method: 'POST', data: { campaign_id } });
        return `<h3>${e(result.title)}${result.is_demo ? ' · Dữ liệu minh họa' : ''}</h3><textarea class="inp ai-brief-output" rows="14" readonly aria-label="Tóm tắt kết quả có nguồn">${e(result.text)}</textarea>${result.evidence.flatMap(row => row.deviations.map(d => `<p>Bản đo ${e(row.id)}: ${e(d.metric === 'views' ? 'Lượt xem' : 'Tương tác')} ${number(d.actual)}, ${e({below: 'dưới', within: 'trong', above: 'trên'}[d.position])} khoảng kịch bản ${number(d.lower)}–${number(d.upper)} · Hồ sơ duyệt ${e(d.approval_id)}</p>`)).join('')}<ul class="studio-muted">${result.limitations.map(text => `<li>${e(text)}</li>`).join('')}</ul>`;
      }
      if (form.dataset.assistForm === 'forecast') {
        result = await api('/api/v1/ai/forecast', { method: 'POST', data: { campaign_id } });
        return `<h3>Tham chiếu hiệu quả trong danh sách KOC</h3><p>${e(result.message)}</p>${result.items.map(row => `<article class="ai-memory-source"><h3>${e(row.display_name)}</h3><p>${e(row.message || '')}</p>${row.historical_er_percent == null ? '' : `<p>Tỷ lệ tương tác lịch sử: <b>${number(row.historical_er_percent)}%</b> · ${number(row.historical_post_count)} bài có nguồn${row.history_fallback ? ' trong lịch sử' : ' trong 90 ngày'}</p>`}${row.predicted_er_percent == null ? '' : `<p>Tỷ lệ tương tác dự kiến: <b>${number(row.predicted_er_percent)}%</b> · Khoảng tham chiếu ${number(row.lower_er_percent)}–${number(row.upper_er_percent)}%</p>`}${row.viral_momentum?.state === 'ranked_pilot' ? `<p>Xếp hạng nhịp tăng lượt xem: <b>${number(row.viral_momentum.rank)} / ${number(row.viral_momentum.compared_count)}</b> · ${number(row.viral_momentum.sample_count)} bài đủ dữ liệu</p><small class="studio-muted">Tham khảo 18–30 giờ; không phải xác suất lan truyền.</small>` : ''}</article>`).join('') || '<p>Chưa có KOC trong danh sách để đối chiếu.</p>'}${!result.items.some(row => row.viral_momentum?.state === 'ranked_pilot') ? `<p class="studio-muted">${result.viral_momentum_model ? 'Chưa có bài trong danh sách đủ dữ liệu để xếp hạng xu hướng.' : 'Tính năng xếp hạng nhịp tăng lượt xem chưa được bật.'}</p>` : ''}${result.truncated ? '<p class="studio-muted">Lượt này phân tích 30 KOC đầu tiên trong danh sách.</p>' : ''}`;
      }
      if (form.dataset.assistForm === 'memory') {
        result = await api('/api/v1/ai/memory', { method: 'POST', data: { question: values.question } });
        for (const row of result.sources) if (row.is_demo) row.title += ' · Dữ liệu minh họa';
        return `<p>${e(result.message)}</p>${result.sources.map(row => `<article class="ai-memory-source"><h3><a href="${e(/^#\/campaigns\/[a-f0-9-]+\/overview$/.test(row.url) ? row.url : '#/campaigns')}">${e(row.title)}</a></h3><p>${e(row.excerpt)}</p><small>Độ tương đồng: ${similarity(row.similarity)}</small>${row.measured_results.map(r => `<p class="studio-muted">${number(r.views)} lượt xem · ${number(r.engagements)} tương tác · Nguồn: ${e(r.source)} · ${e(r.measured_from || '')} → ${e(r.measured_to || '')}</p>`).join('')}</article>`).join('')}`;
      }
      if (form.dataset.assistForm === 'content') {
        const required_terms = values.required_terms.split(',').map(t => t.trim()).filter(Boolean);
        if (required_terms.length > 30 || required_terms.some(term => term.length > 100)) throw new Error('Tối đa 30 ý bắt buộc, mỗi ý tối đa 100 ký tự.');
        result = await api('/api/v1/ai/content/check', { method: 'POST', data: { campaign_id, text: values.text, required_terms } });
        return `<h3>Kết quả đối chiếu bản nháp</h3><ul>${result.flags.map(flag => `<li>${e(flag.message)}${flag.terms ? ' ' + e(flag.terms.join(', ')) : ''}</li>`).join('') || '<li>Chưa thấy điểm khớp với các quy tắc đang cấu hình.</li>'}</ul><p>Ngành gợi ý: <b>${e(result.category?.label || 'Chưa nhận diện')}</b> · Cảm xúc văn bản: <b>${e(sentimentNames[result.sentiment?.label] || 'Chưa đủ dữ liệu')}</b></p>${result.brief_similarity == null ? '' : `<p>Độ tương đồng với brief: ${similarity(result.brief_similarity)}</p>`}<p class="studio-muted">Gợi ý dựa trên quy tắc thương hiệu và nội dung hiện có. Người duyệt xác nhận trước khi đăng.</p>`;
      }
      const data = { campaign_id, brief: values.brief, category: values.category, platform: values.platform || '', limit: 10,
        ...(values.max_fee_million ? {max_fee_million:Number(values.max_fee_million)} : {}) };
      if (form.dataset.assistForm === 'analyze') {
        result = await api(`/api/v1/ai/kocs/${encodeURIComponent(section.dataset.aiKoc)}/analyze`, { method: 'POST', data });
        return this.analysis(result);
      }
      if (form.dataset.assistForm === 'optimize') {
        result = await api('/api/v1/ai/optimize', { method: 'POST', data: { ...data, budget_million: Number(values.budget_million), max_count: Number(values.max_count), max_fee_share: Number(values.max_fee_share) / 100 } });
        const selected=result.alternatives?.[0];
        const proposal={...result,...selected,rows:selected?.team||result.team,budget_million:Number(values.budget_million),brief:values.brief,selected_plan_id:selected?.id};
        this.results.set(section,proposal);
        return this.planningResult(proposal,!!campaign_id);
      }
      if (section.dataset.aiMode === 'discover') Object.assign(data, await this.bridge.discoveryScope?.(), { recent_only: !!values.recent_only });
      result = await api('/api/v1/ai/recommend', { method: 'POST', data });
      this.results.set(section, { rows: result.items });
      this.bridge.recommendations?.(result.items, { brief: result.brief, category: result.category || result.preferred_category });
      const coverage=result.content_coverage||{};
      const budget=result.budget_policy||{};
      const budgetPanel=budget.campaign_budget_million==null?'':`<p class="studio-muted">Áp dụng ngân sách chiến dịch ${money(budget.campaign_budget_million)}: cảnh báo khi phí tham khảo vượt ${number(budget.warning_share_percent)}%; loại khỏi gợi ý mặc định khi vượt ${number(budget.exclude_share_percent)}%. Đây là phí tham khảo, cần xác nhận trước khi chốt.</p>`;
      const excludedPanel=budget.excluded?.length?`<details class="ai-observed-facts"><summary>${number(budget.excluded_count)} hồ sơ bị loại khỏi gợi ý mặc định vì tỷ trọng phí</summary><ul>${budget.excluded.map(row=>`<li><b>${e(row.display_name)}</b>${row.handle?` (@${e(row.handle)})`:''} · ${money(row.fee_million)} · ${number(row.fee_share_percent)}% ngân sách — ${e(row.reason)}</li>`).join('')}</ul></details>`:'';
      return `${this.compareButton(result)}<p>${result.items.length} gợi ý từ ${result.total_in_corpus} hồ sơ trong phạm vi tìm kiếm. Có ${number(coverage.profiles_with_source_posts)} / ${number(coverage.eligible_profiles)} hồ sơ đủ bài gốc; AI đã đối chiếu ${number(coverage.source_posts_compared)} bài có nguồn.${result.unknown_fees_excluded ? ` ${number(result.unknown_fees_excluded)} kênh thiếu báo giá nên bị loại theo trần phí. Bỏ trần phí để xem các kênh cần hỏi giá.` : ''}${result.missing_content ? ` ${result.missing_content} hồ sơ bị loại vì chưa có bài đăng gốc để đối chiếu.` : ''}${budget.excluded_count ? ` ${number(budget.excluded_count)} hồ sơ vượt ngưỡng tỷ trọng phí.` : ''}${result.corpus_truncated ? ' Kho dữ liệu lớn hơn giới hạn phân tích của lượt này.' : ''}</p>${budgetPanel}${excludedPanel}${result.preferred_category ? `<p class="studio-muted">Ưu tiên ${e(result.preferred_category)} theo brief. Chọn ngành trong bộ lọc để chỉ xem các kênh thuộc ngành này.</p>` : !result.category ? '<p class="studio-muted">Chọn ngành hàng để thu hẹp danh sách.</p>' : ''}${this.bridge.showMap?'<p><button class="btn o s" type="button" data-assist-action="show-map">Xem bản đồ các KOC này</button></p>':''}${this.rankedCandidates(result, !!campaign_id)}<p class="studio-muted">Độ tương đồng theo nghĩa giúp xếp thứ tự nội dung; chưa phải điểm Fit hoặc dự báo hiệu quả. Chỉ hồ sơ có bài đăng gốc mới được xếp hạng.</p>`;
    });
  }
  rankedCandidates(result, canShortlist) {
    const main = result.items.filter(row => row.matches_preferred_category !== false);
    const extra = result.items.slice(main.length);
    const first = main.length || !extra.length ? this.candidates(main.slice(0, 3), canShortlist)
      : `<p>Chưa có kênh thuộc ${e(result.preferred_category)} đáp ứng bộ lọc hiện tại.</p>`;
    const more = main.length > 3
      ? `<details><summary>Xem thêm ${main.length - 3} KOC</summary>${this.candidates(main.slice(3), canShortlist, 3)}</details>` : '';
    const other = extra.length
      ? `<details><summary>${extra.length} gợi ý mở rộng ngoài ngành ${e(result.preferred_category)}</summary>${this.candidates(extra, canShortlist, main.length)}</details>` : '';
    return first + more + other;
  }
  compareButton(result) {
    const count = result.items.filter(row => row.matches_preferred_category !== false).length;
    if (count < 2 || !this.main.querySelector('#koc-comparison')) return '';
    return `<button class="btn o s" type="button" data-koc="compare-ai">So sánh ${Math.min(3, count)} KOC đầu tiên</button>`;
  }
  candidates(rows, canShortlist = false,startIndex=0) {
    const context=this.bridge.context?.();
    canShortlist=canShortlist&&context?.profile?.role==='marketing'&&context?.profile?.id===context?.campaign?.owner_id&&planningStates.includes(context.campaign.status);
    return `<div class="ai-candidate-grid">${rows.map((row,index)=>`<article class="ai-candidate"><header class="ai-candidate-heading">${avatar(row)}<div><h3>${e(row.display_name)}</h3><small>@${e(row.handle||'')} · ${e(row.platform||'')}</small></div><span class="ai-candidate-rank" aria-label="Vị trí gợi ý">${startIndex+index+1}</span></header><p class="ai-candidate-categories">${e((row.categories||[]).join(' · '))}</p><dl class="ai-candidate-stats"><div><dt>Người theo dõi</dt><dd>${number(row.follower_count)}</dd></div>${row.engagement_rate == null ? '' : `<div><dt>Tương tác/bài</dt><dd>${number(row.engagement_rate)}%</dd><small>${number(row.source_metrics?.er_sample_count)} bài có nguồn</small></div>`}<div><dt>Phí tham khảo</dt><dd>${row.fee_million==null?'Cần hỏi giá':money(row.fee_million)}</dd></div></dl><section class="ai-candidate-reason"><h4>Vì sao phù hợp</h4><p>${e(row.explanation||'Nội dung gần với mô tả bạn đang tìm.')}</p></section>${row.budget_warning?`<p class="wb tint-d">Phí tham khảo chiếm ${number(row.fee_share_percent)}% ngân sách chiến dịch, vượt ngưỡng cảnh báo 25%.</p>`:''}<details class="ai-candidate-more"><summary>Thông tin và bài viết làm căn cứ</summary><p class="studio-muted">Đã đối chiếu ${number(row.observed_posts)} bài có nguồn${row.latest_post_at?` · Bài mới nhất trong kho: ${e(row.latest_post_at.slice(0,10))}`:''}</p>${row.brand_history?`<p>Đã được thương hiệu chọn ${number(row.brand_history.main_count)} lần vào nhóm chính và ${number(row.brand_history.backup_count)} lần dự phòng trong ${number(row.brand_history.campaign_count)} chiến dịch đã kết thúc.</p>${row.brand_history.measured_result_count?`<p class="studio-muted">Có ${number(row.brand_history.measured_result_count)} kết quả đã đo; thứ hạng hiệu quả trong nhóm: ${number(row.brand_history.measured_performance_percentile)}.</p>`:''}${row.brand_history.campaigns?.length?`<p>Chiến dịch làm căn cứ:</p><ul>${row.brand_history.campaigns.map(name=>`<li>${e(name)}</li>`).join('')}</ul>`:''}`:''}${row.brand_rank_score==null?'':`<p>Điểm xếp thứ tự theo mô tả: <b>${number(row.brand_rank_score)}/100</b>. Đây không phải xác suất thành công.</p>`}<p>Nội dung tương đồng: ${similarity(row.similarity)}</p>${(row.evidence||[]).slice(0,2).map(source).join('')}</details><div class="campaign-row-actions"><button class="btn o s" type="button" data-assist-action="${this.bridge.profile?'profile':'analyze'}" data-assist-koc="${e(row.id)}"><i data-lucide="user-round"></i>Xem hồ sơ</button>${canShortlist?`<button class="btn s" type="button" data-assist-action="shortlist" data-assist-koc="${e(row.id)}"><i data-lucide="user-plus"></i>Thêm vào danh sách chọn</button>`:''}</div></article>`).join('')||'<p>Chưa tìm thấy KOC đáp ứng các điều kiện. Hãy thử mô tả cụ thể hơn hoặc nới ngành, nền tảng và phí tối đa.</p>'}</div>`;
  }
  planningResult(proposal,hasCampaign){
    const alternatives=proposal.alternatives||[];
    if(!alternatives.length)return `<p>${e(proposal.reason||'Chưa có KOC đáp ứng điều kiện hiện tại. Bạn thử nới bộ lọc hoặc bổ sung dữ liệu.')}</p>`;
    const context=this.bridge.context?.();
    const manage=hasCampaign&&context?.profile?.role==='marketing'&&context?.profile?.id===context?.campaign?.owner_id&&planningStates.includes(context.campaign.status);
    const selected=alternatives.find(plan=>plan.id===proposal.selected_plan_id)||alternatives[0];
      return `<h3>Phương án để bạn so sánh</h3><div class="ai-planning-options">${alternatives.map(plan=>`<button class="ai-planning-option ${plan.id===selected.id?'is-selected':''}" type="button" data-assist-action="planning-select" data-assist-plan="${e(plan.id)}" aria-pressed="${plan.id===selected.id}"><b>${e(plan.title)}</b><span>${plan.team.length} KOC · ${plan.quote_required?`${plan.missing_quotes} cần hỏi báo giá`:money(plan.cost_million)}</span><small>${e(plan.description)}</small></button>`).join('')}</div>${alternatives.length<3?'<p class="studio-muted">Dữ liệu hiện tại chưa tạo được ba đội hình khác nhau; các đội hình trùng đã được gộp.</p>':''}<h3>${e(selected.title)}</h3>${selected.quote_required?`<p class="wb tint-d">${selected.known_quotes}/${selected.team.length} KOC có phí tham khảo. <b>Chưa xác nhận đội hình nằm trong ngân sách.</b> Bạn có thể thêm đội hình vào danh sách KOC để hỏi giá.</p>`:`<p>Chi phí tham khảo: <b>${money(selected.cost_million)}</b> · Còn lại: <b>${money(selected.remaining_million)}</b>. Cần xác nhận điều kiện hợp tác.</p>`}${this.candidates(selected.team,hasCampaign)}${manage?'<div class="campaign-row-actions"><button class="btn" type="button" data-assist-action="shortlist-team">Thêm đội hình vào danh sách chọn</button><button class="btn o" type="button" data-assist-action="scenario-draft">Điền bản nháp phương án</button></div>':''}<p class="studio-muted">Phương án chưa được lưu hoặc gửi duyệt. Tổng lượt theo dõi có thể trùng khán giả; chưa phải dự báo lượt xem, doanh thu hoặc hiệu quả.</p>`;
  }
  action(button) {
    const section = button.closest('[data-ai-assistant]');
    if (!section) return;
    const campaign_id = section.dataset.aiCampaign || null;
    const proposal = this.results.get(section);
    const action = button.dataset.assistAction;
    if(action==='writer-refresh'){this.writerAvailability(section);return;}
    if(action==='show-map'){this.bridge.showMap?.();return;}
    if(action==='download-content'){
      const text=section.querySelector('[data-generated-draft]')?.value||proposal?.text||'';
      const safeName=(proposal?.title||'ban-nhap-noi-dung').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-zA-Z0-9]+/g,'-').replace(/^-|-$/g,'').toLowerCase()||'ban-nhap-noi-dung';
      const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
      const link=document.createElement('a');link.href=url;link.download=`${safeName}.txt`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return;
    }
    if(action==='planning-select'){
      const selected=proposal?.alternatives?.find(plan=>plan.id===button.dataset.assistPlan);
      if(!selected)return;
      const updated={...proposal,...selected,rows:selected.team,selected_plan_id:selected.id};
      this.results.set(section,updated);
      section.querySelector('[data-assist-result]').innerHTML=this.planningResult(updated,!!campaign_id);icons();
      section.querySelector(`[data-assist-plan="${selected.id}"]`)?.focus();return;
    }
    if(action==='profile'&&this.bridge.profile){this.bridge.profile(button.dataset.assistKoc);return;}
    if(action==='copy-content'){
      const text=section.querySelector('[data-generated-draft]')?.value||proposal?.text||'';
      navigator.clipboard.writeText(text).then(()=>toast('Đã sao chép bản nháp.')).catch(()=>toast('Bạn có thể chọn nội dung để sao chép.'));return;
    }
    if(action==='regenerate-scene'){
      const form=section.querySelector('[data-assist-form=generate]'),draft=section.querySelector('[data-generated-draft]');
      if(!form||!draft)return;
      const values=Object.fromEntries(new FormData(form));
      const required_terms=values.required_terms.split(',').map(term=>term.trim()).filter(Boolean);
      return this.run(section,async()=>{
        const result=await api('/api/v1/ai/content/generate',{method:'POST',data:{campaign_id,
          koc_id:values.koc_id||null,kind:'video_script',scene_number:Number(button.dataset.sceneNumber),shotlist_text:draft.value,
          instruction:values.instruction,audience:values.audience,tone:values.tone,platform:values.platform,
          duration_seconds:Number(values.duration_seconds),required_terms}});
        this.results.set(section,result);this.draftSection=section;
        return writerOutput(result,!!this.bridge.content&&!!this.bridge.context?.()?.canManageContent)+'<div data-generated-checks aria-live="polite"></div>';
      },section.querySelector('.ai-written-draft'));
    }
    if(action==='rewrite'){
      if(section.querySelector('[data-generated-draft]')?.value!==proposal?.text&&!confirm('Viết lại sẽ thay phần nội dung bạn đã chỉnh. Tiếp tục?'))return;
      section.querySelector('[data-assist-form=generate]').requestSubmit();return;
    }
    if(action==='check-generated'){
      return this.run(section,async()=>{
        const required_terms=(section.querySelector('[data-assist-form=generate] [name=required_terms]')?.value||'').split(',').map(t=>t.trim()).filter(Boolean);
        const result=await api('/api/v1/ai/content/check',{method:'POST',data:{campaign_id,text:section.querySelector('[data-generated-draft]').value,required_terms}});
        return `<h3>Điểm cần kiểm tra</h3><ul>${result.flags.map(f=>`<li>${e(f.message)}</li>`).join('')||'<li>Chưa thấy vấn đề khớp các quy tắc thương hiệu hiện có.</li>'}</ul><p class="studio-muted">Người phụ trách đọc lại trước khi gửi duyệt.</p>`;
      },section.querySelector('[data-generated-checks]'));
    }
    if (['shortlist', 'shortlist-team'].includes(action)) {
      const rows = (proposal?.rows || []).filter(row => action === 'shortlist-team' || row.id === button.dataset.assistKoc);
      if (!rows.length || this.openingShortlist || this.saving) return;
      this.openingShortlist = true;
      this.openShortlist(section, rows).catch(error => toast(error.message)).finally(() => { this.openingShortlist = false; });
      return;
    }
    if (action === 'scenario-draft') { this.bridge.scenario?.(proposal); return; }
    if (action === 'content-draft') {
      const text=section.querySelector('[data-generated-draft]')?.value||proposal?.text;
      if(!text?.trim()){toast('Hãy nhập nội dung bản nháp.');return;}
      if(this.bridge.content?.({...proposal,text})){this.draftSection=null;}
      else toast('Chỉ người phụ trách chiến dịch đang được phép sửa mới có thể tạo bản nội dung.');
      return;
    }
    return this.run(section, async () => {
      if (action === 'brand-recommend') {
        const form = section.querySelector('[data-assist-form=recommend]');
        if (!form?.reportValidity()) throw new Error('Hãy nhập brief hợp lệ trước khi gợi ý KOC.');
        const values = Object.fromEntries(new FormData(form));
        const result = await api('/api/v1/ai/brands/recommend', { method: 'POST', data: {
          campaign_id, brief: values.brief, category: values.category || '', platform: values.platform || '', limit: 10,
          ...await this.bridge.discoveryScope?.(), recent_only: !!values.recent_only,
          ...(values.max_fee_million ? { max_fee_million: Number(values.max_fee_million) } : {}),
        } });
        this.results.set(section, { rows: result.items });
        this.bridge.recommendations?.(result.items, { brief: result.brief, category: result.category || result.preferred_category });
        const note = result.cold_start
          ? 'Thương hiệu chưa có chiến dịch đã kết thúc; thứ tự hiện dựa trên nội dung khớp brief.'
          : `Đối chiếu ${number(result.history.campaign_count)} chiến dịch đã kết thúc, ${number(result.history.membership_count)} lượt KOC được lưu và ${number(result.history.measured_result_count)} kết quả đo của ${number(result.history.measured_koc_count)} KOC. ${result.history.measured_result_count ? 'Kết quả có nguồn và ngày đo hợp lệ mới điều chỉnh thứ hạng.' : 'Chưa có kết quả đo đủ điều kiện; thứ hạng hiện dựa trên nội dung khớp brief.'}`;
        return `<h3>KOC phù hợp với brief và lịch sử thương hiệu</h3>${this.compareButton(result)}<p>${e(note)}</p>${this.rankedCandidates(result, !!campaign_id)}<p class="studio-muted">Lịch sử KOC được chọn không được xem là bằng chứng hiệu quả. Nguồn kết quả do người dùng khai báo, chưa được xác minh độc lập; so sánh trong cùng chiến dịch không phải xác suất thành công.</p>`;
      }
      if (action === 'brief-filters') {
        const form = section.querySelector('form'), brief = form.elements.brief;
        if (!brief.reportValidity()) throw new Error('Hãy nhập brief có ít nhất 5 ký tự.');
        const result = await api('/api/v1/ai/brief/filters', { method: 'POST', data: { brief: brief.value } });
        for (const [key, value] of Object.entries(result.suggested_filters)) {
          const field = form.elements[key];
          if (!value || !field) continue;
          if (field instanceof HTMLSelectElement && !Array.from(field.options).some(item => item.value === value)) {
            field.add(new Option(value, value));
          }
          field.value = value;
          field.dataset.fromBrief = 'true';
        }
        const matches = rows => rows.map(row => `<li><b>${e(row.value)}</b> · cụm từ: ${row.evidence.map(e).join(', ')}</li>`).join('');
        return `<h3>Gợi ý bộ lọc</h3><p>Chỉ nhận diện từ cụm từ được viết rõ trong brief:</p><ul>${matches(result.category_candidates) || '<li>Ngành hàng chưa được nêu rõ.</li>'}</ul><ul>${matches(result.platform_candidates) || '<li>Nền tảng chưa được nêu rõ.</li>'}</ul>${result.money_mentions.map(row => `<p>Số tiền được nhắc: <b>${number(row.amount_vnd)} đ</b> · ${e({campaign: 'Ngân sách chiến dịch', per_koc: 'Phí mỗi KOC/nội dung', unspecified: 'Chưa rõ phạm vi'}[row.scope])}</p>`).join('')}<p class="studio-muted">Chỉ một ngành hoặc nền tảng được nhắc rõ mới được điền sẵn; nhiều lựa chọn hoặc cụm từ mơ hồ cần bạn xác nhận. Số tiền chưa được áp dụng vào ngân sách hay báo giá.</p>`;
      }
      if (button.dataset.assistAction === 'brief') {
        const result = await api('/api/v1/ai/content/brief', { method: 'POST', data: { campaign_id } });
        this.results.set(section, { text: result.text, campaign_id });
        return `<h3>Khung brief từ thông tin chiến dịch</h3><textarea class="inp ai-brief-output" rows="16" readonly aria-label="Khung brief gợi ý">${e(result.text)}</textarea><button class="btn s" type="button" data-assist-action="content-draft">Tạo bản nháp nội dung từ brief này</button><p class="studio-muted">Khung gợi ý dùng thông tin chiến dịch đã nhập. Hãy bổ sung và duyệt trước khi giao KOC.</p>`;
      }
      const form = section.querySelector('form'), values = Object.fromEntries(new FormData(form));
      const result = await api(`/api/v1/ai/kocs/${encodeURIComponent(button.dataset.assistKoc)}/analyze`, { method: 'POST', data: { campaign_id, brief: values.brief, category: values.category || '', limit: 10 } });
      return this.analysis(result);
    });
  }
}
