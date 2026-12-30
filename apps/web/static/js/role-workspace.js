import { api, escape as e, icons } from './ui.js';
import {
  actionButton as btn,
  OperationForms,
  forms,
} from './operations-forms.js';
import { actionNames } from './marketing/campaign-views.js';
import { ManualWorkflows } from './marketing/manual-workflows.js';
import { accountSecurity } from './account-security.js';
import { KocImports } from './koc-imports.js';
import { AIDatasets } from './ai-datasets.js';
import { RetrainingWorkspace } from './ai-retraining.js';
import { MonitoringWorkspace } from './ai-monitoring.js';
import { AIAssistant } from './marketing/ai-assistant.js';
import './business-files.js';
import {
  date,
  empty,
  fact,
  money,
  number,
  table,
  chip,
} from './marketing/components.js';

const roles = {
  marketing: 'Marketing',
  marketing_manager: 'Quản lý Marketing',
  business_admin: 'Quản trị doanh nghiệp',
  system_admin: 'Admin hệ thống',
};
const h = (t, actions = '') =>
  `<header class="studio-page-heading"><h1>${e(t)}</h1><div class="campaign-row-actions">${actions}</div></header>`;
const section = (t, body) =>
  `<section class="operation-section"><h2>${e(t)}</h2>${body}</section>`;
export const operationViews = new Set([
  'company',
  'brands',
  'rules',
  'permissions',
  'audit',
  'tenants',
  'system-users',
  'policies',
  'broadcasts',
  'health',
  'portfolio',
  'analysis',
  'weekly',
  'risks',
  'payments-review',
  'content-review',
  'sla',
  'delegations',
  'monitoring',
  'manual',
  'account',
  'notifications',
  'legal',
  'budget-limits',
  'alerts',
  'koc-data',
  'ai-data',
  'ai-retraining',
  'ai-monitoring',
]);

export class RoleWorkspace {
  constructor(main) {
    this.main = main;
    this.sequence = 0;
    this.selected = '';
    this.manualTab = 'content/posts';
    this.auditQuery = { search: '', from_date: '', to_date: '', page: 1 };
    this.forms = new OperationForms(
      main,
      () => this.context(),
      () => this.render(this.view, this.snapshot),
    );
    this.manual = new ManualWorkflows(main, () =>
      this.render(this.view, this.snapshot),
    );
    this.kocImports = new KocImports(main);
    this.aiDatasets = new AIDatasets(main);
    this.retraining = new RetrainingWorkspace(main);
    this.monitoring = new MonitoringWorkspace(main);
    this.ai = new AIAssistant(main);
    document.addEventListener('legal-changed', () => {
      if (this.view === 'legal') this.render(this.view, this.snapshot);
    });
    main.addEventListener('change', (event) => {
      if (event.target.matches('[data-operations-campaign]')) {
        this.selected = event.target.value;
        this.render(this.view, this.snapshot);
      }
    });
    main.addEventListener('click', (event) => {
      const auditPage = event.target.closest('[data-audit-page]');
      if (auditPage) {
        this.auditQuery.page += Number(auditPage.dataset.auditPage);
        this.render(this.view, this.snapshot);
      }
      const audit = event.target.closest('[data-audit-record]');
      if (audit) this.showAudit(audit.dataset.auditRecord);
      const week = event.target.closest('[data-week-offset]');
      if (week) {
        const day = new Date(this.weekFrom + 'T00:00:00Z');
        day.setUTCDate(day.getUTCDate() + Number(week.dataset.weekOffset) * 7);
        this.weekFrom = day.toISOString().slice(0, 10);
        this.render(this.view, this.snapshot);
      }
      const tab = event.target.closest('[data-manual-tab]');
      if (tab) {
        this.manualTab = tab.dataset.manualTab;
        this.paintManual();
      }
      if (event.target.closest('[data-operations-retry]'))
        this.render(this.view, this.snapshot);
      if (
        event.target.closest('[data-week-print]') &&
        (this.view === 'weekly'
          ? this.report?.export_allowed
          : this.manual.data?.export_allowed)
      )
        window.print();
    });
    main.addEventListener('submit', (event) => {
      if (!event.target.matches('[data-audit-search]')) return;
      event.preventDefault();
      this.auditQuery = {
        ...Object.fromEntries(new FormData(event.target)),
        page: 1,
      };
      this.render(this.view, this.snapshot);
    });
  }
  cancel() {
    this.sequence++;
    this.kocImports.cancel();
    this.aiDatasets.cancel();
    this.retraining.cancel();
    this.monitoring.cancel();
  }
  canLeave() {
    return (
      this.forms.canLeave() &&
      this.kocImports.canLeave() &&
      this.aiDatasets.canLeave() &&
      this.manual.forms.canLeave() &&
      this.manual.imports.canLeave() &&
      this.ai.canLeave() &&
      this.monitoring.canLeave() &&
      this.retraining.canLeave()
    );
  }
  context() {
    return this.data
      ? {
          scope: 'workspace',
          data: this.data,
          endpoint: '/api/v1/operations/commands',
          defaults: (a, id) => this.defaults(a, id),
          options: (s) => this.options(s),
        }
      : null;
  }
  options(source) {
    const p = this.data.profile;
    return source === 'delegates'
      ? this.data.members
          .filter((x) => x.is_active && x.role === p.role && x.id !== p.id)
          .map((x) => [x.id, x.full_name])
      : [];
  }
  defaults(action, id) {
    const d = this.data;
    if (action === 'budget_limit_save')
      return d.budget_limits.find((x) => x.id === id) || {};
    if (action === 'company_save') return d.company;
    if (action === 'rules_save') return d.rules;
    if (action === 'policies_save') return d.policies;
    if (action === 'brand_save') {
      const r = d.brands.find((x) => x.id === id);
      return r
        ? {
            ...r,
            disclosure: r.brand_rules?.required_disclosure || '#QuangCao',
          }
        : {
            primary_color: '#C9C3F2',
            secondary_color: '#B5D8C5',
            disclosure: '#QuangCao',
          };
    }
    if (['member_update', 'system_user_update'].includes(action))
      return d.members.find((x) => x.id === id) || {};
    if (action === 'company_status')
      return d.companies.find((x) => x.id === id) || {};
    if (action === 'delegation_save')
      return {
        level: d.profile.role === 'business_admin' ? 'high_level' : 'level_1',
        is_active: false,
      };
    if (action === 'broadcast_save')
      return { active_from: new Date().toISOString() };
    return {};
  }
  async render(view, snapshot) {
    const sequence = ++this.sequence;
    this.view = view;
    this.snapshot = snapshot;
    this.main.innerHTML =
      '<div class="studio-loading" role="status">Đang tải dữ liệu...</div>';
    try {
      const portfolioView = ['portfolio', 'analysis', 'risks', 'payments-review',
        'content-review', 'sla', 'monitoring', 'manual'].includes(view);
      const [d, portfolio] = await Promise.all([
        api('/api/v1/operations'),
        portfolioView ? api('/api/v1/studio/portfolio') : null,
      ]);
      if (sequence !== this.sequence) return;
      this.data = d;
      if (view === 'ai-retraining') return this.retraining.render(d.profile);
      if (view === 'ai-monitoring') return this.monitoring.render(d.profile);
      if (view === 'ai-data') {
        if (d.profile.role !== 'system_admin')
          throw new Error('Chỉ Admin hệ thống được quản lý dataset AI.');
        return this.aiDatasets.render();
      }
      if (view === 'koc-data') {
        if (d.profile.role !== 'system_admin')
          throw new Error('Chỉ Admin hệ thống được quản lý nguồn dữ liệu KOC.');
        return this.kocImports.render();
      }
      if (view === 'audit') {
        const params = new URLSearchParams(
          Object.entries(this.auditQuery).filter(([, value]) => value !== ''),
        );
        this.audit = await api('/api/v1/operations/audit?' + params);
        if (sequence !== this.sequence) return;
        this.auditQuery.page = this.audit.page;
      }
      if (view === 'health') {
        this.runtime = await api('/api/v1/operations/health');
        if (sequence !== this.sequence) return;
      }
      if (view === 'weekly') {
        if (!this.weekFrom) {
          const day = new Date(d.today + 'T00:00:00Z');
          day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7));
          this.weekFrom = day.toISOString().slice(0, 10);
        }
        this.report = await api(
          `/api/v1/operations/weekly?start=${this.weekFrom}`,
        );
        if (sequence !== this.sequence) return;
      }
      if (portfolioView) {
        if (sequence !== this.sequence) return;
        this.portfolio = portfolio;
        this.selected = portfolio.items.some((c) => c.id === this.selected)
          ? this.selected
          : portfolio.items[0]?.id || '';
        if (this.selected) {
          this.flow = await api(
            `/api/v1/studio/campaigns/${this.selected}/manual`,
          );
          if (sequence !== this.sequence) return;
          this.manual.bind(this.flow, d.profile);
        } else this.flow = null;
      }
      this.paint();
    } catch (error) {
      if (sequence !== this.sequence) return;
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      this.main.innerHTML =
        empty(error.message) +
        `<button type="button" class="btn o" data-operations-retry><i data-lucide="refresh-cw"></i>Thử lại</button>`;
      icons();
    }
  }
  paint() {
    const d = this.data,
      view = this.view,
      admin = d.profile.role === 'business_admin',
      sys = d.profile.role === 'system_admin';
    let html = '';
    const action = (...args) => btn(...args);
    if (view === 'company')
      html =
        h(
          'Doanh nghiệp',
          admin ? action('company_save', 'Chỉnh sửa', '', 'pencil') : '',
        ) +
        fact([
          ['Tên hiển thị', d.company.name],
          ['Tên pháp lý', d.company.legal_name],
          ['Mã số thuế', d.company.tax_code],
          ['Ngành', d.company.industry],
          ['Email', d.company.email],
          ['Điện thoại', d.company.phone],
          ['Địa chỉ', d.company.address],
        ]);
    else if (view === 'brands')
      html =
        h(
          'Thương hiệu & từ khóa',
          admin ? action('brand_save', 'Thêm thương hiệu', '', 'plus') : '',
        ) +
        `<div class="workbench-cards">${
          d.brands
            .map(
              (b) =>
                `<article class="card"><div class="studio-section-title"><h2>${e(b.name)}</h2><span class="brand-swatches"><i style="background:${/^#[a-f\d]{6}$/i.test(b.primary_color) ? b.primary_color : '#C9C3F2'}"></i><i style="background:${/^#[a-f\d]{6}$/i.test(b.secondary_color) ? b.secondary_color : '#B5D8C5'}"></i></span></div>${fact(
                  [
                    ['Ngành', b.industry],
                    ['Giọng điệu', b.tone],
                    ['Từ cần tránh', b.avoid_keywords.join(', ')],
                    ['Đối thủ', (b.competitors || []).join(', ') || 'Chưa đặt'],
                    [
                      'Công bố hợp tác',
                      b.brand_rules.required_disclosure || '#QuangCao',
                    ],
                  ],
                )}<div class="campaign-row-actions">${admin ? action('brand_save', 'Sửa', b.id) + action('brand_delete', 'Xóa', b.id, 'trash-2') : ''}</div></article>`,
            )
            .join('') || empty('Chưa có thương hiệu.')
        }</div>`;
    else if (view === 'rules')
      html =
        h(
          'Quy tắc & ngưỡng duyệt',
          admin
            ? action('rules_save', 'Chỉnh sửa', '', 'sliders-horizontal')
            : '',
        ) +
        fact(
          Object.entries(d.rules)
            .filter(
              ([key]) =>
                !['id', 'company_id', 'created_at', 'updated_at'].includes(key),
            )
            .map(([key, value]) => [
              {
                high_approval_threshold_million: 'Ngưỡng duyệt cấp cao (triệu)',
                payment_approval_threshold_million: 'Ngưỡng duyệt chi (triệu)',
                approval_sla_days: 'Hạn duyệt (ngày)',
                budget_warning_percent: 'Cảnh báo ngân sách (%)',
                contract_warning_days: 'Nhắc hợp đồng (ngày)',
                content_warning_days: 'Nhắc bài đăng (ngày)',
                condition_due_days: 'Hạn điều kiện (ngày)',
                report_export_enabled: 'Cho phép xuất báo cáo',
              }[key] || key,
              typeof value === 'boolean' ? (value ? 'Bật' : 'Tắt') : value,
            ]),
        );
    else if (view === 'budget-limits')
      html =
        h(
          'Hạn mức ngân sách theo nhóm',
          action('budget_limit_save', 'Thêm nhóm', '', 'plus'),
        ) +
        table(
          ['Nhóm', 'Hạn mức', 'Đã giữ chỗ', 'Khả dụng', ''],
          d.budget_limits.map((x) => [
            e(x.name),
            money(x.limit_million),
            money(x.reserved_million),
            x.reserved_million == null
              ? 'Chưa có'
              : money(Number(x.limit_million) - Number(x.reserved_million)),
            action('budget_limit_save', 'Sửa', x.id) +
              action('budget_limit_delete', 'Xóa', x.id, 'trash-2'),
          ]),
        ) +
        fact([
          [
            'Tổng phân bổ kế hoạch',
            money(
              d.budget_limits.reduce((s, x) => s + Number(x.limit_million), 0),
            ),
          ],
        ]);
    else if (view === 'permissions')
      html =
        h('Vai trò & quyền') +
        table(
          [
            'Chức năng',
            'Marketing',
            'Quản lý Marketing',
            'Quản trị doanh nghiệp',
            'Admin hệ thống',
          ],
          [
            [
              'Tạo/sửa chiến dịch',
              'Có, chiến dịch phụ trách',
              'Chỉ xem',
              'Chỉ xem',
              'Không',
            ],
            [
              'Nội dung/hợp tác/số liệu',
              'Có, chiến dịch phụ trách',
              'Xem & phê duyệt',
              'Xem & phê duyệt',
              'Không',
            ],
            ['Duyệt chiến dịch', 'Không', 'Cấp 1', 'Cấp cao', 'Không'],
            [
              'Nhân sự/thương hiệu/quy tắc',
              'Không',
              'Chỉ xem',
              'Quản lý',
              'Không',
            ],
            [
              'Tenant/chính sách/thông báo',
              'Không',
              'Không',
              'Không',
              'Quản lý',
            ],
          ],
        ) +
        (admin
          ? section(
              'Phân quyền thành viên',
              table(
                ['Thành viên', 'Email', 'Vai trò', 'Trạng thái', ''],
                d.members.map((m) => [
                  e(m.full_name),
                  e(m.email),
                  e(roles[m.role]),
                  m.is_active ? 'Hoạt động' : 'Đã khóa',
                  ['marketing', 'marketing_manager'].includes(m.role)
                    ? action('member_update', 'Cập nhật', m.id, 'user-cog')
                    : '',
                ]),
              ),
            )
          : '');
    else if (view === 'audit')
      html =
        h(sys ? 'Nhật ký hệ thống' : 'Nhật ký hoạt động') +
        `<form data-audit-search class="content-calendar-toolbar"><label>Tìm kiếm<input class="inp" name="search" value="${e(this.auditQuery.search)}" maxlength="100"></label><label>Từ ngày<input class="inp" type="date" name="from_date" value="${e(this.auditQuery.from_date)}"></label><label>Đến ngày<input class="inp" type="date" name="to_date" value="${e(this.auditQuery.to_date)}"></label><button class="btn" type="submit"><i data-lucide="search"></i>Tìm</button></form>` +
        table(
          [
            'Thời điểm',
            'Người thực hiện',
            'Hành động',
            'Đối tượng',
            'Ghi chú',
            '',
          ],
          this.audit.items.map((x) => [
            new Date(x.created_at).toLocaleString('vi-VN'),
            e(x.actor_name || x.actor_id || 'Hệ thống'),
            e(
              forms[x.action]?.[0] ||
                actionNames[x.action] ||
                'Cập nhật nghiệp vụ',
            ),
            e(
              {
                campaigns: 'Chiến dịch',
                role_workspace: 'Không gian vai trò',
                company_legal_documents: 'Hồ sơ pháp lý',
              }[x.entity_table] || 'Dữ liệu nghiệp vụ',
            ),
            e(x.reason || ''),
            `<button type="button" class="studio-icon" data-audit-record="${x.id}" title="Chi tiết thay đổi" aria-label="Chi tiết thay đổi"><i data-lucide="file-search"></i></button>`,
          ]),
        ) +
        `<div class="studio-pagination"><span>${number(this.audit.total)} sự kiện · Trang ${number(this.audit.page)}</span><button type="button" class="studio-icon" data-audit-page="-1" ${this.audit.page <= 1 ? 'disabled' : ''} title="Trang trước" aria-label="Trang trước"><i data-lucide="chevron-left"></i></button><button type="button" class="studio-icon" data-audit-page="1" ${this.audit.page * 50 >= this.audit.total ? 'disabled' : ''} title="Trang sau" aria-label="Trang sau"><i data-lucide="chevron-right"></i></button></div>`;
    else if (view === 'tenants')
      html =
        h('Doanh nghiệp trên nền tảng') +
        this.searchTable(
          table(
            ['Doanh nghiệp', 'Ngành', 'Trạng thái', 'Người dùng', ''],
            d.companies.map((c) => [
              e(c.name),
              e(c.industry),
              chip(c.status),
              number(d.members.filter((m) => m.company_id === c.id).length),
              ['active', 'suspended'].includes(c.status)
                ? action('company_status', 'Trạng thái', c.id, 'building-2')
                : '',
            ]),
          ),
        );
    else if (view === 'system-users')
      html =
        h('Người dùng hệ thống') +
        this.searchTable(
          table(
            ['Họ tên', 'Email', 'Doanh nghiệp', 'Vai trò', 'Trạng thái', ''],
            d.members.map((m) => [
              e(m.full_name),
              e(m.email),
              e(
                d.companies.find((c) => c.id === m.company_id)?.name ||
                  'Nền tảng',
              ),
              e(roles[m.role]),
              m.is_active ? 'Hoạt động' : 'Đã khóa',
              m.id !== d.profile.id
                ? action('system_user_update', 'Cập nhật', m.id, 'user-cog')
                : '',
            ]),
          ),
        );
    else if (view === 'policies')
      html =
        h(
          'Chính sách nền tảng',
          action('policies_save', 'Chỉnh sửa', '', 'settings'),
        ) +
        fact([
          [
            'Lý do từ chối',
            d.policies.require_rejection_reason ? 'Bắt buộc' : 'Không bắt buộc',
          ],
          [
            'Công bố hợp tác',
            d.policies.require_disclosure ? 'Bắt buộc' : 'Tắt',
          ],
          ['Xuất báo cáo', d.policies.allow_exports ? 'Cho phép' : 'Tắt'],
        ]);
    else if (view === 'broadcasts')
      html =
        h(
          'Thông báo toàn hệ thống',
          action('broadcast_save', 'Tạo thông báo', '', 'megaphone'),
        ) +
        table(
          ['Tiêu đề', 'Nội dung', 'Bắt đầu', 'Kết thúc', ''],
          d.broadcasts.map((b) => [
            e(b.title),
            e(b.body),
            date(b.active_from),
            date(b.active_until),
            action('broadcast_end', 'Kết thúc', b.id, 'circle-stop'),
          ]),
        );
    else if (view === 'legal')
      html =
        h(sys ? 'Giấy tờ cập nhật' : 'Hồ sơ pháp lý') +
        (admin
          ? `<form data-legal-upload class="workbench-form"><div class="workbench-form-grid"><label>Loại giấy tờ<select class="inp" name="document_type"><option value="dkkd">Đăng ký kinh doanh</option><option value="cccd">Giấy tờ đại diện</option><option value="uq">Ủy quyền</option><option value="tm">Nhãn hiệu</option></select></label><label>Tệp PDF / JPG / PNG<input class="inp" type="file" name="file" accept=".pdf,.jpg,.jpeg,.png" required></label></div><div class="form-error mar" hidden role="alert"></div><button class="btn mar" type="submit"><i data-lucide="upload"></i>Nộp giấy tờ mới</button></form>`
          : '') +
        table(
          ['Giấy tờ', 'Tệp', 'Trạng thái', 'Ghi chú', ''],
          d.legal.map((x) => [
            e(
              {
                dkkd: 'Đăng ký kinh doanh',
                cccd: 'Giấy tờ đại diện',
                uq: 'Ủy quyền',
                tm: 'Nhãn hiệu',
              }[x.document_type] || x.document_type,
            ),
            `<button class="btn o s" type="button" data-private-file="${x.id}" data-kind="legal"><i data-lucide="file-down"></i>${e(x.original_name || 'Mở tệp')}</button>`,
            e(
              {
                pending: 'Chờ đối chiếu',
                valid: 'Hợp lệ',
                rejected: 'Từ chối',
              }[x.status],
            ),
            e(x.review_note),
            sys && x.status === 'pending'
              ? action('legal_review', 'Đối chiếu', x.id, 'clipboard-check')
              : '',
          ]),
        );
    else if (view === 'health') {
      html =
        h('Sức khỏe hệ thống') +
        fact([
          ['API', 'Đã phản hồi'],
          ['Database nghiệp vụ', 'Kết nối thành công'],
          ['Doanh nghiệp', number(d.counts.companies)],
          ['Người dùng', number(d.counts.members)],
          ['Sự kiện nhật ký', number(d.counts.audit)],
          ['CPU máy chủ API', number(this.runtime.host_cpu_percent) + '%'],
          ['RAM máy chủ API', number(this.runtime.host_memory_percent) + '%'],
          ['RAM tiến trình API', number(this.runtime.api_memory_mb) + ' MB'],
          ['API hoạt động', number(this.runtime.api_uptime_seconds) + ' giây'],
          [
            'Thời điểm đo',
            new Date(this.runtime.measured_at).toLocaleString('vi-VN'),
          ],
        ]);
    } else if (view === 'delegations')
      html =
        h(
          'Ủy quyền phê duyệt',
          action('delegation_save', 'Thiết lập', '', 'user-round-check'),
        ) +
        table(
          [
            'Người ủy quyền',
            'Người duyệt thay',
            'Cấp',
            'Đến hết ngày',
            'Trạng thái',
          ],
          d.delegations.map((x) => [
            e(d.members.find((m) => m.id === x.delegator_id)?.full_name),
            e(d.members.find((m) => m.id === x.delegate_id)?.full_name),
            x.level === 'level_1' ? 'Cấp 1' : 'Cấp cao',
            date(x.active_until),
            x.is_active && x.active_until >= d.today
              ? 'Đang hiệu lực'
              : 'Không hiệu lực',
          ]),
        );
    else if (view === 'notifications')
      html =
        h('Hộp thư') +
        ([
          ...d.notifications.map((x) => ({ ...x, kind: 'notification' })),
          ...d.announcements.map((x) => ({ ...x, kind: 'announcement' })),
        ]
          .map(
            (x) =>
              `<article class="card mar"><div class="studio-section-title"><h2>${e(x.title)}</h2>${!x.is_read ? action('notification_read', 'Đã đọc', x.id, 'mail-check', { field: 'kind', value: x.kind }) : '<span class="chip tint-c">Đã đọc</span>'}</div><p class="brief-text">${e(x.body)}</p><small>${date(x.created_at)}</small></article>`,
          )
          .join('') || empty('Chưa có thông báo.'));
    else if (view === 'alerts')
      html =
        h(
          'Cảnh báo chủ động',
          d.dismissals.length
            ? btn('alerts_restore', 'Hiện lại cảnh báo', '', 'rotate-ccw')
            : '',
        ) +
        (d.alerts
          .map(
            (x) =>
              `<article class="wb"><h2>${e(x.title)}</h2><p>${e(x.body)}</p><div class="campaign-row-actions"><a class="btn o s" href="#/campaign/packets?campaign=${x.campaign_id}"><i data-lucide="arrow-up-right"></i>Mở chiến dịch</a>${btn('alerts_hide', 'Ẩn một ngày', '', 'eye-off', { field: 'key', value: x.key })}</div></article>`,
          )
          .join('') || empty('Chưa có cảnh báo cần xử lý.'));
    else if (view === 'weekly') {
      const r = this.report,
        sum = (rows, key) => rows.reduce((s, x) => s + Number(x[key] || 0), 0);
      html =
        h(
          'Báo cáo tuần',
          `<button type="button" class="btn o s" data-week-offset="-1"><i data-lucide="chevron-left"></i>Tuần trước</button><button type="button" class="btn o s" data-week-offset="1">Tuần sau<i data-lucide="chevron-right"></i></button>${r.export_allowed ? `<a class="btn o s" href="/api/v1/operations/weekly/export?start=${this.weekFrom}"><i data-lucide="file-spreadsheet"></i>Excel</a>` : ''}`,
        ) +
        `<p>${date(r.from)} - ${date(r.to)}</p>` +
        fact([
          ['Quyết định trong tuần', number(r.decisions.length)],
          [
            'Đã thanh toán trong tuần',
            money(sum(r.payments, 'amount_million')),
          ],
          ['Cảnh báo đang mở', number(r.open_risks)],
          ['Điều kiện đang quá hạn', number(r.overdue_conditions)],
        ]) +
        section(
          'Kết quả đúng kỳ tuần',
          table(
            [
              'Chiến dịch',
              'Lượt xem',
              'Tương tác',
              'Doanh thu',
              'Chi phí',
              'Nguồn',
            ],
            r.actuals.map((x) => [
              e(x.campaign_name),
              number(x.views),
              number(x.engagements),
              money(x.revenue_million),
              money(x.cost_million),
              e(x.source),
            ]),
            'Chưa có bản đo trọn kỳ tuần này.',
          ),
        ) +
        section(
          'Quyết định trong tuần',
          table(
            ['Chiến dịch', 'Quyết định', 'Lý do', 'Thời điểm'],
            r.decisions.map((x) => [
              e(x.campaign_name),
              chip(x.decision),
              e(x.reason),
              date(x.decided_at),
            ]),
          ),
        ) +
        section(
          'Khoản đã chi',
          table(
            ['Chiến dịch', 'Khoản chi', 'Số tiền', 'Ngày chi'],
            r.payments.map((x) => [
              e(x.campaign_name),
              e(x.label),
              money(x.amount_million),
              date(x.paid_at),
            ]),
          ),
        ) +
        (r.export_allowed
          ? '<button type="button" class="btn o" data-week-print><i data-lucide="printer"></i>In / PDF</button>'
          : '');
    } else if (view === 'account')
      html =
        h('Tài khoản') +
        fact([
          ['Họ tên', d.profile.full_name],
          ['Email', d.profile.email],
          ['Vai trò', roles[d.profile.role]],
        ]);
    else if (
      [
        'portfolio',
        'analysis',
        'weekly',
        'risks',
        'payments-review',
        'content-review',
        'sla',
        'monitoring',
        'manual',
      ].includes(view)
    ) {
      this.paintPortfolio();
      return;
    }
    this.main.innerHTML = html;
    const search = this.main.querySelector('[data-operations-search]');
    search?.addEventListener('input', () =>
      this.main
        .querySelectorAll('tbody tr')
        .forEach(
          (row) =>
            (row.hidden = !row.textContent
              .toLocaleLowerCase('vi')
              .includes(search.value.toLocaleLowerCase('vi'))),
        ),
    );
    if (view === 'account')
      this.main.insertAdjacentHTML('beforeend', accountSecurity());
    icons();
  }
  searchTable(body) {
    return `<label class="operation-search">Tìm kiếm<input class="inp" type="search" data-operations-search maxlength="100" placeholder="Tên, email, vai trò..."></label>${body}`;
  }
  paintPortfolio() {
    const d = this.portfolio,
      view = this.view,
      names = {
        portfolio: 'Toàn bộ chiến dịch',
        analysis: 'Hiệu quả thực tế',
        weekly: 'Báo cáo tuần',
        risks: 'Rủi ro',
        'payments-review': 'Duyệt thanh toán',
        'content-review': 'Duyệt nội dung',
        sla: 'Hồ sơ chờ & SLA',
        monitoring: 'Theo dõi sau duyệt',
        manual: 'Không gian nghiệp vụ',
      };
    let html = h(names[view]);
    if (view === 'portfolio')
      html += table(
        ['Chiến dịch', 'Giai đoạn', 'Ngân sách', 'Cam kết', 'Đã chi'],
        d.items.map((c) => [
          e(c.name),
          chip(c.status),
          money(c.total_budget_million),
          money(
            Number(c.finance.commitment_million || 0) +
              Number(c.finance.expenses_million || 0),
          ),
          money(c.finance.paid_million),
        ]),
      );
    html += `<div class="workbench-context"><label>Chiến dịch<select class="inp" data-operations-campaign>${d.items.map((c) => `<option value="${c.id}" ${c.id === this.selected ? 'selected' : ''}>${e(c.name)}</option>`).join('')}</select></label></div><div id="operations-manual"></div>`;
    this.main.innerHTML = html;
    this.paintManual();
  }
  paintManual() {
    const target = this.main.querySelector('#operations-manual');
    if (!target) return;
    if (!this.flow || !this.selected) {
      target.innerHTML = empty('Chưa có chiến dịch.');
      icons();
      return;
    }
    const f = this.flow;
    let body = '';
    if (this.view === 'risks') body = this.manual.risks();
    else if (this.view === 'payments-review')
      body = this.manual.render('collaboration', 'payments');
    else if (this.view === 'content-review')
      body = this.manual.render('content', 'compliance');
    else if (this.view === 'sla')
      body =
        table(
          ['Hồ sơ', 'Trạng thái', 'Cấp', 'Gửi lúc', 'Hạn duyệt', 'Nhắc'],
          f.approvals.map((p) => {
            const s = f.sla.find((x) => x.packet_id === p.id);
            return [
              number(p.packet_no),
              chip(p.status),
              p.current_level === 'level_1' ? 'Cấp 1' : 'Cấp cao',
              date(p.submitted_at),
              date(s?.due_at),
              number(s?.reminder_count),
            ];
          }),
        ) +
        `<a class="btn o" href="#/campaign/packets?campaign=${f.campaign.id}"><i data-lucide="clipboard-check"></i>Mở hồ sơ duyệt</a>`;
    else if (this.view === 'monitoring')
      body = section(
        'Đối chiếu hồ sơ',
        f.drift
          ? `<p class="wb tint-e">Kế hoạch khác hồ sơ đã duyệt.</p>${btn('drift_review', 'Yêu cầu duyệt lại', '', 'rotate-ccw')}`
          : '<p class="wb tint-c">Chưa phát hiện thay đổi cần duyệt lại.</p>',
      );
    else if (['weekly', 'analysis'].includes(this.view))
      body = this.manual.render('results', 'reports');
    else {
      const tabs = [
        ['content/posts', 'Bài đăng'],
        ['content/briefs', 'Brief'],
        ['content/calendar', 'Lịch'],
        ['collaboration/dossiers', 'Hợp tác'],
        ['collaboration/negotiation', 'Đàm phán'],
        ['collaboration/contracts', 'Hợp đồng'],
        ['results/performance', 'Số liệu'],
        ['results/reviews', 'Đánh giá'],
        ['kocs/shortlist', 'Shortlist'],
        ['kocs/decisions', 'Duyệt từng KOC'],
        ['kocs/relationships', 'CRM'],
      ];
      body =
        `<div class="workbench-tabs">${tabs.map(([key, name]) => `<button class="btn o s" data-manual-tab="${key}" ${this.manualTab === key ? 'aria-current="page"' : ''}>${name}</button>`).join('')}</div>` +
        this.manual.render(...this.manualTab.split('/'));
    }
    target.innerHTML = body;
    const mode=this.view==='content-review'?'content':['weekly','analysis'].includes(this.view)?'results':this.view==='manual'&&this.manualTab.startsWith('collaboration/')?'negotiation':'approval';
    this.ai.mount(target,{mode,campaign:f.campaign});
    icons();
  }
  async showAudit(id) {
    const dialog = document.createElement('dialog');
    dialog.className = 'workbench-dialog operation-dialog';
    dialog.innerHTML = '<p>Đang tải nhật ký...</p>';
    document.body.append(dialog);
    dialog.showModal();
    dialog.addEventListener('close', () => dialog.remove(), { once: true });
    try {
      const record = await api('/api/v1/operations/audit/' + id);
      if (!dialog.isConnected) return;
      dialog.innerHTML = `<div class="dialog-title"><h2>Chi tiết thay đổi</h2><button class="icon-btn" type="button" aria-label="Đóng" title="Đóng"><i data-lucide="x"></i></button></div>${fact(
        [
          [
            'Hành động',
            forms[record.action]?.[0] ||
              actionNames[record.action] ||
              record.action,
          ],
          ['Thời điểm', new Date(record.created_at).toLocaleString('vi-VN')],
        ],
      )}${record.tenant_payload_redacted ? '<p>Nội dung nghiệp vụ riêng của doanh nghiệp không hiển thị cho Admin hệ thống.</p>' : `<h3>Trước thay đổi</h3><pre class="audit-json">${e(JSON.stringify(record.before_data, null, 2))}</pre><h3>Sau thay đổi</h3><pre class="audit-json">${e(JSON.stringify(record.after_data, null, 2))}</pre>`}`;
    } catch (error) {
      dialog.innerHTML = `<div class="dialog-title"><h2>Không thể tải nhật ký</h2><button class="icon-btn" type="button" aria-label="Đóng" title="Đóng"><i data-lucide="x"></i></button></div><p>${e(error.message)}</p>`;
    }
    dialog
      .querySelector('button')
      ?.addEventListener('click', () => dialog.close());
    icons();
  }
}
