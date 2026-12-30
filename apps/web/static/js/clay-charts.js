import { escape as e } from './ui.js';

export const chartNumber = value => new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 }).format(Number(value) || 0);
const palette = Array.from({ length: 5 }, (_, index) => `var(--chart-${index})`);
const amount = value => Math.max(0, Number(value) || 0);
const ringColor = (row, index) => /^#[\da-f]{3,8}$|^var\(--[\w-]+\)$/i.test(row.color || '') ? row.color : palette[index % palette.length];
let ringId = 0;

export function clayRing(rows) {
  const total = rows.reduce((sum, row) => sum + amount(row.value), 0);
  if (!total) return '<svg class="clay-ring is-empty" viewBox="0 0 200 200" aria-hidden="true"><circle cx="100" cy="100" r="74" fill="none" stroke="var(--clay-well)" stroke-width="37"/></svg>';
  const id = `clay-ring-${++ringId}`;
  const point = (radius, angle) => {
    const rad = (angle - 90) * Math.PI / 180;
    return `${(100 + radius * Math.cos(rad)).toFixed(3)} ${(100 + radius * Math.sin(rad)).toFixed(3)}`;
  };
  const visible = rows.filter(row => amount(row.value) > 0).length;
  let angle = 0;
  const sectors = rows.map((row, index) => {
    const size = amount(row.value) / total * 360;
    const gap = visible > 1 ? Math.min(.45, size * .12) : 0;
    const start = angle + gap;
    angle += size;
    const end = Math.min(angle - gap, start + 359.999);
    if (end <= start) return '';
    const large = end - start > 180 ? 1 : 0;
    return `<path id="${id}-sector-${index}" d="M ${point(93, start)} A 93 93 0 ${large} 1 ${point(93, end)} L ${point(55, end)} A 55 55 0 ${large} 0 ${point(55, start)} Z" fill="url(#${id}-${index})"><title>${e(row.label || '')}: ${chartNumber(row.value)} · ${chartNumber(size / 3.6)}%</title></path>`;
  }).join('');
  return `<svg class="clay-ring" viewBox="0 0 200 200" aria-hidden="true"><defs>${rows.map((row, index) => { const color = ringColor(row, index); return `<linearGradient id="${id}-${index}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:color-mix(in srgb, ${color} 68%, white)"/><stop offset=".42" style="stop-color:${color}"/><stop offset="1" style="stop-color:color-mix(in srgb, ${color} 88%, #65556a)"/></linearGradient>`; }).join('')}<filter id="${id}-bevel" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB"><feGaussianBlur in="SourceAlpha" stdDeviation="1.1" result="soft"/><feSpecularLighting in="soft" surfaceScale="3" specularConstant=".48" specularExponent="20" lighting-color="#ffffff" result="light"><fePointLight x="-180" y="-240" z="300"/></feSpecularLighting><feComposite in="light" in2="SourceAlpha" operator="in" result="highlight"/><feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="highlight"/></feMerge></filter></defs><g transform="translate(0 2.5)" class="clay-ring-base">${rows.map((row, index) => amount(row.value) ? `<use href="#${id}-sector-${index}"/>` : '').join('')}</g><g filter="url(#${id}-bevel)">${sectors}</g></svg>`;
}

export function clayDonut(rows, { label = 'Tổng cộng', unit = 'bản ghi', empty = 'Chưa có dữ liệu để phân nhóm.' } = {}) {
  const total = rows.reduce((sum, row) => sum + amount(row.value), 0);
  return `<div class="dashboard-donut-layout"><div class="dashboard-donut ${total ? '' : 'is-empty'}" role="img" aria-label="${e(label)}: ${chartNumber(total)} ${e(unit)}. ${rows.map(row => `${e(row.label)} ${chartNumber(row.value)}`).join(', ')}">${clayRing(rows)}<span><strong>${chartNumber(total)}</strong><small>${e(unit)}</small></span></div><ul class="dashboard-chart-legend">${rows.map((row, index) => `<li><i style="--legend-color:${palette[index % palette.length]}" aria-hidden="true"></i><span>${e(row.label)}</span><b>${chartNumber(row.value)}</b></li>`).join('')}</ul></div>${total ? '' : `<p class="dashboard-chart-note">${e(empty)}</p>`}`;
}

export function clayBars(rows, { unit = '', empty = 'Chưa có số liệu để vẽ biểu đồ.', label = 'Biểu đồ cột' } = {}) {
  const max = Math.max(0, ...rows.map(row => amount(row.value)));
  if (!rows.length || !max) return `<div class="dashboard-chart-empty"><div class="dashboard-empty-grid" aria-hidden="true"></div><i data-lucide="chart-no-axes-column" aria-hidden="true"></i><p>${e(empty)}</p></div>`;
  return `<div class="dashboard-columns" role="img" aria-label="${e(label)}: ${rows.map(row => `${e(row.label)} ${chartNumber(row.value)} ${e(unit)}`).join(', ')}"><div class="dashboard-columns-plot"><div class="dashboard-y-axis" aria-hidden="true"><span>${chartNumber(max)}</span>${max > 1 ? `<span>${chartNumber(max / 2)}</span>` : ''}<span>0</span></div>${rows.map((row, index) => `<div class="dashboard-column"><b>${chartNumber(row.value)}</b><div class="dashboard-column-well"><span style="--bar-height:${amount(row.value) / max * 100}%;--bar-color:${palette[index % palette.length]}" aria-hidden="true"></span></div><span title="${e(row.label)}">${e(row.label)}</span></div>`).join('')}</div><small>${e(unit)}</small></div>`;
}

export function clayBudgetBars(rows, { empty = 'Chưa có ngân sách hoặc cam kết để đối chiếu.' } = {}) {
  const max = Math.max(0, ...rows.flatMap(row => [amount(row.planned), amount(row.committed)]));
  if (!rows.length || !max) return clayBars([], { empty });
  return `<div class="dashboard-budget-legend"><span><i></i>Ngân sách kế hoạch</span><span><i></i>Cam kết & chi phí</span></div><div class="dashboard-budget-bars">${rows.map(row => `<article><b>${e(row.label)}</b><div class="dashboard-budget-row"><span>KH</span><div><i style="width:${amount(row.planned) / max * 100}%" aria-hidden="true"></i></div><strong>${chartNumber(row.planned)}</strong></div><div class="dashboard-budget-row is-committed"><span>CK</span><div><i style="width:${amount(row.committed) / max * 100}%" aria-hidden="true"></i></div><strong>${chartNumber(row.committed)}</strong></div></article>`).join('')}</div><p class="dashboard-chart-note">Đơn vị: triệu đồng. Cam kết và chi phí không đồng nghĩa với tiền đã thanh toán.</p>`;
}
