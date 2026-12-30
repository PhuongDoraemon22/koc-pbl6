import { escape as e } from '../ui.js';
import { date, metrics, money } from './components.js';
import { stageProgress, planningStates } from './campaign-insights.js';
export const portfolioMetrics = (p) =>
  `<div class="campaign-portfolio">${metrics([
    ['Tổng chiến dịch', p.total],
    ['Ngân sách toàn danh mục', money(p.budget_million)],
    ['Đang triển khai', p.running],
    ['Chờ phê duyệt', p.pending],
  ])}</div>`;
export function campaignHealth(row, portfolio) {
  const f = portfolio?.items.find((r) => r.id === row.id)?.finance;
  if (!f) return '';
  const passed = f.checks.filter((c) => c.ok).length;
  return `<div class="campaign-catalog-progress"><div><span>Tiến độ giai đoạn</span><b>${stageProgress(row.status)}%</b></div><progress max="100" value="${stageProgress(row.status)}" aria-label="Tiến độ giai đoạn"></progress><div><span>Cam kết & chi phí</span><b>${money(Number(f.commitment_million) + Number(f.expenses_million))}</b></div><progress max="${Math.max(1, Number(row.total_budget_million))}" value="${Math.max(0, Number(f.commitment_million) + Number(f.expenses_million))}" aria-label="Cam kết và chi phí so với tổng ngân sách"></progress><div><span>Sẵn sàng</span><b>${f.readiness_percent == null ? passed + '/8 tự động' : f.readiness_percent + '%'}</b></div>${f.readiness_percent == null ? '' : `<progress max="100" value="${f.readiness_percent}" aria-label="Mức sẵn sàng triển khai"></progress>`}</div>`;
}
export function timeline(rows, profile = {}) {
  const valid = rows.filter(
      (r) => r.start_date && r.end_date && r.end_date >= r.start_date,
    ),
    day = 86400000;
  if (!valid.length)
    return '<p class="wb tint-d">Chưa có chiến dịch có lịch triển khai.</p>';
  const start = Math.min(...valid.map((r) => Date.parse(r.start_date))),
    end = Math.max(...valid.map((r) => Date.parse(r.end_date))),
    span = Math.max(day, end - start + day);
  const today = Date.parse(
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date()),
  );
  const marker =
    today >= start && today <= end
      ? `<span class="campaign-gantt-today" style="left:${((today - start) / span) * 100}%" title="Hôm nay" aria-label="Hôm nay"></span>`
      : '';
  return `<div class="campaign-gantt" tabindex="0" role="region" aria-label="Lịch Gantt chiến dịch"><div class="campaign-gantt-inner"><div class="campaign-gantt-head"><span>Chiến dịch</span><div class="campaign-gantt-dates">${[0, 0.25, 0.5, 0.75, 1].map((p) => `<span>${date(new Date(start + p * (span - day)).toISOString())}</span>`).join('')}</div></div>${rows.map((r) => `<div class="campaign-gantt-row"><div class="campaign-gantt-label"><a class="campaign-gantt-name" href="#/campaign/dashboard?campaign=${r.id}">${e(r.name)}</a>${r.owner_id === profile.id && planningStates.includes(r.status) ? `<button class="studio-icon" data-catalog-schedule="${r.id}" title="Đổi lịch chiến dịch" aria-label="Đổi lịch ${e(r.name)}"><i data-lucide="calendar-cog"></i></button>` : ''}</div><div class="campaign-gantt-track">${r.start_date && r.end_date && r.end_date >= r.start_date ? `<a href="#/campaign/dashboard?campaign=${r.id}" class="campaign-gantt-bar" data-state="${e(r.status)}" style="--left:${((Date.parse(r.start_date) - start) / span) * 100}%;--width:${((Date.parse(r.end_date) - Date.parse(r.start_date) + day) / span) * 100}%" title="${e(r.name)}: ${date(r.start_date)} - ${date(r.end_date)}" aria-label="${e(r.name)}: ${date(r.start_date)} - ${date(r.end_date)}"></a>` : '<span class="campaign-gantt-unscheduled">Chưa đặt lịch</span>'}${marker}</div></div>`).join('')}</div></div>`;
}
