import { escape as e } from '../ui.js';
import { campaignProgress } from './campaign-chrome.js';
import { campaignLifecycle } from './lifecycle.js';
import {
  latestActual,
  kocJourney,
  readinessDestination,
} from './campaign-insights.js';
import {
  chip,
  date,
  empty,
  fact,
  heading,
  label,
  metrics,
  money,
  number,
  table,
} from './components.js';

export const manualChecks = {
  utm: 'Chuẩn bị link theo dõi (UTM)',
  promotion: 'Chuẩn bị mã ưu đãi',
  support: 'Đội chăm sóc khách hàng sẵn sàng',
  stock: 'Kho hàng đủ tồn cho đợt đăng',
};
export const actionNames = {
  ai_dataset_created: 'Tạo phiên bản dataset AI',
  ai_dataset_label: 'Gán nhãn dataset AI',
  ai_dataset_approve: 'Duyệt dataset AI',
  ai_dataset_revoke: 'Thu hồi dataset AI',
  strategy: 'Định hướng chiến lược',
  budget_group_set: 'Nhóm ngân sách',
  note_add: 'Thêm ghi chú',
  note_delete: 'Xóa ghi chú',
  task_save: 'Lưu công việc',
  task_toggle: 'Cập nhật công việc',
  task_delete: 'Xóa công việc',
  milestone_save: 'Lưu mốc',
  milestone_toggle: 'Cập nhật mốc',
  milestone_delete: 'Xóa mốc',
  expense_add: 'Thêm chi phí',
  expense_delete: 'Xóa chi phí',
  targets: 'Cập nhật KPI',
  brief: 'Cập nhật brief',
  schedule: 'Đổi lịch chiến dịch',
  check: 'Xác nhận chuẩn bị',
  scenario_save: 'Lưu kịch bản',
  scenario_delete: 'Xóa kịch bản',
  scenario_select: 'Chọn kịch bản',
  transition: 'Chuyển giai đoạn',
  budget_request: 'Xin ngân sách',
  budget_cancel: 'Rút đề nghị',
  budget_seen: 'Đã xem phản hồi',
  condition_report: 'Báo cáo điều kiện',
  packet_submit: 'Gửi hồ sơ duyệt',
  packet_withdraw: 'Rút hồ sơ',
  packet_remind: 'Nhắc quá hạn',
  answer: 'Trả lời câu hỏi',
  packet_decide: 'Quyết định hồ sơ',
  budget_decide: 'Quyết định ngân sách',
  question_add: 'Hỏi Marketing',
  condition_add: 'Thêm điều kiện',
  condition_update: 'Cập nhật điều kiện',
  condition_confirm: 'Xác nhận điều kiện',
};
export const formButton = (action, title, icon = 'plus', id = '') =>
  `<button type="button" class="btn o s" data-campaign-form="${action}" data-id="${e(id)}"><i data-lucide="${icon}"></i>${e(title)}</button>`;
export const doButton = (
  action,
  title,
  icon = 'check',
  id = '',
  value = '',
  disabled = '',
) =>
  `<button type="button" class="studio-icon" data-campaign-do="${action}" data-id="${e(id)}" data-value="${e(value)}" title="${e(disabled || title)}" aria-label="${e(title)}" ${disabled ? 'disabled' : ''}><i data-lucide="${icon}"></i></button>`;
const choices = {
  draft: ['planning'],
  planning: ['draft', 'koc_search'],
  koc_search: ['planning', 'shortlisted'],
  shortlisted: ['negotiating'],
  rejected: ['planning'],
  revision_required: ['planning'],
  approved: ['planning', 'running'],
  running: ['completed'],
  completed: ['analyzed'],
  analyzed: ['closed'],
};
const locked = (c) =>
  ![
    'draft',
    'planning',
    'koc_search',
    'shortlisted',
    'negotiating',
    'revision_required',
    'rejected',
  ].includes(c.status);
const person = (f, id) =>
  f.members.find((p) => p.id === id)?.full_name || 'Thành viên';
const history = (f) =>
  `<details class="campaign-history"><summary>Lịch sử thay đổi · 100 thao tác gần nhất</summary>${table(
    ['Thao tác', 'Người thực hiện', 'Thời điểm'],
    f.history.map((h) => [
      e(actionNames[h.action] || h.action),
      e(person(f, h.actor_id)),
      date(h.created_at),
    ]),
  )}</details>`;

function taskList(rows, kind, f, can) {
  return `<ul class="campaign-task-list">${rows.map((r) => `<li><label><input type="checkbox" data-campaign-toggle="${kind}_toggle" data-id="${r.id}" ${r.completed_at ? 'checked' : ''} ${can || (kind === 'task' && r.assigned_to === f.actor_id && f.campaign.status !== 'closed') ? '' : 'disabled'}><span class="${r.completed_at ? 'is-done' : ''}"><b>${e(r.title)}</b><small>${date(r.due_date)}${r.assigned_to ? ' · ' + e(person(f, r.assigned_to)) : ''}</small></span></label><div class="campaign-row-actions">${can ? formButton(`${kind}_save`, 'Sửa', 'pencil', r.id) + doButton(`${kind}_delete`, 'Xóa', 'trash-2', r.id) : ''}</div></li>`).join('') || '<li>Chưa có công việc.</li>'}</ul>`;
}

const campaignLink = (id, path, title, panel = '') =>
  `<a class="btn o s" href="#/${path}?campaign=${id}${panel ? '&panel=' + panel : ''}">${e(title)}<i data-lucide="arrow-up-right"></i></a>`;
const progress = (title, value, target, suffix = '') => {
  const known = value != null && Number.isFinite(Number(value));
  const measurable = known && target != null && Number(target) > 0;
  const pct = measurable
    ? Math.max(0, (Number(value) / Number(target)) * 100)
    : null;
  return `<div class="campaign-progress-row"><span>${e(title)}</span><progress max="100" value="${pct == null ? 0 : Math.min(100, pct)}" aria-label="${e(title)}" ${pct == null ? 'aria-valuetext="Chưa đủ dữ liệu để tính tiến độ"' : `aria-valuetext="${number(pct)}%"`}></progress><b>${known ? number(value) + suffix : 'Chưa có'} / ${target != null ? number(target) + suffix : 'Chưa đặt'}</b><small>${pct == null ? 'Chưa tính tỷ lệ' : number(pct) + '%'}</small></div>`;
};
function healthView(data) {
  const f = data.flow,
    moneyUsed =
      Number(f.finance.commitment_million) + Number(f.finance.expenses_million);
  const open = data.risks.filter(
    (r) => !['closed', 'overridden'].includes(r.status),
  );
  const passed =
    f.finance.checks.filter((r) => r.ok).length +
    f.checks.filter((r) => r.done).length;
  return `<section class="campaign-health-panel">${heading('Sức khỏe chiến dịch')}
    <div class="campaign-health-flags"><span class="chip tint-${moneyUsed <= Number(f.campaign.total_budget_million) - Number(f.campaign.reserve_budget_million) ? 'c' : 'e'}">Ngân sách ${moneyUsed <= Number(f.campaign.total_budget_million) - Number(f.campaign.reserve_budget_million) ? 'trong hạn mức' : 'vượt hạn mức'}</span><span class="chip tint-${open.length ? 'd' : 'c'}">${open.length ? open.length + ' rủi ro mở' : 'Không có rủi ro mở'}</span>${chip(f.campaign.status)}</div>
    <div class="campaign-health-readiness"><div class="campaign-readiness-ring" style="--ready:${Math.round((passed / 12) * 100)}%" role="img" aria-label="Mức sẵn sàng ${Math.round((passed / 12) * 100)}%"><b>${Math.round((passed / 12) * 100)}%</b></div><div><b>${passed}/12 điều kiện sẵn sàng</b><p>${f.conditions.filter((r) => r.status !== 'confirmed').length} điều kiện phê duyệt chưa xác nhận</p>${campaignLink(f.campaign.id, 'campaign/readiness', 'Xem việc đang chặn')}</div></div></section>`;
}
function journeyView(data) {
  const id = data.flow.campaign.id;
  return (
    heading(
      'Tiến độ từng KOC',
      campaignLink(id, 'kocs/shortlist', 'Mở shortlist'),
    ) +
    table(
      [
        'KOC',
        'Giá chốt',
        'Brief',
        'Hợp đồng',
        'Nội dung',
        'Thanh toán',
        'Tiến độ',
        'Việc tiếp theo',
      ],
      kocJourney(data).map((row) => [
        `<b>${e(row.koc.display_name || data.koc_profiles.find((k) => k.id === row.koc.koc_id)?.display_name || 'Chờ hồ sơ KOC')}</b><small>${e({ main: 'Nhóm chính', backup: 'Dự phòng', risky: 'Cần theo dõi' }[row.koc.group_type])}</small>`,
        row.fee ? money(row.koc.final_fee_million) : 'Chưa chốt',
        row.sent ? 'Đã gửi đủ' : 'Chưa gửi đủ',
        row.contract ? chip(row.contract.status) : 'Chưa có',
        row.posts.length
          ? `${row.posts.filter((p) => p.status === 'published').length}/${row.posts.length} bài đã đăng`
          : 'Chưa có bài',
        row.payments.length
          ? `${money(row.paidAmount)} · ${row.payments.filter((p) => p.status === 'paid').length}/${row.payments.length} đợt`
          : 'Chưa có đợt chi',
        `<progress max="6" value="${row.done}" aria-label="Hoàn thành ${row.done}/6 chặng"></progress><small>${row.done}/6 chặng</small>`,
        campaignLink(id, row.next[2], row.next[1]),
      ]),
    ) +
    (!data.kocs.length
      ? `<p class="wb tint-d">Chưa có KOC trong chiến dịch. Bạn vẫn có thể hoàn thiện brief, ngân sách, mốc và công việc.</p>`
      : '')
  );
}

export function campaignWorkflowView(data, tab, panel = 'overview') {
  const f = data.flow,
    c = f.campaign,
    finance = f.finance,
    can = f.can_manage && c.status !== 'closed';
  const edit = can && !locked(c),
    checks = finance.checks;
  const financeCards = metrics([
    ['Ngân sách kế hoạch', money(c.total_budget_million)],
    ['Cam kết KOC', money(finance.commitment_million)],
    ['Chi phí khác', money(finance.expenses_million)],
    ['Chưa cam kết', money(finance.remaining_million)],
  ]);
  const statebar = campaignProgress(c, can, choices[c.status] || []);
  let html = '';
  if (tab === 'dashboard') {
    html =
      statebar +
      `<nav class="tabs campaign-subtabs" aria-label="Bảng điều khiển">${[
        ['overview', 'Tổng quan'],
        ['expenses', 'Ngân sách'],
        ['targets', 'Mục tiêu & KPI'],
        ['notes', 'Ghi chú & công việc'],
      ]
        .map(
          ([key, title]) =>
            `<button type="button" class="${panel === key ? 'on' : ''}" data-campaign-panel="${key}" aria-pressed="${panel === key}">${title}</button>`,
        )
        .join('')}</nav>`;
    if (panel === 'expenses')
      html +=
        financeCards +
        fact([
          ['Ngân sách KOC khả dụng', money(finance.koc_cap_million)],
          ['Đã thanh toán cho KOC', money(finance.paid_million)],
          ['Dự phòng chưa phân bổ', money(c.reserve_budget_million)],
        ]) +
        `<div class="campaign-budget-bars">${[
          ['KOC khả dụng', finance.koc_cap_million],
          ['Cam kết KOC', finance.commitment_million],
          ['Đã thanh toán', finance.paid_million],
          ['Chi phí khác', finance.expenses_million],
          ['Dự phòng', c.reserve_budget_million],
        ]
          .map(([title, value]) =>
            progress(
              title,
              Number(value),
              Number(c.total_budget_million),
              ' triệu',
            ),
          )
          .join('')}</div>` +
        heading(
          'Chi phí phát sinh',
          can &&
            !['waiting_approval', 'waiting_high_approval'].includes(c.status)
            ? formButton('expense_add', 'Thêm chi phí', 'receipt')
            : '',
        ) +
        table(
          ['Khoản chi', 'Số tiền (triệu)', 'Ngày chi', 'Người ghi nhận', ''],
          f.expenses.map((r) => [
            e(r.title),
            money(r.amount_million),
            date(r.spent_on),
            e(person(f, r.created_by)),
            can &&
            !['waiting_approval', 'waiting_high_approval'].includes(c.status)
              ? doButton('expense_delete', 'Xóa chi phí', 'trash-2', r.id)
              : '',
          ]),
        );
    else if (panel === 'targets') {
      const k = c.kpi || {},
        actual = latestActual(data.actuals, data.today);
      html +=
        heading(
          'Mục tiêu kế hoạch',
          edit
            ? formButton('targets', 'Cập nhật KPI', 'sliders-horizontal')
            : '',
        ) +
        `<div class="campaign-kpi-progress">${[
          ['Lượt xem', actual?.views, k.target_views],
          ['Lượt tương tác', actual?.engagements, k.target_engagements],
          [
            'Tỷ lệ tương tác',
            actual?.views > 0
              ? (actual.engagements / actual.views) * 100
              : null,
            k.target_er,
            '%',
          ],
          [
            'Doanh thu',
            actual?.revenue_million,
            c.target_revenue_million,
            ' triệu',
          ],
          [
            'Số nội dung đã đăng',
            data.content.filter((p) => p.status === 'published').length,
            k.target_content_count,
          ],
        ]
          .map((args) => progress(...args))
          .join('')}</div>` +
        table(
          ['Chỉ tiêu', 'Mục tiêu', 'Thực tế có nguồn'],
          [
            ['Lượt xem', number(k.target_views), number(actual?.views)],
            [
              'Lượt tương tác',
              number(k.target_engagements),
              number(actual?.engagements),
            ],
            [
              'Tỷ lệ tương tác (%)',
              number(k.target_er),
              actual?.views > 0 && actual.engagements != null
                ? number((actual.engagements / actual.views) * 100) + '%'
                : 'Chưa có',
            ],
            ['Đơn hàng', number(k.target_orders), number(actual?.orders)],
            [
              'Doanh thu',
              money(c.target_revenue_million),
              money(actual?.revenue_million),
            ],
            [
              'Số nội dung',
              number(k.target_content_count),
              number(
                data.content.filter((i) => i.status === 'published').length,
              ),
            ],
          ],
        ) +
        (actual
          ? `<p class="studio-muted">Nguồn số liệu: ${e(actual.source)} · ${date(actual.measured_from)} - ${date(actual.measured_to)}</p>`
          : '<p class="wb tint-d">Chưa có số liệu đo thực tế. Mục tiêu kế hoạch không được coi là kết quả hay dự báo AI.</p>') +
        heading(
          'Brief chiến dịch',
          `<div class="campaign-row-actions"><button class="studio-icon" data-campaign-copy-brief title="Sao chép brief" aria-label="Sao chép brief" ${c.brief ? '' : 'disabled'}><i data-lucide="copy"></i></button>${edit ? formButton('brief', 'Sửa brief', 'pencil') : ''}</div>`,
        ) +
        `<p class="brief-text">${e(c.brief || 'Chưa có brief.')}</p>`;
    } else if (panel === 'notes')
      html +=
        heading(
          'Ghi chú',
          can ? formButton('note_add', 'Thêm ghi chú', 'notebook-pen') : '',
        ) +
        `<div class="campaign-notes">${f.notes.map((n) => `<article class="card"><div class="studio-section-title"><small>${e(person(f, n.author_id))} · ${date(n.created_at)}</small>${can && n.author_id === data.profileId ? doButton('note_delete', 'Xóa ghi chú', 'trash-2', n.id) : ''}</div><p class="brief-text">${e(n.text)}</p></article>`).join('') || empty('Chưa có ghi chú.')}</div>` +
        heading(
          'Việc cần làm',
          can ? formButton('task_save', 'Thêm công việc', 'list-plus') : '',
        ) +
        taskList(f.tasks, 'task', f, can);
    else
      html +=
        campaignLifecycle(f) + financeCards +
        `<div class="workbench-two-column"><section>${heading('Bản yêu cầu', edit ? formButton('schedule', 'Đổi lịch', 'calendar-days') : '')}${fact(
          [
            ['Mục tiêu', c.objective],
            ['Thương hiệu', data.brands.find((b) => b.id === c.brand_id)?.name],
            ['Sản phẩm', c.metadata?.planning?.product],
            ['Nền tảng', c.metadata?.planning?.platform],
            [
              'Khán giả mục tiêu',
              [
                c.metadata?.planning?.audience_gender,
                c.metadata?.planning?.audience_age,
                c.metadata?.planning?.region,
              ]
                .filter(Boolean)
                .join(' · '),
            ],
            ['Phong cách', c.tone],
            ['Bắt đầu', date(c.start_date)],
            ['Kết thúc', date(c.end_date)],
          ],
        )}<div class="campaign-row-actions">${campaignLink(c.id, 'kocs/shortlist', 'Quy trình & KOC')}${campaignLink(c.id, 'campaign/packets', 'Quy trình phê duyệt')}</div></section>${healthView(data)}</div>` +
        journeyView(data) +
        heading(
          'Mốc triển khai',
          can ? formButton('milestone_save', 'Thêm mốc', 'flag') : '',
        ) +
        taskList(f.milestones, 'milestone', f, can) +
        heading('Rủi ro & cảnh báo') +
        table(
          ['Mức độ', 'Cảnh báo', 'Trạng thái'],
          data.risks.map((r) => [
            chip(r.level, r.level === 'high' ? 'e' : 'd'),
            e(r.title),
            chip(r.status),
          ]),
        );
  } else if (tab === 'readiness') {
    const done =
      checks.filter((i) => i.ok).length + f.checks.filter((i) => i.done).length;
    html =
      metrics([
        ['Mức sẵn sàng', `${Math.round((done / 12) * 100)}%`],
        ['Đã đạt', `${done}/12`],
        ['Còn cần xử lý', 12 - done],
      ]) +
      heading('Việc đang chặn') +
      `<div class="campaign-blockers">${
        checks
          .filter((ch) => !ch.ok)
          .map((ch) => {
            const [path, title, panel] = readinessDestination[ch.key];
            return `<article class="campaign-blocker"><i data-lucide="circle-alert"></i><b>${e(ch.title)}</b>${campaignLink(c.id, path, title, panel)}</article>`;
          })
          .join('') || '<p class="wb tint-c">Mọi điều kiện tự động đã đạt.</p>'
      }</div>` +
      (f.conditions.some((r) => r.status !== 'confirmed')
        ? `<p class="wb tint-d">Còn điều kiện phê duyệt chưa xác nhận. ${campaignLink(c.id, 'campaign/budget', 'Mở điều kiện')}</p>`
        : '') +
      `<div class="workbench-two-column"><section>${heading('Điều kiện tự động')}<ul class="campaign-checks">${checks.map((ch) => `<li><i data-lucide="${ch.ok ? 'circle-check' : 'circle-alert'}"></i><span>${e(ch.title)}</span>${chip(ch.ok ? 'passed' : 'pending', ch.ok ? 'c' : 'd')}</li>`).join('')}</ul>${Number(finance.main_count) === 0 ? '<p class="wb tint-d">Chưa có KOC chính. Các điều kiện phụ thuộc KOC sẽ chờ dữ liệu thật.</p>' : ''}</section><section>${heading('Chuẩn bị thủ công')}<ul class="campaign-checks">${Object.entries(
        manualChecks,
      )
        .map(([key, title]) => {
          const item = f.checks.find((i) => i.key === key);
          return `<li><label><input type="checkbox" data-campaign-check="${key}" ${item?.done ? 'checked' : ''} ${can ? '' : 'disabled'}><span>${title}${item ? `<small>${e(person(f, item.checked_by))} · ${date(item.checked_at)}</small>` : ''}</span></label></li>`;
        })
        .join('')}</ul></section></div>`;
  } else if (tab === 'scenarios') {
    const selected = c.metadata?.selected_scenario_id;
    html =
      heading(
        'Định hướng chiến lược',
        edit
          ? formButton('strategy', 'Chỉnh định hướng', 'sliders-horizontal')
          : '',
      ) +
      fact([
        ['Mục tiêu', c.goal_type],
        ['Nội dung mục tiêu', c.objective],
        ['Sản phẩm', c.metadata?.planning?.product],
        ['Nền tảng', c.metadata?.planning?.platform],
        [
          'Khán giả',
          [
            c.metadata?.planning?.audience_gender,
            c.metadata?.planning?.audience_age,
            c.metadata?.planning?.region,
          ]
            .filter(Boolean)
            .join(' · '),
        ],
        ['Phong cách', c.tone],
        [
          'Số KOC dự kiến',
          c.metadata?.planning?.desired_koc_count ?? 'Chưa đặt',
        ],
      ]) +
      heading(
        'Các phương án chiến dịch',
        edit ? formButton('scenario_save', 'Tạo kịch bản', 'plus') : '',
      ) +
      `<div class="workbench-cards">${
        f.scenarios
          .map((s) => {
            const p = s.explanation || {};
            return `<article class="card campaign-scenario ${s.id === selected ? 'is-selected' : ''}"><div class="studio-section-title"><h3>${e(s.name)}</h3>${s.id === selected ? '<span class="chip tint-c">Đang chọn</span>' : ''}</div><p>${e(s.description || '')}</p><strong class="campaign-scenario-cost">${money(s.estimated_cost_million)}</strong>${fact(
              [
                ['Nền tảng', p.platform],
                ['Định dạng', p.format],
                [
                  'Nhóm lớn / vừa / micro',
                  [
                    p.large_count ?? 0,
                    p.medium_count ?? 0,
                    p.micro_count ?? 0,
                  ].join(' / '),
                ],
                [
                  'KOC / quảng cáo / còn lại',
                  p.koc_percent == null
                    ? 'Chưa phân bổ'
                    : `${p.koc_percent}% / ${p.ads_percent || 0}% / ${100 - p.koc_percent - (p.ads_percent || 0)}%`,
                ],
              ],
            )}<p class="studio-muted">${s.confidence_score == null ? 'Kế hoạch thủ công · Chưa có dự báo AI' : `Độ tin cậy đã lưu: ${number(s.confidence_score)}%`}</p><div class="campaign-row-actions">${edit ? doButton('scenario_select', 'Chọn phương án', 'check', s.id) + formButton('scenario_save', 'Sửa', 'pencil', s.id) + formButton('scenario_clone', 'Nhân bản', 'copy-plus', s.id) + doButton('scenario_delete', 'Xóa kịch bản', 'trash-2', s.id) : ''}</div></article>`;
          })
          .join('') ||
        empty('Chưa có kịch bản. Bạn có thể lập phương án mà chưa cần KOC.')
      }</div>` +
      heading('So sánh phương án') +
      table(
        ['Phương án', 'Ngân sách', 'KOC', 'Quảng cáo', 'Còn lại', 'Shortlist'],
        f.scenarios.map((s) => {
          const p = s.explanation || {},
            b = Number(s.estimated_cost_million);
          const pool = data.kocs
            .filter((k) => ['main', 'backup'].includes(k.group_type))
            .map((k) => data.koc_profiles.find((v) => v.id === k.koc_id))
            .filter(Boolean);
          const available = [
            pool.filter((k) => k.follower_count >= 300000).length,
            pool.filter(
              (k) => k.follower_count >= 100000 && k.follower_count < 300000,
            ).length,
            pool.filter(
              (k) => k.follower_count != null && k.follower_count < 100000,
            ).length,
          ];
          return [
            e(s.name),
            money(b),
            p.koc_percent == null
              ? 'Chưa phân bổ'
              : money((b * p.koc_percent) / 100),
            p.ads_percent == null
              ? 'Chưa phân bổ'
              : money((b * p.ads_percent) / 100),
            p.koc_percent == null
              ? 'Chưa phân bổ'
              : money((b * (100 - p.koc_percent - (p.ads_percent || 0))) / 100),
            e(
              available
                .map(
                  (n, i) =>
                    `${n}/${[p.large_count, p.medium_count, p.micro_count][i] || 0}`,
                )
                .join(' · '),
            ),
          ];
        }),
      );
  } else if (tab === 'budget') {
    const group = (f.budget_limits || []).find(
      (g) => g.id === c.budget_group_id,
    );
    html =
      heading(
        'Hạn mức nhóm',
        edit ? formButton('budget_group_set', 'Chọn nhóm', 'folder-tree') : '',
      ) +
      fact([
        ['Nhóm', group?.name || 'Chưa phân nhóm'],
        ['Hạn mức', money(group?.limit_million)],
        ['Đã giữ chỗ', money(group?.reserved_million)],
      ]) +
      metrics([
        ['Ngân sách hiện tại', money(c.total_budget_million)],
        ['Dự phòng', money(c.reserve_budget_million)],
        [
          'Đề nghị đang chờ',
          f.budgets.filter((b) => b.status === 'waiting').length,
        ],
      ]) +
      heading(
        'Đề nghị ngân sách',
        can ? formButton('budget_request', 'Tạo đề nghị', 'wallet') : '',
      ) +
      table(
        ['Loại', 'Số tiền', 'Lý do', 'Trạng thái', 'Phản hồi', ''],
        f.budgets.map((b) => [
          b.request_type === 'add_budget'
            ? 'Bổ sung ngân sách'
            : 'Chuyển từ dự phòng',
          money(b.amount_million),
          e(b.reason),
          chip(b.status, 'd'),
          e(b.decision_reason || 'Chưa có'),
          f.role === 'marketing'
            ? b.requested_by === data.profileId
              ? b.status === 'waiting'
                ? doButton('budget_cancel', 'Rút đề nghị', 'undo-2', b.id)
                : !b.seen_by_requester
                  ? doButton(
                      'budget_seen',
                      'Đánh dấu đã xem',
                      'mail-check',
                      b.id,
                    )
                  : ''
              : ''
            : b.status === 'waiting'
              ? formButton(
                  'budget_decide',
                  'Xét duyệt',
                  'clipboard-check',
                  b.id,
                )
              : '',
        ]),
      ) +
      heading(
        'Điều kiện kèm theo',
        f.role !== 'marketing'
          ? formButton('condition_add', 'Thêm điều kiện', 'plus')
          : '',
      ) +
      table(
        ['Điều kiện', 'Phụ trách', 'Hạn', 'Trạng thái', 'Báo cáo', ''],
        f.conditions.map((r) => [
          e(r.content),
          e(person(f, r.assigned_to)),
          date(r.due_date),
          chip(r.status, 'f'),
          e(r.report_note || 'Chưa báo cáo'),
          f.role === 'marketing'
            ? r.assigned_to === data.profileId &&
              ['open', 'reopened'].includes(r.status)
              ? formButton('condition_report', 'Báo đã đáp ứng', 'send', r.id)
              : ''
            : (r.status !== 'confirmed'
                ? formButton(
                    'condition_update',
                    'Sửa điều kiện',
                    'pencil',
                    r.id,
                  )
                : '') +
              (r.status === 'reported'
                ? doButton(
                    'condition_confirm',
                    'Xác nhận đã đáp ứng',
                    'check',
                    r.id,
                    'true',
                  )
                : r.status === 'confirmed'
                  ? doButton(
                      'condition_confirm',
                      'Mở lại điều kiện',
                      'rotate-ccw',
                      r.id,
                      'false',
                    )
                  : ''),
        ]),
      );
  } else if (tab === 'questions') {
    html =
      heading('Trao đổi với người duyệt') +
      table(
        ['Hồ sơ', 'Câu hỏi', 'Trả lời', 'Thời điểm', ''],
        f.questions.map((q) => [
          `#${f.approvals.find((a) => a.id === q.packet_id)?.packet_no || ''}`,
          e(q.question),
          e(q.answer || 'Chưa trả lời'),
          date(q.answered_at || q.created_at),
          can && !q.answered_at
            ? formButton('answer', 'Trả lời', 'reply', q.id)
            : '',
        ]),
      ) +
      heading('Quyết định theo KOC') +
      table(
        ['KOC', 'Quyết định', 'Lý do'],
        data.koc_decisions.map((d) => [
          e(
            data.koc_profiles.find(
              (k) =>
                k.id ===
                data.kocs.find((v) => v.id === d.campaign_koc_id)?.koc_id,
            )?.display_name || 'Chờ hồ sơ KOC',
          ),
          chip(d.decision),
          e(d.reason),
        ]),
      );
  } else if (tab === 'packets') {
    const waiting = f.approvals.find((p) =>
      ['waiting', 'waiting_high_approval'].includes(p.status),
    );
    html =
      heading('Quy trình duyệt hiện tại') +
      `<ol class="campaign-approval-flow"><li><b>01 · Marketing gửi hồ sơ</b><span>Kế hoạch, KOC, phí và ngân sách</span></li><li><b>02 · Quản lý duyệt cấp 1</b><span>SLA ${number(data.rules[0]?.approval_sla_days ?? 2)} ngày</span></li><li><b>03 · Duyệt cấp cao</b><span>Khi ngân sách trên ${money(data.rules[0]?.high_approval_threshold_million ?? 45)}</span></li><li><b>04 · Triển khai & theo dõi</b><span>Điều kiện, tuân thủ và rủi ro</span></li></ol>` +
      metrics([
        ['Hồ sơ đã gửi', f.approvals.length],
        ['Hạn duyệt', `${data.rules[0]?.approval_sla_days ?? 2} ngày`],
        [
          'Ngưỡng cấp cao',
          money(data.rules[0]?.high_approval_threshold_million ?? 45),
        ],
      ]) +
      (f.drift
        ? '<p class="wb tint-e">Kế hoạch hiện tại khác hồ sơ đã duyệt. Cần gửi duyệt lại trước khi triển khai.</p>'
        : '') +
      heading(
        'Chuẩn bị hồ sơ',
        can && !waiting
          ? formButton('packet_submit', 'Xem trước & gửi duyệt', 'send')
          : '',
      ) +
      `<details class="campaign-preview"><summary>Bản xem trước hiện tại</summary>${snapshotView(f.preview)}</details>` +
      (Number(finance.main_count) === 0
        ? '<p class="wb tint-d">Chưa có KOC chính. Có thể chuẩn bị kế hoạch và xem trước, nhưng chưa thể gửi duyệt.</p>'
        : '') +
      heading('Lịch sử hồ sơ') +
      f.approvals
        .map((p) => {
          const sla = f.sla.find((s) => s.packet_id === p.id);
          const active = ['waiting', 'waiting_high_approval'].includes(
            p.status,
          );
          const reviewer =
            f.role ===
              (p.current_level === 'high_level'
                ? 'business_admin'
                : 'marketing_manager') ||
            (f.role !== 'marketing' &&
              p.current_level === 'level_1' &&
              f.delegations?.some(
                (d) =>
                  d.delegate_id === data.profileId && d.level === 'level_1',
              ));
          return `<article class="workbench-packet"><div class="studio-section-title"><h3>Hồ sơ #${number(p.packet_no)}</h3>${chip(p.status, 'd')}</div>${fact(
            [
              [
                'Cấp duyệt',
                p.current_level === 'high_level'
                  ? 'Quản trị doanh nghiệp'
                  : 'Quản lý Marketing',
              ],
              ['Gửi lúc', date(p.submitted_at)],
              ['Hạn SLA', date(sla?.due_at)],
              ['Đã nhắc', number(sla?.reminder_count)],
              ['Kết quả lúc', date(p.resolved_at)],
            ],
          )}<div class="campaign-row-actions">${active && can ? doButton('packet_withdraw', 'Rút hồ sơ', 'undo-2', p.id) + doButton('packet_remind', 'Nhắc hồ sơ quá hạn', 'bell-ring', p.id) : ''}${active && reviewer ? formButton('packet_decide', 'Xét duyệt hồ sơ', 'clipboard-check', p.id) : ''}${active && f.role !== 'marketing' ? formButton('question_add', 'Đặt câu hỏi', 'message-circle-question', p.id) : ''}</div><details><summary>Bản chụp bất biến khi gửi</summary>${snapshotView(p.snapshot)}</details>${table(
            ['Quyết định', 'Cấp', 'Lý do', 'Thời điểm'],
            f.decisions
              .filter((d) => d.packet_id === p.id)
              .map((d) => [
                chip(d.decision),
                d.level === 'high_level' ? 'Doanh nghiệp' : 'Quản lý',
                e(d.reason),
                date(d.decided_at),
              ]),
          )}</article>`;
        })
        .join('') +
      (!f.approvals.length ? empty('Chưa gửi hồ sơ phê duyệt.') : '');
  }
  return html + history(f);
}

export function snapshotView(snap) {
  const c = snap?.campaign || {};
  return (
    fact([
      ['Chiến dịch', c.name],
      ['Ngân sách', money(c.total_budget_million ?? c.budget_million)],
      ['Dự phòng', money(c.reserve_budget_million)],
      ['Mục tiêu', c.objective],
      ['Lịch', `${date(c.start_date)} - ${date(c.end_date)}`],
    ]) +
    `<p class="brief-text">${e(c.brief || 'Chưa có brief trong bản chụp.')}</p>` +
    table(
      ['KOC trong hồ sơ', 'Nhóm', 'Phí chốt'],
      (snap?.kocs || []).map((k) => [
        e(k.display_name || k.koc_id),
        e(k.group_type),
        money(k.final_fee_million),
      ]),
    ) +
    `<details><summary>Chi tiết dữ liệu hồ sơ</summary><pre>${e(JSON.stringify(snap, null, 2))}</pre></details>`
  );
}
