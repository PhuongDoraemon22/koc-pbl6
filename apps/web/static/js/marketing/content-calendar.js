import { escape as e } from '../ui.js';
import { date, number } from './components.js';

export function monthOffset(month, offset) {
  const day = new Date(`${month}-01T00:00:00Z`);
  day.setUTCMonth(day.getUTCMonth() + offset);
  return day.toISOString().slice(0, 7);
}

export function weekOffset(day, offset) {
  const value = new Date(`${day}T00:00:00Z`);
  value.setUTCDate(value.getUTCDate() + offset * 7);
  return value.toISOString().slice(0, 10);
}

export function calendarMarkup(data, month, koc = '', view = 'month', anchor = '') {
  const week = view === 'week';
  const start = new Date(`${week && anchor ? anchor : month + '-01'}T00:00:00Z`);
  start.setUTCDate(start.getUTCDate() - ((start.getUTCDay() + 6) % 7));
  const events = [];
  const localDay = (value) =>
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date(value));
  for (const item of data.content) {
    if (koc && item.campaign_koc_id !== koc) continue;
    for (const [field, label, tone] of [
      ['draft_due_date', 'Bản nháp', 'a'],
      ['review_due_date', 'Duyệt', 'c'],
      ['publish_date', 'Đăng', 'd'],
    ])
      if (item[field])
        events.push({
          day: item[field],
          title: `${label}: ${item.title}`,
          item,
          tone,
          field,
        });
    if (item.brief_sent_at)
      events.push({
        day: localDay(item.brief_sent_at),
        title: `Gửi brief: ${item.title}`,
        tone: 'b',
      });
  }
  for (const contract of data.contracts || []) {
    if (!contract.signed_at || (koc && contract.campaign_koc_id !== koc))
      continue;
    const creator = data.kocs.find(
      (row) => row.id === contract.campaign_koc_id,
    );
    events.push({
      day: localDay(contract.signed_at),
      title: `Ký hợp đồng: ${creator?.display_name || 'KOC'}`,
      tone: 'c',
    });
  }
  for (const result of koc
    ? (data.performance || []).filter((row) => row.campaign_koc_id === koc)
    : data.actuals || []) {
    if (result.measured_to && result.source)
      events.push({
        day: result.measured_to,
        title: `Kết quả: ${result.source}`,
        tone: 'd',
      });
  }
  if (!koc)
    for (const milestone of data.milestones)
      if (milestone.due_date)
        events.push({
          day: milestone.due_date,
          title: milestone.title,
          tone: milestone.completed_at ? 'c' : 'e',
        });
  const can = data.can_manage && data.campaign.status !== 'closed';
  return `<section data-content-calendar><div class="content-calendar-toolbar"><div class="campaign-row-actions"><button class="btn o s" type="button" data-calendar-view="month" aria-pressed="${!week}">Tháng</button><button class="btn o s" type="button" data-calendar-view="week" aria-pressed="${week}">Tuần</button></div><button type="button" class="studio-icon" data-calendar-step="-1" title="${week ? 'Tuần' : 'Tháng'} trước" aria-label="${week ? 'Tuần' : 'Tháng'} trước"><i data-lucide="chevron-left"></i></button>${week ? `<label>Ngày trong tuần<input class="inp" type="date" data-calendar-anchor value="${e(anchor || month + '-01')}"></label>` : `<label>Tháng<input class="inp" type="month" data-calendar-month value="${month}"></label>`}<button type="button" class="studio-icon" data-calendar-step="1" title="${week ? 'Tuần' : 'Tháng'} sau" aria-label="${week ? 'Tuần' : 'Tháng'} sau"><i data-lucide="chevron-right"></i></button><label>KOC<select class="inp" data-calendar-koc><option value="">Tất cả</option>${data.kocs.map((k) => `<option value="${k.id}" ${k.id === koc ? 'selected' : ''}>${e(k.display_name)}</option>`).join('')}</select></label></div><div class="content-calendar-scroll"><div class="content-calendar-grid">${['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'].map((day) => `<b>${day}</b>`).join('')}${Array.from(
    { length: week ? 7 : 42 },
    (_, index) => {
      const day = new Date(start);
      day.setUTCDate(start.getUTCDate() + index);
      const iso = day.toISOString().slice(0, 10),
        current = iso.slice(0, 7) === month;
      return `<div class="content-calendar-day ${current ? '' : 'is-outside'}" data-calendar-day="${iso}"><time datetime="${iso}">${number(day.getUTCDate())}</time>${events
        .filter((item) => item.day === iso)
        .map((entry) =>
          entry.item
            ? `<button type="button" class="calendar-event tint-${entry.tone}" data-operation="content_schedule" data-id="${entry.item.id}" data-content-field="${entry.field}" ${can && entry.item.status !== 'published' ? 'draggable="true" data-content-drag="' + entry.item.id + '"' : 'disabled'} title="${e(entry.title)}">${e(entry.title)}${entry.item.publish_time ? `<small>${e(entry.item.publish_time.slice(0, 5))}</small>` : ''}</button>`
            : `<span class="calendar-event tint-${entry.tone}" title="${date(iso)}">${e(entry.title)}</span>`,
        )
        .join('')}</div>`;
    },
  ).join('')}</div></div></section>`;
}
