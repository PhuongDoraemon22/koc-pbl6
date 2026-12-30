import { api, escape as e, icons, toast } from './ui.js';
import {readNumericInput} from './number-inputs.js';

// Shared field definitions keep forms consistent across Marketing and reviewers.
const f = (name, label, type = 'text', options = {}) => ({
  name,
  label,
  type,
  ...options,
});
const id = f('id', '', 'hidden');
const reason = f('reason', 'Lý do', 'textarea', { max: 3000 });
const note = f('note', 'Ghi chú', 'textarea', { max: 3000 });
const koc = f('campaign_koc_id', 'KOC trong chiến dịch', 'select', {
  source: 'kocs',
  required: true,
});
const amount = f('amount_million', 'Số tiền (triệu đồng)', 'number', {
  min: 0.01,
  max: 100000000,
  step: '0.01',
  required: true,
});
const metrics = [
  ...[
    ['views', 'Lượt xem'],
    ['likes', 'Lượt thích'],
    ['comments', 'Bình luận'],
    ['shares', 'Chia sẻ'],
    ['saves', 'Lượt lưu'],
    ['engagements', 'Tổng tương tác'],
    ['clicks', 'Lượt nhấp'],
    ['orders', 'Đơn hàng'],
  ].map(([name, label]) =>
    f(name, label, 'number', {
      min: 0,
      max: 2147483647,
      step: 1,
      nullable: true,
    }),
  ),
  f('revenue_million', 'Doanh thu (triệu)', 'number', {
    min: 0,
    step: '.01',
    nullable: true,
  }),
  f('cost_million', 'Tổng chi phí (triệu)', 'number', {
    min: 0,
    max: 100000000,
    step: '.01',
    nullable: true,
  }),
  f('attribution_method', 'Nguồn quy doanh thu', 'select', {
    nullable: true,
    values: [
      ['', 'Chưa xác định'],
      ['utm', 'UTM'],
      ['coupon', 'Mã ưu đãi'],
      ['affiliate', 'Liên kết affiliate'],
      ['unknown', 'Không xác định được'],
    ],
  }),
  f('source', 'Nguồn đo / chứng từ', 'textarea', { required: true, max: 2000 }),
  f('measured_from', 'Từ ngày', 'date', { required: true }),
  f('measured_to', 'Đến ngày', 'date', { required: true }),
];
const choices = (pairs) => pairs.map((x) => (Array.isArray(x) ? x : [x, x]));
export const forms = {
  company_save: [
    'Thông tin doanh nghiệp',
    [
      f('name', 'Tên hiển thị', 'text', { required: true, max: 160 }),
      f('industry', 'Ngành hàng'),
      f('email', 'Email liên hệ', 'email'),
      f('phone', 'Điện thoại'),
      f('address', 'Địa chỉ', 'textarea', { max: 500 }),
    ],
  ],
  brand_save: [
    'Thương hiệu',
    [
      id,
      f('name', 'Tên thương hiệu', 'text', { required: true, max: 160 }),
      f('industry', 'Ngành hàng'),
      f('tone', 'Giọng điệu', 'textarea', { max: 1000 }),
      f('primary_color', 'Màu chính', 'color'),
      f('secondary_color', 'Màu phụ', 'color'),
      f('avoid_keywords', 'Từ cần tránh, mỗi dòng một từ', 'lines'),
      f('competitors', 'Đối thủ, mỗi dòng một tên', 'lines'),
      f('disclosure', 'Nhãn công bố hợp tác'),
    ],
  ],
  brand_delete: ['Xóa thương hiệu', [id]],
  budget_limit_save: [
    'Hạn mức nhóm',
    [
      id,
      f('name', 'Nhóm ngân sách', 'text', { required: true, max: 160 }),
      f('limit_million', 'Hạn mức kế hoạch (triệu)', 'number', {
        min: 0,
        max: 100000000,
        step: '.01',
        required: true,
      }),
    ],
  ],
  budget_limit_delete: ['Xóa hạn mức nhóm', [id]],
  member_update: [
    'Vai trò & trạng thái thành viên',
    [
      id,
      f('role', 'Vai trò', 'select', {
        values: [
          ['marketing', 'Marketing'],
          ['marketing_manager', 'Quản lý Marketing'],
        ],
      }),
      f('is_active', 'Tài khoản hoạt động', 'checkbox'),
    ],
  ],
  rules_save: [
    'Quy tắc doanh nghiệp',
    [
      f(
        'high_approval_threshold_million',
        'Ngưỡng duyệt cấp cao (triệu)',
        'number',
        { min: 0, step: '.01', required: true },
      ),
      f(
        'payment_approval_threshold_million',
        'Ngưỡng duyệt chi (triệu)',
        'number',
        { min: 0, step: '.01', required: true },
      ),
      ...[
        ['approval_sla_days', 'Hạn duyệt (ngày)', 365],
        ['budget_warning_percent', 'Cảnh báo ngân sách (%)', 200],
        ['contract_warning_days', 'Nhắc hợp đồng trước (ngày)', 365],
        ['content_warning_days', 'Nhắc bài đăng trước (ngày)', 365],
        ['condition_due_days', 'Hạn điều kiện mặc định (ngày)', 365],
      ].map(([name, label, max]) =>
        f(name, label, 'number', { min: 1, max, step: 1, required: true }),
      ),
      f('report_export_enabled', 'Cho phép xuất báo cáo', 'checkbox'),
    ],
  ],
  delegation_save: [
    'Ủy quyền phê duyệt',
    [
      f('delegate_id', 'Người duyệt thay', 'select', {
        source: 'delegates',
        nullable: true,
      }),
      f('level', 'Cấp duyệt', 'hidden'),
      f('active_until', 'Đến hết ngày', 'date', { nullable: true }),
      f('is_active', 'Bật ủy quyền', 'checkbox'),
    ],
  ],
  company_status: [
    'Trạng thái doanh nghiệp',
    [
      id,
      f('status', 'Trạng thái', 'select', {
        values: [
          ['active', 'Hoạt động'],
          ['suspended', 'Tạm khóa'],
        ],
      }),
      reason,
    ],
  ],
  system_user_update: [
    'Trạng thái tài khoản',
    [id, f('is_active', 'Tài khoản hoạt động', 'checkbox'), reason],
  ],
  policies_save: [
    'Chính sách nền tảng',
    [
      f('require_rejection_reason', 'Bắt buộc lý do từ chối', 'checkbox'),
      f('require_disclosure', 'Bắt buộc công bố hợp tác', 'checkbox'),
      f('allow_exports', 'Cho phép xuất báo cáo trên nền tảng', 'checkbox'),
    ],
  ],
  broadcast_save: [
    'Thông báo toàn hệ thống',
    [
      f('title', 'Tiêu đề', 'text', { required: true, max: 160 }),
      f('body', 'Nội dung', 'textarea', { required: true }),
      f('active_from', 'Bắt đầu', 'datetime-local', { required: true }),
      f('active_until', 'Kết thúc', 'datetime-local', { nullable: true }),
    ],
  ],
  broadcast_end: ['Kết thúc thông báo', [id]],
  legal_review: [
    'Đối chiếu giấy tờ mới',
    [
      id,
      f('status', 'Kết quả', 'select', {
        values: [
          ['valid', 'Hợp lệ'],
          ['rejected', 'Từ chối'],
        ],
      }),
      reason,
    ],
  ],
  notification_read: ['Đánh dấu đã đọc', [id, f('kind', '', 'hidden')]],
  alerts_hide: ['Ẩn cảnh báo trong một ngày', [f('key', '', 'hidden')]],
  alerts_restore: ['Hiện lại cảnh báo', []],
  preference_save: [
    'Theo dõi & ghi chú KOC',
    [
      f('koc_id', 'KOC', 'select', { source: 'catalog', required: true }),
      f('watching', 'Theo dõi KOC', 'checkbox'),
      f('hidden', 'Ẩn khỏi danh sách cá nhân', 'checkbox'),
      f('notes', 'Ghi chú cá nhân', 'textarea', { max: 3000 }),
    ],
  ],
  search_save: [
    'Lưu bộ lọc',
    [
      f('name', 'Tên tìm kiếm', 'text', { required: true, max: 100 }),
      f('filters', '', 'json'),
    ],
  ],
  search_delete: ['Xóa bộ lọc', [id]],
  shortlist_save: [
    'Thêm / đổi nhóm KOC',
    [
      f('koc_id', 'KOC', 'select', { source: 'catalog', required: true }),
      f('group_type', 'Nhóm', 'select', {
        values: [
          ['main', 'Chính'],
          ['backup', 'Dự phòng'],
          ['risky', 'Cần theo dõi'],
        ],
      }),
      f('notes', 'Lý do lựa chọn / lưu ý rủi ro', 'textarea', { max: 3000 }),
    ],
  ],
  shortlist_remove: ['Gỡ KOC khỏi shortlist', [id]],
  relationship_save: [
    'Quan hệ KOC',
    [
      f('koc_id', 'KOC', 'select', { source: 'catalog', required: true }),
      f('stage', 'Giai đoạn', 'select', {
        values: [
          ['new', 'Mới'],
          ['contacted', 'Đã liên hệ'],
          ['interested', 'Quan tâm'],
          ['negotiating', 'Đang đàm phán'],
          ['collaborating', 'Đang hợp tác'],
          ['completed', 'Đã hợp tác'],
          ['partner', 'Đối tác'],
          ['inactive', 'Ngừng theo dõi'],
        ],
      }),
      f('notes', 'Ghi chú', 'textarea', { max: 3000 }),
      f('last_contact_at', 'Liên hệ gần nhất', 'datetime-local', {
        nullable: true,
      }),
      f('next_contact_at', 'Hẹn liên hệ', 'datetime-local', { nullable: true }),
    ],
  ],
  offer_add: [
    'Ghi nhận đề nghị giá',
    [
      koc,
      f('from_party', 'Bên đề nghị', 'select', {
        values: [
          ['company', 'Doanh nghiệp'],
          ['koc', 'KOC'],
        ],
      }),
      amount,
      f('deliverables', 'Bàn giao', 'textarea', { required: true, max: 3000 }),
      f('deadline', 'Hạn phản hồi', 'date', { nullable: true }),
      note,
    ],
  ],
  fee_finalize: ['Chốt phí hợp tác', [koc, amount]],
  contract_save: [
    'Soạn hợp đồng',
    [
      koc,
      f('deliverables', 'Nội dung bàn giao', 'textarea', { required: true }),
      f('usage_channels', 'Kênh sử dụng, mỗi dòng một kênh', 'lines'),
      f('usage_months', 'Thời hạn quyền nội dung (tháng)', 'number', {
        min: 1,
        max: 120,
        required: true,
      }),
      f('exclusive_industry', 'Độc quyền ngành', 'checkbox'),
      f('file_url', 'Liên kết tệp hợp đồng HTTPS', 'url'),
    ],
  ],
  contract_stage: [
    'Cập nhật hợp đồng',
    [
      id,
      f('status', 'Trạng thái', 'select', {
        values: [
          ['sent', 'Đã gửi'],
          ['signed', 'Đã ký'],
          ['draft', 'Về bản nháp'],
          ['cancelled', 'Hủy'],
        ],
      }),
    ],
  ],
  payment_save: [
    'Tạo đợt thanh toán',
    [
      koc,
      f('label', 'Tên đợt chi', 'text', { required: true, max: 300 }),
      amount,
      f('due_date', 'Hạn chi', 'date', { required: true }),
      f('is_final', 'Đợt cuối', 'checkbox'),
    ],
  ],
  payment_submit: ['Gửi yêu cầu thanh toán', [id]],
  payment_paid: ['Xác nhận đã chi', [id]],
  payment_decide: [
    'Quyết định khoản chi',
    [
      id,
      f('decision', 'Quyết định', 'select', {
        values: [
          ['approve', 'Duyệt chi'],
          ['reject', 'Từ chối'],
        ],
      }),
      reason,
    ],
  ],
  content_save: [
    'Nội dung & lịch đăng',
    [
      id,
      { ...koc, required: false, nullable: true },
      f('title', 'Tiêu đề', 'text', { required: true, max: 300 }),
      f('platform', 'Nền tảng', 'select', {
        values: choices(['TikTok', 'Instagram', 'Facebook', 'YouTube']),
      }),
      f('brief', 'Brief / kịch bản', 'textarea'),
      f('caption', 'Caption', 'textarea'),
      f('file_url', 'Liên kết bản nội dung HTTPS', 'url'),
      f('publish_date', 'Ngày đăng', 'date', { nullable: true }),
      f('publish_time', 'Giờ đăng', 'time', { nullable: true }),
    ],
  ],
  content_delete: ['Xóa bản nội dung', [id]],
  brief_sent: ['Xác nhận đã gửi brief', [id]],
  content_stage: [
    'Chuyển bước nội dung',
    [
      id,
      f('status', 'Bước tiếp theo', 'select', {
        values: [
          ['submitted', 'Nộp kiểm tra'],
          ['published', 'Xác nhận đã đăng'],
        ],
      }),
      f('published_url', 'Liên kết bài đã đăng HTTPS', 'url'),
      f('reason', 'Ghi chú', 'hidden'),
    ],
  ],
  compliance_check: [
    'Gửi kiểm tra tuân thủ',
    [
      id,
      f('disclosure', 'Đã công bố hợp tác', 'checkbox'),
      f('rights', 'Đã đối chiếu quyền nội dung', 'checkbox'),
      f('claims', 'Thông tin đã được kiểm chứng', 'checkbox'),
    ],
  ],
  compliance_review: [
    'Duyệt tuân thủ',
    [
      id,
      f('decision', 'Quyết định', 'select', {
        values: [
          ['passed', 'Đạt'],
          ['failed', 'Cần sửa'],
          ['overridden', 'Chấp nhận ngoại lệ'],
        ],
      }),
      reason,
    ],
  ],
  actual_save: ['Nhập kết quả thực tế', metrics],
  performance_add: ['Nhập số liệu KOC', [koc, ...metrics, note]],
  content_schedule: [
    'Lịch nội dung',
    [
      id,
      f('draft_due_date', 'Hạn bản nháp', 'date', { nullable: true }),
      f('review_due_date', 'Hạn duyệt', 'date', { nullable: true }),
      f('publish_date', 'Ngày đăng', 'date', { nullable: true }),
      f('publish_time', 'Giờ đăng', 'time', { nullable: true }),
    ],
  ],
  content_bulk_submit: [
    'Nộp kiểm tra các nội dung đã chọn',
    [f('ids', '', 'json')],
  ],
  brief_bulk_sent: [
    'Ghi nhận đã gửi các brief đã chọn',
    [f('ids', '', 'json')],
  ],
  review_add: [
    'Đánh giá hợp tác',
    [
      koc,
      ...[
        ['content_score', 'Chất lượng nội dung'],
        ['timeliness_score', 'Đúng hạn'],
        ['communication_score', 'Giao tiếp'],
      ].map(([name, label]) =>
        f(name, label, 'select', {
          values: [1, 2, 3, 4, 5].map((n) => [n, `${n} / 5`]),
          numeric: true,
        }),
      ),
      f('decision', 'Hợp tác lần sau', 'select', {
        values: [
          ['repeat', 'Ưu tiên hợp tác lại'],
          ['consider', 'Cân nhắc thêm'],
          ['avoid', 'Không hợp tác lại'],
        ],
      }),
      { ...note, required: true },
    ],
  ],
  risk_create: [
    'Ghi nhận cảnh báo',
    [
      f('title', 'Tiêu đề', 'text', { required: true, max: 300 }),
      f('description', 'Mô tả', 'textarea', { required: true, max: 3000 }),
      f('level', 'Mức độ', 'select', {
        values: [
          ['low', 'Thấp'],
          ['medium', 'Trung bình'],
          ['high', 'Cao'],
        ],
      }),
      f('koc_id', 'KOC liên quan', 'select', {
        source: 'campaign_koc_profiles',
        nullable: true,
      }),
      f('source', 'Nguồn / bằng chứng', 'textarea', {
        required: true,
        max: 2000,
      }),
      f('source_url', 'Liên kết bằng chứng HTTPS', 'url', { max: 2000 }),
    ],
  ],
  risk_assign: [
    'Giao xử lý rủi ro',
    [
      id,
      f('assigned_to', 'Người phụ trách', 'select', {
        source: 'marketing',
        required: true,
      }),
      f('due_date', 'Hạn xử lý', 'date', { required: true }),
    ],
  ],
  risk_report: [
    'Báo cáo xử lý',
    [id, f('text', 'Kết quả xử lý', 'textarea', { required: true, max: 3000 })],
  ],
  risk_resolve: [
    'Ghi nhận xử lý rủi ro',
    [
      id,
      f('decision', 'Cách xử lý', 'select', {
        values: [
          ['closed', 'Đóng cảnh báo'],
          ['overridden', 'Chấp nhận rủi ro'],
        ],
      }),
      reason,
    ],
  ],
  risk_reopen: ['Mở lại cảnh báo', [id, reason]],
  koc_decide: [
    'Duyệt từng KOC',
    [
      id,
      koc,
      f('decision', 'Quyết định', 'select', {
        values: [
          ['keep', 'Giữ KOC'],
          ['replace', 'Yêu cầu thay'],
          ['remove', 'Loại khỏi đề xuất'],
        ],
      }),
      reason,
    ],
  ],
  packet_partial: ['Duyệt một phần, yêu cầu thay KOC', [id, reason]],
  drift_review: [
    'Yêu cầu duyệt lại thay đổi',
    [f('decision', '', 'hidden'), reason],
  ],
};
forms.crm_save = ['Quan hệ KOC', forms.relationship_save[1]];
const workspaceActions = new Set([
  'crm_save',
  'company_save',
  'brand_save',
  'brand_delete',
  'budget_limit_save',
  'budget_limit_delete',
  'member_update',
  'rules_save',
  'delegation_save',
  'company_status',
  'system_user_update',
  'policies_save',
  'broadcast_save',
  'broadcast_end',
  'legal_review',
  'notification_read',
  'alerts_hide',
  'alerts_restore',
  'preference_save',
  'search_save',
  'search_delete',
]);

export function actionButton(
  action,
  title,
  record = '',
  icon = 'pencil',
  extra = {},
) {
  return `<button class="btn o s" type="button" data-operation="${e(action)}" data-id="${e(record)}" ${Object.entries(
    extra,
  )
    .map(([key, value]) => `data-${key}="${e(value)}"`)
    .join(' ')}><i data-lucide="${icon}"></i>${e(title)}</button>`;
}

export class OperationForms {
  constructor(container, context, changed, scope = 'workspace') {
    this.context = context;
    this.changed = changed;
    this.scope = scope;
    this.dialog = document.createElement('dialog');
    this.dialog.className = 'workbench-dialog operation-dialog';
    document.body.append(this.dialog);
    container.addEventListener('click', (event) => {
      const btn = event.target.closest('[data-operation]');
      if (btn) this.open(btn.dataset.operation, btn.dataset.id, btn.dataset);
    });
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.close();
    });
    this.dialog.addEventListener('input', () => (this.dirty = true));
    this.dialog.addEventListener('change', () => (this.dirty = true));
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('[data-op-close]')) this.close();
      if (event.target.closest('[data-op-reload]') && this.canLeave())
        this.changed();
    });
    this.dialog.addEventListener('submit', (event) => this.submit(event));
    window.addEventListener('beforeunload', (event) => {
      if (this.dialog.open && (this.dirty || this.saving)) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
  }
  canLeave() {
    if (this.saving) return false;
    if (this.dialog.open && this.dirty && !confirm('Bỏ thay đổi chưa lưu?'))
      return false;
    this.dialog.close();
    this.dirty = false;
    return true;
  }
  close() {
    this.canLeave();
  }
  open(action, id = '', extra = {}, values = {}) {
    if (this.saving || !forms[action]) return;
    if ((this.scope === 'workspace') !== workspaceActions.has(action)) return;
    const ctx = this.context();
    if (!ctx?.data) {
      toast('Hãy tải dữ liệu trước.');
      return;
    }
    if ((ctx.scope === 'workspace') !== workspaceActions.has(action)) return;
    const [title, fields] = forms[action];
    this.action = action;
    this.ctx = ctx;
    this.version = ctx.data.version || ctx.data.campaign?.updated_at;
    this.values = { ...(ctx.defaults?.(action, id) || {}), ...values };
    if (id && !this.values.id) this.values.id = id;
    if (extra.value) this.values[extra.field || 'status'] = extra.value;
    this.pending = null;
    this.dirty = false;
    this.dialog.innerHTML = `<div class="dialog-title"><h2>${e(title)}</h2><button type="button" class="icon-btn" data-op-close title="Đóng" aria-label="Đóng"><i data-lucide="x"></i></button></div><form class="workbench-form"><div class="workbench-form-grid">${fields.map((field) => this.field(field)).join('')}${fields.some((f) => f.name === 'file_url') ? '<label>Tải tệp PDF / JPG / PNG<input class="inp" type="file" data-attachment-upload accept=".pdf,.jpg,.jpeg,.png"></label>' : ''}</div><div class="form-error mar" hidden role="alert"></div><div class="operation-form-actions"><button class="btn o" type="button" data-op-reload><i data-lucide="refresh-cw"></i>Tải lại</button><button class="btn" type="submit"><i data-lucide="check"></i>Xác nhận</button></div></form>`;
    this.dialog.showModal();
    icons();
  }
  field(field) {
    const { name, label, type } = field;
    let value = this.values[name];
    if (value === undefined)
      value =
        type === 'checkbox'
          ? false
          : type === 'color'
            ? '#C9C3F2'
            : type === 'number'
              ? field.nullable
                ? ''
                : 0
              : '';
    if (type === 'hidden' || type === 'json')
      return `<input type="hidden" name="${name}" value="${e(type === 'json' ? JSON.stringify(value || {}) : value || '')}">`;
    const attrs = `${field.required ? 'required' : ''} ${field.max !== undefined ? (type === 'number' ? `max="${field.max}"` : `maxlength="${field.max}"`) : 'maxlength="6000"'} ${field.min !== undefined ? `min="${field.min}"` : ''} ${field.step ? `step="${field.step}"` : ''}`;
    if (type === 'checkbox')
      return `<label class="studio-check"><input type="checkbox" name="${name}" ${value ? 'checked' : ''}>${e(label)}</label>`;
    if (type === 'textarea' || type === 'lines')
      return `<label>${e(label)}<textarea class="inp" name="${name}" rows="4" ${attrs}>${e(type === 'lines' && Array.isArray(value) ? value.join('\n') : value)}</textarea></label>`;
    if (type === 'select') {
      const values = field.values || this.ctx.options?.(field.source) || [];
      if (!field.values) values.unshift(['', 'Chưa chọn']);
      return `<label>${e(label)}<select class="inp" name="${name}" ${attrs}>${values.map(([key, text]) => `<option value="${e(key)}" ${String(key) === String(value) ? 'selected' : ''}>${e(text)}</option>`).join('')}</select></label>`;
    }
    if (type === 'datetime-local' && value) {
      const d = new Date(value);
      if (!isNaN(d))
        value = new Date(d.getTime() - d.getTimezoneOffset() * 60000)
          .toISOString()
          .slice(0, 16);
    }
    return `<label>${e(label)}<input class="inp" name="${name}" type="${name === 'file_url' ? 'text' : type}" value="${e(value)}" ${attrs}></label>`;
  }
  async submit(event) {
    event.preventDefault();
    if (this.saving) return;
    const form = event.target,
      payload = {};
    const selectedFile = form.querySelector('[data-attachment-upload]')
      ?.files[0];
    if (selectedFile) {
      if (selectedFile.size > 5 * 1024 * 1024) {
        toast('Mỗi tệp tối đa 5 MB.');
        return;
      }
      this.saving = true;
      const data = new FormData();
      data.append('file', selectedFile);
      try {
        const result = await api(
          this.ctx.endpoint.replace('/commands', '/files'),
          { method: 'POST', form: data },
        );
        form.elements.file_url.value = result.reference;
        form.querySelector('[data-attachment-upload]').value = '';
      } catch (error) {
        const box = form.querySelector('.form-error');
        box.textContent = error.message;
        box.hidden = false;
        return;
      } finally {
        this.saving = false;
      }
    }
    for (const field of forms[this.action][1]) {
      const control = form.elements.namedItem(field.name),
        raw = control.value;
      payload[field.name] =
        field.type === 'checkbox'
          ? control.checked
          : field.type === 'json'
            ? JSON.parse(raw)
            : field.type === 'lines'
              ? raw
                  .split('\n')
                  .map((x) => x.trim())
                  .filter(Boolean)
              : field.type === 'number' || field.numeric
                ? readNumericInput(control)
                : field.type === 'datetime-local' && raw
                  ? new Date(raw).toISOString()
                  : raw;
      if (raw === '' && (field.nullable || field.name === 'id'))
        payload[field.name] = null;
    }
    const signature = JSON.stringify(payload);
    if (this.pending?.signature !== signature)
      this.pending = { signature, id: crypto.randomUUID() };
    const buttons = this.dialog.querySelectorAll('button');
    buttons.forEach((b) => (b.disabled = true));
    this.saving = true;
    const errorBox = form.querySelector('.form-error');
    errorBox.hidden = true;
    try {
      const result = await api(this.ctx.endpoint, {
        method: 'POST',
        data: {
          action: this.action,
          payload,
          request_id: this.pending.id,
          expected_updated_at: this.version,
        },
      });
      this.dirty = false;
      this.dialog.close();
      toast(result.message || 'Đã lưu.');
      await this.changed();
    } catch (error) {
      if (error.status === 401) location.assign('/auth/login');
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } finally {
      this.saving = false;
      buttons.forEach((b) => (b.disabled = false));
    }
  }
}
