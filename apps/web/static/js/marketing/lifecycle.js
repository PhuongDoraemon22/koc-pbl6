import { escape as e } from '../ui.js';
import { kocJourney, latestActual, readinessDestination } from './campaign-insights.js';

export function lifecycleSteps(data) {
  const c = data.campaign;
  const main = kocJourney(data).filter(row => row.koc.group_type === 'main');
  const approved = ['approved', 'running', 'completed', 'analyzed', 'closed'].includes(c.status);
  const actual = latestActual(data.actuals || []);
  const measured = main.filter(row => latestActual((data.performance || []).filter(item => item.campaign_koc_id === row.koc.id))).length;
  const reviewed = main.filter(row => (data.reviews || []).some(item => item.campaign_koc_id === row.koc.id)).length;
  const unsettled = (data.payments || []).filter(item => !['paid', 'rejected', 'cancelled'].includes(item.status)).length;
  const conditions = (data.conditions || []).filter(item => item.status !== 'confirmed').length;
  const budgets = (data.budgets || []).filter(item => item.status === 'waiting').length;
  return [
    { title: 'Kế hoạch', done: !!c.brief?.trim() && !!c.metadata?.selected_scenario_id, route: 'campaign/scenarios', note: 'Hoàn thiện brief, ngân sách và chọn kịch bản gửi duyệt.' },
    { title: 'Chọn KOC và chốt phí', done: main.length > 0 && main.every(row => row.fee), route: 'kocs/shortlist', note: `${main.length} KOC chính · ${main.filter(row => row.fee).length} đã chốt phí.` },
    { title: 'Phê duyệt', done: approved, route: 'campaign/packets', note: approved ? 'Chiến dịch đã qua bước duyệt.' : 'Gửi hồ sơ và nhận quyết định của người duyệt.' },
    { title: 'Hợp đồng và brief', done: main.length > 0 && main.every(row => row.signed && row.sent), route: 'collaboration/dossiers', note: 'Ghi nhận ký hợp đồng, giao brief và kiểm tra điều kiện triển khai.' },
    { title: 'Nội dung và tuân thủ', done: (data.content || []).length > 0 && data.content.every(item => item.status === 'published') && main.length > 0 && main.every(row => row.compliant), route: 'content/posts', note: 'Duyệt bản nháp, kiểm tra tuân thủ và ghi nhận link đã đăng.' },
    { title: 'Kết quả và đánh giá', done: !!actual && main.length > 0 && measured === main.length && reviewed === main.length, route: 'results/performance', note: `${actual ? 'Đã có' : 'Chưa có'} số liệu chiến dịch có nguồn · ${measured}/${main.length} KOC có bản đo · ${reviewed}/${main.length} đã đánh giá.` },
    { title: 'Quyết toán', done: main.length > 0 && main.every(row => row.fee && row.paidAmount >= Number(row.koc.final_fee_million)) && !unsettled && !conditions && !budgets, route: 'collaboration/payments', note: `Đối chiếu tổng đã chi với phí chốt. ${unsettled} khoản chi, ${conditions} điều kiện và ${budgets} đề nghị ngân sách còn chờ.` },
    { title: 'Đóng và lưu kinh nghiệm', done: c.status === 'closed', route: c.status === 'closed' ? 'results/memory' : 'campaign/dashboard', note: c.status === 'closed' ? 'Tra cứu chiến dịch và kết quả trong bộ nhớ doanh nghiệp.' : 'Hoàn tất, phân tích rồi đóng chiến dịch theo điều kiện hệ thống.' },
  ];
}

export function campaignLifecycle(data) {
  const steps = lifecycleSteps(data);
  const next = steps.find(step => !step.done);
  const link = route => `#/${route}?campaign=${encodeURIComponent(data.campaign.id)}`;
  const blockers = (data.finance?.checks || []).filter(check => !check.ok && readinessDestination[check.key]);
  return `<section class="card marketing-lifecycle" data-marketing-lifecycle><div class="studio-section-title"><div><p class="studio-eyebrow">VÒNG ĐỜI CHIẾN DỊCH</p><h2>${steps.filter(step => step.done).length}/${steps.length} chặng đã có đủ dữ liệu</h2></div><a class="btn o s" href="${link('campaign/readiness')}">Kiểm tra sẵn sàng</a></div><ol>${steps.map(step => `<li data-complete="${step.done}" ${step === next ? 'data-next="true"' : ''}><i data-lucide="${step.done ? 'circle-check' : 'circle-dashed'}" aria-hidden="true"></i><div><b>${e(step.title)}</b><small>${e(step.note)}</small></div><a href="${link(step.route)}" class="studio-text-button">${step.done ? 'Xem' : 'Tiếp tục'}<i data-lucide="arrow-up-right" aria-hidden="true"></i></a></li>`).join('')}</ol>${blockers.length && !['completed','analyzed','closed'].includes(data.campaign.status) ? `<details><summary>${blockers.length} điều kiện triển khai cần xử lý</summary><div class="campaign-row-actions">${blockers.map(check => { const [route, label] = readinessDestination[check.key]; return `<a class="btn o s" href="${link(route)}">${e(label)}</a>`; }).join('')}</div></details>` : ''}<p class="studio-muted">Tiến độ dựa trên hồ sơ đang có. Quyền duyệt và điều kiện chuyển giai đoạn được hệ thống kiểm tra khi lưu.</p></section>`;
}
