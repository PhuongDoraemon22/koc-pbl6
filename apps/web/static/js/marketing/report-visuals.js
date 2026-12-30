import { escape as e } from '../ui.js';
import { latestActual } from './campaign-insights.js';
import { date, money, number } from './components.js';

const measured = (value) =>
  value !== null &&
  value !== undefined &&
  value !== '' &&
  Number.isFinite(Number(value)) &&
  Number(value) >= 0;

export function reportVisuals(data, kocName) {
  const actual = latestActual(data.actuals || []);
  const people = [
    ...new Set((data.performance || []).map((row) => row.campaign_koc_id)),
  ]
    .map((id) =>
      latestActual(
        data.performance.filter((row) => row.campaign_koc_id === id),
      ),
    )
    .filter(Boolean);
  const maxMoney = Math.max(
    1,
    ...people.flatMap((row) =>
      [row.cost_million, row.revenue_million].filter(measured).map(Number),
    ),
  );
  const funnel = [
    ['Lượt xem', 'views'],
    ['Lượt nhấp', 'clicks'],
    ['Đơn hàng', 'orders'],
  ];
  const maxCount = Math.max(
    1,
    ...funnel.map(([, key]) =>
      measured(actual?.[key]) ? Number(actual[key]) : 0,
    ),
  );
  const bar = (label, value, kind) =>
    `<div class="report-bar-row" data-kind="${kind}"><span>${label}</span><div class="report-bar-track" aria-hidden="true"><span style="width:${measured(value) ? (Number(value) / maxMoney) * 100 : 0}%"></span></div><b>${measured(value) ? money(value) : 'Chưa có'}</b></div>`;
  return `<div class="report-visuals">
    <section class="card report-chart" aria-labelledby="report-money-title"><div class="report-visual-heading"><span class="report-visual-symbol" aria-hidden="true"><i data-lucide="chart-no-axes-combined"></i></span><h3 id="report-money-title">Chi phí & doanh thu theo KOC</h3></div>${people.length ? `<div class="report-money-list">${people.map((row) => `<article><h4>${e(kocName(row.campaign_koc_id))}</h4>${bar('Chi phí', row.cost_million, 'cost')}${bar('Doanh thu', row.revenue_million, 'revenue')}<small>${date(row.measured_from)} – ${date(row.measured_to)} · ${e(row.source)}</small></article>`).join('')}</div><p class="report-chart-note">Mỗi KOC dùng bản đo mới nhất có nguồn. Các kỳ đo có thể khác nhau.</p>` : '<p class="home-empty">Nhập số liệu có nguồn của từng KOC để xem biểu đồ.</p>'}</section>
    <section class="card report-chart" aria-labelledby="report-funnel-title"><div class="report-visual-heading"><span class="report-visual-symbol" aria-hidden="true"><i data-lucide="filter"></i></span><h3 id="report-funnel-title">Phễu chuyển đổi</h3></div>${actual ? `<ol class="report-funnel">${funnel.map(([label, key]) => `<li data-measure="${key}"><div><span>${label}</span><b>${measured(actual[key]) ? number(actual[key]) : 'Chưa có'}</b></div><div class="report-funnel-track" aria-hidden="true"><span style="width:${measured(actual[key]) ? (Number(actual[key]) / maxCount) * 100 : 0}%"></span></div></li>`).join('')}</ol><p class="report-chart-note">${date(actual.measured_from)} – ${date(actual.measured_to)} · ${e(actual.source)}<br>Độ dài thanh theo số đã nhập; trường chưa có dữ liệu giữ trống.</p>` : '<p class="home-empty">Chưa có bản đo chiến dịch có nguồn để hiển thị phễu.</p>'}</section>
  </div>`;
}
