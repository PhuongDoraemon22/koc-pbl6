import { escape as e } from '../ui.js';
import { date } from './components.js';

export function invitationText(data, person) {
  if (!person) return '';
  const c = data.campaign;
  const brand = data.brand?.name || 'nhóm phụ trách chiến dịch';
  return `Chào ${person.display_name},\n\nMình đại diện ${brand}, muốn trao đổi với bạn về chiến dịch “${c.name}”.\n${c.brief?.trim() || c.objective || ''}\n\n${c.start_date && c.end_date ? `Thời gian dự kiến: ${date(c.start_date)} – ${date(c.end_date)}.\n` : ''}Bạn có thể chia sẻ báo giá, định dạng nội dung phù hợp và lịch có thể hợp tác không? Phí, bàn giao, quyền sử dụng nội dung và lịch thanh toán sẽ được hai bên xác nhận trong hợp đồng.\n\nCảm ơn bạn!`;
}

export function invitationMarkup(data) {
  if (!data.kocs?.length) return '';
  return `<section class="card invitation-template"><h3>Mẫu lời mời hợp tác</h3><label>KOC<select class="inp" data-invitation-select>${data.kocs.map(person => `<option value="${e(person.id)}">${e(person.display_name)}</option>`).join('')}</select></label><textarea class="inp" data-invitation-text rows="9" readonly aria-label="Lời mời hợp tác">${e(invitationText(data, data.kocs[0]))}</textarea><button class="btn o s" type="button" data-invitation-copy><i data-lucide="copy"></i>Sao chép lời mời</button><p class="studio-muted">Kiểm tra nội dung rồi gửi qua kênh liên hệ của bạn. Ghi nhận cuộc trao đổi trong hồ sơ KOC.</p></section>`;
}
