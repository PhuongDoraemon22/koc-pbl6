import { escape as e } from '../ui.js';

export const number = (value) =>
  value == null
    ? 'Chưa có'
    : new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(
        Number(value),
      );
export const money = (value) =>
  value == null ? 'Chưa có' : `${number(value)} triệu`;
export const date = (value) => {
  if (!value) return 'Chưa đặt';
  const parsed = new Date(
    value.includes('T') ? value : `${value}T00:00:00+07:00`,
  );
  return Number.isNaN(parsed.valueOf())
    ? 'Chưa đặt'
    : new Intl.DateTimeFormat('vi-VN', {
        timeZone: 'Asia/Ho_Chi_Minh',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      }).format(parsed);
};
const labels = {
  active: 'Hoạt động',
  suspended: 'Tạm khóa',
  pending_review: 'Chờ xét duyệt',
  approve_partial: 'Duyệt một phần',
  draft: 'Bản nháp',
  planning: 'Lập kế hoạch',
  koc_search: 'Tìm KOC',
  shortlisted: 'Đã chọn KOC',
  negotiating: 'Đàm phán',
  waiting_approval: 'Chờ duyệt',
  waiting_high_approval: 'Chờ cấp cao',
  approved: 'Đã duyệt',
  running: 'Đang chạy',
  completed: 'Hoàn thành',
  analyzed: 'Đã phân tích',
  closed: 'Đã đóng',
  revision_required: 'Cần bổ sung',
  rejected: 'Từ chối',
  main: 'Chính',
  backup: 'Dự phòng',
  risky: 'Cần theo dõi',
  waiting: 'Chờ duyệt',
  quoted: 'Đã báo giá',
  finalized: 'Đã chốt giá',
  sent: 'Đã gửi',
  signed: 'Đã ký',
  expired: 'Hết hạn',
  cancelled: 'Đã hủy',
  not_assigned: 'Chưa giao',
  assigned: 'Đã giao',
  submitted: 'Đã nộp',
  needs_revision: 'Cần chỉnh sửa',
  published: 'Đã đăng',
  pending: 'Chờ kiểm tra',
  passed: 'Đạt',
  failed: 'Chưa đạt',
  overridden: 'Ngoại lệ',
  planned: 'Kế hoạch',
  paid: 'Đã chi',
  open: 'Cần xử lý',
  reopened: 'Mở lại',
  reported: 'Đã báo cáo',
  confirmed: 'Đã xác nhận',
  low: 'Thấp',
  medium: 'Trung bình',
  high: 'Cao',
  approve: 'Phê duyệt',
  reject: 'Từ chối',
  request_revision: 'Yêu cầu chỉnh sửa',
  new: 'Phát hiện',
  contacted: 'Đã liên hệ',
  interested: 'Quan tâm',
  collaborating: 'Đang hợp tác',
  keep: 'Giữ KOC',
  replace: 'Thay KOC',
  remove: 'Bỏ KOC',
};
export const label = (value) => labels[value] || 'Chưa cập nhật';
export const chip = (value, tone = 'a') =>
  `<span class="chip tint-${tone}">${e(label(value))}</span>`;
export const empty = (text) =>
  `<div class="studio-empty"><i data-lucide="inbox"></i><p>${e(text)}</p></div>`;
export const heading = (title, action = '') =>
  `<div class="studio-section-title"><h2>${e(title)}</h2>${action}</div>`;
export const table = (
  headers,
  rows,
  emptyText = 'Chưa có dữ liệu.',
  tableClass = '',
) =>
  `<div class="studio-table-scroll card" tabindex="0" role="region" aria-label="${e(headers[0])}"><table class="studio-table${headers.length <= 3 ? ' studio-table--compact' : ''}${tableClass ? ' ' + e(tableClass) : ''}"><thead><tr>${headers.map((text) => `<th>${e(text)}</th>`).join('')}</tr></thead><tbody>${rows.length ? rows.map((row) => `<tr>${row.map((cell) => `<td>${cell ?? 'Chưa có'}</td>`).join('')}</tr>`).join('') : `<tr><td colspan="${headers.length}" class="workbench-table-empty">${e(emptyText)}</td></tr>`}</tbody></table></div>`;
export const metrics = (rows) =>
  `<dl class="workbench-metrics">${rows.map(([title, value], i) => `<div class="card tint-${['a', 'c', 'd', 'e'][i % 4]}"><dt>${e(title)}</dt><dd>${e(value)}</dd></div>`).join('')}</dl>`;
export const fact = (rows) =>
  `<dl class="workbench-definition">${rows.map(([title, value]) => `<div><dt>${e(title)}</dt><dd>${e(value ?? 'Chưa có')}</dd></div>`).join('')}</dl>`;
export const unavailable = (title) =>
  `<button class="btn o s" type="button" disabled title="Chưa nối xử lý backend cho thao tác này">${e(title)}</button>`;
export function safeLink(url, title) {
  try {
    const parsed = new URL(url);
    if (!['https:', 'http:'].includes(parsed.protocol)) return '';
    return `<a class="studio-text-button studio-link" href="${e(parsed.href)}" target="_blank" rel="noopener noreferrer"><span class="studio-link-label">${e(title)}</span><i data-lucide="external-link" aria-hidden="true"></i></a>`;
  } catch {
    return '';
  }
}
export const jsonText = (value) =>
  typeof value === 'string' ? value : JSON.stringify(value ?? {}, null, 2);
