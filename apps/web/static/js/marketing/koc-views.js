import { escape as e } from '../ui.js';
import { comparisonData, viewsPerPost, reactionPanel, measuredPosts, quotePlanner } from './koc-evidence.js';
import {
  fact,
  money,
  number,
  date,
  table,
  empty,
  chip,
  heading,
  safeLink,
} from './components.js';
import {
  platforms,
  stages,
  groups,
  tierLabels,
  tier,
  https,
  audienceRows,
  contentPosts,
  shortlistHealth,
  relationshipStats,
  isDue,
} from './koc-model.js';
const profileTable = (...args) =>
  table(...args).replace('studio-table-scroll card', 'studio-table-scroll');
const metricLabels = {
  af: 'Khả năng khuếch đại (AF)',
  pp: 'Độ phù hợp chủ đề (PP)',
  ces: 'Chất lượng nội dung (CES)',
  pf: 'Hiệu quả ước tính (PF)',
};
export function metricPanel(m) {
  if (!m || m.state !== 'ready')
    return `<section class="koc-section koc-metrics"><h3>Chỉ số KOC</h3><p class="studio-muted">${e(m?.message || 'Chưa có dữ liệu chỉ số mới.')}</p></section>`;
  const sample = m.sample,
    scores = m.scores,
    policy = m.fit_policy,
    referenceFit = m.fit_reference;
  const value = (v, unit = '') =>
    v == null ? 'Chưa đủ dữ liệu' : number(v) + unit;
  const goal = {
    balanced: 'Cân bằng',
    awareness: 'Nhận biết',
    consideration: 'Cân nhắc',
    conversion: 'Chuyển đổi',
    retention: 'Duy trì',
  }[policy.goal];
  const bands = {
    under_10k: 'Dưới 10K',
    '10k_100k': '10K đến dưới 100K',
    '100k_500k': '100K đến dưới 500K',
    '500k_plus': 'Từ 500K',
  };
  const contributionKeys = Object.keys(metricLabels);
  const contributions = policy?.contributions || {};
  const hasContributions = scores.fit != null && contributionKeys.every((key) =>
    Number.isFinite(Number(contributions[key])),
  );
  const contributionPanel = hasContributions
    ? `<h4>Đóng góp so với trung bình nhóm</h4>${profileTable(
        ['Yếu tố', 'Điểm KOC', 'Trọng số', 'Đóng góp'],
        contributionKeys.map((key) => {
          const amount = Number(contributions[key]);
          return [
            metricLabels[key],
            number(scores[key]),
            number(policy.weights[key] * 100) + '%',
            `${amount >= 0 ? '+' : '−'}${number(Math.abs(amount))} điểm`,
          ];
        }),
      )}<p class="studio-muted">Đóng góp = trọng số × (điểm KOC − trung bình nhóm). Đây là phép tính giải thích, không phải chỉ số dự báo.</p>`
    : '<p class="studio-muted">Chưa có điểm tổng hợp. Hãy xem điều kiện còn thiếu bên dưới.</p>';
  const historyScope = m.history_fallback
    || m.window_days == null
    ? `Tối đa ${number(m.sample_limit || 20)} bài gần nhất trong lịch sử đã ghi nhận`
    : `Tối đa ${number(m.sample_limit || 20)} bài gần nhất trong ${number(m.window_days)} ngày`;
  const missingGuidance = `<details class="koc-metric-details"><summary>Vì sao một số chỉ số chưa có và cách bổ sung</summary><ul><li>Tỷ lệ tương tác công khai cần lượt xem, thích, bình luận và chia sẻ; công thức đầy đủ cần thêm lượt lưu. Mỗi bài cần đường dẫn, ngày đăng và ngày ghi nhận số liệu.</li><li>AF cần lượt xem, thích, bình luận, chia sẻ và số người theo dõi có nguồn tại thời điểm ghi nhận; nhóm so sánh hiện có ${number(m.cohort.af_reference_count)} hồ sơ đủ dữ liệu, cần ít nhất ${number(m.cohort.minimum_reference_count || 2)} hồ sơ.</li><li>PP cần mô tả chiến dịch, bài đăng có nguồn thuộc ngành được hỗ trợ và bình luận đã được phân tích cảm xúc.</li><li>CES cần mức tương tác so với nhóm, cảm xúc bình luận, nội dung bài để kiểm tra trùng lặp và số bài hoạt động.</li><li>PF cần mô hình dự báo tương tác trong bảy ngày đã được kiểm chứng và đủ bài có mốc thời gian; tỷ lệ tương tác trước đây không thay cho dự báo.</li><li>Điểm Fit chính thức chỉ tính khi cả AF, PP, CES và PF đều có điểm hợp lệ; thiếu một yếu tố thì để trống và giữ nguyên trọng số.</li></ul><p class="studio-muted">Có thể bổ sung bài đăng công khai kèm đường dẫn và ngày ghi nhận để tăng mẫu. Không thể suy ra nhân khẩu học, lượt lưu hay dự báo chỉ từ số người theo dõi hoặc tỷ lệ tương tác.</p></details>`;
  const referencePanel = referenceFit && referenceFit.state !== 'full_fit_available'
    ? `<details class="koc-metric-details"><summary>Mức phù hợp tham khảo · ${number(referenceFit.available_factor_count)}/${number(referenceFit.factor_count)} yếu tố</summary>${referenceFit.state === 'reference_only'
      ? `<p>Mức phù hợp tham khảo (Fit): <b>${number(referenceFit.score)}/100</b> · Phủ ${number(referenceFit.weight_coverage_percent)}% tổng trọng số ban đầu.</p><p>Đã tính lại trọng số trên các yếu tố hiện có: ${referenceFit.available_factors.map(key => `${e(metricLabels[key])} ${number(referenceFit.renormalized_weights[key] * 100)}%`).join(' · ')}.</p>`
      : `<p>Chưa hiện điểm tham khảo: cần ít nhất 3/4 yếu tố và độ phủ từ 60% trọng số ban đầu. Hiện có ${number(referenceFit.available_factor_count)}/4 yếu tố, độ phủ ${number(referenceFit.weight_coverage_percent)}%. Thiếu: ${referenceFit.missing_factors.map(key => e(metricLabels[key])).join(', ') || 'Không có'}.</p>`}<p class="studio-muted">Đây là điểm phụ để tham khảo trên cùng nhóm yếu tố có dữ liệu; không phải điểm Fit chính thức, không so sánh trực tiếp với hồ sơ đủ 4/4 và không dùng làm dự báo.</p></details>`
    : '';
  return `<section class="koc-section koc-metrics"><h3>Chỉ số KOC</h3>${fact([
    ['Tỷ lệ tương tác công khai trung vị (3 chỉ số)', value(sample.public_er_percent, '%')],
    ...(sample.er_percent == null ? [] : [['Tỷ lệ tương tác trung vị gồm lượt lưu', value(sample.er_percent, '%')]]),
    ...(sample.observed_activity?.median_views == null ? [] : [
      [`Lượt xem trung vị (${sample.observed_activity.view_sample_count} bài)`, number(sample.observed_activity.median_views)],
    ]),
    ...(m.cohort.public_er_peer_median == null ? [] : [
      [`Tỷ lệ tương tác công khai của ${m.cohort.public_er_peer_count} kênh cùng nhóm (trung vị)`, value(m.cohort.public_er_peer_median, '%')],
    ]),
    [
      'Chỉ số khuếch đại cơ sở (AF)',
      sample.af_raw == null
        ? 'Chưa đủ dữ liệu'
        : new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 4 }).format(
            sample.af_raw,
          ),
    ],
    ...Object.entries(metricLabels).filter(([key]) => scores[key] != null).map(([key, label]) => [
      label,
      value(scores[key]),
    ]),
    ...(scores.fit == null
      ? [['Chưa thể tính', [...contributionKeys.filter(key => scores[key] == null).map(key => metricLabels[key]), 'Mức phù hợp chiến dịch'].join(', ')]]
      : [['Mức phù hợp chiến dịch (Fit)', value(scores.fit)]]),
    ...(scores.fit == null && referenceFit?.state === 'reference_only'
      ? [[`Fit tham khảo (${number(referenceFit.available_factor_count)}/4)`, `${number(referenceFit.score)}/100`]]
      : []),
    [
      'Bài đủ dữ liệu tương tác công khai',
      `${number(sample.public_er_sample_count)} / ${number(sample.sample_count)}`,
    ],
    [
      'Bài đủ lượt xem, thích, bình luận, chia sẻ và lưu',
      `${number(sample.er_sample_count)} / ${number(sample.sample_count)}`,
    ],
    [
      'Bài có đủ dữ liệu AF',
      `${number(sample.af_sample_count)} / ${number(sample.sample_count)}`,
    ],
    ])}<p class="studio-muted">${e(m.cohort.industry || 'Chưa có ngành')} · ${e(bands[m.cohort.tier] || 'Chưa có nhóm quy mô')} · ${e(m.cohort.platform)} · ${number(m.cohort.af_reference_count)} hồ sơ có đủ dữ liệu để so sánh AF</p><p class="studio-muted">${historyScope} · Cập nhật ${date(m.as_of)}</p>${m.history_fallback ? '<p class="wb tint-d">Chưa đủ 10 bài có số liệu tương tác hợp lệ trong 90 ngày gần đây; đang dùng bài cũ hơn có nguồn. Đây là mô tả lịch sử, không phải dự báo.</p>' : sample.low_history ? '<p class="wb tint-d">Có dưới 10 bài đủ số liệu tương tác; kết quả có thể dao động và không thay thế dự báo.</p>' : ''}${missingGuidance}${referencePanel}<details><summary>Trọng số phù hợp chiến dịch: ${e(goal)}</summary><p>Fit = w<sub>AF</sub> × AF + w<sub>PP</sub> × PP + w<sub>CES</sub> × CES + w<sub>PF</sub> × PF</p>${profileTable(
    ['Yếu tố', 'Trọng số'],
    Object.entries(metricLabels).map(([key, label]) => [
      label,
      number(policy.weights[key] * 100) + '%',
    ]),
  )}<p class="studio-muted">Trọng số khởi tạo, chưa hiệu chỉnh.${policy.goal_fallback ? ' Mục tiêu hiện tại chưa có bộ trọng số riêng; dùng Cân bằng.' : ''}</p>${contributionPanel}<p class="studio-muted">${e(m.formula_version)}</p></details>${m.budget.fee_share_percent == null ? '' : `<p>Tỷ trọng phí: <b>${number(m.budget.fee_share_percent)}%</b> ngân sách chiến dịch.${m.budget.exclude_from_default_recommendation ? ' Vượt ngưỡng 40% của danh sách đề xuất mặc định.' : m.budget.warning ? ' Vượt ngưỡng cảnh báo 25%.' : ''}</p>`}</section>`;
}
export const icon = (name) => `<i data-lucide="${name}"></i>`;
export const button = (action, title, id = '', symbol = '', extra = '') =>
  `<button type="button" class="btn o s" data-koc="${action}" data-id="${e(id)}" ${extra}>${symbol ? icon(symbol) : ''}${e(title)}</button>`;
export const tool = (action, title, id, symbol, extra = '') =>
  `<button type="button" class="studio-icon" data-koc="${action}" data-id="${e(id)}" title="${e(title)}" aria-label="${e(title)}" ${extra}>${icon(symbol)}</button>`;
const title = (key) =>
  ({
    female: 'Nữ',
    male: 'Nam',
    other: 'Khác',
    real: 'Được nguồn phân loại thật',
    suspicious: 'Cần kiểm chứng',
    inactive: 'Ít hoạt động',
  })[key] || key;
export const avatar = (k) =>
  https(k.metadata?.avatar_url)
    ? `<img class="koc-photo" src="${e(https(k.metadata.avatar_url))}" alt="${e(k.display_name)}" loading="lazy" referrerpolicy="no-referrer">`
    : `<span class="koc-photo koc-initial" aria-hidden="true">${e(k.display_name?.slice(0, 1) || 'K')}</span>`;
export const bars = (rows, denom = null) =>
  rows.length
    ? `<div class="koc-bars">${rows.map(([label, value, count]) => `<div><span>${e(title(label))}</span><meter min="0" max="${Math.max(1, denom ?? 100, value)}" value="${value}" aria-label="${e(label)}"></meter><b>${number(value)}${denom === null ? '%' : ''}${count !== undefined ? ` <small>(${count} hồ sơ)</small>` : ''}</b></div>`).join('')}</div>`
    : empty('Chưa có dữ liệu.');
export function filters(q, facets = {}) {
  const checks = (key, items) =>
    items
      .map(
        ([value, label]) =>
          `<label class="koc-filter-check"><input type="checkbox" name="${key}" value="${e(value)}" ${q[key].includes(value) ? 'checked' : ''}>${e(label)}</label>`,
      )
      .join('');
  const opts = (arr, current) =>
    '<option value="">Tất cả</option>' +
    arr
      .map((v) => `<option ${v === current ? 'selected' : ''}>${e(v)}</option>`)
      .join('');
  return `<form id="koc-search-form"><div class="koc-search-line"><label>Tên, tài khoản hoặc thẻ<input class="inp" name="search" maxlength="100" value="${e(q.search)}"></label><button class="btn" type="submit">${icon('search')}Tìm KOC</button>${tool('reset', 'Xóa bộ lọc', '', 'filter-x')}${tool('save-search', 'Lưu bộ lọc', '', 'bookmark-plus')}</div><details class="koc-filter-details" open><summary>Bộ lọc chi tiết</summary><div class="koc-filter-grid"><fieldset><legend>Nền tảng</legend>${checks(
    'platforms',
    platforms.map((v) => [v, v]),
  )}</fieldset><fieldset><legend>Tầm cỡ</legend>${checks('tiers', Object.entries(tierLabels))}</fieldset><fieldset class="koc-filter-industries"><legend>Ngành hàng</legend>${
    checks(
      'categories',
      (facets.categories || []).map((v) => [v, v]),
    ) || '<span class="studio-muted">Chưa có ngành hàng trong kho.</span>'
  }</fieldset><div><label>Khu vực<input class="inp" name="region" maxlength="100" value="${e(q.region)}"></label><label>Giọng điệu<select class="inp" name="tone">${opts(facets.tones || [], q.tone)}</select></label></div><div><label>Phí tối đa (triệu)<input class="inp" type="number" min="0" max="100000000" step="0.01" name="max_fee" value="${q.max_fee ?? ''}"></label><label>Tương tác tối thiểu (%)<input class="inp" type="number" min="0" max="100" step="0.1" name="min_er" value="${q.min_er}"></label></div><div><label>Khán giả chính<select class="inp" name="audience_gender">${[
    ['', 'Tất cả'],
    ['female', 'Nữ từ 70%'],
    ['male', 'Nam từ 60%'],
  ]
    .map(
      ([v, l]) =>
        `<option value="${v}" ${q.audience_gender === v ? 'selected' : ''}>${l}</option>`,
    )
    .join(
      '',
    )}</select></label><label>Nhóm tuổi từ 35%<select class="inp" name="audience_age">${opts(['13-17', '18-24', '25-34', '35+'], q.audience_age)}</select></label></div><label class="koc-filter-check"><input type="checkbox" name="cooperated" ${q.cooperated ? 'checked' : ''}>Đã có hợp tác với doanh nghiệp</label><label class="koc-filter-check"><input type="checkbox" name="no_open_risks" ${q.no_open_risks ? 'checked' : ''}>Không có cảnh báo nghiệp vụ đang mở</label></div></details></form>`;
}
export function card(k, ctx) {
  const pref = ctx.hub.preferences.find((p) => p.koc_id === k.id) || {},
    link = ctx.manual?.kocs.find((x) => x.koc_id === k.id);
  return `<article class="card directory-koc koc-result"><div class="koc-result-top"><label class="koc-selection"><input type="checkbox" data-koc-select="${k.id}" ${ctx.selected.has(k.id) ? 'checked' : ''} aria-label="Chọn ${e(k.display_name)}">Chọn</label><div>${tool('watch', pref.watching ? 'Bỏ theo dõi' : 'Theo dõi', k.id, 'heart', `aria-pressed="${!!pref.watching}"`)}${tool('hide', pref.hidden ? 'Khôi phục' : 'Ẩn KOC', k.id, pref.hidden ? 'eye' : 'eye-off')}</div></div>${avatar(k)}<div class="koc-result-name"><h3>${e(k.display_name)}</h3><small>${e(k.handle || k.platform)}</small></div><div class="koc-tags"><span class="chip tint-f">${e(k.platform)}</span>${(k.categories || []).map((v) => `<span class="chip tint-a">${e(v)}</span>`).join('')}<span class="chip tint-d">${e(tierLabels[tier(k)] || 'Chưa phân nhóm')}</span></div><dl class="koc-mini-stats"><div><dt>Người theo dõi</dt><dd>${number(k.follower_count)}</dd></div><div><dt>Tương tác/bài</dt><dd>${k.engagement_rate == null ? 'Chưa có' : number(k.engagement_rate) + '%'}</dd></div>${k.avg_fee_million == null && viewsPerPost(k) != null ? `<div><dt>Lượt xem/bài</dt><dd>${number(Math.round(viewsPerPost(k)))}</dd></div>` : `<div><dt>Phí tham khảo</dt><dd>${money(k.avg_fee_million)}</dd></div>`}</dl><p class="koc-result-region">${e(k.region || (k.avg_fee_million == null ? 'Cần hỏi báo giá' : ''))}${k.metadata?.tone ? ' · ' + e(k.metadata.tone) : ''}</p>${link ? `<p>${chip(link.group_type)}</p>` : ''}${k.open_risks ? `<p class="chip tint-e">${number(k.open_risks)} cảnh báo đang mở</p>` : ''}<div class="campaign-row-actions">${button('profile', 'Hồ sơ', k.id, 'user-round')}${tool('compare', ctx.compared.has(k.id) ? 'Bỏ so sánh' : 'So sánh', k.id, 'scale', `aria-pressed="${ctx.compared.has(k.id)}"`)}${ctx.canShortlist ? button('add', 'Thêm vào danh sách chọn', k.id, 'user-plus') : ''}${button('crm', 'Quan hệ', k.id, 'contact')}${tool('note', 'Ghi chú cá nhân', k.id, 'notebook-pen')}</div></article>`;
}
export function comparison(rows, recommended) {
  if (!rows.length) return '';
  const { facts, radar } = comparisonData(rows, recommended);
  return (
    heading(
      `So sánh ${rows.length}/3 KOC`,
      tool('compare-clear', 'Xóa so sánh', '', 'x'),
    ) +
    radar +
    quotePlanner(rows) +
    table(
      ['Tiêu chí', ...rows.map((k) => k.display_name)],
      [
        [
          'Hồ sơ',
          ...rows.map(
            (k) =>
              button('profile', 'Mở hồ sơ', k.id, 'user-round') +
              tool('compare', 'Bỏ khỏi so sánh', k.id, 'x'),
          ),
        ],
        ['Nền tảng', ...rows.map((k) => e(k.platform))],
        ['Tầm cỡ', ...rows.map((k) => e(tierLabels[tier(k)] || 'Chưa có'))],
        ...facts,
        ['Phí tham khảo', ...rows.map((k) => k.avg_fee_million == null ? 'Cần hỏi báo giá' : money(k.avg_fee_million))],
        ...(rows.some(k => k.region) ? [['Khu vực', ...rows.map(k => e(k.region || '—'))]] : []),
        ['Ngành', ...rows.map((k) => e((k.categories || []).join(', ')))],
        ...(rows.some(k => k.metadata?.tone) ? [['Giọng điệu', ...rows.map(k => e(k.metadata?.tone || '—'))]] : []),
        ...(rows.some(k => audienceRows(k.audience, 'gender').some(([key]) => key === 'female')) ? [[
          'Khán giả nữ',
          ...rows.map((k) => {
            const v = audienceRows(k.audience, 'gender').find(
              ([key]) => key === 'female',
            );
            return v ? number(v[1]) + '%' : 'Chưa có';
          }),
        ]] : []),
      ],
    )
  );
}
export {priceEngagementMap as scatter} from './koc-chart.js';
export function shortlist(ctx) {
  if (!ctx.manual) return empty('Chọn một chiến dịch để mở danh sách KOC đã chọn.');
  const d = ctx.manual,
    h = shortlistHealth(d, ctx.profiles);
  const item = (k) => {
    const p = ctx.profiles.get(k.koc_id) || {
      id: k.koc_id,
      display_name: k.display_name,
      platform: k.platform,
    };
    return `<article class="card koc-short-item" draggable="${ctx.canShortlist}" data-shortlist-id="${k.id}" data-koc-id="${k.koc_id}"><div class="koc-short-name">${avatar(p)}<div><h3>${e(p.display_name)}</h3><small>${e(p.platform || '')} · ${e(tierLabels[tier(p)] || 'Chưa phân nhóm')}</small></div></div>${fact(
      [
        ['Phí chốt', money(k.final_fee_million)],
        ['Phí tham khảo', money(p.avg_fee_million)],
        [
          'Hợp đồng',
          {
            draft: 'Bản nháp',
            sent: 'Đã gửi',
            signed: 'Đã ký',
            cancelled: 'Đã hủy',
          }[k.contract_status] || k.contract_status,
        ],
      ],
    )}<p>${e(k.notes || 'Chưa có ghi chú')}</p><div class="campaign-row-actions">${button('profile', 'Hồ sơ', k.koc_id, 'user-round')}${ctx.canShortlist ? button('move', 'Đổi nhóm', k.id, 'arrow-right-left') + button('remove', 'Gỡ', k.id, 'user-minus') : ''}</div></article>`;
  };
  return `${heading('Tình trạng danh sách chọn', ctx.canShortlist ? button('contact-main', 'Chuyển nhóm chính sang tiếp cận', '', 'contact') + button('swap', 'Thay bằng dự phòng', '', 'replace', !h.main.length || !h.backup.length ? 'disabled' : '') : '')}<div class="koc-checks">${h.checks.map(([ok, text]) => `<div class="${ok ? 'is-ok' : ''}">${icon(ok ? 'circle-check' : 'circle-alert')}<span>${e(text)}</span></div>`).join('')}</div><div class="koc-short-summary"><section><h3>Cơ cấu nhóm chính</h3>${bars(h.tiers, h.main.length)}${bars(h.platforms, h.main.length)}</section><section><h3>Ngân sách KOC</h3>${fact(
    [
      ['Phần KOC khả dụng', money(h.cap)],
      ['Phí theo dữ liệu hiện có', money(h.cost)],
      ['Hồ sơ chưa có phí', number(h.unknownFees)],
      ['Cam kết thực tế', money(d.finance?.commitment_million)],
    ],
  )}</section><section><h3>Khán giả trung bình</h3>${h.audience.map(([key, rows]) => `<h4>${key === 'gender' ? 'Giới tính' : 'Độ tuổi'}</h4>${bars(rows)}`).join('')}<small class="studio-muted">Trung bình các hồ sơ có dữ liệu, không loại trùng khán giả.</small></section></div><div class="koc-shortlist-board">${groups
    .map(
      ([key, label]) =>
        `<section data-koc-drop="${key}" aria-label="${label}"><h3>${label} <span>${d.kocs.filter((k) => k.group_type === key).length}</span></h3>${
          d.kocs
            .filter((k) => k.group_type === key)
            .map(item)
            .join('') || '<p class="studio-muted">Chưa có KOC trong nhóm.</p>'
        }</section>`,
    )
    .join(
      '',
    )}</div><a class="btn o" href="#/kocs/discover?campaign=${d.campaign.id}">${icon('user-plus')}Khám phá KOC</a>`;
}
export function relationships(ctx) {
  const q = ctx.crmFilters || {},
    all = ctx.hub.relationships,
    stats = relationshipStats(all, ctx.hub.today),
    members = ctx.hub.members;
  const rows = all.filter(
    (r) =>
      (!q.search ||
        (r.display_name || '')
          .toLowerCase()
          .includes(q.search.toLowerCase())) &&
      (!q.owner || r.owner_id === q.owner) &&
      (!q.due || isDue(r, ctx.hub.today)),
  );
  const controls = `<div class="koc-crm-toolbar"><div class="tabs">${[
    ['board', 'Bảng giai đoạn'],
    ['table', 'Danh sách'],
    ['funnel', 'Phễu'],
  ]
    .map(([v, l]) =>
      button('crm-view', l, v, '', `aria-pressed="${ctx.crmView === v}"`),
    )
    .join(
      '',
    )}</div><label>Tìm KOC<input class="inp" data-crm-filter="search" value="${e(q.search || '')}"></label><label>Người phụ trách<select class="inp" data-crm-filter="owner"><option value="">Tất cả</option>${members
    .filter((m) => m.role === 'marketing')
    .map(
      (m) =>
        `<option value="${m.id}" ${q.owner === m.id ? 'selected' : ''}>${e(m.full_name)}</option>`,
    )
    .join(
      '',
    )}</select></label><label class="koc-filter-check"><input type="checkbox" data-crm-filter="due" ${q.due ? 'checked' : ''}>Đến hạn liên hệ</label></div>`;
  const summary = `<dl class="koc-summary"><div><dt>KOC trong quan hệ</dt><dd>${stats.total}</dd></div><div><dt>Đến hạn liên hệ</dt><dd>${stats.due}</dd></div><div><dt>Quan hệ từ 4/5</dt><dd>${stats.warm}</dd></div><div><dt>Từ giai đoạn hợp tác</dt><dd>${stats.cooperating}</dd></div></dl>`;
  const actions = (r) =>
    button('profile', 'Hồ sơ', r.koc_id, 'user-round') +
    button('crm', 'Cập nhật', r.koc_id, 'pencil') +
    button('contact', 'Liên hệ', r.koc_id, 'message-circle');
  let body;
  if (ctx.crmView === 'table')
    body = table(
      [
        'KOC',
        'Giai đoạn',
        'Sức khỏe',
        'Phụ trách',
        'Gần nhất',
        'Hẹn lại',
        'Ghi chú',
        '',
      ],
      rows.map((r) => [
        e(r.display_name),
        e(stages.find(([k]) => k === r.stage)?.[1] || r.stage),
        r.health == null ? 'Chưa đánh giá' : `${r.health}/5`,
        e(members.find((m) => m.id === r.owner_id)?.full_name || 'Chưa giao'),
        date(r.last_contact_at),
        date(r.next_contact_at),
        e(r.notes || ''),
        actions(r),
      ]),
    );
  else if (ctx.crmView === 'funnel')
    body = `<section><h3>Đã tới hoặc vượt giai đoạn hiện tại</h3>${bars(relationshipStats(rows, ctx.hub.today).funnel, Math.max(rows.length, 1))}</section>`;
  else
    body = `<div class="koc-crm-board">${stages
      .map(
        ([key, label], index) =>
          `<section data-crm-drop="${key}"><h3>${label} <span>${rows.filter((r) => r.stage === key).length}</span></h3>${
            rows
              .filter((r) => r.stage === key)
              .map(
                (r) =>
                  `<article class="card koc-crm-item" draggable="true" data-relationship-id="${r.id}" data-koc-id="${r.koc_id}"><h4>${e(r.display_name)}</h4><p>${e(members.find((m) => m.id === r.owner_id)?.full_name || 'Chưa giao phụ trách')}</p><p>${r.health == null ? 'Chưa đánh giá sức khỏe' : `Sức khỏe ${r.health}/5`}</p><p class="${isDue(r, ctx.hub.today) ? 'koc-due' : ''}">Hẹn ${date(r.next_contact_at)}</p><div class="campaign-row-actions">${index > 0 ? tool('crm-prev', 'Lùi giai đoạn', r.koc_id, 'chevron-left') : ''}${button('crm', 'Chi tiết', r.koc_id, 'contact')}${index < stages.length - 1 ? tool('crm-next', 'Tiến giai đoạn', r.koc_id, 'chevron-right') : ''}${tool('contact', 'Ghi nhận liên hệ', r.koc_id, 'message-circle')}</div></article>`,
              )
              .join('') || '<p class="studio-muted">Chưa có KOC.</p>'
          }</section>`,
      )
      .join('')}</div>`;
  return (
    heading(
      'Quan hệ KOC',
      `<a class="btn o s" href="#/kocs/discover">${icon('user-plus')}Chọn KOC</a>`,
    ) +
    summary +
    controls +
    body
  );
}
export function sourceOverview(profile){
  const m=profile.metadata?.source_metrics;if(!m)return '';
  const samples=Number(m.sample_count)||0;
  const counter=(key)=>m[key]==null?'Chưa có':`${number(m[key])}${m[`${key}_known_posts`]<samples?' · '+number(m[`${key}_known_posts`])+'/'+samples+' bài có số liệu':''}`;
  const historyCount=m.history_fallback?m.observed_posts_history:m.observed_posts_90d;
  return `<section class="card koc-source-overview"><h3>Số liệu bài viết đã ghi nhận</h3>${fact([
    [m.history_fallback?'Bài mẫu trong lịch sử':'Bài mẫu trong 90 ngày',`${number(samples)} / ${number(historyCount)} bài đã quan sát`],
    ['Tổng lượt xem của mẫu',counter('views')],['Tổng lượt thích của mẫu',counter('likes')],
    ['Tổng bình luận của mẫu',counter('comments')],['Tổng chia sẻ của mẫu',counter('shares')],
    ['Tổng lượt lưu của mẫu',counter('saves')],
    ['Tỷ lệ tương tác công khai (3 chỉ số)',profile.engagement_rate==null?'Chưa đủ dữ liệu':number(profile.engagement_rate)+'%'],
    ['Bài đủ Tỷ lệ tương tác công khai',number(m.er_sample_count)],['Lần đo mới nhất',date(m.latest_observed_at)],
  ])}<p class="studio-muted">Tỷ lệ tương tác công khai là trung vị (thích + bình luận + chia sẻ)/lượt xem, tính từ tối đa 20 bài có số liệu và nguồn.</p>${m.history_fallback?'<p class="wb tint-d">Không đủ 10 bài hợp lệ trong 90 ngày; dùng các bài mới nhất đã ghi nhận trong lịch sử. Hãy xem ngày đăng và ngày đo trước khi so sánh.</p>':''}${Number(m.er_sample_count)<10?'<p class="wb tint-d">Mẫu còn ít; chỉ số có thể dao động.</p>':''}</section>`;
}
function profileObservationHistory(data) {
  const observations = Array.isArray(data.profile_observations)
    ? data.profile_observations
    : [];
  const rows = observations.map((observation) => [
    date(observation.observed_at),
    observation.follower_count == null
      ? 'Chưa ghi nhận'
      : number(observation.follower_count),
    safeLink(observation.source_url, 'Mở nguồn'),
  ]);
  return `<details class="koc-metric-details"><summary>Lịch sử người theo dõi (${number(observations.length)} lần đo)</summary><p class="studio-muted">Số liệu hồ sơ theo thời điểm quan sát; dùng để tham khảo và xem xu hướng người theo dõi.</p>${profileTable(
    ['Thời điểm', 'Người theo dõi', 'Nguồn'],
    rows,
    'Chưa có lần đo hồ sơ được lưu trên Supabase.',
  )}</details>`;
}
export function profileContent(data, tab, ctx) {
  const k = data.profile;
  if (tab === 'audience') {
    const dimensions = [
      ['gender', 'Giới tính'],
      ['age', 'Độ tuổi'],
      ['regions', 'Khu vực'],
      ['interests', 'Sở thích'],
      ['follower_quality', 'Phân loại người theo dõi từ nguồn'],
      ['activity', 'Giờ hoạt động'],
    ];
    const available = dimensions.filter(([key]) => audienceRows(k.audience, key).length);
    const activity = data.metrics?.sample?.observed_activity;
    const response = reactionPanel(activity, bars);
    const audience = available.length
      ? `<div class="koc-profile-grid">${available.map(([key, label]) =>
          `<section><h3>${label}</h3>${bars(audienceRows(k.audience, key))}</section>`).join('')}</div>`
      : '<p class="studio-muted">Chưa có phân bố khán giả. Cần báo cáo từ chủ kênh hoặc nguồn được phép sử dụng, kèm kỳ đo. Tương tác công khai không cho biết tuổi, giới tính hay nơi ở của người xem.</p>';
    return audience + (response ? `<h3>Phản hồi trên ${activity.posts.length} bài ${data.metrics.history_fallback ? 'trong lịch sử' : 'trong 90 ngày'}</h3>${response}` : '');
  }
  if (tab === 'content') {
    const posts = contentPosts(k.content_stats);
    const measured = measuredPosts(data.metrics?.sample?.observed_activity);
    return (
      (measured ? heading('Bài đã đo và nguồn gốc') + measured : '') +
      (posts.length || !measured ? heading('Nội dung từ hồ sơ') : '') +
      (posts.length
        ? `<div class="koc-post-grid">${posts
            .map(
              (p) =>
                `<article>${https(p.thumbnail_url) ? `<img src="${e(https(p.thumbnail_url))}" alt="${e(p.title || 'Nội dung KOC')}" loading="lazy" referrerpolicy="no-referrer">` : ''}<h3>${e(p.title || 'Nội dung chưa có tiêu đề')}</h3>${safeLink(p.url, 'Mở nội dung gốc')}<p>${date(p.published_at)}</p>${fact(
                  [
                    ['Lượt xem', number(p.views)],
                    ['Tương tác', number(p.engagements)],
                  ],
                )}</article>`,
            )
            .join('')}</div>`
        : measured ? '' : empty('Chưa có nội dung từ nguồn.')) +
      heading('Kết quả hợp tác có nguồn') +
      profileTable(
        ['Kỳ đo', 'Lượt xem', 'Tương tác', 'Doanh thu', 'Nguồn'],
        data.performance.map((r) => [
          `${date(r.measured_from)} - ${date(r.measured_to)}`,
          number(r.views),
          number(r.engagements),
          money(r.revenue_million),
          e(r.source),
        ]),
      )
    );
  }
  if (tab === 'risks')
    return (
      heading('Cảnh báo nghiệp vụ trong doanh nghiệp') +
      (data.risks.length
        ? data.risks
            .map(
              (r) =>
                `<section class="koc-risk"><h3>${e(r.title)}</h3>${chip(r.level)}${chip(r.status)}<p>${e(r.description || '')}</p><details><summary>Bằng chứng nguồn</summary><pre>${e(JSON.stringify(r.evidence, null, 2))}</pre></details></section>`,
            )
            .join('')
        : empty('Chưa có cảnh báo nghiệp vụ được ghi nhận.')) +
      `<details><summary>Thông tin rủi ro từ hồ sơ nguồn</summary><pre>${e(JSON.stringify(k.risk_summary, null, 2))}</pre></details>`
    );
  if (tab === 'history')
    return (
      heading('Lịch sử hợp tác trong doanh nghiệp') +
      profileTable(
        ['Chiến dịch', 'Nhóm', 'Phí chốt', 'Hợp đồng'],
        data.history.map((r) => [
          `<a href="#/campaign/dashboard?campaign=${r.campaign_id}">${e(r.campaign_name)}</a>`,
          chip(r.group_type),
          money(r.final_fee_million),
          chip(r.contract_status),
        ]),
      ) +
      heading(`Lịch sử quan hệ (${data.events_total})`) +
      (data.events
        .map(
          (v) =>
            `<article class="koc-history-event"><time>${date(v.occurred_at)}</time><b>${e(v.actor_name || 'Thành viên')}</b><p>${e(v.note)}</p></article>`,
        )
        .join('') || empty('Chưa có lịch sử liên hệ.'))
    );
  const collection = data.collection;
  const evidence = collection?.report
    ? `<section class="koc-section"><h3>Nguồn thu thập sâu đã duyệt</h3>${fact([
        [
          'Bài lịch sử 12 tháng',
          number(collection.report.counts.history_posts),
        ],
        ['Bài trong 90 ngày', number(collection.report.counts.recent_posts)],
        ['Bình luận mẫu', number(collection.report.counts.comments)],
        ['Thu thập', date(collection.report.as_of)],
      ])}<p class="wb tint-d">Nguồn thu thập chưa bao phủ toàn bộ lịch sử; hãy đối chiếu ngày đo và các chỉ số còn thiếu trước khi ra quyết định.</p>${profileTable(
        ['Chỉ số', 'Điều kiện còn thiếu'],
        collection.report.metrics
          .filter((m) => m.state !== 'ready')
          .map((m) => [e(m.title), e(m.reason)]),
      )}</section>`
    : '';
  return `${sourceOverview(k)}${profileObservationHistory(data)}<details class="koc-metric-details"><summary>Chi tiết các chỉ số phù hợp và dữ liệu còn thiếu</summary>${metricPanel(data.metrics)}</details>${evidence}<div class="koc-profile-grid"><section><h3>Thông tin KOC</h3>${fact(
    [
      ['Nền tảng', k.platform],
      ['Tài khoản', k.handle],
      ['Ngành', (k.categories || []).join(', ')],
      ['Khu vực', k.region],
      ['Theo dõi', number(k.follower_count)],
      [
        'Tỷ lệ tương tác từ hồ sơ nguồn',
        k.engagement_rate == null ? 'Chưa có' : number(k.engagement_rate) + '%',
      ],
      ['Phí tham khảo', k.avg_fee_million == null ? 'Cần hỏi báo giá' : money(k.avg_fee_million)],
      ['Giọng điệu', k.metadata?.tone || 'Chưa có'],
      ['Bio', k.metadata?.bio || 'Chưa có'],
    ],
  )}${safeLink(k.profile_url, 'Kênh gốc')}</section><section><h3>Quan hệ với doanh nghiệp</h3>${fact(
    [
      [
        'Giai đoạn',
        stages.find(([s]) => s === data.relationship?.stage)?.[1] ||
          'Chưa có quan hệ',
      ],
      [
        'Sức khỏe',
        data.relationship?.health == null
          ? 'Chưa đánh giá'
          : data.relationship.health + '/5',
      ],
      ['Liên hệ gần nhất', date(data.relationship?.last_contact_at)],
      ['Hẹn tiếp', date(data.relationship?.next_contact_at)],
    ],
  )}<p>${e(data.relationship?.notes || 'Chưa có ghi chú quan hệ.')}</p>${button('crm', 'Cập nhật quan hệ', k.id, 'contact')}${data.relationship ? button('contact', 'Ghi nhận liên hệ', k.id, 'message-circle') : ''}<h3 class="mar">Ghi chú cá nhân</h3><p>${e(data.preference?.notes || 'Chưa có ghi chú.')}</p>${button('note', 'Sửa ghi chú', k.id, 'notebook-pen')}</section></div><details><summary>Nguồn và thời điểm dữ liệu</summary>${fact(
    [
      ['Cập nhật hồ sơ', date(k.updated_at)],
      ['Nguồn', k.metadata?.source || 'Chưa ghi nguồn'],
      ['Thu thập', date(k.metadata?.observed_at)],
      ['Followers được đo', date(k.metadata?.followers_observed_at)],
      ['Đo từ', date(k.metadata?.measured_from)],
      ['Đo đến', date(k.metadata?.measured_to)],
    ],
  )}${safeLink(k.metadata?.source_url, 'Mở nguồn')}</details>`;
}
