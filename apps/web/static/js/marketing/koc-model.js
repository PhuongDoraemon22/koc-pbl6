export const stages = [
  ['new', 'Phát hiện'],
  ['contacted', 'Tiếp cận'],
  ['interested', 'Quan tâm'],
  ['negotiating', 'Đàm phán'],
  ['collaborating', 'Hợp tác'],
  ['completed', 'Đã hợp tác'],
  ['partner', 'Đối tác lâu dài'],
  ['inactive', 'Tạm dừng'],
];
export const groups = [
  ['main', 'Nhóm chính'],
  ['backup', 'Dự phòng'],
  ['risky', 'Cần theo dõi'],
];
export const platforms = ['TikTok', 'Instagram', 'YouTube', 'Facebook'];
export const tierLabels = {
  large: 'KOC lớn',
  medium: 'KOC vừa',
  micro: 'Micro-KOC',
};
export const defaults = () => ({
  search: '',
  platform: '',
  category: '',
  platforms: [],
  categories: [],
  tiers: [],
  region: '',
  tone: '',
  max_fee: null,
  min_er: 0,
  sort: 'quality',
  cooperated: false,
  no_open_risks: false,
  audience_gender: '',
  audience_age: '',
  page: 1,
  mode: 'discover',
});
export function cleanQuery(raw = {}) {
  const d = defaults();
  for (const key of Object.keys(d))
    if (raw[key] !== undefined) d[key] = raw[key];
  for (const key of ['platforms', 'categories', 'tiers'])
    if (!Array.isArray(d[key])) d[key] = [];
  if (d.platform && !d.platforms.length) d.platforms = [d.platform];
  if (d.category && !d.categories.length) d.categories = [d.category];
  d.platform = '';
  d.category = '';
  if (!['quality', 'followers', 'engagement', 'fee', 'name'].includes(d.sort))
    d.sort = 'quality';
  if (d.max_fee === '') d.max_fee = null;
  return d;
}
export const numeric = (v) =>
  v === null || v === undefined || v === '' || !Number.isFinite(Number(v))
    ? null
    : Number(v);
export const percent = (v) =>
  typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 100 ? v : null;
export const tier = (k) =>
  numeric(k?.follower_count) == null
    ? null
    : k.follower_count >= 300000
      ? 'large'
      : k.follower_count >= 100000
        ? 'medium'
        : 'micro';
export function https(value) {
  try {
    const u = new URL(value);
    return u.protocol === 'https:' && !u.username && !u.password ? u.href : '';
  } catch {
    return '';
  }
}
export function audienceRows(a, key) {
  const value = a?.[key];
  if (!value || typeof value !== 'object' || Array.isArray(value)) return [];
  return Object.entries(value)
    .map(([label, v]) => [label, percent(v)])
    .filter(([, v]) => v !== null);
}
export function contentPosts(stats) {
  if (!Array.isArray(stats?.posts)) return [];
  return stats.posts
    .filter((p) => p && typeof p === 'object' && !Array.isArray(p))
    .slice(0, 20)
    .map((p) => ({
      ...Object.fromEntries(
        ['title', 'url', 'thumbnail_url', 'published_at'].map((key) => [
          key,
          typeof p[key] === 'string' ? p[key] : '',
        ]),
      ),
      ...Object.fromEntries(
        ['views', 'engagements'].map((key) => [
          key,
          typeof p[key] === 'number' && Number.isFinite(p[key]) && p[key] >= 0
            ? p[key]
            : null,
        ]),
      ),
    }));
}
export function shortlistHealth(data, profiles) {
  const main = data.kocs.filter((k) => k.group_type === 'main'),
    backup = data.kocs.filter((k) => k.group_type === 'backup');
  const joined = main.map((k) => ({
    ...k,
    profile: profiles.get(k.koc_id),
    fee: numeric(
      k.final_fee_million ??
        k.offered_fee_million ??
        k.quoted_fee_million ??
        profiles.get(k.koc_id)?.avg_fee_million,
    ),
  }));
  const known = joined.every((k) => k.fee !== null),
    cost = known
      ? Math.round(joined.reduce((s, k) => s + Math.round(k.fee * 100), 0)) /
        100
      : null;
  const cap = numeric(data.finance?.koc_cap_million),
    levels = new Set(joined.map((k) => tier(k.profile)).filter(Boolean));
  const risks = (data.risks || []).filter(
    (r) => !['closed', 'overridden'].includes(r.status),
  );
  const affected = (k) =>
    risks.some(
      (r) =>
        r.koc_id === k.koc_id ||
        (data.content || []).some(
          (i) => i.id === r.content_item_id && i.campaign_koc_id === k.id,
        ),
    );
  return {
    main: joined,
    backup,
    cost,
    cap,
    unknownFees: joined.filter((k) => k.fee === null).length,
    checks: [
      [main.length >= 3, `Nhóm chính có ít nhất 3 KOC (${main.length})`],
      [
        main.length > 0 && backup.length >= Math.ceil(main.length / 2),
        `Dự phòng: ${backup.length} / ${Math.ceil(main.length / 2)} hồ sơ`,
      ],
      [
        main.length > 0 && known && cap !== null && cost <= cap * 0.85,
        'Phí dự kiến nhóm chính không vượt 85% phần KOC',
      ],
      [
        main.length > 0 &&
          joined.every(
            (k) => !affected(k) || (k.notes || '').trim().length >= 3,
          ),
        'Đã ghi lý do giữ KOC có cảnh báo đang mở',
      ],
      [levels.size >= 2, `Có ít nhất 2 tầm cỡ (${levels.size})`],
    ],
    tiers: Object.entries(tierLabels).map(([key, label]) => [
      label,
      joined.filter((k) => tier(k.profile) === key).length,
    ]),
    platforms: platforms.map((key) => [
      key,
      joined.filter((k) => k.profile?.platform === key).length,
    ]),
    audience: ['gender', 'age'].map((key) => [
      key,
      averageAudience(
        joined.map((k) => k.profile?.audience),
        key,
      ),
    ]),
  };
}
export function averageAudience(list, key) {
  const labels = new Set(
    list.flatMap((a) => audienceRows(a, key).map(([label]) => label)),
  );
  return [...labels].map((label) => {
    const values = list
      .map((a) => percent(a?.[key]?.[label]))
      .filter((v) => v !== null);
    return [
      label,
      Math.round((values.reduce((s, v) => s + v, 0) / values.length) * 10) / 10,
      values.length,
    ];
  });
}
export function localDay(value) {
  if (!value) return null;
  const day = new Date(value.length === 10 ? `${value}T00:00:00+07:00` : value);
  if (Number.isNaN(day.valueOf())) return null;
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    })
      .formatToParts(day)
      .map((p) => [p.type, p.value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}`;
}
export function isDue(row, today) {
  const day = localDay(row.next_contact_at);
  return row.stage !== 'inactive' && day !== null && day <= today;
}
export function relationshipStats(rows, today) {
  const active = rows.filter((r) => r.stage !== 'inactive');
  return {
    total: rows.length,
    due: active.filter((r) => isDue(r, today)).length,
    warm: active.filter((r) => r.health >= 4).length,
    cooperating: active.filter((r) =>
      ['collaborating', 'completed', 'partner'].includes(r.stage),
    ).length,
    funnel: stages
      .slice(0, 7)
      .map(([key, label], i) => [
        label,
        active.filter((r) => stages.slice(i, 7).some(([k]) => k === r.stage))
          .length,
      ]),
  };
}
