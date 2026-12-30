import { escape as e, icons, toast } from '../ui.js';
import { actionButton as btn, OperationForms } from '../operations-forms.js';
import { fileLink } from '../business-files.js';
import { ResultImport } from './result-import.js';
import { calendarMarkup, monthOffset, weekOffset } from './content-calendar.js';
import { latestActual as selectActual } from './campaign-insights.js';
import { reportVisuals } from './report-visuals.js';
import { invitationMarkup, invitationText } from './collaboration-tools.js';
import { cooperationDossier } from './cooperation-dossiers.js';
import {
  chip,
  date,
  empty,
  fact,
  money,
  metrics,
  number,
  safeLink,
  table,
} from './components.js';

const title = (text, actions = '') =>
  `<div class="studio-section-title"><h2>${e(text)}</h2><div class="campaign-row-actions">${actions}</div></div>`;
const block = (text, body, actions = '') =>
  `<section class="operation-section">${title(text, actions)}${body}</section>`;
const states = {
  new: 'Mới',
  contacted: 'Đã liên hệ',
  partner: 'Đối tác',
  inactive: 'Ngừng theo dõi',
  repeat: 'Ưu tiên hợp tác lại',
  consider: 'Cân nhắc thêm',
  avoid: 'Không hợp tác lại',
  keep: 'Giữ',
  replace: 'Yêu cầu thay',
  remove: 'Loại',
  passed: 'Đạt',
  failed: 'Cần sửa',
  overridden: 'Ngoại lệ',
  open: 'Mở',
  reported: 'Đã báo cáo',
  closed: 'Đã đóng',
};
const state = (value) =>
  states[value]
    ? `<span class="chip tint-a">${e(states[value])}</span>`
    : chip(value);
const latest = (rows, key) => [
  ...new Map([...rows].reverse().map((r) => [r[key], r])).values(),
];

export class ManualWorkflows {
  constructor(container, changed) {
    this.container = container;
    this.changed = changed;
    this.selectedContent = new Set();
    this.calendarView = 'month';
    this.imports = new ResultImport(() => this.data, changed);
    this.forms = new OperationForms(
      container,
      () => this.context(),
      changed,
      'campaign',
    );
    container.addEventListener('click', (event) => {
      if (event.target.closest('[data-invitation-copy]')) {
        const text = container.querySelector('[data-invitation-text]');
        navigator.clipboard.writeText(text.value).then(() => toast('Đã sao chép lời mời.'), () => { text.focus(); text.select(); toast('Đã chọn lời mời. Nhấn Ctrl+C để sao chép.'); });
      }
      const copyBrief = event.target.closest('[data-brief-copy]');
      if (copyBrief) this.copyBrief(copyBrief.dataset.briefCopy);
      if (event.target.closest('[data-op-print]')) window.print();
      const importer = event.target.closest('[data-results-import]');
      if (importer) this.imports.open(importer.dataset.resultsImport);
      const step = event.target.closest('[data-calendar-step]');
      if (step) {
        if (this.calendarView === 'week') {
          this.calendarAnchor = weekOffset(this.calendarAnchor || this.month + '-01', Number(step.dataset.calendarStep));
          this.month = this.calendarAnchor.slice(0, 7);
        } else this.month = monthOffset(this.month, Number(step.dataset.calendarStep));
        this.paintCalendar();
      }
      const calendarView = event.target.closest('[data-calendar-view]');
      if (calendarView) {
        this.calendarView = calendarView.dataset.calendarView;
        this.calendarAnchor ||= this.month + '-01';
        this.paintCalendar();
      }
      const bulk = event.target.closest('[data-content-bulk]');
      if (bulk && this.selectedContent.size)
        this.forms.open(
          bulk.dataset.contentBulk,
          '',
          {},
          { ids: [...this.selectedContent] },
        );
    });
    container.addEventListener('change', (event) => {
      if (event.target.matches('[data-invitation-select]')) {
        container.querySelector('[data-invitation-text]').value = invitationText(this.data, this.data.kocs.find(row => row.id === event.target.value));
      }
      if (!event.target.matches('[data-dossier-koc]') || !this.data) return;
      this.dossierId = event.target.value;
      container.querySelector('#cooperation-dossiers').outerHTML =
        this.dossierMarkup();
      icons();
    });
    container.addEventListener('change', (event) => {
      if (
        event.target.matches('[data-calendar-month]') &&
        /^\d{4}-\d{2}$/.test(event.target.value)
      ) {
        this.month = event.target.value;
        this.calendarAnchor = this.month + '-01';
        this.paintCalendar();
      }
      if (event.target.matches('[data-calendar-anchor]') && /^\d{4}-\d{2}-\d{2}$/.test(event.target.value)) {
        this.calendarAnchor = event.target.value;
        this.month = this.calendarAnchor.slice(0, 7);
        this.paintCalendar();
      }
      if (event.target.matches('[data-calendar-koc]')) {
        this.calendarKoc = event.target.value;
        this.paintCalendar();
      }
      if (event.target.matches('[data-content-select]')) {
        const id = event.target.dataset.contentSelect;
        if (event.target.checked) this.selectedContent.add(id);
        else this.selectedContent.delete(id);
        const count = container.querySelector('[data-content-selected]');
        if (count) count.textContent = this.selectedContent.size;
        container
          .querySelectorAll('[data-content-bulk]')
          .forEach((node) => (node.disabled = !this.selectedContent.size));
      }
    });
    container.addEventListener('dragstart', (event) => {
      const node = event.target.closest('[data-content-drag]');
      if (!node) return;
      this.draggedContent = {
        id: node.dataset.contentDrag,
        field: node.dataset.contentField,
      };
      event.dataTransfer.setData(
        'application/x-koc-content',
        node.dataset.contentDrag,
      );
    });
    container.addEventListener('dragover', (event) => {
      if (
        this.draggedContent &&
        event.target.closest('[data-calendar-day],[data-content-column]')
      )
        event.preventDefault();
    });
    container.addEventListener('dragend', () => {
      this.draggedContent = null;
    });
    container.addEventListener('drop', (event) => {
      const drag = this.draggedContent,
        target = event.target.closest(
          '[data-calendar-day],[data-content-column]',
        );
      if (!drag || !target || !this.canEdit()) return;
      event.preventDefault();
      const item = this.data.content.find((r) => r.id === drag.id);
      if (!item) return;
      if (target.dataset.calendarDay)
        this.forms.open(
          'content_schedule',
          item.id,
          {},
          { [drag.field || 'publish_date']: target.dataset.calendarDay },
        );
      else if (
        target.dataset.contentColumn === 'draft' &&
        ['assigned', 'needs_revision'].includes(item.status)
      )
        this.forms.open('content_stage', item.id, { value: 'submitted' });
      else if (
        target.dataset.contentColumn === 'published' &&
        item.status === 'approved'
      )
        this.forms.open('content_stage', item.id, { value: 'published' });
      else toast('Trạng thái này cần xử lý qua bước kiểm tra hoặc phê duyệt.');
      this.draggedContent = null;
    });
  }
  bind(data, profile) {
    if (this.data?.campaign.id !== data.campaign.id) {
      this.selectedContent.clear();
      this.month = null;
      this.calendarKoc = '';
    }
    this.data = data;
    this.profile = profile;
    this.month ||= new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    })
      .format(new Date())
      .slice(0, 7);
  }
  context() {
    if (!this.data) return null;
    return {
      scope: 'campaign',
      data: this.data,
      endpoint: `/api/v1/studio/campaigns/${this.data.campaign.id}/commands`,
      defaults: (a, id) => this.defaults(a, id),
      options: (source) => this.options(source),
    };
  }
  options(source) {
    const d = this.data;
    if (source === 'catalog')
      return [
        ...new Map([
          ...(this.catalog || []).map((k) => [k.id, k.display_name]),
          ...d.kocs.map((k) => [k.koc_id, k.display_name]),
        ]).entries(),
      ];
    if (source === 'kocs') return d.kocs.map((k) => [k.id, k.display_name]);
    if (source === 'campaign_koc_profiles')
      return d.kocs.map((k) => [k.koc_id, k.display_name]);
    if (source === 'marketing')
      return d.members
        .filter((m) => m.role === 'marketing')
        .map((m) => [m.id, m.full_name]);
    if (source === 'budget_groups')
      return (d.budget_limits || []).map((g) => [g.id, g.name]);
    return [];
  }
  defaults(action, id) {
    const d = this.data,
      today = new Date().toLocaleDateString('en-CA', {
        timeZone: 'Asia/Ho_Chi_Minh',
      }),
      k = d.kocs.find((x) => x.id === id);
    let row = {};
    if (action === 'content_save')
      row = d.content.find((x) => x.id === id) || {};
    if (action === 'content_schedule')
      row = d.content.find((x) => x.id === id) || {};
    if (action === 'budget_group_set')
      row = { budget_group_id: d.campaign.budget_group_id };
    if (action === 'shortlist_save')
      row = {
        ...k,
        koc_id: k?.koc_id || '',
        group_type: k?.group_type || 'main',
      };
    if (action === 'relationship_save')
      row = d.relationships.find((x) => x.id === id) || {
        koc_id: k?.koc_id || id,
        stage: 'new',
      };
    if (action === 'contract_save') {
      const c = d.contracts.find((x) => x.id === id);
      row = c || {
        campaign_koc_id: k?.id || '',
        usage_months: 3,
        usage_channels: ['social'],
      };
    }
    if (action === 'fee_finalize')
      row = {
        campaign_koc_id: k?.id || '',
        amount_million: k?.offered_fee_million || k?.quoted_fee_million || 0,
      };
    if (
      ['offer_add', 'payment_save', 'performance_add', 'review_add'].includes(
        action,
      )
    )
      row = { campaign_koc_id: k?.id || '' };
    if (action === 'koc_decide')
      row = {
        id: d.approvals.find((x) =>
          ['waiting', 'waiting_high_approval'].includes(x.status),
        )?.id,
        campaign_koc_id: k?.id,
        decision: 'keep',
      };
    if (action === 'packet_partial')
      row = {
        id: d.approvals.find((x) =>
          ['waiting', 'waiting_high_approval'].includes(x.status),
        )?.id,
      };
    if (action === 'drift_review') row = { decision: 'request_revision' };
    return {
      brief: d.campaign.brief || '',
      platform: 'TikTok',
      due_date: today,
      measured_from: today,
      measured_to: today,
      decision: 'approve',
      ...row,
    };
  }
  canEdit() {
    return this.data.can_manage && this.data.campaign.status !== 'closed';
  }
  isReviewer() {
    return ['marketing_manager', 'business_admin'].includes(this.data.role);
  }
  kocName(id) {
    return (
      this.data.kocs.find((k) => k.id === id)?.display_name || 'Chưa giao KOC'
    );
  }
  async copyBrief(id) {
    const brief = this.data?.content.find((item) => item.id === id)?.brief;
    if (!brief) return;
    try {
      await navigator.clipboard.writeText(brief);
      toast('Đã sao chép brief.');
    } catch {
      toast('Chưa sao chép được. Bạn có thể chọn nội dung brief để sao chép.');
    }
  }
  dossierMarkup() {
    return cooperationDossier(this.data, this.dossierId, (person) =>
      this.canEdit()
        ? this.action(
            'relationship_save',
            'Cập nhật liên hệ',
            person.id,
            'contact',
          )
        : '',
    );
  }
  action(a, t, id = '', icon = 'pencil', extra = {}) {
    return btn(a, t, id, icon, extra);
  }
  paintCalendar() {
    const target = this.container.querySelector('[data-content-calendar]');
    if (target)
      target.outerHTML = calendarMarkup(
        this.data,
        this.month,
        this.calendarKoc,
        this.calendarView,
        this.calendarAnchor,
      );
    icons();
  }
  importButton(kind) {
    return this.canEdit()
      ? `<button type="button" class="btn o s" data-results-import="${kind}"><i data-lucide="file-up"></i>Nhập từ tệp</button>`
      : '';
  }
  render(view, tab) {
    const d = this.data,
      edit = this.canEdit(),
      review = this.isReviewer(),
      a = (...args) => this.action(...args);
    if (view === 'kocs') {
      if (tab === 'decisions') {
        const packet = d.approvals.find((x) =>
          ['waiting', 'waiting_high_approval'].includes(x.status),
        );
        return block(
          'Duyệt từng KOC',
          table(
            ['KOC', 'Phí chốt', 'Quyết định', 'Lý do', ''],
            d.kocs.map((k) => {
              const decision = d.koc_decisions.find(
                (x) => x.campaign_koc_id === k.id && x.packet_id === packet?.id,
              );
              return [
                e(k.display_name),
                money(k.final_fee_million),
                decision ? state(decision.decision) : 'Chưa quyết định',
                e(decision?.reason || ''),
                review && packet
                  ? a('koc_decide', 'Quyết định', k.id, 'user-check')
                  : '',
              ];
            }),
          ),
          review && packet
            ? a(
                'packet_partial',
                'Gửi yêu cầu thay KOC',
                packet.id,
                'git-pull-request',
              )
            : '',
        );
      }
      if (tab === 'shortlist')
        return block(
          'Danh sách KOC đã chọn',
          table(
            ['KOC', 'Nhóm', 'Phí chốt', 'Ghi chú', 'Thao tác'],
            d.kocs.map((k) => [
              e(k.display_name),
              state(k.group_type),
              money(k.final_fee_million),
              e(k.notes || ''),
              edit
                ? a('shortlist_save', 'Đổi nhóm', k.id) +
                  a('shortlist_remove', 'Gỡ', k.id, 'user-minus')
                : '',
            ]),
          ),
          edit
            ? `<a class="btn o s" href="#/kocs/discover?campaign=${d.campaign.id}"><i data-lucide="user-plus"></i>Chọn KOC</a>`
            : '',
        );
      return block(
        'Quan hệ KOC',
        table(
          ['KOC', 'Giai đoạn', 'Liên hệ', 'Hẹn lại', 'Ghi chú', ''],
          d.relationships.map((r) => [
            e(
              d.kocs.find((k) => k.koc_id === r.koc_id)?.display_name ||
                r.koc_id,
            ),
            state(r.stage),
            date(r.last_contact_at),
            date(r.next_contact_at),
            e(r.notes || ''),
            edit ? a('relationship_save', 'Cập nhật', r.id) : '',
          ]),
        ),
        edit ? a('relationship_save', 'Thêm quan hệ', '', 'user-plus') : '',
      );
    }
    if (view === 'collaboration') {
      if (tab === 'dossiers') return this.dossierMarkup() + this.risks();
      if (tab === 'contracts')
        return block(
          'Hợp đồng',
          table(
            ['KOC', 'Bàn giao', 'Quyền sử dụng', 'Trạng thái', 'Tệp', ''],
            d.contracts.map((r) => [
              e(this.kocName(r.campaign_koc_id)),
              e(r.deliverables),
              e(
                `${r.usage_channels.join(', ')} · ${r.usage_months} tháng${r.exclusive_industry ? ' · Độc quyền' : ''}`,
              ),
              state(r.status),
              fileLink(r.file_url),
              edit
                ? a('contract_save', 'Sửa', r.id) +
                  a('contract_stage', 'Chuyển bước', r.id, 'arrow-right')
                : '',
            ]),
          ),
          edit ? a('contract_save', 'Soạn hợp đồng', '', 'file-plus-2') : '',
        );
      if (tab === 'payments')
        return block(
          'Thanh toán',
          table(
            ['KOC', 'Đợt chi', 'Số tiền', 'Hạn', 'Trạng thái', 'Phản hồi', ''],
            d.payments.map((r) => [
              e(this.kocName(r.campaign_koc_id)),
              e(r.label),
              money(r.amount_million),
              date(r.due_date),
              state(r.status),
              e(r.decision_reason || ''),
              (edit
                ? r.status === 'approved'
                  ? a('payment_paid', 'Xác nhận chi', r.id, 'check')
                  : ['planned', 'rejected'].includes(r.status)
                    ? a('payment_submit', 'Gửi duyệt', r.id, 'send')
                    : ''
                : '') +
                (review && r.status === 'waiting_approval'
                  ? a('payment_decide', 'Duyệt chi', r.id, 'clipboard-check')
                  : ''),
            ]),
          ),
          edit ? a('payment_save', 'Thêm đợt chi', '', 'plus') : '',
        );
      if (tab === 'negotiation')
        return (
          invitationMarkup(d) +
          block(
            'Chốt phí hợp tác',
            table(
              [
                'KOC',
                'KOC báo giá',
                'Doanh nghiệp đề nghị',
                'Phí chốt',
                'Trạng thái',
                '',
              ],
              d.kocs.map((k) => [
                e(k.display_name),
                money(k.quoted_fee_million),
                money(k.offered_fee_million),
                money(k.final_fee_million),
                state(k.negotiation_status),
                edit
                  ? a('offer_add', 'Đề nghị', k.id, 'message-square-plus') +
                    a('fee_finalize', 'Chốt phí', k.id, 'check')
                  : '',
              ]),
            ),
          ) +
          block(
            'Sổ đàm phán',
            table(
              [
                'Thời điểm',
                'KOC',
                'Bên đề nghị',
                'Số tiền',
                'Bàn giao',
                'Hạn',
                'Ghi chú',
              ],
              d.offers.map((r) => [
                date(r.created_at),
                e(this.kocName(r.campaign_koc_id)),
                r.from_party === 'koc' ? 'KOC' : 'Doanh nghiệp',
                money(r.amount_million),
                e(r.deliverables),
                date(r.deadline),
                e(r.note),
              ]),
            ),
          )
        );
      return (
        block(
          tab === 'dossiers' ? 'Hồ sơ hợp tác' : 'Điều phối hợp tác',
          table(
            ['KOC', 'Đàm phán', 'Hợp đồng', 'Nội dung', 'Đã chi', ''],
            d.kocs.map((k) => [
              e(k.display_name),
              state(k.negotiation_status),
              state(k.contract_status),
              number(
                d.content.filter((x) => x.campaign_koc_id === k.id).length,
              ),
              money(
                d.payments
                  .filter(
                    (x) => x.campaign_koc_id === k.id && x.status === 'paid',
                  )
                  .reduce((s, x) => s + Number(x.amount_million), 0),
              ),
              edit ? a('relationship_save', 'Liên hệ', k.id, 'contact') : '',
            ]),
          ),
        ) + this.risks()
      );
    }
    if (view === 'content') {
      const controls = edit
        ? a('content_save', 'Tạo nội dung', '', 'plus')
        : '';
      if (tab === 'compliance')
        return (
          block(
            'Tuân thủ nội dung',
            table(
              ['Nội dung', 'Trạng thái', 'Kiểm tra', 'Vấn đề', ''],
              d.content.map((r) => {
                const check = d.compliance.find(
                  (x) => x.content_item_id === r.id,
                );
                return [
                  e(r.title),
                  state(check?.status || 'pending'),
                  (check?.checklist || [])
                    .map(
                      (x) =>
                        `<p>${x.checked ? 'Đã kiểm tra: ' : 'Chưa kiểm tra: '}${e(x.label)}</p>`,
                    )
                    .join(''),
                  e((check?.issues || []).join('; ')),
                  (edit
                    ? a('compliance_check', 'Gửi kiểm tra', r.id, 'list-checks')
                    : '') +
                    (review
                      ? a(
                          'compliance_review',
                          'Quyết định',
                          r.id,
                          'clipboard-check',
                        )
                      : ''),
                ];
              }),
            ),
          ) + this.risks()
        );
      if (tab === 'briefs')
        return block(
          'Brief nội dung',
          `<div class="workbench-cards">${d.content.map((r) => `<article class="card"><h3>${e(r.title)}</h3><small>${e(this.kocName(r.campaign_koc_id))}</small><p class="brief-text">${e(r.brief || 'Chưa có brief.')}</p><p>${r.brief_sent_at ? 'Đã gửi: ' + date(r.brief_sent_at) : 'Chưa gửi'}</p><div class="campaign-row-actions"><button type="button" class="btn o s" data-brief-copy="${r.id}" ${r.brief ? '' : 'disabled'}><i data-lucide="copy"></i>Sao chép brief</button>${edit ? a('content_save', 'Sửa brief', r.id) + a('brief_sent', 'Đánh dấu đã gửi', r.id, 'send') : ''}</div></article>`).join('') || empty('Chưa có brief.')}</div>`,
          controls,
        );
      if (tab === 'calendar')
        return (
          calendarMarkup(d, this.month, this.calendarKoc, this.calendarView, this.calendarAnchor) +
          block(
            'Lịch đăng',
            table(
              ['Ngày', 'Giờ', 'Nội dung', 'Nền tảng', 'KOC', 'Trạng thái', ''],
              [...d.content]
                .sort((x, y) =>
                  (x.publish_date || '9999').localeCompare(
                    y.publish_date || '9999',
                  ),
                )
                .map((r) => [
                  date(r.publish_date),
                  e(r.publish_time?.slice(0, 5) || 'Chưa đặt'),
                  e(r.title),
                  e(r.platform),
                  e(this.kocName(r.campaign_koc_id)),
                  state(r.status),
                  edit
                    ? a('content_schedule', 'Đổi lịch', r.id, 'calendar-days')
                    : '',
                ]),
            ),
            controls,
          ) +
          block(
            'Mốc triển khai',
            table(
              ['Mốc', 'Hạn', 'Hoàn tất'],
              d.milestones.map((r) => [
                e(r.title),
                date(r.due_date),
                r.completed_at ? date(r.completed_at) : 'Chưa hoàn tất',
              ]),
            ),
          )
        );
      return block(
        'Bài đăng',
        `${edit ? `<div class="campaign-row-actions content-bulk-bar"><span>Đã chọn <b data-content-selected>${this.selectedContent.size}</b></span><button type="button" class="btn o s" data-content-bulk="content_bulk_submit" ${this.selectedContent.size ? '' : 'disabled'}><i data-lucide="send"></i>Nộp kiểm tra</button><button type="button" class="btn o s" data-content-bulk="brief_bulk_sent" ${this.selectedContent.size ? '' : 'disabled'}><i data-lucide="mail-check"></i>Đã gửi brief</button></div>` : ''}<div class="workbench-board operation-board">${[
          ['request', 'Yêu cầu', ['not_assigned', 'assigned']],
          ['draft', 'Bản nháp', ['submitted', 'needs_revision']],
          ['approved', 'Đã duyệt', ['approved']],
          ['published', 'Đã đăng', ['published']],
        ]
          .map(
            ([column, label, statuses]) =>
              `<section data-content-column="${column}" class="tint-${column === 'approved' ? 'c' : column === 'published' ? 'd' : 'a'}"><h3>${e(label)}</h3>${
                d.content
                  .filter((r) => statuses.includes(r.status))
                  .map(
                    (r) =>
                      `<article class="card" ${edit && r.status !== 'published' ? `draggable="true" data-content-drag="${r.id}"` : ''}>${edit && r.status !== 'published' ? `<label><input type="checkbox" data-content-select="${r.id}" ${this.selectedContent.has(r.id) ? 'checked' : ''}>Chọn</label>` : ''}<h3>${e(r.title)}</h3>${state(r.status)}<small>${e(r.platform)} · ${date(r.publish_date)}</small><p>${e(this.kocName(r.campaign_koc_id))}</p><p class="brief-text">${e(r.caption)}</p>${safeLink(r.published_url, 'Bài đã đăng')}<div class="campaign-row-actions">${edit ? (r.status !== 'published' ? a('content_save', 'Sửa', r.id) : '') + (['assigned', 'needs_revision'].includes(r.status) ? a('content_stage', 'Nộp kiểm tra', r.id, 'send', { value: 'submitted' }) : '') + (r.status === 'approved' ? a('content_stage', 'Xác nhận đăng', r.id, 'external-link', { value: 'published' }) : '') + (['not_assigned', 'assigned', 'needs_revision'].includes(r.status) ? a('content_delete', 'Xóa', r.id, 'trash-2') : '') : ''}</div></article>`,
                  )
                  .join('') || '<p class="studio-muted">Chưa có bài</p>'
              }</section>`,
          )
          .join('')}</div>`,
        controls,
      );
    }
    if (view === 'results') {
      if (tab === 'memory')
        return empty(
          'Chưa có dữ liệu bộ nhớ AI được xác thực.',
          'brain-circuit',
        );
      if (tab === 'performance')
        return block(
          'Số liệu KOC',
          table(
            [
              'KOC',
              'Lượt xem',
              'Tương tác',
              'Lượt nhấp',
              'Đơn hàng',
              'Doanh thu',
              'Nguồn',
              'Kỳ đo',
            ],
            d.performance.map((r) => [
              e(this.kocName(r.campaign_koc_id)),
              number(r.views),
              number(r.engagements),
              number(r.clicks),
              number(r.orders),
              money(r.revenue_million),
              e(r.source || 'Chưa ghi nguồn'),
              `${date(r.measured_from)} - ${date(r.measured_to)}`,
            ]),
          ),
          edit
            ? a('performance_add', 'Nhập số liệu', '', 'plus') +
                this.importButton('performance')
            : '',
        );
      if (tab === 'reviews')
        return block(
          'Đánh giá hợp tác',
          table(
            ['KOC', 'Nội dung', 'Đúng hạn', 'Giao tiếp', 'Lần sau', 'Ghi chú'],
            d.reviews.map((r) => [
              e(this.kocName(r.campaign_koc_id)),
              `${r.content_score}/5`,
              `${r.timeliness_score}/5`,
              `${r.communication_score}/5`,
              state(r.decision),
              e(r.note),
            ]),
          ),
          edit ? a('review_add', 'Ghi đánh giá', '', 'star') : '',
        );
      const latestActual = selectActual(d.actuals),
        cost = latestActual?.cost_million,
        revenue = latestActual?.revenue_million;
      const summary = block(
          'Kết quả thực tế',
          fact([
            [
              'Lượt xem',
              latestActual ? number(latestActual.views) : 'Chưa có số liệu',
            ],
            [
              'Tương tác',
              latestActual
                ? number(latestActual.engagements)
                : 'Chưa có số liệu',
            ],
            ['Doanh thu', money(revenue)],
            ['Chi phí', money(cost)],
            ['Đơn hàng', number(latestActual?.orders)],
            ...[
              ['er', 'Tỷ lệ tương tác'],
              ['ctr', 'CTR'],
              ['cvr', 'CVR'],
              ['roi', 'ROI'],
            ].map(([key, label]) => [
              label,
              latestActual?.metrics?.[key] == null
                ? 'Chưa tính'
                : number(latestActual.metrics[key] * 100) + '%',
            ]),
            ...[
              ['cpv', 'CPV'],
              ['cpe', 'CPE'],
            ].map(([key, label]) => [
              label,
              latestActual?.metrics?.[key] == null
                ? 'Chưa tính'
                : number(latestActual.metrics[key]) + ' đ',
            ]),
            [
              'ROAS',
              latestActual?.metrics?.roas != null
                ? number(latestActual.metrics.roas) + 'x'
                : 'Chưa tính',
            ],
            ['Nguồn', latestActual?.source || 'Chưa có'],
            [
              'Kỳ đo',
              latestActual
                ? `${date(latestActual.measured_from)} - ${date(latestActual.measured_to)}`
                : 'Chưa có',
            ],
          ]),
        ),
        actions = edit
          ? a('actual_save', 'Nhập kết quả', '', 'plus') +
            this.importButton('actuals')
          : '';
      if (tab === 'reports')
        return (
          title('Báo cáo chiến dịch') +
          metrics([
            ['Lượt xem', number(latestActual?.views)],
            ['Doanh thu', money(revenue)],
            [
              'ROAS',
              latestActual?.metrics?.roas == null
                ? 'Chưa tính'
                : number(latestActual.metrics.roas) + 'x',
            ],
            ['Đơn hàng', number(latestActual?.orders)],
          ]) +
          reportVisuals(d, (id) => this.kocName(id)) +
          block(
            'Báo cáo',
            `<div class="campaign-row-actions">${
              d.export_allowed
                ? `${[
                    ['actuals', 'Kết quả'],
                    ['performance', 'Số liệu KOC'],
                    ['contracts', 'Hợp đồng'],
                    ['payments', 'Thanh toán'],
                    ['content', 'Nội dung'],
                    ['reviews', 'Đánh giá'],
                    ['budgets', 'Ngân sách'],
                    ['compliance', 'Tuân thủ'],
                    ['negotiations', 'Đàm phán'],
                    ['approvals', 'Hồ sơ duyệt'],
                  ]
                    .map(
                      ([key, name]) =>
                        `<a class="btn o s" href="/api/v1/studio/campaigns/${d.campaign.id}/export?kind=${key}&format=xlsx"><i data-lucide="file-spreadsheet"></i>${name} Excel</a><a class="btn o s" href="/api/v1/studio/campaigns/${d.campaign.id}/export?kind=${key}"><i data-lucide="download"></i>${name} CSV</a>`,
                    )
                    .join(
                      '',
                    )}<button type="button" class="btn o" data-op-print><i data-lucide="printer"></i>In / PDF</button>`
                : '<p class="wb">Doanh nghiệp hoặc nền tảng đã tắt xuất báo cáo.</p>'
            }</div>`,
          ) +
          summary +
          block(
            'Xếp hạng doanh thu đã ghi nhận',
            table(
              ['KOC', 'Doanh thu', 'Lượt xem'],
              latest(d.performance, 'campaign_koc_id')
                .sort(
                  (x, y) =>
                    Number(y.revenue_million) - Number(x.revenue_million),
                )
                .map((r) => [
                  e(this.kocName(r.campaign_koc_id)),
                  money(r.revenue_million),
                  number(r.views),
                ]),
            ),
          )
        );
      return (
        title('Tổng hợp kết quả', actions) +
        summary +
        block(
          'Lịch sử lần nhập',
          table(
            [
              'Ngày nhập',
              'Lượt xem',
              'Tương tác',
              'Doanh thu',
              'Chi phí',
              'Nguồn',
            ],
            d.actuals.map((r) => [
              date(r.created_at),
              number(r.views),
              number(r.engagements),
              money(r.revenue_million),
              money(r.cost_million),
              e(r.source),
            ]),
          ),
        )
      );
    }
    return '';
  }
  risks() {
    const d = this.data,
      review = this.isReviewer();
    return block(
      'Rủi ro & người phụ trách',
      table(
        [
          'Cảnh báo',
          'Mức',
          'Trạng thái',
          'Bằng chứng / mô tả',
          'Phụ trách',
          '',
        ],
        d.risks.map((r) => {
          const ass = d.risk_assignments.find((x) => x.risk_id === r.id),
            name = d.members.find((x) => x.id === ass?.assigned_to)?.full_name;
          return [
            e(r.title),
            state(r.level),
            state(r.status),
            e(r.description) +
              (r.evidence?.source_description
                ? `<p>${e(r.evidence.source_description)}</p>${safeLink(r.evidence.source_url, 'Bằng chứng')}`
                : ''),
            e(name || 'Chưa giao') +
              (ass
                ? `<p>${date(ass.due_date)}</p><p>${e(ass.report_note || '')}</p>`
                : ''),
            review
              ? this.action('risk_assign', 'Giao việc', r.id, 'user-check') +
                this.action('risk_resolve', 'Xử lý', r.id, 'shield-check') +
                this.action('risk_reopen', 'Mở lại', r.id, 'rotate-ccw')
              : ass?.assigned_to === d.actor_id
                ? this.action('risk_report', 'Báo cáo', r.id, 'message-square')
                : '',
          ];
        }),
      ),
      this.canEdit() || review
        ? this.action('risk_create', 'Ghi nhận cảnh báo', '', 'shield-plus')
        : '',
    );
  }
}
