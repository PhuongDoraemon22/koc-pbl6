import { api, escape as e, icons, toast } from '../ui.js';
import { date, money } from './components.js';
import {
  actionNames,
  campaignWorkflowView,
  snapshotView,
} from './campaign-views.js';

const input = (name, title, value = '', type = 'text', attrs = '') =>
  `<label>${e(title)}<input class="inp" name="${name}" type="${type}" value="${e(value ?? '')}" ${attrs}></label>`;
const area = (name, title, value = '', max = 6000) =>
  `<label>${e(title)}<textarea class="inp" name="${name}" rows="5" maxlength="${max}" required>${e(value)}</textarea></label>`;
const select = (name, title, values, current) =>
  `<label>${e(title)}<select class="inp" name="${name}">${values.map(([id, text]) => `<option value="${e(id)}" ${id === current ? 'selected' : ''}>${e(text)}</option>`).join('')}</select></label>`;
const num = (
  name,
  title,
  value = '',
  max = 100000000,
  step = '0.01',
  min = 0,
) =>
  input(
    name,
    title,
    value,
    'number',
    `min="${min}" max="${max}" step="${step}"`,
  );

export class CampaignActions {
  constructor(main, changed) {
    this.main = main;
    this.changed = changed;
    this.defaultChanged = changed;
    this.panel = 'overview';
    main.addEventListener('click', (event) => this.click(event));
    main.addEventListener('change', (event) => this.toggle(event));
    this.dialog = document.createElement('dialog');
    this.dialog.className = 'workbench-dialog campaign-dialog';
    document.body.append(this.dialog);
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.close();
    });
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('[data-campaign-close]')) this.close();
      if (event.target.closest('[data-campaign-reload]')) this.reload();
    });
    this.dialog.addEventListener('input', () => {
      this.dirty = true;
      this.previewAllocation();
      const output = this.dialog.querySelector('[data-control-value]');
      if (output)
        output.textContent =
          this.dialog.querySelector('[name=content_control]').value + '%';
    });
    this.dialog.addEventListener('change', () => {
      this.dirty = true;
      this.previewAllocation();
    });
    this.dialog.addEventListener('submit', (event) => this.submit(event));
    window.addEventListener('beforeunload', (event) => {
      if (this.dialog.open && (this.dirty || this.saving)) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
  }
  bind(data, changed = null) {
    this.data = data;
    this.changed = changed || this.defaultChanged;
  }
  view(tab) {
    return campaignWorkflowView(this.data, tab, this.panel);
  }
  canLeave(discard = true) {
    if (this.saving) return false;
    if (
      this.dialog.open &&
      this.dirty &&
      !confirm('Bạn có thay đổi chưa lưu. Rời biểu mẫu và bỏ thay đổi?')
    )
      return false;
    if (discard) this.close(true);
    return true;
  }
  close(force = false) {
    if (
      !force &&
      (this.saving || (this.dirty && !confirm('Bỏ những thay đổi chưa lưu?')))
    )
      return;
    this.dialog.close();
    this.dirty = false;
    this.pending = null;
  }
  async click(event) {
    if (event.target.closest('[data-campaign-copy-brief]')) {
      try {
        await navigator.clipboard.writeText(this.data.campaign.brief || '');
        toast('Đã sao chép brief.');
      } catch {
        toast('Trình duyệt chưa cho phép sao chép.');
      }
      return;
    }
    const panel = event.target.closest('[data-campaign-panel]');
    if (panel) {
      this.panel = panel.dataset.campaignPanel;
      const query = location.hash.split('?')[1] || '';
      const params = new URLSearchParams(query);
      params.set('campaign', this.data.campaign.id);
      params.set('panel', this.panel);
      history.replaceState(
        { ...history.state },
        '',
        `#/campaign/dashboard?${params}`,
      );
      window.dispatchEvent(new CustomEvent('campaign-panel-changed'));
      this.changed(false);
      return;
    }
    const form = event.target.closest('[data-campaign-form]');
    if (form) {
      this.open(form.dataset.campaignForm, form.dataset.id);
      return;
    }
    const btn = event.target.closest('[data-campaign-do]');
    if (!btn || this.saving) return;
    const action = btn.dataset.campaignDo,
      id = btn.dataset.id;
    const payload =
      action === 'transition'
        ? { status: btn.dataset.value }
        : action === 'condition_confirm'
          ? { id, done: btn.dataset.value === 'true' }
          : { id };
    this.open(action, id, payload);
  }
  async toggle(event) {
    const target = event.target;
    if (!target.matches('[data-campaign-toggle],[data-campaign-check]')) return;
    const done = target.checked;
    if (this.saving) {
      target.checked = !done;
      return;
    }
    const action = target.dataset.campaignCheck
      ? 'check'
      : target.dataset.campaignToggle;
    const payload = target.dataset.campaignCheck
      ? { key: target.dataset.campaignCheck, done }
      : { id: target.dataset.id, done };
    this.saving = true;
    target.disabled = true;
    try {
      await api(`/api/v1/studio/campaigns/${this.data.campaign.id}/commands`, {
        method: 'POST',
        data: {
          action,
          request_id: crypto.randomUUID(),
          expected_updated_at: this.data.flow.campaign.updated_at,
          payload,
        },
      });
    } catch (error) {
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      target.checked = !done;
      toast(error.message);
    } finally {
      this.saving = false;
      target.disabled = false;
      await this.changed(true);
    }
  }
  open(action, id = '', direct = null) {
    if (this.saving || !this.data?.flow) return;
    const f = this.data.flow,
      c = f.campaign;
    this.action = action === 'scenario_clone' ? 'scenario_save' : action;
    this.id = id;
    this.direct = direct;
    this.dirty = false;
    this.pending = null;
    let body = '';
    if (
      [
        'note_add',
        'brief',
        'answer',
        'condition_report',
        'question_add',
      ].includes(action)
    ) {
      const row =
        action === 'answer'
          ? f.questions.find((q) => q.id === id)
          : action === 'condition_report'
            ? f.conditions.find((q) => q.id === id)
            : null;
      body =
        (row
          ? `<p class="wb tint-d">${e(row.question || row.content)}</p>`
          : '') +
        area(
          'text',
          action === 'brief'
            ? 'Brief chiến dịch'
            : action === 'answer'
              ? 'Nội dung trả lời'
              : action === 'condition_report'
                ? 'Bạn đã đáp ứng thế nào?'
                : 'Nội dung',
          action === 'brief' ? c.brief : '',
        );
    } else if (action === 'strategy') {
      const p = c.metadata?.planning || {},
        styles = p.styles || (c.tone ? [c.tone] : []);
      body =
        area('objective', 'Mục tiêu chiến dịch', c.objective, 2000) +
        `<div class="workbench-form-grid">${select(
          'goal_type',
          'Mục tiêu chính',
          [
            ...new Set(
              [
                c.goal_type,
                'Cân bằng',
                'Nhận biết',
                'Cân nhắc',
                'Chuyển đổi',
                'Duy trì',
                'Tăng nhận diện',
                'Tăng tương tác',
                'Tăng chuyển đổi',
                'Tăng doanh số',
              ].filter(Boolean),
            ),
          ].map((v) => [v, v]),
          c.goal_type,
        )}${input('product', 'Sản phẩm', p.product, 'text', 'required maxlength="300"')}${select(
          'platform',
          'Nền tảng',
          ['TikTok', 'Instagram', 'YouTube', 'Facebook'].map((v) => [v, v]),
          p.platform || 'TikTok',
        )}${input('audience_age', 'Độ tuổi khán giả', p.audience_age || '18-25', 'text', 'required maxlength="100"')}${select(
          'audience_gender',
          'Giới tính',
          ['Nữ', 'Nam', 'Tất cả'].map((v) => [v, v]),
          p.audience_gender || 'Tất cả',
        )}${input('region', 'Khu vực', p.region || 'Việt Nam', 'text', 'required maxlength="150"')}${num('desired_koc_count', 'Số KOC dự kiến', p.desired_koc_count || 3, 1000, '1', 1)}</div><fieldset class="wizard-choices"><legend>Phong cách nội dung</legend>${[...new Set(['Tự nhiên', 'Hài hước', 'Chuyên gia', 'Kể chuyện', 'Trải nghiệm', 'Review', ...styles])].map((s) => `<label><input type="checkbox" name="styles" value="${e(s)}" ${styles.includes(s) ? 'checked' : ''}><span>${e(s)}</span></label>`).join('')}</fieldset>`;
      body += `<label>Mức kiểm soát nội dung <output data-control-value>${p.content_control ?? 50}%</output><input type="range" name="content_control" min="0" max="100" step="1" value="${p.content_control ?? 50}"></label>`;
    } else if (action === 'budget_group_set') {
      body = select(
        'budget_group_id',
        'Nhóm ngân sách',
        [
          ['', 'Chưa phân nhóm'],
          ...(f.budget_limits || []).map((g) => [g.id, g.name]),
        ],
        c.budget_group_id || '',
      );
    } else if (['task_save', 'milestone_save'].includes(action)) {
      const row =
        (action === 'task_save' ? f.tasks : f.milestones).find(
          (r) => r.id === id,
        ) || {};
      body =
        input(
          'title',
          'Tên công việc',
          row.title,
          'text',
          'required maxlength="300"',
        ) +
        input('due_date', 'Hạn hoàn thành', row.due_date, 'date') +
        (action === 'task_save'
          ? select(
              'assigned_to',
              'Người phụ trách',
              f.members.map((m) => [m.id, m.full_name]),
              row.assigned_to || this.data.profileId,
            )
          : '');
    } else if (action === 'expense_add')
      body =
        input('title', 'Khoản chi', '', 'text', 'required maxlength="300"') +
        num(
          'amount_million',
          'Số tiền (triệu đồng)',
          '',
          100000000,
          '0.01',
          0.01,
        ) +
        input('spent_on', 'Ngày chi', this.data.today, 'date', 'required') +
        `<p class="studio-muted">Dự phòng chưa phân bổ: ${money(c.reserve_budget_million)}. Chi phí này không phải số liệu đo hiệu quả KOC.</p>`;
    else if (action === 'schedule')
      body =
        input('start_date', 'Ngày bắt đầu', c.start_date, 'date', 'required') +
        input('end_date', 'Ngày kết thúc', c.end_date, 'date', 'required');
    else if (action === 'targets') {
      const k = c.kpi || {};
      body = `<div class="workbench-form-grid">${num('target_views', 'Lượt xem', k.target_views, 2147483647, '1')}${num('target_engagements', 'Lượt tương tác', k.target_engagements, 2147483647, '1')}${num('target_er', 'Tỷ lệ tương tác (%)', k.target_er, 100, '0.001')}${num('target_orders', 'Đơn hàng', k.target_orders, 2147483647, '1')}${num('target_revenue_million', 'Doanh thu (triệu)', c.target_revenue_million)}${num('target_content_count', 'Số nội dung', k.target_content_count || 3, 10000, '1', 1)}</div>`;
    } else if (['scenario_save', 'scenario_clone'].includes(action)) {
      const s = f.scenarios.find((v) => v.id === id) || {},
        p = s.explanation || {};
      if (action === 'scenario_clone') this.id = '';
      body =
        input(
          'name',
          'Tên phương án',
          s.name
            ? action === 'scenario_clone'
              ? s.name + ' - bản sao'
              : s.name
            : '',
          'text',
          'required maxlength="160"',
        ) +
        area('description', 'Định hướng', s.description || '', 2000).replace(
          ' required',
          '',
        ) +
        `<div class="workbench-form-grid">${num('estimated_cost_million', 'Ngân sách phương án (triệu)', s.estimated_cost_million || c.total_budget_million, 100000000, '0.01', 0.01)}${select(
          'platform',
          'Nền tảng',
          ['TikTok', 'Instagram', 'YouTube', 'Facebook'].map((v) => [v, v]),
          p.platform || c.metadata?.planning?.platform || 'TikTok',
        )}${input('format', 'Định dạng', p.format || 'Video trải nghiệm', 'text', 'required maxlength="100"')}</div><label>KOC <output data-range="koc_percent">${p.koc_percent ?? 70}</output>%<input type="range" name="koc_percent" min="0" max="100" value="${p.koc_percent ?? 70}"></label><label>Quảng cáo <output data-range="ads_percent">${p.ads_percent ?? 15}</output>%<input type="range" name="ads_percent" min="0" max="100" value="${p.ads_percent ?? 15}"></label><div class="workbench-form-grid">${num('large_count', 'KOC lớn (từ 300K)', p.large_count || 0, 1000, '1')}${num('medium_count', 'KOC vừa (100K-300K)', p.medium_count || 0, 1000, '1')}${num('micro_count', 'Micro-KOC (dưới 100K)', p.micro_count || 0, 1000, '1')}</div><div id="campaign-allocation" class="wb tint-c"></div><p class="studio-muted">Số lượng là nhu cầu dự kiến. Đây là kế hoạch sơ bộ; hiệu quả sẽ hiển thị khi có dữ liệu chiến dịch tương ứng.</p>`;
    } else if (action === 'budget_request')
      body =
        select(
          'request_type',
          'Loại đề nghị',
          [
            ['add_budget', 'Bổ sung ngân sách mới'],
            ['move_from_reserve', 'Chuyển từ dự phòng'],
          ],
          'add_budget',
        ) +
        num('amount_million', 'Số tiền (triệu)') +
        area('reason', 'Lý do đề nghị', '', 3000) +
        `<p>Dự phòng còn ${money(c.reserve_budget_million)}. Chuyển dự phòng không làm tăng tổng ngân sách.</p>`;
    else if (['packet_decide', 'budget_decide'].includes(action))
      body =
        (action === 'packet_decide'
          ? snapshotView(f.approvals.find((a) => a.id === id)?.snapshot)
          : `<p>${e(f.budgets.find((b) => b.id === id)?.reason || '')}</p>`) +
        select(
          'decision',
          'Quyết định',
          [
            ['approve', 'Phê duyệt'],
            ...(action === 'packet_decide'
              ? [['request_revision', 'Yêu cầu chỉnh sửa']]
              : []),
            ['reject', 'Từ chối'],
          ],
          'approve',
        ) +
        area('reason', 'Ghi chú / lý do', '', 3000).replace(' required', '');
    else if (['condition_add', 'condition_update'].includes(action)) {
      const condition = f.conditions.find((r) => r.id === id) || {};
      body =
        area(
          'content',
          'Điều kiện cần đáp ứng',
          condition.content || '',
          3000,
        ) +
        select(
          'assigned_to',
          'Người thực hiện',
          f.members
            .filter((m) => m.role === 'marketing')
            .map((m) => [m.id, m.full_name]),
          condition.assigned_to || c.owner_id,
        ) +
        input(
          'due_date',
          'Hạn hoàn thành',
          condition.due_date || c.start_date,
          'date',
          'required',
        );
    } else if (action === 'packet_submit')
      body =
        snapshotView(f.preview) +
        `<p class="wb tint-d">Bản chụp sẽ được lưu bất biến. Hệ thống kiểm tra KOC chính, giá chốt và ngân sách trước khi gửi.</p>`;
    else
      body = `<p>${e(actionNames[action] || action)}${action === 'transition' ? ' → ' + e({ planning: 'Lập kế hoạch', draft: 'Bản nháp', koc_search: 'Tìm KOC', shortlisted: 'Đã chọn KOC', negotiating: 'Đàm phán', running: 'Triển khai', completed: 'Hoàn thành', analyzed: 'Đã phân tích', closed: 'Đóng chiến dịch' }[direct?.status] || '') : ''}?</p>${action === 'scenario_select' ? '<p>Chọn phương án để đưa vào hồ sơ duyệt; không tự thay tổng ngân sách đã được cấp.</p>' : ''}`;
    this.dialog.innerHTML = `<div class="dialog-title"><h2>${e(actionNames[this.action] || 'Nhân bản kịch bản')}</h2><button type="button" class="studio-icon" data-campaign-close title="Đóng" aria-label="Đóng"><i data-lucide="x"></i></button></div><form id="campaign-action-form">${body}<div class="form-error" role="alert" hidden></div><div class="campaign-dialog-footer"><button class="btn o" type="button" data-campaign-close>Hủy</button><button class="btn" type="submit"><i data-lucide="${action.includes('delete') ? 'trash-2' : 'check'}"></i>${action === 'packet_submit' ? 'Gửi duyệt' : 'Xác nhận'}</button></div></form>`;
    const required = {
      expense_add: ['amount_million'],
      budget_request: ['amount_million'],
      targets: ['target_content_count'],
      scenario_save: [
        'estimated_cost_million',
        'large_count',
        'medium_count',
        'micro_count',
      ],
    };
    for (const name of required[this.action] || [])
      this.dialog.querySelector(`[name="${name}"]`).required = true;
    this.dialog.showModal();
    this.previewAllocation();
    icons();
  }
  previewAllocation() {
    const form = this.dialog.querySelector('form');
    if (!form) return;
    if (this.action === 'schedule')
      form.elements.end_date.min = form.elements.start_date.value;
    if (['packet_decide', 'budget_decide'].includes(this.action))
      form.elements.reason.required =
        form.elements.decision.value !== 'approve';
    for (const output of this.dialog.querySelectorAll('[data-range]'))
      output.textContent = form.elements[output.dataset.range].value;
    const target = this.dialog.querySelector('#campaign-allocation');
    if (target) {
      const values = Object.fromEntries(new FormData(form)),
        total = Number(values.estimated_cost_million),
        k = Number(values.koc_percent),
        a = Number(values.ads_percent);
      form.elements.koc_percent.setCustomValidity(
        k + a > 100
          ? 'Tổng phân bổ KOC và quảng cáo không được vượt 100%.'
          : '',
      );
      target.textContent = `KOC: ${money((total * k) / 100)} · Quảng cáo: ${money((total * a) / 100)} · Còn lại: ${money((total * (100 - k - a)) / 100)}`;
    }
  }
  async submit(event) {
    event.preventDefault();
    if (this.saving) return;
    const form = event.target,
      values = Object.fromEntries(new FormData(form));
    let payload = this.direct || { ...values };
    for (const key of ['id', 'assigned_to', 'due_date', 'budget_group_id'])
      if (payload[key] === '') payload[key] = null;
    if (this.id && !this.direct) payload.id = this.id;
    if (this.action === 'question_add') payload.id = this.id;
    if (
      ['task_save', 'milestone_save', 'scenario_save'].includes(this.action) &&
      !this.id
    )
      payload.id = null;
    if (
      ['scenario_save', 'expense_add', 'budget_request'].includes(this.action)
    )
      for (const key of [
        'estimated_cost_million',
        'amount_million',
        'large_count',
        'medium_count',
        'micro_count',
        'koc_percent',
        'ads_percent',
      ])
        if (key in payload) payload[key] = Number(payload[key]);
    if (this.action === 'targets')
      for (const key of Object.keys(payload))
        payload[key] = payload[key] === '' ? null : Number(payload[key]);
    if (this.action === 'strategy') {
      payload.desired_koc_count = Number(payload.desired_koc_count);
      payload.content_control = Number(payload.content_control);
      payload.styles = new FormData(form).getAll('styles');
    }
    const errorBox = form.querySelector('.form-error');
    errorBox.hidden = true;
    const version = this.data.flow.campaign.updated_at;
    const signature = JSON.stringify(payload);
    // Retrying an uncertain network result must reuse the same operation ID.
    if (!this.pending || this.pending.signature !== signature)
      this.pending = {
        signature,
        action: this.action,
        request_id: crypto.randomUUID(),
        expected_updated_at: version,
        payload,
      };
    this.saving = true;
    form.inert = true;
    this.dialog.setAttribute('aria-busy', 'true');
    try {
      await api(`/api/v1/studio/campaigns/${this.data.campaign.id}/commands`, {
        method: 'POST',
        data: {
          action: this.pending.action,
          request_id: this.pending.request_id,
          expected_updated_at: this.pending.expected_updated_at,
          payload: this.pending.payload,
        },
      });
      this.saving = false;
      this.close(true);
      toast('Đã lưu thay đổi.');
      await this.changed(true);
    } catch (error) {
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      errorBox.innerHTML = `${e(error.message)}${error.status === 409 ? '<br><button type="button" class="btn o s" data-campaign-reload><i data-lucide="refresh-cw"></i>Tải bản mới</button>' : ''}`;
      errorBox.hidden = false;
      errorBox.scrollIntoView({ block: 'nearest' });
      icons();
    } finally {
      this.saving = false;
      form.inert = false;
      this.dialog.removeAttribute('aria-busy');
    }
  }
  async reload() {
    if (
      this.saving ||
      !confirm('Tải bản mới và bỏ nội dung đang nhập trong biểu mẫu này?')
    )
      return;
    this.close(true);
    await this.changed(true);
  }
}
