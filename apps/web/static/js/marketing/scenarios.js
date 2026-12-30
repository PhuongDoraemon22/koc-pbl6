import { api, escape as e, icons, toast } from '../ui.js';
import {readNumericInput,setNumericInput,validateNumericForm} from '../number-inputs.js';
import { fact, money, number, table } from './components.js';
import { planningStates } from './campaign-insights.js';
import {
  tiers,
  optionalNumber,
  scenarioDraft,
  scenarioCosts,
  scenarioPool,
  scenarioWarnings,
  scenarioWhatIf,
} from './scenario-model.js';

const icon = (name) => `<i data-lucide="${name}"></i>`;
const moneyOrUnknown = (n) => (n == null ? 'Chưa có' : money(n));
const countLabel = (n) => (n == null ? 'Chưa nhập' : number(n));
const heading = (title, extra = '') =>
  `<div class="studio-section-title"><h2>${e(title)}</h2>${extra}</div>`;
const numeric = new Set([
  'estimated_cost_million',
  'koc_percent',
  'ads_percent',
  'large_count',
  'medium_count',
  'micro_count',
  'large_fee_million',
  'medium_fee_million',
  'micro_fee_million',
  'production_cost_million',
]);

export class ScenarioWorkbench {
  importProposal(proposal) {
    if (!this.canEdit || (!proposal?.feasible&&!proposal?.quote_required) || !proposal.team?.length) return false;
    if (this.dirty() && !confirm('Thay các giả định trong bản nháp bằng đội hình vừa gợi ý?')) return;
    const rows = proposal.team;
    if (rows.some(row => row.follower_count == null || !Number.isFinite(Number(row.follower_count)))) {
      toast('Có KOC thiếu số người theo dõi. Hãy bổ sung dữ kiện trước khi phân nhóm kịch bản.');
      return;
    }
    const draft = this.draft || scenarioDraft(null, this.data.campaign);
    const platform = this.data.campaign.metadata?.planning?.platform || draft.platform;
    if (rows.some(row => row.platform && row.platform !== platform)) {
      toast('Đội hình có nhiều nền tảng. Hãy lập riêng kịch bản cho từng nền tảng.');
      return;
    }
    const group = followers => followers >= 300000 ? 'large' : followers >= 100000 ? 'medium' : 'micro';
    for (const tier of ['large', 'medium', 'micro']) {
      const members = rows.filter(row => group(Number(row.follower_count)) === tier);
      draft[`${tier}_count`] = members.length;
      draft[`${tier}_fee_million`] = members.length&&members.every(row=>row.fee_million!=null) ? Math.round(members.reduce((sum, row) => sum + Number(row.fee_million), 0) / members.length * 100) / 100 : null;
    }
    draft.estimated_cost_million = proposal.budget_million;
    draft.koc_percent = 100;
    draft.ads_percent = 0;
    draft.production_cost_million = null;
    draft.description = proposal.quote_required?'Đội hình gợi ý để hỏi báo giá; ngân sách là giới hạn dự kiến, chưa xác nhận tổng chi phí.':'Đội hình gợi ý theo mức phù hợp nội dung và ngân sách. Cần xác minh báo giá, sản xuất và điều kiện hợp tác.';
    draft.cost_source = (`Phí tham chiếu khi đối chiếu AI (${proposal.as_of || ''}); mã gợi ý ${proposal.event_id || ''}. ` + rows.map(row => `${row.display_name}: ${row.fee_million==null?'chưa có báo giá':row.fee_million+' triệu'}`).join('; ') + '. Nhóm còn thiếu phí để trống; chưa gồm sản xuất.').slice(0, 2000);
    this.draft = draft;
    this.pending = null;
    const target = this.main.querySelector('#scenario-workbench');
    target.outerHTML = this.render();
    this.mount();
    toast('Đã điền bản nháp kịch bản. Kiểm tra chi phí sản xuất, rồi lưu và chọn gửi duyệt.');
    return true;
  }
  constructor(main, changed) {
    this.main = main;
    this.changed = changed;
    this.forecastRequest = 0;
    this.forecast = null;
    main.addEventListener(
      'click',
      (event) => {
        if (
          !this.active() ||
          !event.target.closest('[data-campaign-form="strategy"]')
        )
          return;
        if (!this.canLeave()) {
          event.preventDefault();
          event.stopImmediatePropagation();
        } else {
          this.draft = scenarioDraft(
            this.data.flow.scenarios.find((r) => r.id === this.activeId),
            this.data.campaign,
          );
          this.baseline = JSON.stringify(this.draft);
          this.redraw();
        }
      },
      true,
    );
    main.addEventListener('click', (event) => this.click(event));
    main.addEventListener('input', (event) => this.capture(event));
    main.addEventListener('change', (event) => this.capture(event));
    main.addEventListener('submit', (event) => {
      if (event.target.id === 'scenario-editor') {
        event.preventDefault();
        this.save();
      }
    });
    window.addEventListener('beforeunload', (event) => {
      if (this.active() && (this.dirty() || this.saving)) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
  }
  active() {
    return !!this.main.querySelector('#scenario-workbench');
  }
  dirty() {
    return (
      !!this.draft &&
      (this.explicitNew || JSON.stringify(this.draft) !== this.baseline)
    );
  }
  canLeave(discard = true) {
    if (!this.active()) return true;
    if (this.saving) return false;
    if (
      this.dirty() &&
      !confirm('Kịch bản có thay đổi chưa lưu. Bỏ thay đổi và rời trang?')
    )
      return false;
    if (discard) this.discard();
    return true;
  }
  discard() {
    this.draft = null;
    this.baseline = null;
    this.explicitNew = false;
    this.pending = null;
  }
  bind(data) {
    const same = this.data?.campaign.id === data.campaign.id;
    this.data = data;
    this.canEdit =
      data.flow.can_manage && planningStates.includes(data.campaign.status);
    const rows = data.flow.scenarios;
    const row =
      rows.find((r) => r.id === (same ? this.activeId : null)) ||
      rows.find((r) => r.id === data.campaign.metadata?.selected_scenario_id) ||
      rows[0];
    this.discard();
    this.activeId = row?.id || null;
    this.draft = scenarioDraft(row, data.campaign);
    this.baseline = JSON.stringify(this.draft);
    this.loadForecast(data.campaign.id);
  }
  async loadForecast(campaignId) {
    const request = ++this.forecastRequest;
    this.forecast = null;
    this.updateForecast();
    try {
      const result = await api('/api/v1/ai/forecast', {
        method: 'POST',
        data: { campaign_id: campaignId },
      });
      if (request !== this.forecastRequest || this.data?.campaign.id !== campaignId) return;
      this.forecast = result;
      this.updateForecast();
    } catch {
      if (request !== this.forecastRequest || this.data?.campaign.id !== campaignId) return;
      this.forecast = { items: [], unavailable: true };
      this.updateForecast();
    }
  }
  updateForecast() {
    const target = this.main.querySelector('.scenario-forecast');
    if (!target) return;
    if (!this.forecast) {
      target.innerHTML = '<b>Đang xem lại số liệu KOC đã chọn…</b><span>Các số liệu hiển thị là mốc tham khảo từ bài viết đã ghi nhận.</span>';
      return;
    }
    const items = Array.isArray(this.forecast.items) ? this.forecast.items : [];
    const measured = items.map((item) => ({
      ...item,
      followers: Number(item.follower_count),
    }));
    const historical = measured.filter((item) => Number.isFinite(item.historical_er_percent));
    const predicted = measured.filter((item) => Number.isFinite(item.predicted_er_percent));
    const momentum = measured.filter((item) => item.viral_momentum?.state === 'ranked_pilot')
      .sort((a, b) => (a.viral_momentum.rank || 999) - (b.viral_momentum.rank || 999));
    const median = (values) => {
      const sorted = [...values].sort((a, b) => a - b);
      const middle = Math.floor(sorted.length / 2);
      return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
    };
    const needed = tiers.filter((tier) => Number(this.draft[`${tier.key}_count`]) > 0);
    let views = 0, engagements = 0, viewsLow = 0, viewsHigh = 0;
    let engagementsLow = 0, engagementsHigh = 0, covered = 0, rangeCovered = 0, fallback = false;
    for (const tier of needed) {
      const count = Number(this.draft[`${tier.key}_count`]) || 0;
      const group = historical.filter((item) => Number.isFinite(item.followers) && item.followers >= tier.min && item.followers < tier.max && Number.isFinite(item.historical_views_median) && Number.isFinite(item.historical_engagements_median));
      if (!group.length) continue;
      views += median(group.map((item) => item.historical_views_median)) * count;
      engagements += median(group.map((item) => item.historical_engagements_median)) * count;
      covered += 1;
      const ranged = group.filter((item) => Number.isFinite(item.historical_views_p25) && Number.isFinite(item.historical_views_p75) && Number.isFinite(item.historical_engagements_p25) && Number.isFinite(item.historical_engagements_p75));
      if (ranged.length) {
        viewsLow += median(ranged.map((item) => item.historical_views_p25)) * count;
        viewsHigh += median(ranged.map((item) => item.historical_views_p75)) * count;
        engagementsLow += median(ranged.map((item) => item.historical_engagements_p25)) * count;
        engagementsHigh += median(ranged.map((item) => item.historical_engagements_p75)) * count;
        rangeCovered += 1;
      }
      fallback ||= group.some((item) => item.history_fallback);
    }
    const complete = needed.length > 0 && covered === needed.length;
    const rangeComplete = needed.length > 0 && rangeCovered === needed.length;
    const coverage = this.forecast.coverage || {};
    const shortlistCount = Number(coverage.shortlist_count ?? items.length);
    const processedCount = Number(coverage.profiles_processed ?? items.length);
    const historicalCount = Number(coverage.historical_er_reference_count ?? historical.length);
    const erForecastCount = Number(coverage.er_model_prediction_count ?? predicted.length);
    const viralCount = Number(coverage.viral_ranked_count ?? momentum.length);
    const coverageLine = this.forecast.unavailable
      ? '<span class="scenario-data-coverage">Chưa tải được tình trạng dữ liệu KOC đã chọn.</span>'
      : `<span class="scenario-data-coverage">Đã đối chiếu ${number(processedCount)}/${number(shortlistCount)} KOC đã chọn: ${number(historicalCount)} có số liệu tương tác/lượt xem lịch sử, ${number(erForecastCount)} đủ dữ liệu dự báo tỷ lệ tương tác, ${number(viralCount)} đủ dữ liệu để xếp hạng nhịp tăng lượt xem sớm.${coverage.not_processed_count ? ` Còn ${number(coverage.not_processed_count)} hồ sơ chưa xử lý.` : ''}</span>`;
    const scenarioCoverage = needed.length
      ? `<span>Kịch bản hiện tại có mốc lịch sử ở ${number(covered)}/${number(needed.length)} nhóm KOC; khoảng P25–P75 có ở ${number(rangeCovered)}/${number(needed.length)} nhóm.</span>`
      : '<span>Nhập số KOC theo nhóm để tính mốc tham chiếu cho phương án.</span>';
    const er = predicted.length
      ? `<b>Tỷ lệ tương tác dự kiến:</b> ${number(median(predicted.map((item) => item.predicted_er_percent)))}% trên ${number(predicted.length)} KOC`
      : historical.length
        ? `<b>Tỷ lệ tương tác lịch sử trung vị:</b> ${number(median(historical.map((item) => item.historical_er_percent)))}% trên ${number(historical.length)} KOC`
        : '<b>Tỷ lệ tương tác:</b> Chưa có bài đủ số liệu trong danh sách đã chọn';
    const exposure = complete
      ? `<div class="scenario-forecast-metrics"><span><small>Lượt xem tham chiếu</small><b>${number(Math.round(views))}</b></span><span><small>Tương tác tham chiếu</small><b>${number(Math.round(engagements))}</b></span></div>${rangeComplete ? `<span>Khoảng 50% bài ở giữa trong lịch sử: ${number(Math.round(viewsLow))}–${number(Math.round(viewsHigh))} lượt xem và ${number(Math.round(engagementsLow))}–${number(Math.round(engagementsHigh))} lượt tương tác (cộng theo nhóm KOC).</span>` : '<span>Chưa đủ hồ sơ có ít nhất 5 bài hợp lệ để lập khoảng lịch sử cho mọi nhóm.</span>'}`
      : `<span>Chưa đủ bài lịch sử trong ${covered}/${needed.length || 0} nhóm KOC để tính lượt xem và tương tác tham chiếu cho toàn phương án.</span>`;
    const detail = this.forecast.unavailable
      ? 'Chưa tải được lịch sử KOC. Thử tải lại trang để cập nhật.'
      : `Mốc lượt xem/tương tác dùng trung vị bài có nguồn theo từng nhóm KOC × số lượng trong phương án${fallback ? '; một số hồ sơ dùng lịch sử cũ hơn 90 ngày' : ''}${this.forecast.truncated ? '; đang xem tối đa 100 KOC đầu tiên trong danh sách đã chọn' : ''}. Đây là tham chiếu kế hoạch, không phải cam kết kết quả.`;
    const asOf = this.forecast.provenance?.data_as_of;
    const asOfLine = asOf && Number.isFinite(Date.parse(asOf))
      ? `<small>Dữ liệu đối chiếu đến ${new Date(asOf).toLocaleDateString('vi-VN')}.</small>`
      : '';
    const momentumPanel = momentum.length
      ? `<div class="scenario-momentum"><b>Dấu hiệu tăng lượt xem sớm</b><ol>${momentum.slice(0, 3).map((item) => `<li><span>Vị trí ${number(item.viral_momentum.rank)} trong ${number(item.viral_momentum.compared_count)} KOC có dữ liệu</span><strong>${e(item.display_name)}</strong><small>${number(item.viral_momentum.sample_count)} bài đủ dữ liệu để xếp hạng</small></li>`).join('')}</ol><small>Tham chiếu nhịp tăng lượt xem trong khoảng 18–30 giờ; không phải xác suất lan truyền hay dự báo doanh thu.</small></div>`
      : `<div class="scenario-momentum"><b>Dấu hiệu tăng lượt xem sớm</b><span>${this.forecast.viral_momentum_model ? 'Chưa có bài trong danh sách đã chọn đủ dữ liệu để xếp hạng.' : 'Tính năng xếp hạng nhịp tăng lượt xem sớm chưa được bật.'}</span></div>`;
    target.innerHTML = `<b>${predicted.length ? 'Hiệu quả dự kiến' : 'Tham chiếu hiệu quả'}</b>${er}${exposure}${scenarioCoverage}${coverageLine}${momentumPanel}<span>${detail} Chưa có dữ liệu giao dịch đủ nguồn để tính đơn hàng, doanh thu hoặc ROAS.</span>${asOfLine}`;
  }
  cardsMarkup() {
    const chosen = this.data.campaign.metadata?.selected_scenario_id;
    const rows = this.data.flow.scenarios.map((r, i) => ({
      row: r,
      d: scenarioDraft(r, this.data.campaign),
      letter: String.fromCharCode(65 + i),
    }));
    if (!this.draft.id)
      rows.push({
        row: null,
        d: this.draft,
        letter: String.fromCharCode(65 + rows.length),
      });
    return rows
      .map(({ row, d, letter }) => {
        const active = (row?.id || null) === this.activeId;
        if (active) d = this.draft;
        const c = scenarioCosts(d);
        return `<button type="button" class="card scenario-option ${active ? 'is-active' : ''}" data-scenario-open="${row?.id || ''}" aria-pressed="${active}"><span class="scenario-option-top"><b>Kịch bản ${letter}</b>${row?.id && row.id === chosen ? '<span class="chip tint-a">Đã chọn gửi duyệt</span>' : ''}</span><strong>${e(d.name)}</strong><span>Ngân sách ${moneyOrUnknown(c.budget)}</span><span>Chi phí theo giả định: ${moneyOrUnknown(c.total)}</span><small>${countLabel(c.count)} KOC · ${e(d.platform)}</small></button>`;
      })
      .join('');
  }
  render() {
    const d = this.draft;
    const readonly = this.canEdit ? '' : 'disabled';
    return `<div id="scenario-workbench">${heading('Kịch bản chiến dịch', `<div class="campaign-row-actions"><button class="btn o s" data-scenario-action="new" ${!this.canEdit || this.data.flow.scenarios.length >= 3 ? 'disabled' : ''}>${icon('plus')}Tạo kịch bản</button><button class="btn o s" data-scenario-action="clone" ${!this.canEdit || this.data.flow.scenarios.length >= 3 ? 'disabled' : ''}>${icon('copy-plus')}Nhân bản kịch bản</button></div>`)}
    <div id="scenario-options" class="scenario-options">${this.cardsMarkup()}</div>
    <div class="scenario-editor-layout"><section><div class="scenario-editor-heading">${heading('Thiết lập phương án')}<span id="scenario-save-state" class="studio-muted">${d.id ? 'Đã lưu' : 'Chưa lưu phương án'}</span></div>
      <form id="scenario-editor"><fieldset ${readonly}><label>Tên phương án<input class="inp" name="name" value="${e(d.name)}" required maxlength="160"></label>
      <div class="scenario-control"><label for="scenario-budget">Ngân sách phương án (triệu)</label><output data-output="estimated_cost_million">${number(d.estimated_cost_million)}</output><input id="scenario-budget" type="range" data-scenario-range="estimated_cost_million" min="0.01" max="${Math.max(200, Number(d.estimated_cost_million) || 0, Number(this.data.campaign.total_budget_million))}" step="0.01" value="${d.estimated_cost_million}"><input class="inp" type="number" name="estimated_cost_million" aria-label="Nhập ngân sách phương án" min="0.01" max="100000000" step="0.01" value="${d.estimated_cost_million}" required></div>
      ${[
        ['koc_percent', 'Ngân sách KOC'],
        ['ads_percent', 'Quảng cáo'],
      ]
        .map(
          ([key, title]) =>
            `<div class="scenario-control"><label for="scenario-${key}">${title} (%)</label><output data-output="${key}">${d[key]}</output><input id="scenario-${key}" type="range" name="${key}" min="0" max="100" step="1" value="${d[key]}"></div>`,
        )
        .join('')}
      <div class="scenario-tier-controls">${tiers.map((t) => `<div><label for="scenario-${t.key}">${t.title}<small>${t.range}</small></label><button type="button" class="studio-icon" data-scenario-step="${t.key}_count" data-delta="-1" title="Bớt 1 ${t.title}" aria-label="Bớt 1 ${t.title}">${icon('minus')}</button><input class="inp" id="scenario-${t.key}" type="number" name="${t.key}_count" min="0" max="1000" step="1" value="${d[t.key + '_count']}" aria-label="Số ${t.title}" required><button type="button" class="studio-icon" data-scenario-step="${t.key}_count" data-delta="1" title="Thêm 1 ${t.title}" aria-label="Thêm 1 ${t.title}">${icon('plus')}</button></div>`).join('')}</div>
      <fieldset class="scenario-formats"><legend>Định dạng nội dung</legend>${[...new Set(['Review dài', 'Video ngắn', 'Livestream', d.format])].map((v) => `<label><input type="radio" name="format" value="${e(v)}" ${d.format === v ? 'checked' : ''}><span>${e(v)}</span></label>`).join('')}</fieldset>
      <label>Nền tảng<select class="inp" name="platform">${['TikTok', 'Instagram', 'YouTube', 'Facebook'].map((v) => `<option ${d.platform === v ? 'selected' : ''}>${v}</option>`).join('')}</select></label>
      <label>Định hướng phương án<textarea class="inp" name="description" maxlength="2000" rows="3">${e(d.description)}</textarea></label>
      <h3 class="scenario-cost-heading">Giả định chi phí</h3><div class="scenario-cost-inputs">${[...tiers.map((t) => [t.key + '_fee_million', 'Phí tham chiếu / ' + t.title + ' (triệu)']), ['production_cost_million', 'Sản xuất nội dung (triệu)']].map(([key, title]) => `<label>${title}<input class="inp" name="${key}" type="number" min="0" max="100000000" step="0.01" placeholder="Chưa nhập" value="${d[key] ?? ''}"></label>`).join('')}</div>
      <label>Nguồn giả định chi phí<textarea class="inp" name="cost_source" rows="2" maxlength="2000" placeholder="Báo giá, tài liệu hoặc căn cứ lập kế hoạch">${e(d.cost_source)}</textarea></label></fieldset>
      <p id="scenario-error" class="form-error" role="alert" hidden></p><div class="scenario-save-actions">${this.canEdit ? `<button class="btn" type="submit">${icon('save')}Lưu phương án</button><button class="btn o" type="button" data-scenario-action="reset">${icon('rotate-ccw')}Bỏ thay đổi</button><button class="studio-icon" type="button" data-scenario-action="delete" title="Xóa phương án" aria-label="Xóa phương án" ${d.id ? '' : 'disabled'}>${icon('trash-2')}</button>` : '<span class="chip tint-f">Chỉ xem</span>'}</div></form></section>
      <section><div id="scenario-shortlist"></div><div id="scenario-costs"></div></section></div>
      <section class="scenario-section">${heading('Hiệu quả & dữ liệu tham chiếu')}<div class="scenario-forecast" role="status"><b>Đang đối chiếu lịch sử KOC…</b></div></section>
      <section class="scenario-section">${heading('Vì sao có các khoản chi này')}<div id="scenario-explanation"></div><div id="scenario-warnings"></div></section>
      <section class="scenario-section">${heading('Thử thay đổi')}<div id="scenario-what-if"></div></section>
      <section class="scenario-section">${heading('So sánh kịch bản')}<div id="scenario-comparison"></div><div id="scenario-selection"></div></section>
      <details class="scenario-section"><summary>Định hướng chiến lược: mục tiêu & phong cách</summary>${fact(
        [
          ['Mục tiêu', this.data.campaign.goal_type],
          ['Định hướng', this.data.campaign.objective],
          ['Phong cách', this.data.campaign.tone],
          ['Sản phẩm', this.data.campaign.metadata?.planning?.product],
          ['Khu vực', this.data.campaign.metadata?.planning?.region],
          ['Độ tuổi', this.data.campaign.metadata?.planning?.audience_age],
          ['Giới tính', this.data.campaign.metadata?.planning?.audience_gender],
          [
            'Số KOC mong muốn',
            this.data.campaign.metadata?.planning?.desired_koc_count,
          ],
        ],
      )}${this.canEdit ? '<button class="btn o s" data-campaign-form="strategy"><i data-lucide="sliders-horizontal"></i>Chỉnh định hướng</button>' : ''}</details></div>`;
  }
  mount() {
    this.update();
    icons();
  }
  update() {
    if (!this.active()) return;
    const d = this.draft,
      c = scenarioCosts(d),
      pool = scenarioPool(this.data),
      main = this.main;
    main.querySelector('#scenario-options').innerHTML = this.cardsMarkup();
    main
      .querySelectorAll('[data-output]')
      .forEach(
        (o) =>
          (o.textContent =
            d[o.dataset.output] == null
              ? 'Chưa nhập'
              : number(d[o.dataset.output])),
      );
    main.querySelector('#scenario-save-state').textContent = this.dirty()
      ? 'Có thay đổi chưa lưu'
      : d.id
        ? 'Đã lưu'
        : 'Chưa lưu phương án';
    main.querySelector('#scenario-shortlist').innerHTML =
      heading('Danh sách KOC đã chọn có đáp ứng không?') +
      pool.tiers
        .map(
          (t) =>
            `<div class="scenario-availability" data-state="${d[t.key + '_count'] != null && t.people.length >= d[t.key + '_count'] ? 'ok' : 'missing'}"><div>${icon(d[t.key + '_count'] != null && t.people.length >= d[t.key + '_count'] ? 'circle-check' : 'circle-alert')}<b>${t.title}</b><strong>Cần ${countLabel(d[t.key + '_count'])} · Có ${t.people.length}</strong></div><small>${e(t.range)}</small>${t.people.length ? `<p>${t.people.map((k) => e(k.name)).join(', ')}</p>` : ''}</div>`,
        )
        .join('') +
      (pool.unknown.length
        ? `<p class="wb tint-d">${pool.unknown.length} hồ sơ chưa đủ dữ liệu phân nhóm.</p>`
        : '') +
      `<a class="btn o s" href="#/kocs/shortlist?campaign=${this.data.campaign.id}">${icon('users')}Mở danh sách đã chọn</a>`;
    main.querySelector('#scenario-costs').innerHTML =
      heading('Ngân sách & chi phí') +
      fact([
        ['Phần dành cho KOC', moneyOrUnknown(c.kocCap)],
        ['Phí KOC theo giả định', moneyOrUnknown(c.fees)],
        ['Sản xuất', moneyOrUnknown(c.production)],
        ['Quảng cáo', moneyOrUnknown(c.ads)],
        ['Tổng chi phí theo giả định', moneyOrUnknown(c.total)],
        ['Dư / thiếu so với phương án', moneyOrUnknown(c.balance)],
      ]) +
      `<div class="scenario-budget-bar" aria-label="Phân bổ ngân sách"><span style="width:${Math.max(0, Math.min(100, d.koc_percent))}%"></span><span style="width:${Math.max(0, Math.min(100 - d.koc_percent, d.ads_percent))}%"></span></div><small>KOC ${d.koc_percent}% · Quảng cáo ${d.ads_percent}% · Còn lại ${100 - d.koc_percent - d.ads_percent}%</small>`;
    main.querySelector('#scenario-explanation').innerHTML =
      table(
        ['Khoản', 'Cách tính', 'Số tiền'],
        [
          ...tiers.map((t) => [
            t.title,
            `${countLabel(d[t.key + '_count'])} × ${moneyOrUnknown(d[t.key + '_fee_million'])}`,
            d[t.key + '_count'] === 0
              ? money(0)
              : d[t.key + '_count'] == null || d[t.key + '_fee_million'] == null
                ? 'Chưa có'
                : money(
                    Math.round(
                      d[t.key + '_count'] * d[t.key + '_fee_million'] * 100,
                    ) / 100,
                  ),
          ]),
          [
            'Sản xuất',
            'Khoản dự kiến nhập trực tiếp',
            moneyOrUnknown(c.production),
          ],
          [
            'Quảng cáo',
            `${moneyOrUnknown(c.budget)} × ${d.ads_percent}%`,
            moneyOrUnknown(c.ads),
          ],
        ],
      ) +
      `<p class="studio-muted">Nguồn giả định: ${e(d.cost_source || 'Chưa ghi nguồn')}</p>`;
    main.querySelector('#scenario-warnings').innerHTML = scenarioWarnings(
      d,
      this.data.campaign,
      pool,
    )
      .map(
        ([level, text]) =>
          `<p class="wb tint-${level === 'high' ? 'e' : level === 'note' ? 'f' : 'd'}">${e(text)}</p>`,
      )
      .join('');
    main.querySelector('#scenario-what-if').innerHTML = table(
      [
        'Thay đổi',
        'Tổng chi phí theo giả định',
        'Chênh lệch chi phí',
      ],
      scenarioWhatIf(d).map((r) => [
        e(r.title),
        moneyOrUnknown(r.total),
        r.delta == null
          ? 'Chưa đủ giả định'
          : (r.delta > 0 ? '+' : '') + money(r.delta),
      ]),
    );
    const all = this.data.flow.scenarios.map((r) =>
      r.id === d.id ? d : scenarioDraft(r, this.data.campaign),
    );
    if (!d.id) all.push(d);
    const costs = all.map(scenarioCosts),
      complete = costs.every((v) => v.total != null),
      lowest = complete ? Math.min(...costs.map((v) => v.total)) : null;
    const lines = [
      ['Ngân sách', (_, c) => moneyOrUnknown(c.budget)],
      [
        'Cơ cấu lớn / vừa / micro',
        (v) =>
          `${countLabel(v.large_count)} / ${countLabel(v.medium_count)} / ${countLabel(v.micro_count)}`,
      ],
      ['Nền tảng', (v) => e(v.platform)],
      ['Định dạng', (v) => e(v.format)],
      ['Phí KOC', (_, c) => moneyOrUnknown(c.fees)],
      ['Sản xuất', (_, c) => moneyOrUnknown(c.production)],
      ['Quảng cáo', (_, c) => moneyOrUnknown(c.ads)],
      [
        'Chi phí theo giả định',
        (_, c) =>
          `<span class="${all.length > 1 && complete && c.total === lowest ? 'scenario-lowest' : ''}">${moneyOrUnknown(c.total)}</span>`,
      ],
      ['Dư / thiếu', (_, c) => moneyOrUnknown(c.balance)],
    ];
    main.querySelector('#scenario-comparison').innerHTML = table(
      ['Tiêu chí', ...all.map((v) => v.name)],
      lines.map(([title, render]) => [
        title,
        ...all.map((v, i) => render(v, costs[i])),
      ]),
    );
    const selected =
      this.data.campaign.metadata?.selected_scenario_id === d.id && d.id;
    main.querySelector('#scenario-selection').innerHTML =
      `<div class="scenario-selection"><span>${selected ? 'Phương án đã được chọn để gửi duyệt.' : 'Chưa chọn phương án này để gửi duyệt.'}</span><button class="btn" data-scenario-action="select" ${!this.canEdit || !d.id || this.dirty() || selected ? 'disabled' : ''} title="${this.dirty() ? 'Lưu thay đổi trước khi chọn' : 'Chọn phương án gửi duyệt'}">${icon('check')}${selected ? 'Đã chọn gửi duyệt' : 'Chọn phương án để gửi duyệt'}</button></div>`;
    const form = main.querySelector('#scenario-editor');
    form.elements.ads_percent.setCustomValidity(
      Number(d.koc_percent) + Number(d.ads_percent) > 100
        ? 'Tổng phân bổ không được vượt 100%.'
        : '',
    );
    form.elements.cost_source.required = [
      'large_fee_million',
      'medium_fee_million',
      'micro_fee_million',
      'production_cost_million',
    ].some((k) => d[k] != null);
    this.updateForecast();
    icons();
  }
  capture(event) {
    if (
      !this.active() ||
      this.saving ||
      !this.canEdit ||
      !event.target.closest('#scenario-editor')
    )
      return;
    const input = event.target,
      key = input.dataset.scenarioRange || input.name;
    if (!key || !(key in this.draft)) return;
    this.draft[key] = numeric.has(key)
      ? optionalNumber(readNumericInput(input))
      : input.value;
    if (key === 'estimated_cost_million') {
      const amount=this.main.querySelector('[name=estimated_cost_million]');
      if(amount!==input)setNumericInput(amount,this.draft[key]);
      const range = this.main.querySelector(
        '[data-scenario-range=estimated_cost_million]',
      );
      range.max = Math.max(
        200,
        Number(this.draft[key]) || 0,
        Number(this.data.campaign.total_budget_million),
      );
      range.value = String(this.draft[key]??'');
    }
    this.update();
  }
  redraw() {
    this.main.querySelector('#workbench-body').innerHTML = this.render();
    this.mount();
  }
  async click(event) {
    if (!this.active()) return;
    const open = event.target.closest('[data-scenario-open]');
    if (open) {
      if ((open.dataset.scenarioOpen || null) === this.activeId) return;
      if (!this.canLeave()) return;
      const row = this.data.flow.scenarios.find(
        (r) => r.id === open.dataset.scenarioOpen,
      );
      this.activeId = row?.id || null;
      this.draft = scenarioDraft(row, this.data.campaign);
      this.baseline = JSON.stringify(this.draft);
      this.redraw();
      return;
    }
    const step = event.target.closest('[data-scenario-step]');
    if (step && this.canEdit && !this.saving) {
      const key = step.dataset.scenarioStep;
      this.draft[key] = Math.max(
        0,
        Math.min(1000, Number(this.draft[key]) + Number(step.dataset.delta)),
      );
      this.main.querySelector(`[name="${key}"]`).value = this.draft[key];
      this.update();
      return;
    }
    const action = event.target.closest('[data-scenario-action]')?.dataset
      .scenarioAction;
    if (!action || this.saving) return;
    if (action === 'reset' || action === 'reload') {
      if (!this.canLeave()) return;
      await this.changed();
      return;
    }
    if (!this.canEdit) return;
    if (action === 'new' || action === 'clone') {
      if (this.data.flow.scenarios.length >= 3) return;
      const copy = action === 'clone' ? structuredClone(this.draft) : null;
      if (action === 'new' && !this.canLeave()) return;
      this.discard();
      this.activeId = null;
      this.draft = copy
        ? { ...copy, id: null, name: copy.name.slice(0, 148) + ' - bản sao' }
        : scenarioDraft(null, this.data.campaign);
      this.baseline = JSON.stringify(this.draft);
      this.explicitNew = true;
      this.redraw();
      return;
    }
    if (action === 'select' && this.draft.id && !this.dirty())
      await this.command('scenario_select', { id: this.draft.id });
    if (
      action === 'delete' &&
      this.draft.id &&
      confirm(
        'Xóa phương án này? Nếu đang được chọn gửi duyệt, lựa chọn đó cũng được gỡ.',
      )
    )
      await this.command('scenario_delete', { id: this.draft.id });
  }
  async save() {
    if (!this.canEdit || this.saving) return;
    if (!validateNumericForm(this.main.querySelector('#scenario-editor'))||!this.main.querySelector('#scenario-editor').reportValidity()) return;
    await this.command('scenario_save', structuredClone(this.draft));
  }
  async command(action, payload) {
    const key = JSON.stringify({ action, payload });
    if (this.pending?.key !== key)
      this.pending = {
        key,
        body: {
          action,
          payload,
          request_id: crypto.randomUUID(),
          expected_updated_at: this.data.flow.campaign.updated_at,
        },
      };
    this.saving = true;
    const form = this.main.querySelector('#scenario-editor');
    form.inert = true;
    this.main
      .querySelector('#scenario-workbench')
      .setAttribute('aria-busy', 'true');
    try {
      const result = await api(
        `/api/v1/studio/campaigns/${this.data.campaign.id}/commands`,
        { method: 'POST', data: this.pending.body },
      );
      this.activeId =
        action === 'scenario_delete'
          ? null
          : result.scenario_id || this.draft.id;
      this.discard();
      toast(
        action === 'scenario_save'
          ? 'Đã lưu phương án.'
          : action === 'scenario_select'
            ? 'Đã chọn phương án gửi duyệt.'
            : 'Đã xóa phương án.',
      );
      await this.changed();
    } catch (error) {
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      const box = this.main.querySelector('#scenario-error');
      if (box) {
        box.hidden = false;
        box.innerHTML =
          e(error.message) +
          (error.status === 409
            ? '<br><button type="button" class="btn o s" data-scenario-action="reload">Tải bản mới</button>'
            : '');
        box.scrollIntoView({ block: 'nearest' });
      }
    } finally {
      this.saving = false;
      if (form.isConnected) form.inert = false;
      this.main
        .querySelector('#scenario-workbench')
        ?.removeAttribute('aria-busy');
    }
  }
}
