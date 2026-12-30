import { escape as e } from '../ui.js';
import { campaignProgress } from './campaign-chrome.js';
import {
  chip,
  date,
  empty,
  fact,
  heading,
  jsonText,
  label,
  metrics,
  money,
  number,
  safeLink,
  table,
  unavailable,
} from './components.js';

const sum = (rows, field) => rows.reduce((total, row) => total + Number(row[field] || 0), 0);
const person = (data, id) => data.koc_profiles.find((row) => row.id === id);
const name = (data, linkId) =>
  person(data, data.kocs.find((row) => row.id === linkId)?.koc_id)?.display_name ||
  'Hồ sơ chưa sẵn sàng';
const route = (section, tab, data) =>
  `#/${section}/${tab}${data.campaign ? `?campaign=${data.campaign.id}` : ''}`;
const jump = (section, tab, text, data) =>
  `<a class="btn o s" href="${route(section, tab, data)}">${e(text)}<i data-lucide="arrow-up-right"></i></a>`;
const mainKocs = (data) => data.kocs.filter((row) => row.group_type === 'main');

export function readiness(data) {
  const main = mainKocs(data),
    every = (test) => main.length > 0 && main.every(test);
  const briefs = (row) =>
    data.content.some((item) => item.campaign_koc_id === row.id && item.brief?.trim());
  return [
    [main.length >= 3, `Đã chọn ít nhất 3 KOC chính (${main.length})`, 'kocs', 'shortlist'],
    [
      every((row) => row.final_fee_million != null && row.negotiation_status === 'finalized'),
      'Đã chốt giá với mọi KOC',
      'collaboration',
      'negotiation',
    ],
    [every(briefs), 'Đã có brief cho mọi KOC', 'content', 'briefs'],
    [
      every((row) =>
        data.contracts.some((item) => item.campaign_koc_id === row.id && item.status === 'signed'),
      ),
      'Hợp đồng đã ký đủ',
      'collaboration',
      'contracts',
    ],
    [
      every((row) =>
        data.payments.some(
          (item) => item.campaign_koc_id === row.id && !item.is_final && item.status === 'paid',
        ),
      ),
      'Đã thanh toán đợt đầu cho mọi KOC',
      'collaboration',
      'payments',
    ],
    [
      every((row) =>
        data.content.some(
          (item) =>
            item.campaign_koc_id === row.id &&
            data.compliance.find((check) => check.content_item_id === item.id)?.status === 'passed',
        ),
      ),
      'Bài đăng đã qua tuân thủ',
      'content',
      'compliance',
    ],
    [
      sum(main, 'final_fee_million') <= Number(data.campaign?.total_budget_million || 0),
      'Cam kết KOC không vượt ngân sách chiến dịch',
      'campaign',
      'budget',
    ],
    [
      !data.risks.some(
        (row) => row.level === 'high' && !['closed', 'overridden'].includes(row.status),
      ),
      'Không có rủi ro cao chưa xử lý',
      'campaign',
      'dashboard',
    ],
  ];
}

export function campaignView(data, tab) {
  const row = data.campaign;
  if (!row) return empty('Chưa có chiến dịch.');
  const plan = row.metadata?.planning || {};
  const checks = readiness(data),
    passed = checks.filter((item) => item[0]).length;
  if (tab === 'readiness')
    return (
      metrics([
        ['Mức sẵn sàng', `${Math.round((passed / checks.length) * 100)}%`],
        ['Điều kiện đạt', `${passed}/${checks.length}`],
        ['Còn cần xử lý', checks.length - passed],
      ]) +
      heading('Điều kiện triển khai') +
      `<ul class="readiness-list">${checks.map(([ok, title, section, target]) => `<li class="card"><i data-lucide="${ok ? 'circle-check' : 'circle-alert'}"></i><span>${e(title)}</span>${chip(ok ? 'passed' : 'pending', ok ? 'c' : 'd')}${jump(section, target, 'Xem', data)}</li>`).join('')}</ul>`
    );
  if (tab === 'dashboard')
    return (
      metrics([
        ['Ngân sách kế hoạch', money(row.total_budget_million)],
        ['Cam kết KOC đã chốt', money(sum(mainKocs(data), 'final_fee_million'))],
        [
          'Đã thanh toán',
          money(
            sum(
              data.payments.filter((item) => item.status === 'paid'),
              'amount_million',
            ),
          ),
        ],
        ['Sẵn sàng', `${passed}/${checks.length}`],
      ]) +
      campaignProgress(row) +
      `<div class="workbench-two-column"><section><h2>Tóm tắt chiến dịch</h2>${fact([
        ['Mục tiêu', row.objective],
        ['Thương hiệu', data.brands.find((item) => item.id === row.brand_id)?.name],
        ['Sản phẩm', plan.product],
        ['Nền tảng', plan.platform],
        ['Phong cách', row.tone],
        ['Bắt đầu', date(row.start_date)],
        ['Kết thúc', date(row.end_date)],
      ])}</section><section><h2>Mốc triển khai</h2>${
        data.milestones.length
          ? `<ol class="studio-milestones">${[...data.milestones]
              .sort((a, b) => a.sort_order - b.sort_order)
              .map(
                (item) =>
                  `<li class="card"><i data-lucide="${item.completed_at ? 'circle-check' : 'calendar'}"></i><b>${e(item.title)}</b><span>${date(item.due_date)}</span></li>`,
              )
              .join('')}</ol>`
          : empty('Chưa có mốc công việc.')
      }</section></div>` +
      heading('Rủi ro & cảnh báo') +
      table(
        ['Mức độ', 'Cảnh báo', 'Bằng chứng', 'Trạng thái'],
        data.risks.map((item) => [
          chip(item.level, item.level === 'high' ? 'e' : 'd'),
          `<b>${e(item.title)}</b><small class="studio-muted">${e(item.description)}</small>`,
          `<details><summary>Xem nguồn</summary><pre>${e(jsonText(item.evidence))}</pre></details>`,
          chip(item.status),
        ]),
      ) +
      heading('Ghi chú chiến dịch') +
      `<p class="brief-text card">${e(row.brief || 'Chưa có ghi chú.')}</p>`
    );
  if (tab === 'scenarios')
    return (
      heading('Định hướng chiến lược') +
      fact([
        ['Mục tiêu', row.goal_type],
        [
          'Khán giả',
          [plan.audience_gender, plan.audience_age, plan.region].filter(Boolean).join(' / ') ||
            'Chưa đặt',
        ],
        ['Chủ đề', plan.topic],
        [
          'Ngân sách KOC',
          plan.koc_percent == null
            ? 'Chưa chia tỷ lệ'
            : money((row.total_budget_million * plan.koc_percent) / 100),
        ],
      ]) +
      heading('Phương án ngân sách', unavailable('Lưu phương án')) +
      `<div class="workbench-cards">${
        data.scenarios
          .map(
            (item) =>
              `<article class="card"><h3>${e(item.name)}</h3><p>${e(item.description)}</p>${fact([
                ['Chi phí dự kiến', money(item.estimated_cost_million)],
                ['Rủi ro', label(item.risk_level)],
                [
                  'Lượt xem dự báo',
                  item.predicted_views_min == null
                    ? 'Chưa có dự báo'
                    : `${number(item.predicted_views_min)} - ${number(item.predicted_views_max)}`,
                ],
                [
                  'Tương tác dự báo',
                  item.predicted_engagement_min == null
                    ? 'Chưa có dự báo'
                    : `${number(item.predicted_engagement_min)}% - ${number(item.predicted_engagement_max)}%`,
                ],
                [
                  'Độ tin cậy',
                  item.confidence_score == null ? 'Chưa có' : `${item.confidence_score}%`,
                ],
              ])}</article>`,
          )
          .join('') || empty('Chưa có phương án ngân sách.')
      }</div>` +
      heading('Thử phân bổ ngân sách') +
      `<div class="scenario-lab"><label>Ngân sách KOC: <output id="scenario-percent">${plan.koc_percent ?? 70}</output>%<input type="range" min="0" max="100" value="${plan.koc_percent ?? 70}" data-wb="scenario"></label><div id="scenario-allocation">${fact(
        [
          ['KOC', money((row.total_budget_million * (plan.koc_percent ?? 70)) / 100)],
          [
            'Ngân sách còn lại',
            money((row.total_budget_million * (100 - (plan.koc_percent ?? 70))) / 100),
          ],
        ],
      )}</div></div>`
    );
  if (tab === 'questions')
    return (
      heading('Câu hỏi từ người duyệt') +
      table(
        ['Câu hỏi', 'Trả lời', 'Thời điểm', ''],
        data.questions.map((item) => [
          e(item.question),
          e(item.answer || 'Chưa trả lời'),
          date(item.answered_at),
          unavailable('Trả lời'),
        ]),
      ) +
      heading('Quyết định theo KOC') +
      table(
        ['KOC', 'Quyết định', 'Lý do'],
        data.koc_decisions.map((item) => [
          e(name(data, item.campaign_koc_id)),
          chip(item.decision),
          e(item.reason),
        ]),
      )
    );
  if (tab === 'packets') {
    const rules = data.rules[0];
    return (
      metrics([
        ['Hồ sơ đã gửi', data.approvals.length],
        ['Hạn duyệt', rules ? `${rules.approval_sla_days} ngày` : 'Chưa cấu hình'],
        [
          'Ngưỡng duyệt cấp cao',
          rules ? money(rules.high_approval_threshold_million) : 'Chưa cấu hình',
        ],
      ]) +
      heading('Hồ sơ phê duyệt', unavailable('Gửi duyệt')) +
      data.approvals
        .map((packet) => {
          const sla = data.sla.find((item) => item.packet_id === packet.id);
          return `<article class="workbench-packet"><div class="studio-section-title"><h3>Hồ sơ #${number(packet.packet_no)}</h3>${chip(packet.status, 'd')}</div>${fact(
            [
              [
                'Cấp hiện tại',
                packet.current_level === 'high_level'
                  ? 'Quản trị doanh nghiệp'
                  : 'Quản lý Marketing',
              ],
              ['Gửi lúc', date(packet.submitted_at)],
              ['Hạn SLA', date(sla?.due_at)],
              ['Đã nhắc', sla ? number(sla.reminder_count) : 'Chưa có'],
              ['Kết quả lúc', date(packet.resolved_at)],
            ],
          )}<details><summary>Bản chụp hồ sơ đã gửi</summary><pre>${e(jsonText(packet.snapshot))}</pre></details>${table(
            ['Quyết định', 'Cấp', 'Lý do', 'Thời điểm'],
            data.decisions
              .filter((item) => item.packet_id === packet.id)
              .map((item) => [
                chip(item.decision),
                item.level === 'high_level' ? 'Doanh nghiệp' : 'Quản lý',
                e(item.reason),
                date(item.decided_at),
              ]),
          )}</article>`;
        })
        .join('') +
      (!data.approvals.length ? empty('Chưa gửi hồ sơ phê duyệt.') : '')
    );
  }
  return (
    heading('Xin ngân sách', unavailable('Tạo đề nghị')) +
    metrics([
      ['Ngân sách hiện tại', money(row.total_budget_million)],
      ['Dự phòng', money(row.reserve_budget_million)],
      ['Đề nghị đang chờ', data.budgets.filter((item) => item.status === 'waiting').length],
    ]) +
    table(
      ['Loại đề nghị', 'Số tiền', 'Lý do', 'Trạng thái', 'Phản hồi'],
      data.budgets.map((item) => [
        item.request_type === 'move_from_reserve' ? 'Chuyển từ dự phòng' : 'Bổ sung ngân sách',
        money(item.amount_million),
        e(item.reason),
        chip(item.status, 'd'),
        e(item.decision_reason || 'Chưa có'),
      ]),
    ) +
    heading('Điều kiện kèm theo', unavailable('Báo cáo hoàn thành')) +
    table(
      ['Điều kiện', 'Hạn', 'Trạng thái', 'Báo cáo'],
      data.conditions.map((item) => [
        e(item.content),
        date(item.due_date),
        chip(item.status, 'f'),
        e(item.report_note || 'Chưa báo cáo'),
      ]),
    )
  );
}

export function shortlistView(data) {
  const main = mainKocs(data),
    plan = data.campaign?.metadata?.planning || {};
  const cap =
    plan.koc_percent == null ? null : (data.campaign.total_budget_million * plan.koc_percent) / 100;
  return (
    metrics([
      ['KOC chính', main.length],
      ['Dự phòng', data.kocs.filter((item) => item.group_type === 'backup').length],
      ['Phí KOC đã chốt', money(sum(main, 'final_fee_million'))],
      ['Ngân sách KOC', money(cap)],
    ]) +
    `<div class="shortlist-board">${[
      ['main', 'Nhóm chính', 'c'],
      ['backup', 'Dự phòng', 'd'],
      ['risky', 'Cần theo dõi', 'e'],
    ]
      .map(
        ([group, title, tone]) =>
          `<section><h2><span class="chip tint-${tone}">${title}</span></h2>${
            data.kocs
              .filter((item) => item.group_type === group)
              .map(
                (item) =>
                  `<article class="card"><h3>${e(person(data, item.koc_id)?.display_name || 'Hồ sơ chưa sẵn sàng')}</h3>${fact(
                    [
                      ['Phí chốt', money(item.final_fee_million)],
                      ['Phù hợp', item.fit_score == null ? 'Chưa có điểm' : `${item.fit_score}%`],
                    ],
                  )}<p>${e(item.notes || '')}</p>${unavailable('Chuyển nhóm')}</article>`,
              )
              .join('') || empty('Chưa chọn KOC.')
          }</section>`,
      )
      .join('')}</div>`
  );
}

export function relationshipsView(data) {
  const stages = [
    ['new', 'Phát hiện'],
    ['contacted', 'Đã liên hệ'],
    ['interested', 'Quan tâm'],
    ['negotiating', 'Thương lượng'],
    ['collaborating', 'Đang hợp tác'],
    ['completed', 'Đã hợp tác'],
  ];
  return (
    heading('Quan hệ KOC', unavailable('Ghi nhận liên hệ')) +
    metrics([
      ['Quan hệ đã lưu', data.relationships.length],
      [
        'Cần liên hệ lại',
        data.relationships.filter(
          (row) => row.next_contact_at && new Date(row.next_contact_at) <= new Date(),
        ).length,
      ],
    ]) +
    `<div class="relationship-board">${stages
      .map(
        ([stage, title]) =>
          `<section><h3>${title}</h3>${
            data.relationships
              .filter((row) => row.stage === stage)
              .map(
                (row) =>
                  `<article class="card"><h3>${e(person(data, row.koc_id)?.display_name || 'Hồ sơ chưa sẵn sàng')}</h3><p>${e(row.notes || 'Chưa có ghi chú.')}</p><small>Liên hệ gần nhất: ${date(row.last_contact_at)}</small><br><small>Hẹn lại: ${date(row.next_contact_at)}</small></article>`,
              )
              .join('') || '<p class="board-empty">Chưa có KOC</p>'
          }</section>`,
      )
      .join('')}</div>`
  );
}

export function collaborationView(data, tab) {
  if (tab === 'contracts')
    return (
      heading('Hợp đồng & quyền nội dung', unavailable('Tạo hợp đồng')) +
      table(
        [
          'KOC',
          'Trạng thái',
          'Sản phẩm bàn giao',
          'Quyền sử dụng',
          'Độc quyền ngành',
          'Đã ký',
          'Tệp',
        ],
        data.contracts.map((item) => [
          e(name(data, item.campaign_koc_id)),
          chip(item.status, 'c'),
          e(item.deliverables),
          `${e(item.usage_channels.join(', '))} / ${item.usage_months} tháng`,
          item.exclusive_industry ? 'Có' : 'Không',
          date(item.signed_at),
          safeLink(item.file_url, 'Mở hợp đồng') || 'Chưa có tệp',
        ]),
      )
    );
  if (tab === 'payments')
    return (
      metrics([
        ['Tổng kế hoạch chi', money(sum(data.payments, 'amount_million'))],
        [
          'Đã thanh toán',
          money(
            sum(
              data.payments.filter((row) => row.status === 'paid'),
              'amount_million',
            ),
          ),
        ],
        ['Chờ duyệt', data.payments.filter((row) => row.status === 'waiting_approval').length],
      ]) +
      heading('Các đợt thanh toán', unavailable('Thêm đợt')) +
      table(
        ['KOC', 'Đợt chi', 'Số tiền', 'Hạn', 'Điều kiện', 'Trạng thái', ''],
        data.payments.map((item) => [
          e(name(data, item.campaign_koc_id)),
          e(item.label),
          money(item.amount_million),
          date(item.due_date),
          item.is_final
            ? 'Đợt cuối / tuân thủ'
            : item.approval_required
              ? 'Cần phê duyệt'
              : 'Theo hợp đồng',
          chip(item.status, 'd'),
          unavailable('Gửi duyệt chi'),
        ]),
      )
    );
  if (tab === 'negotiation')
    return (
      heading('Thương lượng theo KOC', unavailable('Ghi nhận báo giá')) +
      table(
        ['KOC', 'KOC báo giá', 'Doanh nghiệp đề xuất', 'Giá chốt', 'Trạng thái'],
        data.kocs.map((row) => [
          e(name(data, row.id)),
          money(row.quoted_fee_million),
          money(row.offered_fee_million),
          money(row.final_fee_million),
          chip(row.negotiation_status, 'b'),
        ]),
      ) +
      heading('Lịch sử trao đổi') +
      table(
        ['KOC', 'Bên đề xuất', 'Giá', 'Bàn giao', 'Hạn', 'Ghi chú'],
        data.offers.map((item) => [
          e(name(data, item.campaign_koc_id)),
          item.from_party === 'koc' ? 'KOC' : 'Doanh nghiệp',
          money(item.amount_million),
          e(item.deliverables),
          date(item.deadline),
          e(item.note),
        ]),
      )
    );
  const rows = mainKocs(data);
  if (tab === 'coordination')
    return (
      heading('Điều phối hợp tác') +
      table(
        ['KOC', 'Giá', 'Hợp đồng', 'Nội dung', 'Thanh toán', 'Việc tiếp theo'],
        rows.map((row) => {
          const content = data.content.filter((item) => item.campaign_koc_id === row.id);
          const paid = data.payments.filter(
            (item) => item.campaign_koc_id === row.id && item.status === 'paid',
          );
          return [
            e(name(data, row.id)),
            money(row.final_fee_million),
            chip(row.contract_status, 'c'),
            `${content.filter((item) => item.status === 'published').length}/${content.length} đã đăng`,
            money(sum(paid, 'amount_million')),
            jump(
              'collaboration',
              row.negotiation_status === 'finalized' ? 'contracts' : 'negotiation',
              row.negotiation_status === 'finalized' ? 'Hợp đồng' : 'Đàm phán',
              data,
            ),
          ];
        }),
      )
    );
  return (
    heading('Hồ sơ hợp tác theo KOC') +
    `<div class="workbench-cards">${
      rows
        .map((row) => {
          const content = data.content.filter((item) => item.campaign_koc_id === row.id),
            payments = data.payments.filter((item) => item.campaign_koc_id === row.id);
          const stages = [
            ['Đàm phán', row.negotiation_status === 'finalized', 'collaboration', 'negotiation'],
            ['Brief', content.some((item) => item.brief), 'content', 'briefs'],
            ['Hợp đồng', row.contract_status === 'signed', 'collaboration', 'contracts'],
            ['Nội dung', content.some((item) => item.status === 'published'), 'content', 'posts'],
            [
              'Tuân thủ',
              content.some(
                (item) =>
                  data.compliance.find((check) => check.content_item_id === item.id)?.status ===
                  'passed',
              ),
              'content',
              'compliance',
            ],
            [
              'Thanh toán',
              payments.length > 0 && payments.every((item) => item.status === 'paid'),
              'collaboration',
              'payments',
            ],
            [
              'Kết quả',
              data.performance.some((item) => item.campaign_koc_id === row.id),
              'results',
              'performance',
            ],
          ];
          return `<article class="card"><h3>${e(name(data, row.id))}</h3><p>${stages.filter((item) => item[1]).length}/7 chặng hoàn tất</p><ol class="cooperation-stages">${stages.map(([title, done, section, target]) => `<li><i data-lucide="${done ? 'circle-check' : 'circle'}"></i><a href="${route(section, target, data)}">${title}</a></li>`).join('')}</ol>${fact(
            [
              ['Phí thỏa thuận', money(row.final_fee_million)],
              [
                'Đã chi',
                money(
                  sum(
                    payments.filter((item) => item.status === 'paid'),
                    'amount_million',
                  ),
                ),
              ],
            ],
          )}</article>`;
        })
        .join('') || empty('Chiến dịch chưa có KOC chính.')
    }</div>`
  );
}

export function contentView(data, tab, month) {
  if (tab === 'briefs')
    return (
      heading('Brief gửi người sáng tạo', unavailable('Tạo brief')) +
      `<div class="workbench-cards">${data.content.map((item) => `<article class="card"><div class="studio-section-title"><h3>${e(item.title)}</h3>${chip(item.status)}</div><small>${e(item.platform)} / ${e(item.campaign_koc_id ? name(data, item.campaign_koc_id) : 'Chưa giao KOC')}</small><p class="brief-text">${e(item.brief || 'Chưa có brief.')}</p><div class="actions"><button class="btn o s" type="button" data-wb="copy" data-id="${e(item.id)}"><i data-lucide="copy"></i>Sao chép</button>${unavailable('Đánh dấu đã gửi')}</div></article>`).join('') || empty('Chưa có brief nội dung.')}</div>` +
      heading('Quy tắc thương hiệu') +
      table(
        ['Thương hiệu', 'Giọng điệu', 'Từ khóa cần tránh'],
        data.brands
          .filter((row) => row.id === data.campaign?.brand_id)
          .map((row) => [e(row.name), e(row.tone), e(row.avoid_keywords.join(', '))]),
      )
    );
  if (tab === 'compliance')
    return (
      heading('Kiểm tra tuân thủ', unavailable('Gửi kiểm tra')) +
      table(
        ['Nội dung', 'Trạng thái', 'Checklist', 'Vấn đề', 'Kiểm tra lúc'],
        data.content.map((item) => {
          const check = data.compliance.find((row) => row.content_item_id === item.id);
          const list = Array.isArray(check?.checklist) ? check.checklist : [];
          return [
            e(item.title),
            chip(check?.status || 'pending', 'd'),
            list.length
              ? list
                  .map(
                    (row) =>
                      `<p>${e(row.label)}: ${row.checked ? 'Đã kiểm tra' : 'Chưa kiểm tra'}</p>`,
                  )
                  .join('')
              : 'Chưa có checklist',
            `<pre>${e(jsonText(check?.issues || []))}</pre>`,
            date(check?.checked_at),
          ];
        }),
      )
    );
  if (tab === 'calendar') return calendarView(data, month);
  return (
    heading('Bài đăng', unavailable('Thêm bài đăng')) +
    `<div class="content-board">${[
      ['not_assigned', 'Chưa giao', 'a'],
      ['assigned', 'Đang làm', 'f'],
      ['needs_revision', 'Chỉnh sửa', 'b'],
      ['submitted', 'Chờ duyệt', 'd'],
      ['approved', 'Đã duyệt', 'c'],
      ['published', 'Đã đăng', 'e'],
    ]
      .map(
        ([state, title, tone]) =>
          `<section><h2><span class="chip tint-${tone}">${title}</span></h2>${
            data.content
              .filter((row) => row.status === state)
              .map(
                (row) =>
                  `<article class="card"><h3>${e(row.title)}</h3><small>${e(row.platform)} / ${date(row.publish_date)}</small><p>${e(row.campaign_koc_id ? name(data, row.campaign_koc_id) : 'Chưa giao KOC')}</p><details><summary>Brief & caption</summary><p class="brief-text">${e(row.brief)}</p><p class="brief-text">${e(row.caption)}</p>${safeLink(row.published_url, 'Bài đã đăng')}</details></article>`,
              )
              .join('') || '<p class="board-empty">Chưa có bài</p>'
          }</section>`,
      )
      .join('')}</div>`
  );
}

function calendarView(data, month) {
  const [year, index] = month.split('-').map(Number),
    first = new Date(Date.UTC(year, index - 1, 1));
  const offset = (first.getUTCDay() + 6) % 7,
    days = new Date(Date.UTC(year, index, 0)).getUTCDate();
  const cells = Array.from({ length: Math.ceil((offset + days) / 7) * 7 }, (_, i) => {
    const day = i - offset + 1;
    if (day < 1 || day > days) return '<div class="calendar-cell is-outside"></div>';
    const value = `${month}-${String(day).padStart(2, '0')}`;
    const items = data.content.filter((row) => row.publish_date === value);
    return `<div class="calendar-cell"><b>${day}</b>${items.map((row) => `<a href="${route('content', 'posts', data)}" title="${e(row.title)}"><span>${e(row.publish_time?.slice(0, 5) || '')}</span>${e(row.title)}</a>`).join('')}</div>`;
  });
  const conflicts = data.content.filter(
    (row) =>
      row.publish_date &&
      row.publish_time &&
      data.content.some(
        (other) =>
          other.id !== row.id &&
          other.publish_date === row.publish_date &&
          other.publish_time === row.publish_time &&
          other.platform === row.platform,
      ),
  );
  return (
    heading(
      'Lịch đăng nội dung',
      `<label class="calendar-month">Tháng<input class="inp" type="month" data-wb="month" value="${month}"></label>`,
    ) +
    (conflicts.length
      ? `<p class="wb h">${conflicts.length} nội dung trùng nền tảng và giờ đăng.</p>`
      : '') +
    `<div class="calendar-scroll" tabindex="0" role="region" aria-label="Lịch tháng"><div class="workbench-calendar"><div class="calendar-weekdays">${['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'].map((text) => `<b>${text}</b>`).join('')}</div><div class="calendar-days">${cells.join('')}</div></div></div>` +
    heading('Mốc triển khai') +
    table(
      ['Công việc', 'Hạn', 'Hoàn thành'],
      data.milestones.map((row) => [
        e(row.title),
        date(row.due_date),
        row.completed_at ? date(row.completed_at) : 'Chưa hoàn thành',
      ]),
    )
  );
}

export function reportRows(data) {
  // Records are append-only observations, not independent contributions to sum over time.
  const latest = new Map();
  for (const row of data.performance)
    if (!latest.has(row.campaign_koc_id)) latest.set(row.campaign_koc_id, row);
  return data.kocs.map((link) => ({
    link,
    result: latest.get(link.id),
    name: name(data, link.id),
  }));
}

export function resultsView(data, tab) {
  if (tab === 'memory')
    return (
      heading('Bộ nhớ doanh nghiệp') +
      `<div class="workbench-cards">${
        data.memory
          .map(
            (row) =>
              `<article class="card"><div class="studio-section-title"><h3>${e(row.industry)}</h3><span class="chip tint-${row.is_enabled ? 'c' : 'd'}">${row.is_enabled ? 'Đang bật' : 'Đang tắt'}</span></div>${fact(
                [
                  ['Chiến dịch đã tổng hợp', number(row.campaign_count)],
                  [
                    'ROAS trung bình',
                    row.avg_roas == null ? 'Chưa có' : `${number(row.avg_roas)}x`,
                  ],
                  ['Phí trung bình', money(row.avg_fee_million)],
                  ['Cập nhật', date(row.last_refreshed_at)],
                ],
              )}<details><summary>Kinh nghiệm nội dung</summary><pre>${e(jsonText(row.content_insights))}</pre></details></article>`,
          )
          .join('') || empty('Chưa có dữ liệu bộ nhớ doanh nghiệp.')
      }</div>`
    );
  const rows = reportRows(data),
    measured = rows.filter((row) => row.result),
    latest = data.actuals[0];
  const views = latest?.views,
    revenue = latest?.revenue_million,
    cost = latest?.cost_million;
  if (tab === 'performance')
    return (
      heading('Số liệu KOC', unavailable('Nhập số liệu')) +
      table(
        ['KOC', 'Lượt xem', 'Tương tác', 'Lượt nhấp', 'Doanh thu', 'Chất lượng', 'Nguồn / ghi chú'],
        rows.map((row) => [
          e(row.name),
          number(row.result?.views),
          number(row.result?.engagements),
          number(row.result?.clicks),
          money(row.result?.revenue_million),
          row.result?.quality_score == null ? 'Chưa đánh giá' : `${row.result.quality_score}/100`,
          e(row.result?.note || 'Chưa có số liệu'),
        ]),
      ) +
      heading('Lịch sử lần nhập') +
      table(
        ['KOC', 'Nhập lúc', 'Lượt xem', 'Doanh thu'],
        data.performance.map((row) => [
          e(name(data, row.campaign_koc_id)),
          date(row.created_at),
          number(row.views),
          money(row.revenue_million),
        ]),
      )
    );
  if (tab === 'reviews')
    return (
      heading('Đánh giá sau hợp tác') +
      `<div class="workbench-cards">${
        rows
          .map(
            (row) =>
              `<article class="card"><h3>${e(row.name)}</h3>${fact([
                ['Kết quả', row.result ? 'Đã có số liệu' : 'Chưa có số liệu'],
                [
                  'Điểm chất lượng đã lưu',
                  row.result?.quality_score == null
                    ? 'Chưa đánh giá'
                    : `${row.result.quality_score}/100`,
                ],
              ])}<p>${e(row.result?.note || 'Chưa có ghi chú đánh giá.')}</p>${unavailable('Lưu đánh giá hợp tác')}</article>`,
          )
          .join('') || empty('Chưa có KOC để đánh giá.')
      }</div>`
    );
  if (tab === 'reports')
    return (
      metrics([
        ['KOC có số liệu', `${measured.length}/${rows.length}`],
        ['Nguồn tổng hợp', latest?.source || 'Chưa có'],
        [
          'Kỳ đo',
          latest ? `${date(latest.measured_from)} - ${date(latest.measured_to)}` : 'Chưa có',
        ],
      ]) +
      heading('Xuất báo cáo') +
      `<div class="workbench-cards">${[
        ['performance', 'Số liệu KOC'],
        ['budget', 'Ngân sách & thanh toán'],
        ['content', 'Lịch nội dung'],
        ['approval', 'Hồ sơ phê duyệt'],
      ]
        .map(
          ([key, title]) =>
            `<article class="card"><h3>${title}</h3><div class="actions"><button class="btn o s" type="button" data-wb="csv" data-report="${key}" ${data.rules[0]?.report_export_enabled === false ? 'disabled' : ''}><i data-lucide="download"></i>CSV</button><button class="btn o s" type="button" data-wb="preview" data-report="${key}"><i data-lucide="eye"></i>Xem trước</button></div></article>`,
        )
        .join('')}</div><div id="report-preview"></div>`
    );
  const expected = data.campaign?.kpi || {};
  const metricsRows = [
    ['Lượt xem', expected.target_views ?? expected.views, views],
    ['Tương tác', expected.target_engagements ?? expected.engagements, latest?.engagements],
    ['Doanh thu (triệu)', data.campaign?.target_revenue_million, revenue],
  ];
  return (
    heading('Kết quả chiến dịch', unavailable('Nhập kết quả')) +
    metrics([
      ['Lượt xem thực tế', number(views)],
      ['Doanh thu thực tế', money(revenue)],
      ['Chi phí thực tế', money(cost)],
      ['ROAS', revenue != null && Number(cost) > 0 ? `${number(revenue / cost)}x` : 'Chưa tính'],
    ]) +
    table(
      ['Chỉ số', 'Mục tiêu kế hoạch', 'Thực tế', 'So với mục tiêu'],
      metricsRows.map(([title, target, actual]) => [
        title,
        number(target),
        number(actual),
        target != null && Number(target) > 0 && actual != null
          ? `${number(((actual - target) / target) * 100)}%`
          : 'Chưa tính',
      ]),
    ) +
    heading('Nguồn số liệu') +
    table(
      ['Nguồn', 'Kỳ đo', 'Ghi nhận lúc'],
      data.actuals.map((row) => [
        e(row.source || 'Chưa ghi nguồn'),
        `${date(row.measured_from)} - ${date(row.measured_to)}`,
        date(row.created_at),
      ]),
    ) +
    heading('Dự báo AI') +
    empty('Chưa có dự báo AI được xác thực cho chiến dịch này.')
  );
}

export function reportData(data, key) {
  if (key === 'performance')
    return [
      ['KOC', 'Lượt xem', 'Tương tác', 'Lượt nhấp', 'Doanh thu (triệu)', 'Ghi chú'],
      reportRows(data).map((row) => [
        row.name,
        row.result?.views ?? '',
        row.result?.engagements ?? '',
        row.result?.clicks ?? '',
        row.result?.revenue_million ?? '',
        row.result?.note ?? '',
      ]),
    ];
  if (key === 'budget')
    return [
      ['KOC', 'Đợt chi', 'Số tiền (triệu)', 'Hạn', 'Trạng thái'],
      data.payments.map((row) => [
        name(data, row.campaign_koc_id),
        row.label,
        row.amount_million,
        row.due_date,
        label(row.status),
      ]),
    ];
  if (key === 'content')
    return [
      ['Nội dung', 'KOC', 'Nền tảng', 'Ngày', 'Giờ', 'Trạng thái'],
      data.content.map((row) => [
        row.title,
        row.campaign_koc_id ? name(data, row.campaign_koc_id) : '',
        row.platform,
        row.publish_date,
        row.publish_time,
        label(row.status),
      ]),
    ];
  return [
    ['Hồ sơ', 'Trạng thái', 'Cấp', 'Gửi ngày'],
    data.approvals.map((row) => [
      row.packet_no,
      label(row.status),
      row.current_level === 'high_level' ? 'Doanh nghiệp' : 'Quản lý Marketing',
      row.submitted_at,
    ]),
  ];
}
