import { escape as e } from '../ui.js';
import { empty } from './components.js';

const moduleRows = [
  ['01', 'Khám phá KOC', 'Tìm KOC theo brief, ngành hàng, nền tảng và ngân sách.', 'users-round', 'kocs/discover'],
  ['02', 'Ghép chiến dịch với KOC', 'So khớp brief, xem lý do và mở bằng chứng trước khi chọn.', 'git-compare-arrows', 'campaign/scenarios'],
  ['03', 'Gợi ý theo thương hiệu', 'Ưu tiên lịch sử hợp tác và lựa chọn đã lưu của thương hiệu.', 'heart-handshake', 'brand'],
  ['04', 'Phân tích hồ sơ KOC', 'Xem chủ đề, phản hồi, ý định mua và số liệu có nguồn.', 'scan-search', 'profile'],
  ['05', 'An toàn thương hiệu', 'Rà cảnh báo nội dung cùng bằng chứng để người phụ trách xác nhận.', 'shield-alert', 'risk'],
  ['06', 'Dự báo hiệu quả', 'Đối chiếu với các chiến dịch đã đo; chỉ hiện số dự kiến khi dữ liệu đủ tin cậy.', 'chart-no-axes-combined', 'results/overview'],
  ['07', 'Tối ưu kịch bản', 'So sánh đội hình theo mục tiêu và dữ liệu đang có.', 'layers-3', 'campaign/scenarios'],
  ['08', 'Tối ưu ngân sách', 'Tìm tổ hợp trong giới hạn; phí chưa biết vẫn để trống.', 'wallet-cards', 'campaign/scenarios'],
  ['09', 'Rà nội dung', 'Đối chiếu caption hoặc kịch bản với brief trước khi gửi duyệt.', 'scan-text', 'content/posts'],
  ['10', 'Tuân thủ thương hiệu', 'Kiểm hashtag, mention, CTA, disclosure và từ cần tránh.', 'badge-check', 'content/compliance'],
  ['11', 'Theo dõi kết quả chiến dịch', 'Ghi nhận lượt xem, tương tác và doanh thu thực tế để rút kinh nghiệm cho kế hoạch sau.', 'chart-no-axes-combined', 'results/overview'],
  ['12', 'Báo cáo AI', 'Tóm tắt từ dữ liệu đã lưu, kèm bằng chứng và kỳ đo.', 'file-text', 'results/reports'],
];

export function aiCenter(data, profile) {
  const campaign = data?.campaign;
  const query = campaign?.id ? `?campaign=${encodeURIComponent(campaign.id)}` : '';
  return `<div class="ai-center-meta"><span class="chip tint-c">Tiếng Việt · có nguồn · người dùng xác nhận</span></div>
    <section class="card ai-center-intro"><div><p class="studio-eyebrow">KOC.AI WORKSPACE</p><h2>Một nơi để mở đúng trợ lý cho từng bước chiến dịch</h2><p>AI gợi ý và giải thích theo dữ liệu hiện có. Việc chọn KOC, duyệt nội dung và quyết định ngân sách vẫn theo quyền của bạn.</p></div><div class="ai-center-current"><span>Chiến dịch đang chọn</span><b>${e(campaign?.name || 'Chọn chiến dịch ở thanh phía trên')}</b><small>${campaign ? `Trạng thái: ${e(campaign.status || 'Chưa rõ')}` : 'Một số trợ lý cần chiến dịch và thương hiệu đã gắn.'}</small></div></section>
    <section class="ai-center-grid" aria-label="12 chức năng AI">${moduleRows.map(([number, title, description, icon, target]) => {
      const href = target === 'brand'
        ? `#/kocs/discover${query}`
        : target === 'profile' || target === 'risk'
          ? `#/kocs/discover${query}`
          : `#/${target}${query}`;
      const unavailable = target === 'brand' && !campaign?.brand_id;
      const actionLabel = target === 'brand'
        ? 'Gợi ý theo thương hiệu'
        : target === 'profile'
          ? 'Chọn KOC để phân tích'
          : target === 'risk'
            ? 'Chọn KOC để kiểm tra'
            : target === 'campaign/scenarios'
              ? 'Mở trợ lý gợi ý'
              : target === 'content/posts'
                ? 'Viết nội dung'
                : target === 'content/compliance'
                  ? 'Kiểm tra tuân thủ'
                  : target === 'results/overview'
                    ? 'Xem tham chiếu ER'
                    : target === 'results/reports'
                        ? 'Mở báo cáo AI'
                        : 'Mở khám phá KOC';
      return `<article class="card ai-center-card"><span class="ai-center-icon"><i data-lucide="${icon}" aria-hidden="true"></i></span><small>AI-${number}</small><h3>${e(title)}</h3><p>${e(description)}</p>${unavailable ? '<span class="ai-center-hint">Chọn chiến dịch có thương hiệu để dùng</span>' : `<a class="btn o s" href="${href}" aria-label="${e(actionLabel)}">${e(actionLabel)}<i data-lucide="arrow-up-right" aria-hidden="true"></i></a>`}</article>`;
    }).join('')}</section>
    ${!profile?.company_id ? empty('Tài khoản chưa gắn với doanh nghiệp.') : ''}`;
}
