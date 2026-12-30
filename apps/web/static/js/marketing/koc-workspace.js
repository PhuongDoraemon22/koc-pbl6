import { api, escape as e, icons, toast } from '../ui.js';
import { money, number, table, empty, heading } from './components.js';
import { planningStates } from './campaign-insights.js';
import { defaults, cleanQuery, stages, groups, localDay } from './koc-model.js';
import { recent, similarPanel, viewsPerPost, updateQuotePlanner } from './koc-evidence.js';
import {
  icon,
  avatar,
  button,
  tool,
  filters,
  card,
  scatter,
  comparison,
  shortlist,
  relationships,
  profileContent,
} from './koc-views.js';

function qualitySignals(profile) {
  const source = profile.metadata?.source_metrics || {};
  const count = (value) => Number.isFinite(Number(value)) && Number(value) > 0 ? Number(value) : 0;
  const samples = count(source.er_sample_count);
  const recent = count(source.observed_posts_90d);
  const fallback = source.history_fallback === true;
  const band = !fallback && samples >= 10 ? 3 : !fallback && samples > 0 ? 2 : samples > 0 ? 1 : 0;
  const audience = profile.audience || {};
  const audienceFields = ['gender', 'age', 'location'].filter((key) =>
    audience[key] && typeof audience[key] === 'object' && Object.keys(audience[key]).length,
  ).length;
  return [band, samples, recent, audienceFields, profile.avg_fee_million == null ? 0 : 1,
    Number(profile.engagement_rate) || 0, Number(profile.follower_count) || 0];
}

function sortByDataQuality(rows) {
  return [...rows].sort((a, b) => {
    const left = qualitySignals(a), right = qualitySignals(b);
    for (let i = 0; i < left.length; i += 1) {
      if (left[i] !== right[i]) return right[i] - left[i];
    }
    return String(a.id).localeCompare(String(b.id));
  });
}

class KocForms {
  constructor(workspace) {
    this.w = workspace;
    this.dialog = document.createElement('dialog');
    this.dialog.className = 'card koc-edit-dialog';
    document.body.append(this.dialog);
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.close();
    });
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('[data-koc-form-close]')) this.close();
      if (event.target.closest('[data-koc-form-reload]')) {
        if (this.close()) this.w.refresh();
      }
    });
    this.dialog.addEventListener('submit', (event) => {
      event.preventDefault();
      this.submit();
    });
  }
  dirty() {
    return (
      this.dialog.open &&
      this.baseline !==
        JSON.stringify([...new FormData(this.dialog.querySelector('form'))])
    );
  }
  canLeave() {
    return (
      !this.dialog.open ||
      (!this.w.busy &&
        (!this.dirty() || confirm('Có thay đổi chưa lưu. Bỏ thay đổi?')))
    );
  }
  close(force = false) {
    if (!force && !this.canLeave()) return false;
    this.dialog.close();
    this.pending = null;
    return true;
  }
  open(action, initial = {}) {
    if (!this.close()) return;
    this.w.closeProfile();
    this.action = action;
    this.initial = structuredClone(initial);
    const w = this.w,
      options = (items, current) =>
        items
          .map(
            ([v, l]) =>
              `<option value="${e(v ?? '')}" ${String(v ?? '') === String(current ?? '') ? 'selected' : ''}>${e(l)}</option>`,
          )
          .join('');
    const field = (key, label, type = 'text', extra = '') =>
      `<label>${label}<input class="inp" name="${key}" type="${type}" value="${e(initial[key] ?? '')}" ${extra}></label>`;
    const select = (key, label, items) =>
      `<label>${label}<select class="inp" name="${key}">${options(items, initial[key])}</select></label>`;
    const area = (key, label, required = false) =>
      `<label>${label}<textarea class="inp" name="${key}" maxlength="3000" rows="4" ${required ? 'required' : ''}>${e(initial[key] || '')}</textarea></label>`;
    let title, body;
    if (action === 'crm_save') {
      title = 'Quan hệ KOC';
      body =
        select('stage', 'Giai đoạn', stages) +
        select('owner_id', 'Người phụ trách', [
          ['', 'Chưa giao'],
          ...w.hub.members
            .filter((m) => m.role === 'marketing' && m.is_active)
            .map((m) => [m.id, m.full_name]),
        ]) +
        select('health', 'Sức khỏe quan hệ', [
          ['', 'Chưa đánh giá'],
          ...[1, 2, 3, 4, 5].map((n) => [n, `${n}/5`]),
        ]) +
        field('next_contact_at', 'Hẹn liên hệ tiếp', 'date') +
        area('notes', 'Ghi chú quan hệ');
    } else if (action === 'crm_contact') {
      title = 'Ghi nhận liên hệ';
      body =
        area('note', 'Nội dung trao đổi', true) +
        field('next_contact_at', 'Hẹn liên hệ tiếp', 'date');
    } else if (action === 'shortlist_bulk') {
      title = `Danh sách KOC · ${initial.ids.length}`;
      body =
        select('group_type', 'Nhóm', groups) +
        area('notes', 'Ghi chú / lý do giữ KOC');
    } else if (action === 'shortlist_swap') {
      title = 'Thay KOC bằng dự phòng';
      body =
        select(
          'main_id',
          'KOC nhóm chính',
          w.manual.kocs
            .filter((k) => k.group_type === 'main')
            .map((k) => [k.id, k.display_name]),
        ) +
        select(
          'backup_id',
          'KOC dự phòng',
          w.manual.kocs
            .filter((k) => k.group_type === 'backup')
            .map((k) => [k.id, k.display_name]),
        );
    } else return;
    this.version = action.startsWith('shortlist_')
      ? w.manual.campaign.updated_at
      : w.hub.version;
    this.campaign = action.startsWith('shortlist_')
      ? w.manual.campaign.id
      : null;
    this.dialog.innerHTML = `<div class="studio-section-title"><h2>${title}</h2><button type="button" class="studio-icon" data-koc-form-close aria-label="Đóng" title="Đóng">${icon('x')}</button></div><form>${body}<p class="form-error" id="koc-form-error" role="alert" hidden></p><div class="campaign-row-actions"><button class="btn" type="submit">${icon('save')}Lưu</button><button class="btn o" type="button" data-koc-form-close>Hủy</button></div></form>`;
    this.baseline = JSON.stringify([
      ...new FormData(this.dialog.querySelector('form')),
    ]);
    this.dialog.showModal();
    icons();
  }
  async submit() {
    if (this.w.busy) return;
    const form = this.dialog.querySelector('form');
    if (!form.reportValidity()) return;
    const values = Object.fromEntries(new FormData(form)),
      payload = { ...this.initial, ...values };
    if (this.action === 'crm_save') {
      payload.health = values.health ? Number(values.health) : null;
      payload.owner_id = values.owner_id || null;
    }
    if ('next_contact_at' in values)
      payload.next_contact_at = values.next_contact_at
        ? `${values.next_contact_at}T09:00:00+07:00`
        : null;
    delete payload.display_name;
    const body = {
      action: this.action,
      payload,
      campaign_id: this.campaign,
      expected_updated_at: this.version,
    };
    if (this.pending?.key !== JSON.stringify(body))
      this.pending = {
        key: JSON.stringify(body),
        body: { ...body, request_id: crypto.randomUUID() },
      };
    form.inert = true;
    try {
      await this.w.send(this.pending.body);
      this.close(true);
      await this.w.refresh();
      toast('Đã lưu thay đổi.');
    } catch (error) {
      const target = this.dialog.querySelector('#koc-form-error');
      target.hidden = false;
      target.innerHTML =
        e(error.message) +
        (error.status === 409
          ? '<br><button type="button" class="btn o s" data-koc-form-reload>Tải bản mới</button>'
          : '');
    } finally {
      form.inert = false;
    }
  }
}

export class KocWorkspace {
  constructor(parent) {
    this.parent = parent;
    this.main = parent.main;
    this.query = defaults();
    this.mode = 'discover';
    this.layout = 'cards';
    this.crmView = 'board';
    this.crmFilters = {};
    this.selected = new Map();
    this.compared = new Map();
    this.chartAxis = 'auto';
    this.chartRows = null;
    this.chartRowsKey = '';
    this.forms = new KocForms(this);
    this.request = 0;
    this.main.addEventListener('click', (event) => this.click(event));
    this.main.addEventListener('submit', (event) => {
      if (event.target.id === 'koc-search-form') {
        event.preventDefault();
        this.readFilters();
        this.query.page = 1;
        this.fetch();
      }
    });
    this.main.addEventListener('change', (event) => this.change(event));
    this.main.addEventListener('input', event => {
      if (event.target.matches('#koc-comparison [data-target-cpm]'))
        updateQuotePlanner(event.target, [...this.compared.values()]);
    });
    this.main.addEventListener('keydown', (event) => {
      if (
        event.target.matches('g[data-koc], g[data-koc-cluster]') &&
        ['Enter', ' '].includes(event.key)
      ) {
        event.preventDefault();
        event.target.dispatchEvent(new MouseEvent('click',{bubbles:true}));
      }
    });
    this.main.addEventListener('dragstart', (event) => {
      const item = event.target.closest(
        '[data-shortlist-id],[data-relationship-id]',
      );
      if (!item || this.busy) return;
      event.dataTransfer.setData(
        'application/json',
        JSON.stringify({
          campaign: this.manual?.campaign.id,
          id: item.dataset.shortlistId,
          koc: item.dataset.kocId,
          relation: item.dataset.relationshipId,
        }),
      );
    });
    this.main.addEventListener('dragover', (event) => {
      if (event.target.closest('[data-koc-drop],[data-crm-drop]'))
        event.preventDefault();
    });
    this.main.addEventListener('drop', (event) => this.drop(event));
    window.addEventListener('beforeunload', (event) => {
      if (this.busy || this.forms.dirty()) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
  }
  async bind(data, hub) {
    this.chartRows = null;
    this.chartPending = null;
    this.recommendedRows = null;
    this.recommendationContext = null;
    this.chartSource = 'catalogue';
    if (this.manual?.campaign.id !== data.manual?.campaign.id){
      this.selected.clear();
      this.chartAxis='auto';
      this.compared.clear();
    }
    this.data = data;
    this.hub = hub;
    this.manual = data.manual;
    this.profiles = new Map(
      [...(data.koc_profiles || []), ...(hub.koc_profiles || [])].map((k) => [
        k.id,
        k,
      ]),
    );
    this.canShortlist =
      !!this.manual?.can_manage &&
      planningStates.includes(this.manual.campaign.status);
  }
  active() {
    return !!this.main.querySelector('#koc-workspace');
  }
  canLeave(discard = true) {
    if (!this.active() && !this.forms.dialog.open) return true;
    if (this.busy || !this.forms.canLeave()) return false;
    if (discard) {
      this.forms.close(true);
      this.closeProfile();
    }
    return true;
  }
  closeProfile() {
    this.main.querySelector('#koc-profile-dialog')?.close();
  }
  async refresh() {
    this.pending = null;
    this.selected.clear();
    this.parent.clear();
    await this.parent.render(this.parent.current, this.parent.snapshot);
  }
  mount(tab) {
    this.tab = tab;
    this.render();
  }
  render() {
    const target = this.main.querySelector('#workbench-body');
    target.innerHTML = `<div id="koc-workspace"><p id="koc-error" class="form-error" role="alert" hidden></p><div id="koc-workspace-body"></div><dialog class="card koc-profile-dialog" id="koc-profile-dialog"></dialog></div>`;
    const body = target.querySelector('#koc-workspace-body');
    if (this.tab === 'shortlist') body.innerHTML = shortlist(this);
    else if (this.tab === 'relationships') body.innerHTML = relationships(this);
    else {
      body.innerHTML = `<div class="tabs koc-directory-tabs">${[
        ['discover', 'Khám phá'],
        ['followed', 'Đang theo dõi'],
        ['hidden', 'Đã ẩn'],
        ['saved', 'Tìm kiếm đã lưu'],
      ]
        .map(([v, l]) =>
          button('mode', l, v, '', `aria-pressed="${this.mode === v}"`),
        )
        .join('')}</div>${
        this.mode === 'saved'
          ? this.savedMarkup()
          : `${filters(this.query, this.result?.facets)}<div id="koc-filter-chips"></div><div class="koc-directory-toolbar"><label>Xếp theo<select class="inp" data-koc-sort>${[
              ['quality', 'Đủ dữ liệu gần đây'],
              ['followers', 'Theo dõi'],
              ['engagement', 'Tương tác có nguồn'],
              ['fee', 'Phí thấp'],
              ['name', 'Tên KOC'],
            ]
              .map(
                ([v, l]) =>
                  `<option value="${v}" ${this.query.sort === v ? 'selected' : ''}>${l}</option>`,
              )
              .join(
                '',
              )}</select></label><div>${tool('layout', 'Dạng thẻ', 'cards', 'layout-grid', `aria-pressed="${this.layout === 'cards'}"`)}${tool('layout', 'Dạng bảng', 'table', 'list', `aria-pressed="${this.layout === 'table'}"`)}</div></div><section class="card koc-section koc-price-map-section" aria-label="Bản đồ so sánh KOC"><div id="koc-price-map"><p role="status">Đang tải dữ liệu bản đồ...</p></div></section><div id="koc-directory-results" aria-live="polite"></div><div id="koc-directory-pages" class="studio-pagination"></div><div id="koc-bulk-bar"></div>`
      }<section id="koc-comparison" class="koc-section"></section>`;
      this.paintComparison();
      if (this.mode !== 'saved') this.fetch();
    }
    if (this.tab === 'discover' && this.mode === 'discover')
      this.parent.ai?.mount(target, { mode: 'discover', campaign: this.parent.data?.campaign });
    if(this.mode==='discover')target.querySelector('.koc-filter-details')?.removeAttribute('open');
    icons();
  }
  savedMarkup() {
    return table(
      ['Tên tìm kiếm', 'Điều kiện', ''],
      this.hub.searches.map((s) => [
        e(s.name),
        e(
          this.filterLabels(cleanQuery(s.filters))
            .map((x) => x.label)
            .join(' · ') || 'Không lọc',
        ),
        button('apply-search', 'Áp dụng', s.id, 'search') +
          tool('delete-search', 'Xóa tìm kiếm', s.id, 'trash-2'),
      ]),
    );
  }
  readFilters() {
    const form = this.main.querySelector('#koc-search-form');
    if (!form) return;
    const f = new FormData(form);
    for (const key of [
      'search',
      'region',
      'tone',
      'audience_gender',
      'audience_age',
    ])
      this.query[key] = f.get(key) || '';
    for (const key of ['platforms', 'categories', 'tiers'])
      this.query[key] = f.getAll(key);
    this.query.max_fee =
      f.get('max_fee') === '' ? null : Number(f.get('max_fee'));
    this.query.min_er = Number(f.get('min_er'));
    this.query.cooperated = f.has('cooperated');
    this.query.no_open_risks = f.has('no_open_risks');
    this.query.platform = '';
    this.query.category = '';
  }
  filterLabels(q = this.query) {
    const labels = [];
    for (const key of ['platforms', 'categories', 'tiers'])
      q[key].forEach((v) =>
        labels.push({
          key,
          value: v,
          label:
            { large: 'KOC lớn', medium: 'KOC vừa', micro: 'Micro-KOC' }[v] || v,
        }),
      );
    for (const [key, label] of [
      ['search', 'Tên/thẻ'],
      ['region', 'Khu vực'],
      ['tone', 'Giọng điệu'],
      ['max_fee', 'Phí tối đa'],
      ['min_er', 'Tương tác có nguồn tối thiểu'],
      ['cooperated', 'Đã có hợp tác'],
      ['no_open_risks', 'Không cảnh báo mở'],
      ['audience_gender', 'Khán giả'],
      ['audience_age', 'Nhóm tuổi'],
    ])
      if (
        q[key] !== '' &&
        q[key] !== null &&
        q[key] !== false &&
        (q[key] !== 0 || key === 'max_fee')
      )
        labels.push({
          key,
          label:
            typeof q[key] === 'boolean'
              ? label
              : `${label}: ${{ female: 'Nữ từ 70%', male: 'Nam từ 60%' }[q[key]] || q[key]}`,
        });
    return labels;
  }
  async fetch() {
    const target = this.main.querySelector('#koc-directory-results');
    if (!target) return;
    const request = ++this.request;
    target.innerHTML =
      '<div class="studio-loading" role="status">Đang tìm KOC...</div>';
    this.main.querySelector('#koc-directory-pages').innerHTML = '';
    try {
      const requestQuery = { ...this.query, mode: this.mode };
      if (requestQuery.sort === 'quality') requestQuery.sort = 'followers';
      const result = await api('/api/v1/studio/kocs/search', {
        method: 'POST',
        data: requestQuery,
      });
      if (request !== this.request || !target.isConnected) return;
      if (result.schema_version !== 2)
        throw new Error(
          'Cần chạy 012_koc_workspace.sql để bật bộ lọc KOC mới.',
        );
      this.result = result;
      this.query.page = result.page;
      const chartKey = JSON.stringify({ ...this.query, page: 1, mode: this.mode });
      const chartReady = this.chartRowsKey === chartKey &&
        Array.isArray(this.chartRows) && this.chartRows.length === result.total;
      if (!chartReady) {
        this.chartRows = null;
        this.chartLoadFailed = false;
        this.qualitySortUnavailable = false;
        this.chartRowsKey = chartKey;
      }
      if (chartReady && this.query.sort === 'quality') {
        const start = (result.page - 1) * 12;
        result.items = this.chartRows.slice(start, start + 12);
      }
      for (const row of result.items) this.profiles.set(row.id, row);
      if (this.query.sort === 'quality' && !chartReady && result.total > 0) {
        this.result = result;
        this.query.page = result.page;
        target.innerHTML = '<div class="studio-loading" role="status">Đang xếp hồ sơ theo số liệu gần đây...</div>';
        this.chartPending = this.loadChartRows(result, request, chartKey);
        return;
      }
      this.paintResults();
      this.chartPending = chartReady ? null : this.loadChartRows(result, request, chartKey);
    } catch (error) {
      if (request !== this.request || !target.isConnected) return;
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      target.innerHTML =
        empty(error.message) + button('retry', 'Thử lại', '', 'refresh-cw');
      icons();
    }
  }
  async loadChartRows(firstPage, request, chartKey) {
    if (firstPage.items.length === firstPage.total) {
      this.chartRows = this.query.sort === 'quality'
        ? sortByDataQuality(firstPage.items)
        : firstPage.items;
      this.chartRowsKey = chartKey;
      this.chartLoadFailed = false;
      if (this.query.sort === 'quality' && this.result) {
        this.result.items = this.chartRows;
        this.qualitySortUnavailable = false;
        this.paintResults();
      } else this.paintChart();
      return;
    }
    const query = {
      ...this.query,
      page_size: 100,
      sort: this.query.sort === 'quality' ? 'followers' : this.query.sort,
    };
    const pageCount = Math.ceil(firstPage.total / query.page_size);
    const mode = this.mode;
    const pagesByNumber = new Map();
    try {
      for (let start = 1; start <= pageCount; start += 2) {
        if (request !== this.request || chartKey !== this.chartRowsKey) return;
        const pages = Array.from(
          { length: Math.min(2, pageCount - start + 1) },
          (_, index) => start + index,
        );
        const results = await Promise.all(
          pages.map((page) => api('/api/v1/studio/kocs/search', {
            method: 'POST',
            data: { ...query, page, mode },
          })),
        );
        if (request !== this.request || chartKey !== this.chartRowsKey) return;
        for (const result of results) {
          if (result.schema_version !== 2 || result.page_size !== query.page_size || result.total !== firstPage.total)
            throw new Error('Danh mục vừa thay đổi.');
          pagesByNumber.set(result.page, result.items);
        }
      }
      const rows = [...pagesByNumber].sort(([a], [b]) => a - b).flatMap(([, page]) => page);
      if (new Set(rows.map(k => k.id)).size !== firstPage.total)
        throw new Error('Cần tải lại danh mục để so sánh.');
      this.chartRows = this.query.sort === 'quality' ? sortByDataQuality(rows) : rows;
      for (const row of rows) this.profiles.set(row.id, row);
      this.chartLoadFailed = false;
      if (this.query.sort === 'quality' && this.result) {
        const pageCount = Math.max(1, Math.ceil(this.result.total / 12));
        this.result.page = Math.min(this.query.page, pageCount);
        this.query.page = this.result.page;
        const start = (this.result.page - 1) * 12;
        this.result.items = this.chartRows.slice(start, start + 12);
        this.qualitySortUnavailable = false;
        this.paintResults();
      } else this.paintChart();
    } catch {
      if (request !== this.request || chartKey !== this.chartRowsKey) return;
      this.chartLoadFailed = true;
      if (this.query.sort === 'quality' && this.result) {
        this.qualitySortUnavailable = true;
        this.paintResults();
      } else this.paintChart();
    }
  }
  paintResults() {
    const result = this.result,
      target = this.main.querySelector('#koc-directory-results');
    if (!target) return;
    const summary = `<dl class="koc-summary"><div><dt>KOC phù hợp bộ lọc</dt><dd>${number(result.total)}</dd></div><div><dt>Phí tham khảo trung bình</dt><dd>${money(result.summary.avg_fee)}</dd><small>${result.summary.fee_count} hồ sơ có phí</small></div><div><dt>Tương tác trung bình</dt><dd>${result.summary.avg_er == null ? 'Chưa có' : number(result.summary.avg_er) + '%'}</dd><small>${result.summary.er_count} hồ sơ có số liệu tương tác</small></div><div><dt>Có cảnh báo đang mở</dt><dd>${number(result.summary.with_risks)}</dd></div></dl>`;
    const qualityNote = this.query.sort === 'quality'
      ? `<p class="studio-muted">${this.qualitySortUnavailable
        ? 'Chưa tải đủ danh mục để xếp theo độ đầy đủ; danh sách hiện sắp theo lượng người theo dõi. Hãy thử tải lại.'
        : 'Ưu tiên hồ sơ có mẫu tương tác công khai gần đây và đủ bài hơn; đây là độ đầy đủ của dữ liệu quan sát, không khẳng định đã đủ PP, CES, PF hay Fit.'}</p>`
      : '';
    target.innerHTML =
      summary + qualityNote +
      (this.layout === 'cards'
        ? `<div class="workbench-cards">${result.items.map((k) => card(k, this)).join('') || empty('Chưa có KOC phù hợp bộ lọc.')}</div>`
        : table(
            [
              'Chọn',
              'KOC',
              'Nền tảng',
              'Ngành',
              'Xem/bài',
              'Theo dõi',
              'Tương tác có nguồn',
              'Phí',
              '',
            ],
            result.items.map((k) => [
              `<input type="checkbox" data-koc-select="${k.id}" ${this.selected.has(k.id) ? 'checked' : ''} aria-label="Chọn ${e(k.display_name)}">`,
              e(k.display_name),
              e(k.platform),
              e(k.categories.join(', ')),
              viewsPerPost(k) == null ? '—' : number(Math.round(viewsPerPost(k))),
              number(k.follower_count),
              k.engagement_rate == null
                ? 'Chưa có'
                : number(k.engagement_rate) + '%',
              k.avg_fee_million == null ? 'Cần hỏi giá' : money(k.avg_fee_million),
              button('profile', 'Hồ sơ', k.id, 'user-round') +
                tool('compare', 'So sánh', k.id, 'scale') +
                (this.canShortlist
                  ? tool('add', 'Thêm vào danh sách chọn', k.id, 'user-plus')
                  : '') +
                tool('watch', 'Theo dõi', k.id, 'heart') +
                tool(
                  'hide',
                  this.mode === 'hidden' ? 'Khôi phục' : 'Ẩn',
                  k.id,
                  this.mode === 'hidden' ? 'eye' : 'eye-off',
                ),
            ]),
          ));
    target.querySelectorAll('.directory-koc').forEach((card,index)=>{
      const metrics=result.items[index]?.metadata?.source_metrics;
      if(!metrics)return;
      const note=document.createElement('p');note.className='studio-muted koc-source-note';
      note.textContent = metrics.history_fallback
        ? `${metrics.observed_posts_90d || 0} bài quan sát trong 90 ngày · tỷ lệ tương tác từ ${metrics.er_sample_count || 0} bài lịch sử có nguồn. Đọc ngày đăng trước khi so sánh.`
        : metrics.er_sample_count
          ? `${metrics.observed_posts_90d ?? metrics.er_sample_count} bài quan sát trong 90 ngày · tỷ lệ tương tác tính từ ${metrics.er_sample_count} bài${metrics.er_sample_count < 10 ? ' · Mẫu tương tác còn ít' : ''}.`
          : `${metrics.observed_posts_90d || 0} bài quan sát trong 90 ngày · Chưa có bài đủ số liệu tương tác.`;
      card.querySelector('.koc-result-region')?.after(note);
    });
    this.main.querySelector('#koc-directory-pages').innerHTML =
      `<span>${number(result.total)} KOC · Trang ${result.page}/${Math.max(1, Math.ceil(result.total / 12))}</span><div>${tool('page', 'Trang trước', '-1', 'chevron-left', result.page === 1 ? 'disabled' : '')}${tool('page', 'Trang sau', '1', 'chevron-right', result.page * 12 >= result.total ? 'disabled' : '')}</div>`;
    this.paintChart();
    this.main.querySelector('#koc-filter-chips').innerHTML = this.filterLabels()
      .map((f, i) => button('remove-filter', f.label, String(i), 'x'))
      .join('');
    // Facets come from the complete catalogue, not only the current result page.
    const previous = this.main.querySelector('#koc-search-form');
    const filtersOpen=previous.querySelector('details')?.open;
    previous.outerHTML = filters(this.query, result.facets);
    this.main.querySelector('#koc-search-form details').open=!!filtersOpen;
    const category=this.main.querySelector('[data-assist-form=recommend] [name=category]');
    if(category){
      const current=category.value,values=[...new Set([current,...(result.facets?.categories||[])].filter(Boolean))];
      category.innerHTML='<option value="">Tất cả ngành hàng</option>'+values.map(value=>`<option value="${e(value)}" ${value===current?'selected':''}>${e(value)}</option>`).join('');
    }
    this.paintBulk();
    icons();
  }
  paintBulk() {
    const target = this.main.querySelector('#koc-bulk-bar');
    if (!target) return;
    target.innerHTML =
      `<div class="koc-bulk-select">${button('select-page', 'Chọn trang này', '', 'list-checks')}${this.selected.size ? button('select-clear', 'Bỏ chọn', '', 'x') : ''}</div>` +
      (this.selected.size
        ? `<div class="koc-bulk-actions"><b>Đã chọn ${this.selected.size}/50 KOC</b>${this.canShortlist ? button('add-selected', 'Thêm vào danh sách chọn', '', 'user-plus') : ''}${button('compare-selected', 'So sánh', '', 'scale')}${button('watch-selected', 'Theo dõi', '', 'heart')}${button(this.mode === 'hidden' ? 'restore-selected' : 'hide-selected', this.mode === 'hidden' ? 'Khôi phục' : 'Ẩn', '', 'eye-off')}</div>`
        : '');
    icons();
  }
  paintChart() {
    const target=this.main.querySelector('#koc-price-map');
    if(target&&this.result){
      const ai=this.chartSource==='ai'&&this.recommendedRows;
      const switcher=this.recommendedRows?`<div class="campaign-row-actions" role="group" aria-label="Nguồn dữ liệu bản đồ"><button type="button" class="btn o s" data-koc="chart-source" data-id="catalogue" aria-pressed="${!ai}">Trang danh sách</button><button type="button" class="btn o s" data-koc="chart-source" data-id="ai" aria-pressed="${!!ai}">KOC vừa được AI gợi ý</button></div>`:'';
      const complete=!ai&&Array.isArray(this.chartRows)&&this.chartRowsKey===JSON.stringify({...this.query,page:1,mode:this.mode})&&this.chartRows.length===this.result.total;
      const rows = ai ? this.recommendedRows : complete ? this.chartRows : this.result.items;
      const ranked = rows.filter(k => recent(k) && k.engagement_rate != null)
        .sort((a, b) => b.engagement_rate - a.engagement_rate);
      const rail = ranked.length ? `<div class="koc-rail"><b>Tương tác cao trong ${ranked.length} kênh đủ 10 bài gần đây</b>
        ${ranked.slice(0, 3).map(k => button('profile', `${k.display_name} · ${number(k.engagement_rate)}%`, k.id)).join('')}
        ${ranked.length > 1 ? button('compare-recent', 'So sánh nhóm này', '', 'scale') : ''}</div>` : '';
      this.recentRows = ranked.slice(0, 3);
      target.innerHTML=switcher+rail+scatter(rows,{axis:this.chartAxis,
        total:ai?this.recommendedRows.length:this.result.total,
        loading:!ai&&!complete&&!this.chartLoadFailed,
        partial:!ai&&!complete&&this.chartLoadFailed,
        scopeLabel:ai?'nhóm vừa được AI gợi ý':'kết quả đang lọc',
        shortlisted:new Set((this.manual?.kocs||[]).map(k=>k.koc_id))});
    }
  }
  async discoveryScope() {
    if (this.mode !== 'discover' || this.tab !== 'discover') return {};
    const request = this.request;
    await this.chartPending;
    if (request !== this.request) throw new Error('Bộ lọc vừa thay đổi. Hãy tìm lại với danh sách mới.');
    const complete = this.mode === 'discover' && this.tab === 'discover'
      && this.chartRowsKey === JSON.stringify({ ...this.query, page: 1, mode: this.mode })
      && this.chartRows?.length === this.result?.total;
    if (!complete) {
      if (this.chartLoadFailed) throw new Error('Chưa tải đủ danh mục. Bấm Tìm KOC để tải lại trước khi so sánh.');
      throw new Error('Danh mục đang cập nhật. Vui lòng thử lại khi danh sách đã tải xong.');
    }
    if (!this.chartRows.length) throw new Error('Danh sách hiện tại trống. Hãy nới bộ lọc Khám phá trước khi tìm bằng AI.');
    if (this.chartRows.length > 500) throw new Error('Hãy lọc xuống tối đa 500 KOC để đối chiếu toàn bộ danh sách.');
    return { candidate_ids: this.chartRows.map(row => row.id) };
  }
  showRecommendations(rows, context){
    this.recommendationContext = context;
    this.recommendedRows=rows.filter(row => row.matches_preferred_category !== false)
      .map(row=>({...row,avg_fee_million:row.fee_million,metadata:{source_metrics:row.source_metrics}}));
    if (!this.recommendedRows.length) {
      this.recommendedRows = null;
      this.chartSource = 'catalogue';
      this.paintChart();
      this.paintComparison();
      return;
    }
    this.chartSource='ai';this.chartAxis='auto';this.paintChart();this.paintComparison();
  }
  paintComparison() {
    const target = this.main.querySelector('#koc-comparison');
    if (target) target.innerHTML = comparison([...this.compared.values()], this.recommendedRows);
    icons();
  }
  compareGroup(rows) {
    if (!rows?.length) return;
    this.compared = new Map(rows.slice(0, 3).map(k => [k.id, this.profiles.get(k.id) || k]));
    this.closeProfile();
    this.paintComparison();
    if (this.result && this.tab === 'discover' && this.mode !== 'saved') this.paintResults();
    this.main.querySelector('#koc-comparison')?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }
  async findSimilar(trigger, id) {
    const target = this.main.querySelector('#koc-similar');
    if (!target || this.profileId !== id) return;
    trigger.disabled = true;
    target.textContent = 'Đang đối chiếu các bài có nguồn…';
    try {
      const data = await api(`/api/v1/ai/kocs/${id}/similar`, {
        method: 'POST', data: {
          ...await this.discoveryScope(),
          recent_only: !!this.main.querySelector('[data-assist-form=recommend] [name=recent_only]')?.checked,
        },
      });
      if (!target.isConnected || this.profileId !== id) return;
      this.neighbours = data.items.map(k => ({ ...k, avg_fee_million: k.fee_million }));
      target.innerHTML = similarPanel(data);
      icons();
    } catch (error) {
      if (target.isConnected) target.textContent = error.message;
    } finally {
      trigger.disabled = false;
    }
  }
  async openProfile(id,{ai=false}={}) {
    const dialog = this.main.querySelector('#koc-profile-dialog');
    if (!dialog) return;
    this.profileId = id;
    this.profileContext = ai || this.recommendedRows?.some(row => row.id === id)
      ? this.recommendationContext : null;
    this.neighbours = [];
    this.profileTab = ai?'ai':'overview';
    dialog.innerHTML = empty('Đang tải hồ sơ...');
    if (!dialog.open) dialog.showModal();
    try {
      const data = await api(
        `/api/v1/studio/kocs/${id}${this.manual ? '?campaign_id=' + this.manual.campaign.id : ''}`,
      );
      if (!dialog.isConnected || this.profileId !== id) return;
      this.profileData = data;
      this.profiles.set(id, data.profile);
      this.paintProfile();
    } catch (error) {
      if (dialog.isConnected) {
        dialog.innerHTML =
          tool('profile-close', 'Đóng hồ sơ', '', 'x') + empty(error.message);
        icons();
      }
    }
  }
  paintProfile() {
    const dialog = this.main.querySelector('#koc-profile-dialog'),
      k = this.profileData.profile,
      pref = this.hub.preferences.find((p) => p.koc_id === k.id) || {};
    dialog.innerHTML = `<header class="koc-profile-heading">${avatar(k)}<div><h2>${e(k.display_name)}</h2><p>${e(k.platform)} · ${e(k.handle || '')}</p></div>${tool('profile-close', 'Đóng hồ sơ', '', 'x')}</header><div class="campaign-row-actions">${this.canShortlist ? button('add', 'Thêm vào danh sách chọn', k.id, 'user-plus') : ''}${button('watch', pref.watching ? 'Bỏ theo dõi' : 'Theo dõi', k.id, 'heart')}${button('compare', this.compared.has(k.id) ? 'Bỏ so sánh' : 'So sánh', k.id, 'scale')}</div><nav class="tabs koc-profile-tabs">${[
      ['overview', 'Tổng quan'],
      ['ai', 'Phân tích AI'],
      ['audience', 'Khán giả'],
      ['content', 'Nội dung & hiệu quả'],
      ['risks', 'Rủi ro & nguồn'],
      ['history', 'Lịch sử'],
    ]
      .map(([v, l]) =>
        button(
          'profile-tab',
          l,
          v,
          '',
          `aria-pressed="${this.profileTab === v}"`,
        ),
      )
      .join(
        '',
      )}</nav><div id="koc-profile-content">${profileContent(this.profileData, this.profileTab, this)}</div>`;
    const analysis = { profile: k, campaign: this.parent.data?.campaign, context: this.profileContext };
    if (this.profileTab === 'overview') this.parent.ai?.mountProfile(dialog.querySelector('#koc-profile-content'), analysis);
    if(this.profileTab==='ai'){
      const target=dialog.querySelector('#koc-profile-content');target.innerHTML='';
      this.parent.ai?.mountProfile(target,analysis);
      const details = target.querySelector('details');
      if (details) details.open = true;
    }
    if (this.tab === 'discover' && this.mode === 'discover') {
      dialog.querySelector('.campaign-row-actions').insertAdjacentHTML('beforeend',
        button('similar', 'Tìm KOC tương tự', k.id, 'scan-search'));
      dialog.querySelector('.koc-profile-tabs').insertAdjacentHTML('beforebegin', '<div id="koc-similar" aria-live="polite"></div>');
    }
    icons();
  }
  async send(body) {
    if (this.busy) throw new Error('Đang lưu thay đổi.');
    this.busy = true;
    const root = this.main.querySelector('#koc-workspace');
    if (root) {
      root.inert = true;
      root.setAttribute('aria-busy', 'true');
    }
    try {
      return await api('/api/v1/studio/kocs/commands', {
        method: 'POST',
        data: body,
      });
    } finally {
      this.busy = false;
      if (root) {
        root.inert = false;
        root.removeAttribute('aria-busy');
      }
    }
  }
  async run(action, payload, campaign = false) {
    if (this.busy) return;
    const body = {
      action,
      payload,
      campaign_id: campaign ? this.manual.campaign.id : null,
      expected_updated_at: campaign
        ? this.manual.campaign.updated_at
        : this.hub.version,
    };
    const key = JSON.stringify(body);
    if (this.pending?.key !== key)
      this.pending = {
        key,
        body: { ...body, request_id: crypto.randomUUID() },
      };
    try {
      await this.send(this.pending.body);
      this.closeProfile();
      await this.refresh();
      toast('Đã lưu thay đổi.');
    } catch (error) {
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      const target = this.main.querySelector('#koc-error');
      if (target) {
        target.hidden = false;
        target.textContent = error.message;
        target.scrollIntoView({ block: 'nearest' });
      }
    }
  }
  crmInitial(id) {
    const r = this.hub.relationships.find((r) => r.koc_id === id);
    return {
      koc_id: id,
      stage: r?.stage || 'new',
      owner_id: r?.owner_id ?? (r ? null : this.hub.profile.id),
      health: r?.health ?? null,
      notes: r?.notes || '',
      next_contact_at: localDay(r?.next_contact_at) || '',
      record_version: r?.updated_at || null,
    };
  }
  showMapCluster(rawIds) {
    const roster = this.main.querySelector('[data-map-roster]');
    if (!roster) return;
    const ids = new Set(String(rawIds || '').split(',').filter(Boolean));
    const rows = roster.querySelectorAll('[data-map-koc]');
    let visible = 0;
    rows.forEach((row) => {
      row.hidden = !ids.has(row.dataset.mapKoc);
      if (!row.hidden) visible += 1;
    });
    const note = roster.querySelector('[data-map-cluster-note]');
    const label = roster.querySelector('[data-map-cluster-label]');
    if (label) label.textContent = `${visible} KOC ở gần nhau trên bản đồ.`;
    if (note) note.hidden = false;
    roster.open = true;
    roster.querySelector('summary')?.focus();
  }
  async click(event) {
    const cluster = event.target.closest('[data-koc-cluster]');
    if (cluster && this.active() && !this.busy) {
      this.showMapCluster(cluster.dataset.kocCluster);
      return;
    }
    const b = event.target.closest('[data-koc]');
    if (!b || b.disabled || !this.active() || this.busy) return;
    const action = b.dataset.koc,
      id = b.dataset.id;
    if (action === 'map-cluster-clear') {
      const roster = b.closest('[data-map-roster]');
      roster?.querySelectorAll('[data-map-koc]').forEach((row) => { row.hidden = false; });
      const note = roster?.querySelector('[data-map-cluster-note]');
      if (note) note.hidden = true;
      if (roster) roster.open = false;
      return;
    }
    if (action === 'similar') return this.findSimilar(b, id);
    if (action === 'compare-similar') return this.compareGroup([this.profileData.profile, ...this.neighbours]);
    if (action === 'compare-recent') return this.compareGroup(this.recentRows);
    if (action === 'compare-ai') return this.compareGroup(this.recommendedRows);
    if (action === 'profile-close') {
      this.closeProfile();
      return;
    }
    if (action === 'profile-tab') {
      this.profileTab = id;
      this.paintProfile();
      return;
    }
    if (action === 'profile') {
      await this.openProfile(id);
      return;
    }
    if(action==='chart-axis'){
      this.chartAxis=['followers','views'].includes(id)?id:'fee';
      this.paintChart();
      this.main.querySelector(`[data-koc="chart-axis"][data-id="${this.chartAxis}"]`)?.focus();
      return;
    }
    if(action==='chart-source'){
      this.chartSource=id==='ai'?'ai':'catalogue';this.chartAxis='auto';this.paintChart();return;
    }
    if (action === 'mode') {
      this.readFilters();
      this.mode = id;
      this.query.page = 1;
      this.render();
    }
    if (action === 'reset') {
      this.query = defaults();
      this.render();
    }
    if (action === 'retry') await this.fetch();
    if (action === 'layout') {
      this.layout = id;
      this.paintResults();
    }
    if (action === 'page') {
      this.readFilters();
      this.query.page += Number(id);
      await this.fetch();
    }
    if (action === 'remove-filter') {
      const f = this.filterLabels()[Number(id)];
      if (Array.isArray(this.query[f.key]))
        this.query[f.key] = this.query[f.key].filter((v) => v !== f.value);
      else this.query[f.key] = defaults()[f.key];
      this.query.page = 1;
      this.render();
    }
    if (action === 'save-search') {
      this.readFilters();
      this.parent.personalForms.open(
        'search_save',
        '',
        {},
        {
          name: this.query.search || 'Tìm kiếm KOC',
          filters: { ...this.query, page: 1 },
        },
      );
    }
    if (action === 'apply-search') {
      const s = this.hub.searches.find((s) => s.id === id);
      this.query = cleanQuery(s.filters);
      this.query.page = 1;
      this.mode = 'discover';
      this.render();
    }
    if (action === 'delete-search')
      this.parent.personalForms.open('search_delete', id);
    if (action === 'select-clear') {
      this.selected.clear();
      this.paintResults();
    }
    if (action === 'select-page') {
      for (const k of this.result.items) {
        if (this.selected.size === 50) break;
        this.selected.set(k.id, k);
      }
      this.paintResults();
    }
    if (action === 'compare-clear') {
      this.compared.clear();
      this.paintComparison();
      if (this.result) this.paintResults();
    }
    if (action === 'compare' || action === 'compare-selected') {
      const rows =
        action === 'compare'
          ? [this.profiles.get(id)]
          : [...this.selected.values()];
      if (action === 'compare-selected' && rows.length > 3) {
        toast('Chỉ so sánh tối đa 3 KOC.');
        return;
      }
      if (action === 'compare-selected') this.compared.clear();
      for (const row of rows) {
        if (!row) continue;
        if (action === 'compare' && this.compared.has(row.id))
          this.compared.delete(row.id);
        else if (this.compared.size < 3) this.compared.set(row.id, row);
        else toast('Chỉ so sánh tối đa 3 KOC.');
      }
      this.paintComparison();
      if (this.result && this.tab === 'discover' && this.mode !== 'saved')
        this.paintResults();
      if (this.main.querySelector('#koc-profile-dialog')?.open)
        this.paintProfile();
    }
    if (action === 'add' || action === 'add-selected' || action === 'move') {
      const link =
        action === 'move' ? this.manual.kocs.find((k) => k.id === id) : null;
      this.forms.open('shortlist_bulk', {
        ids:
          action === 'add-selected'
            ? [...this.selected.keys()]
            : [link?.koc_id || id],
        group_type: link?.group_type || 'backup',
        notes: link?.notes || '',
      });
    }
    if (action === 'swap') this.forms.open('shortlist_swap', {});
    if (action === 'contact-main')
      await this.run('shortlist_contact', {}, true);
    if (action === 'remove') {
      this.closeProfile();
      this.parent.manual.forms.open('shortlist_remove', id);
    }
    if (action === 'watch' || action === 'hide') {
      const pref = this.hub.preferences.find((p) => p.koc_id === id) || {};
      await this.run('preferences_bulk', {
        ids: [id],
        operation:
          action === 'watch'
            ? pref.watching
              ? 'unwatch'
              : 'watch'
            : pref.hidden
              ? 'restore'
              : 'hide',
      });
    }
    if (
      ['watch-selected', 'hide-selected', 'restore-selected'].includes(action)
    )
      await this.run('preferences_bulk', {
        ids: [...this.selected.keys()],
        operation: {
          'watch-selected': 'watch',
          'hide-selected': 'hide',
          'restore-selected': 'restore',
        }[action],
      });
    if (action === 'note') {
      this.closeProfile();
      this.parent.personalForms.open('preference_save', id);
    }
    if (action === 'crm') this.forms.open('crm_save', this.crmInitial(id));
    if (action === 'contact') {
      const initial = this.crmInitial(id);
      this.forms.open('crm_contact', {
        koc_id: id,
        note: '',
        next_contact_at: initial.next_contact_at,
        record_version: initial.record_version,
      });
    }
    if (action === 'crm-view') {
      this.crmView = id;
      this.render();
    }
    if (['crm-prev', 'crm-next'].includes(action)) {
      const initial = this.crmInitial(id),
        index =
          stages.findIndex(([k]) => k === initial.stage) +
          (action === 'crm-prev' ? -1 : 1);
      if (stages[index])
        await this.run('crm_save', {
          ...initial,
          stage: stages[index][0],
          next_contact_at: initial.next_contact_at
            ? `${initial.next_contact_at}T09:00:00+07:00`
            : null,
        });
    }
  }
  change(event) {
    if (!this.active()) return;
    const input = event.target;
    if (input.matches('[data-koc-select]')) {
      const row = this.profiles.get(input.dataset.kocSelect);
      if (input.checked && this.selected.size < 50)
        this.selected.set(row.id, row);
      else {
        this.selected.delete(row.id);
        input.checked = false;
      }
      this.paintBulk();
    }
    if (input.matches('[data-koc-sort]')) {
      this.readFilters();
      this.query.sort = input.value;
      this.query.page = 1;
      this.fetch();
    }
    if (input.dataset.crmFilter) {
      this.crmFilters[input.dataset.crmFilter] =
        input.type === 'checkbox' ? input.checked : input.value;
      this.render();
    }
  }
  async drop(event) {
    const target = event.target.closest('[data-koc-drop],[data-crm-drop]');
    if (!target || !this.active() || this.busy) return;
    event.preventDefault();
    let item;
    try {
      item = JSON.parse(event.dataTransfer.getData('application/json'));
    } catch {
      return;
    }
    if (target.dataset.kocDrop) {
      if (!this.canShortlist || item.campaign !== this.manual.campaign.id)
        return;
      const link = this.manual.kocs.find((k) => k.id === item.id);
      if (!link || link.group_type === target.dataset.kocDrop) return;
      this.forms.open('shortlist_bulk', {
        ids: [link.koc_id],
        group_type: target.dataset.kocDrop,
        notes: link.notes || '',
      });
    } else {
      const r = this.hub.relationships.find(
        (r) => r.id === item.relation && r.koc_id === item.koc,
      );
      if (!r || r.stage === target.dataset.crmDrop) return;
      const initial = this.crmInitial(r.koc_id);
      await this.run('crm_save', {
        ...initial,
        stage: target.dataset.crmDrop,
        next_contact_at: initial.next_contact_at
          ? `${initial.next_contact_at}T09:00:00+07:00`
          : null,
      });
    }
  }
}
