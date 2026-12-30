import { escape as e } from '../ui.js';
import { number, date, table, safeLink } from './components.js';
import { numeric } from './koc-model.js';
import { readNumericInput } from '../number-inputs.js';

const sample = k => k.metadata?.source_metrics ?? k.source_metrics ?? {};
export const recent = k => sample(k).history_fallback === false && sample(k).er_sample_count >= 10;
export function viewsPerPost(k) {
  const m = sample(k);
  return m.views != null && m.views_known_posts > 0 ? m.views / m.views_known_posts : null;
}

function rate(k, key) {
  const m = sample(k);
  return m.views > 0 && m[key] != null && m.views_known_posts === m.sample_count &&
    m[key + '_known_posts'] === m.sample_count ? 1000 * m[key] / m.views : null;
}

export function measuredPosts(activity) {
  if (!activity?.posts?.length) return '';
  return table(['Bài đăng', 'Ngày đo', 'Xem', 'Thích', 'Bình luận', 'Chia sẻ', 'Lưu'],
    activity.posts.map(p => [
      safeLink(p.source_url, date(p.published_at)) || date(p.published_at), date(p.observed_at),
      ...[p.views, p.likes, p.comments, p.shares, p.saves].map(number),
    ]));
}

export function reactionPanel(activity, bars) {
  if (!activity?.posts?.length) return '';
  const labels = { likes: 'Thích', comments: 'Bình luận', shares: 'Chia sẻ', saves: 'Lưu' };
  const rows = Object.entries(activity.per_thousand_views)
    .map(([k, v]) => [labels[k], v.value, v.sample_count]);
  const hours = activity.published_by_6h_vn.map((n, i) => [`${i * 6}–${(i + 1) * 6} giờ`, n]);
  return `<div class="koc-profile-grid">${rows.length ? `<section><h3>Phản hồi trên 1.000 lượt xem</h3>
    ${bars(rows.map(([key, value, count]) => [key + (count < activity.posts.length ? ' (' + count + ' bài)' : ''), value]), Math.max(...rows.map(r => r[1])))}
    <p class="studio-muted">Tổng từng loại tương tác chia cho tổng lượt xem của các bài có đủ hai số đo, nhân 1.000.</p></section>` : ''}
    <section><h3>Khung giờ đăng bài</h3>${bars(hours, activity.posts.length)}
    <p class="studio-muted">Số bài KOC đăng theo giờ Việt Nam trong mẫu ${activity.posts.length} bài. Giờ hoạt động của người xem cần dữ liệu riêng.</p></section></div>`;
}

export function comparisonData(rows, recommended) {
  const matches = new Map((recommended || []).map(k => [k.id, k.similarity]));
  const axes = [
    ['Theo dõi', 'Người theo dõi', k => k.follower_count],
    ['Xem/bài', 'Lượt xem trung bình mỗi bài', viewsPerPost],
    ['ER', 'ER công khai (%)', k => k.engagement_rate],
    ['Bình luận', 'Bình luận / 1.000 lượt xem', k => rate(k, 'comments')],
    ['Chia sẻ', 'Chia sẻ / 1.000 lượt xem', k => rate(k, 'shares')],
    ['Lưu', 'Lưu / 1.000 lượt xem', k => rate(k, 'saves')],
    ['Khớp brief', 'Tương đồng với brief gần nhất (0–1)', k => matches.get(k.id)],
  ].map(([title, label, get]) => ({ title, label, values: rows.map(k => numeric(get(k))) }));
  const common = axes.filter(a => a.values.every(v => v != null && v >= 0) && Math.max(...a.values) > 0);
  const facts = axes.filter(a => a.values.some(v => v != null))
    .map(a => [a.label, ...a.values.map(v => v == null ? '—' : number(v))]);
  facts.push(['Số bài dùng tính ER', ...rows.map(k => {
    const m = sample(k);
    return m.er_sample_count == null ? '—' : `${number(m.er_sample_count)} · ${m.history_fallback ? 'lịch sử' : '90 ngày'}`;
  })]);
  if (rows.length < 2 || common.length < 3) return { facts, radar: '' };
  const point = (i, radius) => {
    const angle = i * 2 * Math.PI / common.length;
    return [220 + radius * Math.sin(angle), 149 - radius * Math.cos(angle)];
  };
  const shape = values => common.map((a, i) => point(i, 106 * values(a))).join(' ');
  const colors = ['#7451b0', '#09786e', '#c05129'];
  const radar = `<figure class="koc-radar">
    <svg viewBox="0 0 440 298" role="img" aria-label="So sánh các chỉ số chung, số liệu chi tiết ở bảng bên dưới">
      ${[.25, .5, .75, 1].map(f => `<polygon points="${shape(() => f)}" fill="none" stroke="currentColor" opacity=".16"/>`).join('')}
      ${common.map((a, i) => {
        const [x, y] = point(i, 106), [tx, ty] = point(i, 130);
        return `<line x1="220" y1="149" x2="${x}" y2="${y}" stroke="currentColor" opacity=".2"/>
          <text x="${tx}" y="${ty + 4}" text-anchor="middle" fill="currentColor" font-size="13">${e(a.title)}</text>`;
      }).join('')}
      ${rows.map((k, j) => `<polygon points="${shape(a => a.values[j] / Math.max(...a.values))}" fill="${colors[j]}" fill-opacity=".1" stroke="${colors[j]}" stroke-width="2.5"><title>${e(k.display_name)}</title></polygon>`).join('')}
    </svg>
    <figcaption>${rows.map((k, j) => `<b><span style="color:${colors[j]}">●</span> ${e(k.display_name)}</b>`).join('')}
    <p>Mỗi trục lấy giá trị lớn nhất trong nhóm làm mốc 100%. Bình luận, chia sẻ và lưu tính trên 1.000 lượt xem. Hãy xem số bài và kỳ đo trước khi chọn KOC.</p></figcaption>
  </figure>`;
  return { facts, radar };
}

export function quotePlanner(rows) {
  if (!rows.some(k => viewsPerPost(k) > 0)) return '';
  return `<details class="koc-metric-details"><summary>Tính trần phí theo mục tiêu chi phí</summary>
    <label>Chi phí mong muốn cho 1.000 lượt xem (đồng)
      <input class="inp" type="number" name="target_cpm" min="1" max="100000000" step="1" placeholder="Nhập CPM mục tiêu" data-target-cpm>
    </label>
    <p class="studio-muted">Trần phí cho một bài = lượt xem trung bình đã đo × CPM mục tiêu / 1.000. Đây là giả định để thương lượng. Giá thực tế do KOC xác nhận.</p>
    <div aria-live="polite" data-cpm-result></div></details>`;
}

export function updateQuotePlanner(input, rows) {
  const output = input.closest('details').querySelector('[data-cpm-result]');
  const cpm = readNumericInput(input);
  if (!Number.isInteger(cpm) || cpm <= 0 || cpm > 100000000) {
    output.replaceChildren();
    return;
  }
  output.innerHTML = table(['KOC', 'Xem/bài', 'Mẫu lượt xem', 'Trần phí giả định / bài'],
    rows.filter(k => viewsPerPost(k) > 0).map(k => [
      e(k.display_name), number(Math.round(viewsPerPost(k))),
      number(sample(k).views_known_posts) + ' bài', number(Math.floor(viewsPerPost(k) * cpm / 1000)) + ' đ',
    ]));
}

export function similarPanel(result) {
  if (!result.items.length) return '<p>Chưa tìm thấy kênh khác có bài phù hợp. Hãy mở rộng bộ lọc.</p>';
  return `<section class="koc-section"><h3>KOC có nội dung tương tự</h3>
    <p class="studio-muted">Đối chiếu ${number(result.target_post_count)} bài của kênh này với ${number(result.compared_count)} KOC bằng ${result.method === 'multilingual_e5' ? 'nội dung bài đăng' : 'nội dung và chủ đề ngành hàng'}. Mỗi kênh dùng tối đa 3 bài gần nhất có nguồn.${result.corpus_truncated ? ' Kết quả mới bao phủ một phần kho.' : ''}</p>
    ${result.items.map(k => `<article class="koc-neighbour"><div><button type="button" class="btn o s" data-koc="profile" data-id="${e(k.id)}">${e(k.display_name)}</button>
      <span>${number(k.matches)} bài đối chiếu${k.engagement_rate == null ? '' : ' · ER ' + number(k.engagement_rate) + '% (' + number(sample(k).er_sample_count) + ' bài)'}</span></div>
      <p>${e(k.example.text)} ${safeLink(k.example.url, 'Bài gốc')}</p></article>`).join('')}
    <button class="btn s" data-koc="compare-similar" type="button">So sánh với ${Math.min(2, result.items.length)} kênh gần nhất</button></section>`;
}
