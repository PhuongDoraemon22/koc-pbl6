import { api, busy, escape as e, icons, toast } from '../ui.js';
import {readNumericInput} from '../number-inputs.js';
import { date, fact, money, number } from './components.js';

const steps = [
  'Thông tin',
  'Mục tiêu & khán giả',
  'Ngân sách',
  'Nội dung',
  'Rà soát',
];
const templates = [
  [
    'Ra mắt sản phẩm mới',
    'Tăng chuyển đổi',
    'Giới thiệu sản phẩm mới qua trải nghiệm thực tế.',
    ['Kể chuyện', 'Chuyên gia'],
    60,
    70,
    15,
    4,
    'TikTok',
  ],
  [
    'Nhận diện thương hiệu',
    'Tăng nhận diện',
    'Kể câu chuyện thương hiệu qua những góc nhìn gần gũi.',
    ['Tự nhiên', 'Hài hước'],
    50,
    75,
    10,
    5,
    'TikTok',
  ],
  [
    'Seeding sản phẩm',
    'Tăng tương tác',
    'Khơi gợi cuộc trò chuyện từ trải nghiệm sản phẩm chân thật.',
    ['Tự nhiên'],
    25,
    60,
    15,
    8,
    'TikTok',
  ],
  [
    'Sale mùa lễ',
    'Tăng doanh số',
    'Kết nối ưu đãi mùa lễ với nhu cầu thực tế của khách hàng.',
    ['Hài hước', 'Kể chuyện'],
    90,
    65,
    20,
    6,
    'Instagram',
  ],
];
const field = (title, name, value, attrs = '') =>
  `<label>${e(title)}<input class="inp" name="${name}" value="${e(value)}" ${attrs}></label>`;
const select = (title, name, value, options) =>
  `<label>${e(title)}<select class="inp" name="${name}">${options.map(([key, text]) => `<option value="${e(key)}" ${value === key ? 'selected' : ''}>${e(text)}</option>`).join('')}</select></label>`;
const choices = (title, name, value, options) =>
  `<fieldset class="wizard-choices"><legend>${e(title)}</legend>${[...new Set([...options, ...(name === 'goal_type' ? ['Cân bằng', 'Nhận biết', 'Cân nhắc', 'Chuyển đổi', 'Duy trì'] : []), ...(value ? [value] : [])])].map((text) => `<label><input type="radio" name="${name}" value="${e(text)}" ${value === text ? 'checked' : ''}><span>${e(text)}</span></label>`).join('')}</fieldset>`;

export class CampaignWizard {
  constructor(main, saved, reload) {
    this.main = main;
    this.saved = saved;
    this.reload = reload;
    this.step = 0;
    this.draft = null;
    main.addEventListener('input', (event) => this.capture(event));
    main.addEventListener('change', (event) => this.capture(event));
    main.addEventListener('click', (event) => {
      const button = event.target.closest('[data-wizard]');
      if (!button || !this.active() || this.saving) return;
      if (button.dataset.wizard === 'cancel') {
        const destination = this.returnUrl();
        if (this.canLeave()) location.hash = destination;
        return;
      }
      if (button.dataset.wizard === 'reload') {
        if (this.canLeave()) this.reload();
        return;
      }
      if (button.dataset.wizard === 'next' && !this.valid()) return;
      if (button.dataset.wizard === 'template') {
        const template = templates[Number(button.dataset.index)];
        Object.assign(this.draft, {
          goal_type: template[1],
          objective: template[2],
          styles: [...template[3]],
          total_budget_million: template[4],
          koc_percent: template[5],
          content_percent: template[6],
          desired_koc_count: template[7],
          platform: template[8],
        });
      } else if (button.dataset.wizard === 'goto')
        this.step = Number(button.dataset.step);
      else this.step += button.dataset.wizard === 'next' ? 1 : -1;
      this.render();
      this.main.querySelector('h1')?.focus();
    });
    main.addEventListener('submit', (event) => {
      if (!event.target.matches('#campaign-wizard')) return;
      event.preventDefault();
      if (this.saving) return;
      if (this.step < 4) {
        if (this.valid()) {
          this.step++;
          this.render();
        }
      } else this.save(event.target.querySelector('[type="submit"]'));
    });
    window.addEventListener('beforeunload', (event) => {
      if (this.active() && (this.dirty() || this.saving)) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
  }

  active() {
    return Boolean(
      this.sessionKey &&
      this.main.querySelector('#campaign-wizard')?.dataset.session ===
        this.sessionKey,
    );
  }

  dirty() {
    return Boolean(this.draft && JSON.stringify(this.draft) !== this.initial);
  }

  canLeave(discard = true) {
    if (!this.active()) return true;
    if (this.saving) {
      toast('Đang lưu chiến dịch, vui lòng chờ.');
      return false;
    }
    if (
      this.dirty() &&
      !window.confirm('Bạn có thay đổi chưa lưu. Bỏ các thay đổi và rời trang?')
    )
      return false;
    if (discard) this.reset();
    return true;
  }

  reset() {
    this.draft = null;
    this.initial = null;
    this.sessionKey = '';
    this.step = 0;
    this.conflict = false;
    this.error = '';
  }

  returnUrl() {
    return this.editId ? `/campaigns/${this.editId}/overview` : '/campaigns';
  }

  start(snapshot, data, source = '', editId = '') {
    this.snapshot = snapshot;
    this.data = data;
    const sessionKey = editId ? `edit:${editId}` : `create:${source}`;
    if (!this.draft || this.sessionKey !== sessionKey) {
      const start = snapshot.today;
      this.draft = {
        request_id: crypto.randomUUID(),
        brand_id: '',
        name: '',
        product: '',
        industry: '',
        platform: 'TikTok',
        objective: '',
        goal_type: 'Tăng nhận diện',
        audience_age: '18-25',
        audience_gender: 'Tất cả',
        region: 'Việt Nam',
        total_budget_million: 50,
        koc_percent: 70,
        content_percent: 15,
        content_control: 50,
        target_views: '',
        target_engagements: '',
        target_orders: '',
        target_er: '',
        desired_koc_count: 3,
        target_content_count: 3,
        target_revenue_million: '',
        topic: '',
        styles: ['Tự nhiên'],
        brief: '',
        start_date: start,
        end_date: start,
      };
      this.editId = editId;
      this.sessionKey = sessionKey;
      this.source = source;
      this.step = 0;
      this.conflict = false;
      this.error = '';
      this.legacyAllocation = false;
      const row = editId
        ? data.campaign
        : data.campaigns.find((item) => item.id === source);
      if (row) {
        this.version = editId ? row.updated_at : null;
        if (editId && !this.version)
          throw new Error(
            'Chưa có phiên bản chiến dịch để chỉnh sửa. Hãy tải lại trang.',
          );
        const planning = row.metadata?.planning || {};
        for (const key of [
          'brand_id',
          'objective',
          'goal_type',
          'total_budget_million',
          'target_revenue_million',
          'start_date',
          'end_date',
          'brief',
        ])
          if (row[key] != null) this.draft[key] = row[key];
        for (const key of [
          'product',
          'industry',
          'platform',
          'audience_age',
          'audience_gender',
          'region',
          'koc_percent',
          'content_percent',
          'content_control',
          'topic',
          'styles',
          'desired_koc_count',
        ])
          if (planning[key] != null)
            this.draft[key] = structuredClone(planning[key]);
        for (const key of [
          'target_views',
          'target_engagements',
          'target_content_count',
          'target_orders',
          'target_er',
        ])
          if (row.kpi?.[key] != null) this.draft[key] = row.kpi[key];
        if (planning.styles == null)
          this.draft.styles = row.tone ? [row.tone] : [];
        this.draft.name = editId ? row.name : `${row.name} (bản sao)`;
        if (editId) {
          this.draft.start_date = row.start_date || '';
          this.draft.end_date = row.end_date || '';
          this.draft.industry ||=
            data.brands.find((brand) => brand.id === row.brand_id)?.industry ||
            '';
          this.legacyAllocation =
            planning.koc_percent == null || planning.content_percent == null;
          this.savedReserve = row.reserve_budget_million;
          this.originalTotal = Number(row.total_budget_million);
          this.draft.preserve_allocation = this.legacyAllocation;
        }
      }
      for (const key of [
        'total_budget_million',
        'koc_percent',
        'content_percent',
        'content_control',
        'target_views',
        'target_engagements',
        'target_content_count',
        'target_revenue_million',
        'target_orders',
        'target_er',
        'desired_koc_count',
      ]) {
        if (this.draft[key] !== '' && this.draft[key] != null)
          this.draft[key] = Number(this.draft[key]);
      }
      this.initial = JSON.stringify(this.draft);
    }
    this.render();
  }

  capture(event) {
    if (!this.draft || !this.active() || this.saving) return;
    const input = event.target;
    if (input.matches('[data-allocation-change]') && !this.saving) {
      this.draft.preserve_allocation = !input.checked;
      this.render();
      return;
    }
    if (!input.closest('#campaign-wizard') || !input.name || this.saving)
      return;
    input.setCustomValidity('');
    if (input.name === 'styles')
      this.draft.styles = [
        ...this.main.querySelectorAll('[name="styles"]:checked'),
      ].map((el) => el.value);
    else
      this.draft[input.name] =
        input.type === 'number' || input.type === 'range' || input.hasAttribute('data-number-input')
          ? input.value === ''
            ? ''
            : readNumericInput(input)
          : input.value;
    if (input.type === 'range' || input.name === 'total_budget_million')
      this.updateAllocation();
    this.updateDirtyState();
    const control = this.main.querySelector('[data-wizard-control]');
    if (control) control.textContent = this.draft.content_control + '%';
  }

  updateDirtyState() {
    const state = this.main.querySelector('#wizard-save-state');
    if (state)
      state.textContent = this.dirty()
        ? 'Có thay đổi chưa lưu'
        : this.editId
          ? 'Chưa có thay đổi'
          : 'Chưa tạo bản nháp';
  }

  valid() {
    const form = this.main.querySelector('#campaign-wizard');
    for (const input of form.querySelectorAll('input,select,textarea')) {
      if (input.disabled) continue;
      input.setCustomValidity('');
      const minimum = {
        name: 2,
        product: 1,
        industry: 1,
        objective: 3,
        region: 1,
      }[input.name];
      if (
        input.checkValidity() &&
        (!minimum || input.value.trim().length >= minimum)
      )
        continue;
      const message = input.validity.rangeUnderflow
        ? `Giá trị cần từ ${input.min} trở lên.`
        : input.validity.rangeOverflow
          ? `Giá trị không được vượt ${input.max}.`
          : input.validity.stepMismatch
            ? 'Số đã nhập chưa đúng bước giá trị cho phép.'
            : minimum && input.value.trim().length < minimum
              ? `Vui lòng nhập ít nhất ${minimum} ký tự hợp lệ.`
              : 'Vui lòng điền đầy đủ và đúng định dạng trường này.';
      this.error = message;
      this.main.querySelector('#wizard-error').textContent = message;
      input.setAttribute('aria-invalid', 'true');
      input.setCustomValidity(message);
      input.reportValidity();
      return false;
    }
    const d = this.draft;
    let message = '';
    if (this.step === 0 && d.end_date < d.start_date)
      message = 'Ngày kết thúc phải từ ngày bắt đầu trở đi.';
    if (
      this.step === 2 &&
      Number(d.koc_percent) + Number(d.content_percent) > 100
    )
      message = 'Tổng tỷ lệ ngân sách đang vượt 100%.';
    if (
      this.step === 2 &&
      d.preserve_allocation &&
      Number(d.total_budget_million) !== this.originalTotal
    )
      message =
        'Ngân sách đã thay đổi. Hãy bật Cập nhật phân bổ ngân sách trước khi tiếp tục.';
    if (!this.conflict) this.error = message;
    this.main.querySelector('#wizard-error').textContent = this.error;
    return !message;
  }

  allocation() {
    const d = this.draft,
      total = Number(d.total_budget_million) || 0;
    if (this.editId && d.preserve_allocation)
      return fact([
        ['Tổng ngân sách', money(total)],
        ['Dự phòng giữ nguyên', money(this.savedReserve)],
      ]);
    return fact([
      ['Dành cho KOC', money((total * d.koc_percent) / 100)],
      ['Sản xuất nội dung', money((total * d.content_percent) / 100)],
      [
        'Dự phòng',
        money((total * (100 - d.koc_percent - d.content_percent)) / 100),
      ],
    ]);
  }

  updateAllocation() {
    this.main
      .querySelectorAll('output[data-value]')
      .forEach(
        (output) =>
          (output.textContent = this.draft.preserve_allocation
            ? 'Chưa đặt'
            : this.draft[output.dataset.value]),
      );
    const target = this.main.querySelector('#wizard-allocation');
    if (target) target.innerHTML = this.allocation();
  }

  render() {
    const d = this.draft;
    let body;
    if (this.step === 0)
      body = `<div class="wizard-templates">${templates.map(([name], i) => `<button class="btn o s" type="button" data-wizard="template" data-index="${i}"><i data-lucide="wand-sparkles"></i>${e(name)}</button>`).join('')}</div><div class="workbench-form-grid">${field('Tên chiến dịch', 'name', d.name, 'required minlength="2" maxlength="160"')}${select('Thương hiệu', 'brand_id', d.brand_id, [['', 'Chưa chọn'], ...this.data.brands.map((row) => [row.id, row.name])])}${field('Sản phẩm', 'product', d.product, 'required maxlength="300"')}${field('Ngành hàng', 'industry', d.industry, 'required maxlength="100"')}${field('Ngày bắt đầu', 'start_date', d.start_date, 'type="date" required')}${field('Ngày kết thúc', 'end_date', d.end_date, 'type="date" required')}</div>${choices('Nền tảng', 'platform', d.platform, ['TikTok', 'Instagram', 'YouTube', 'Facebook'])}`;
    if (this.step === 1)
      body = `${choices('Mục tiêu chính', 'goal_type', d.goal_type, ['Tăng nhận diện', 'Tăng tương tác', 'Tăng lượt truy cập', 'Tăng chuyển đổi', 'Tăng doanh số'])}<label>Mục tiêu chiến dịch<textarea class="inp" name="objective" required minlength="3" maxlength="2000" rows="3">${e(d.objective)}</textarea></label>${choices('Độ tuổi khán giả', 'audience_age', d.audience_age, ['15-17', '18-25', '26-35', '36+', 'Tất cả'])}${choices('Giới tính', 'audience_gender', d.audience_gender, ['Nữ', 'Nam', 'Tất cả'])}${field('Khu vực', 'region', d.region, 'required maxlength="150"')}`;
    if (this.step === 2)
      body = `${this.editId && this.legacyAllocation ? `<p class="wb">Chưa có tỷ lệ phân bổ đã lưu. Dự phòng hiện tại: ${money(this.savedReserve)}.</p><label class="studio-check"><input type="checkbox" data-allocation-change ${d.preserve_allocation ? '' : 'checked'}>Cập nhật phân bổ ngân sách</label>` : ''}${field('Tổng ngân sách (triệu đồng)', 'total_budget_million', d.total_budget_million, 'type="number" min="0.01" max="100000000" step="0.01" required')}<div class="workbench-form-grid">${[
        ['Tỷ lệ ngân sách KOC', 'koc_percent'],
        ['Tỷ lệ sản xuất nội dung', 'content_percent'],
      ]
        .map(
          ([title, key]) =>
            `<label>${title}: <output data-value="${key}">${d.preserve_allocation ? 'Chưa đặt' : d[key]}</output>${d.preserve_allocation ? '' : '%'}<input type="range" name="${key}" min="0" max="100" value="${d[key]}" ${d.preserve_allocation ? 'disabled' : ''}></label>`,
        )
        .join(
          '',
        )}</div><div id="wizard-allocation">${this.allocation()}</div><div class="workbench-form-grid">${field('Mục tiêu lượt xem', 'target_views', d.target_views, 'type="number" min="0" max="2147483647" step="1"')}${field('Mục tiêu tương tác', 'target_engagements', d.target_engagements, 'type="number" min="0" max="2147483647" step="1"')}${field('Doanh thu mục tiêu (triệu)', 'target_revenue_million', d.target_revenue_million, 'type="number" min="0" step="0.01"')}</div>`;
    if (this.step === 3)
      body = `${field('Chủ đề nội dung', 'topic', d.topic, 'maxlength="500"')}<fieldset class="wizard-choices"><legend>Phong cách</legend>${[...new Set(['Tự nhiên', 'Hài hước', 'Chuyên gia', 'Kể chuyện', 'Trải nghiệm', 'Review', ...d.styles])].map((text) => `<label><input type="checkbox" name="styles" value="${e(text)}" ${d.styles.includes(text) ? 'checked' : ''}><span>${e(text)}</span></label>`).join('')}</fieldset><div class="workbench-form-grid">${field('Số KOC dự kiến', 'desired_koc_count', d.desired_koc_count, 'type="number" min="1" max="1000" step="1" required')}${field('Số lượng nội dung', 'target_content_count', d.target_content_count, 'type="number" min="1" max="10000" step="1" required')}${field('Mục tiêu đơn hàng', 'target_orders', d.target_orders, 'type="number" min="0" max="2147483647" step="1"')}${field('Mục tiêu tương tác (%)', 'target_er', d.target_er, 'type="number" min="0" max="100" step="0.001"')}</div><label>Brief chiến dịch<textarea class="inp" name="brief" maxlength="12000" rows="6">${e(d.brief)}</textarea></label>`;
    if (this.step === 4)
      body = `${fact([
        ['Chiến dịch', d.name],
        ['Sản phẩm', d.product],
        [
          'Thương hiệu',
          this.data.brands.find((row) => row.id === d.brand_id)?.name ||
            'Chưa chọn',
        ],
        ['Ngành hàng / nền tảng', `${d.industry} / ${d.platform}`],
        ['Mục tiêu', `${d.goal_type}: ${d.objective}`],
        ['Khán giả', `${d.audience_gender}, ${d.audience_age}, ${d.region}`],
        ['Thời gian', `${date(d.start_date)} - ${date(d.end_date)}`],
        ['Tổng ngân sách', money(d.total_budget_million)],
        ['Số KOC dự kiến', number(d.desired_koc_count)],
        [
          'Mục tiêu đơn hàng',
          d.target_orders === '' ? 'Chưa đặt' : number(d.target_orders),
        ],
        [
          'Mục tiêu ER',
          d.target_er === '' ? 'Chưa đặt' : number(d.target_er) + '%',
        ],
        [
          'Mục tiêu lượt xem',
          d.target_views === '' ? 'Chưa đặt' : number(d.target_views),
        ],
        [
          'Mục tiêu tương tác',
          d.target_engagements === ''
            ? 'Chưa đặt'
            : number(d.target_engagements),
        ],
        [
          'Doanh thu mục tiêu',
          d.target_revenue_million === ''
            ? 'Chưa đặt'
            : money(d.target_revenue_million),
        ],
        [
          'Nội dung',
          `${d.topic || 'Chưa có chủ đề'} / ${d.styles.join(', ')} / ${number(d.target_content_count)} nội dung`,
        ],
      ])}${this.allocation()}<p class="brief-text">${e(d.brief)}</p>`;
    if (this.step === 3)
      body += `<label>Mức kiểm soát nội dung <output data-wizard-control>${d.content_control}%</output><input type="range" name="content_control" min="0" max="100" step="1" value="${d.content_control}"></label>`;
    this.main.innerHTML = `<a class="studio-back" href="#${this.returnUrl()}"><i data-lucide="arrow-left"></i>Chiến dịch</a><header class="studio-page-heading"><h1 tabindex="-1">${this.editId ? 'Chỉnh sửa bản nháp' : 'Tạo chiến dịch'}</h1><span class="chip tint-c">Bản nháp</span></header><ol class="wizard-steps">${steps.map((title, i) => `<li class="${i === this.step ? 'is-current' : i < this.step ? 'is-done' : ''}" ${i === this.step ? 'aria-current="step"' : ''}>${i < this.step ? `<button class="wizard-step-link" type="button" data-wizard="goto" data-step="${i}"><b>${i + 1}</b>${title}</button>` : `<b>${i + 1}</b>${title}`}</li>`).join('')}</ol><form id="campaign-wizard" class="workbench-form" data-session="${e(this.sessionKey)}" novalidate><div class="wizard-fields">${body}</div><p id="wizard-error" class="form-error" role="alert">${e(this.error || '')}</p>${this.conflict ? '<button class="btn o" type="button" data-wizard="reload"><i data-lucide="refresh-cw"></i>Tải bản mới</button>' : ''}<p id="wizard-save-state" class="wizard-save-state" aria-live="polite"></p><footer class="wizard-actions">${this.step ? '<button class="btn o" type="button" data-wizard="previous"><i data-lucide="arrow-left"></i>Quay lại</button>' : ''}<button class="btn o" type="button" data-wizard="cancel">Hủy${this.editId ? ' thay đổi' : ''}</button>${this.step < 4 ? '<button class="btn" type="button" data-wizard="next">Tiếp tục<i data-lucide="arrow-right"></i></button>' : `<button class="btn y" type="submit" ${this.conflict ? 'disabled' : ''}><i data-lucide="save"></i>${this.editId ? 'Lưu thay đổi' : 'Tạo bản nháp'}</button>`}</footer></form>`;
    const saveButton = this.main.querySelector('[type="submit"]');
    if (saveButton && this.editId && !this.dirty()) {
      saveButton.disabled = true;
      saveButton.title = 'Chưa có thay đổi để lưu.';
    }
    this.updateDirtyState();
    icons();
  }

  async save(button) {
    if (this.saving || this.conflict) return;
    this.saving = true;
    const form = button.closest('form');
    form.inert = true;
    busy(button, true, 'Đang lưu...');
    try {
      const data = { ...this.draft, brand_id: this.draft.brand_id || null };
      for (const key of [
        'target_views',
        'target_engagements',
        'target_revenue_million',
        'target_orders',
        'target_er',
      ])
        if (data[key] === '') data[key] = null;
      const editing = Boolean(this.editId);
      if (editing) {
        delete data.request_id;
        data.expected_updated_at = this.version;
      }
      const result = await api(
        `/api/v1/studio/campaigns${editing ? '/' + this.editId : ''}`,
        {
          method: editing ? 'PUT' : 'POST',
          data,
        },
      );
      this.reset();
      await this.saved(result.campaign, editing);
    } catch (error) {
      if (error.status === 401) {
        this.reset();
        location.assign('/auth/login');
        return;
      }
      this.error = error.message;
      this.conflict = Boolean(this.editId && error.status === 409);
      this.render();
    } finally {
      this.saving = false;
      if (form.isConnected) form.inert = false;
      if (button.isConnected) busy(button, false);
    }
  }
}
