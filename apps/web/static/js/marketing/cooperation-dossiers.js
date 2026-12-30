import { escape as e } from '../ui.js';
import { kocJourney, latestActual } from './campaign-insights.js';
import { date, empty, fact, money, table } from './components.js';

export function cooperationDossier(data, selected = '', contact = () => '') {
  const journey = kocJourney(data);
  const row = journey.find((item) => item.koc.id === selected) || journey[0];
  if (!row)
    return `<div id="cooperation-dossiers">${empty('Đưa KOC vào Shortlist để mở hồ sơ hợp tác.')}<a class="btn o" href="#/kocs/shortlist?campaign=${encodeURIComponent(data.campaign.id)}">Mở Shortlist</a></div>`;
  const observed = latestActual(
    (data.performance || []).filter(
      (item) => item.campaign_koc_id === row.koc.id,
    ),
  );
  const fee = row.koc.final_fee_million;
  const steps = [
    [
      row.fee,
      'Đàm phán',
      'collaboration/negotiation',
      row.fee ? `Phí chốt ${money(fee)}` : 'Chưa chốt phí',
    ],
    [
      row.sent,
      'Brief',
      'content/briefs',
      row.sent ? 'Đã ghi nhận gửi brief' : 'Chưa đủ brief đã gửi',
    ],
    [
      row.signed,
      'Hợp đồng',
      'collaboration/contracts',
      row.signed ? 'Đã ghi nhận ký' : 'Chưa có hợp đồng đã ký',
    ],
    [
      row.compliant,
      'Tuân thủ',
      'content/compliance',
      row.compliant ? 'Nội dung đã đạt kiểm tra' : 'Còn nội dung cần kiểm tra',
    ],
    [
      row.published,
      'Nội dung',
      'content/posts',
      row.published ? 'Nội dung đã đăng' : 'Chưa hoàn tất đăng bài',
    ],
    [
      row.paid,
      'Thanh toán',
      'collaboration/payments',
      row.paid ? 'Các đợt chi đã hoàn tất' : 'Còn khoản chi cần xử lý',
    ],
    [
      !!observed,
      'Kết quả',
      'results/performance',
      observed
        ? `Có bản đo đến ${date(observed.measured_to)}`
        : 'Chưa có bản đo KOC có nguồn',
    ],
  ];
  const next = steps.find(([done]) => !done);
  const link = (route) =>
    `#/${route}?campaign=${encodeURIComponent(data.campaign.id)}`;
  const offers = (data.offers || []).filter(
    (item) => item.campaign_koc_id === row.koc.id,
  );
  return `<section id="cooperation-dossiers"><div class="dossier-heading"><div><p class="studio-eyebrow">MỘT HÀNH TRÌNH, BẢY CHẶNG</p><h2>Hồ sơ hợp tác</h2></div><label>KOC đang xem<select class="inp" data-dossier-koc>${data.kocs.map((person) => `<option value="${e(person.id)}" ${person.id === row.koc.id ? 'selected' : ''}>${e(person.display_name)}</option>`).join('')}</select></label></div>
    <div class="dossier-person"><h3>${e(row.koc.display_name)}</h3><span class="chip">${steps.filter(([done]) => done).length}/7 chặng</span>${contact(row.koc)}</div>
    <ol class="dossier-steps">${steps.map(([done, title, route, note]) => `<li data-complete="${done}" ${next?.[1] === title ? 'data-next="true"' : ''}><span class="dossier-step-mark" aria-hidden="true"><i data-lucide="${done ? 'check' : 'circle-dashed'}"></i></span><b>${title}</b><small>${e(note)}</small><a class="studio-text-button" href="${link(route)}">${done ? 'Xem' : 'Mở'}<i data-lucide="arrow-up-right" aria-hidden="true"></i></a></li>`).join('')}</ol>
    <div class="dossier-detail-grid"><section class="card"><h3>Việc cần làm tiếp</h3><p>${next ? e(next[3]) : 'Các chặng hiện có đã hoàn tất. Bạn có thể ghi đánh giá hợp tác.'}</p><a class="btn o s" href="${link(next?.[2] || 'results/reviews')}">${next ? `Mở ${e(next[1].toLowerCase())}` : 'Đánh giá KOC'}<i data-lucide="arrow-up-right" aria-hidden="true"></i></a><h3 class="mar">Phí & khoản chi</h3>${fact(
      [
        ['Phí chốt', money(fee)],
        ['Đã xác nhận chi', money(row.paidAmount)],
        [
          'Còn lại theo phí chốt',
          money(fee == null ? null : Math.max(0, Number(fee) - row.paidAmount)),
        ],
      ],
    )}</section>
    <section class="card"><h3>Lịch sử đề nghị giá</h3>${
      offers.length
        ? table(
            ['Thời điểm', 'Bên đề nghị', 'Giá', 'Ghi chú'],
            offers.map((offer) => [
              date(offer.created_at),
              offer.from_party === 'koc' ? 'KOC' : 'Doanh nghiệp',
              money(offer.amount_million),
              e(offer.note || ''),
            ]),
          ).replace('studio-table-scroll card', 'studio-table-scroll')
        : empty('Chưa ghi nhận lượt trao đổi giá.')
    }<a class="studio-text-button" href="${link('collaboration/negotiation')}">Ghi thêm lượt trao đổi<i data-lucide="arrow-up-right" aria-hidden="true"></i></a></section></div>
  </section>`;
}
