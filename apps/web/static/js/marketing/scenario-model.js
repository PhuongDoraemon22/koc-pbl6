export const tiers = [
  {
    key: 'large',
    title: 'KOC lớn',
    range: 'Từ 300.000 người theo dõi',
    min: 300000,
    max: Infinity,
  },
  {
    key: 'medium',
    title: 'KOC vừa',
    range: '100.000 - dưới 300.000',
    min: 100000,
    max: 300000,
  },
  {
    key: 'micro',
    title: 'Micro-KOC',
    range: 'Dưới 100.000 người theo dõi',
    min: 0,
    max: 100000,
  },
];
export const optionalNumber = (v) =>
  v == null || v === '' || !Number.isFinite(Number(v)) ? null : Number(v);
const cents = (v) => Math.round(Number(v) * 100);
export function scenarioDraft(row, campaign) {
  const p = row?.explanation || {};
  return {
    id: row?.id || null,
    name: row?.name || 'Phương án mới',
    description: row?.description || '',
    estimated_cost_million: Number(
      row?.estimated_cost_million ?? campaign.total_budget_million,
    ),
    koc_percent: Number(p.koc_percent ?? 70),
    ads_percent: Number(p.ads_percent ?? 15),
    large_count: Number(p.large_count ?? 0),
    medium_count: Number(p.medium_count ?? 0),
    micro_count: Number(p.micro_count ?? 0),
    platform: p.platform || campaign.metadata?.planning?.platform || 'TikTok',
    format: p.format || 'Video ngắn',
    large_fee_million: optionalNumber(p.large_fee_million),
    medium_fee_million: optionalNumber(p.medium_fee_million),
    micro_fee_million: optionalNumber(p.micro_fee_million),
    production_cost_million: optionalNumber(p.production_cost_million),
    cost_source: p.cost_source || '',
  };
}
export function scenarioCosts(d) {
  const budget = optionalNumber(d.estimated_cost_million);
  const countsKnown = tiers.every(
    (t) => optionalNumber(d[`${t.key}_count`]) != null,
  );
  const missing = tiers.filter(
    (t) =>
      d[`${t.key}_count`] > 0 &&
      optionalNumber(d[`${t.key}_fee_million`]) == null,
  );
  const fees =
    missing.length || !countsKnown
      ? null
      : tiers.reduce(
          (sum, t) =>
            sum +
            Number(d[`${t.key}_count`] || 0) *
              cents(d[`${t.key}_fee_million`] ?? 0),
          0,
        ) / 100;
  const ads =
    budget == null
      ? null
      : Math.round((cents(budget) * Number(d.ads_percent)) / 100) / 100;
  const production = optionalNumber(d.production_cost_million);
  const total =
    fees == null || ads == null || production == null
      ? null
      : (cents(fees) + cents(ads) + cents(production)) / 100;
  return {
    budget,
    fees,
    ads,
    production,
    total,
    missing,
    count: countsKnown
      ? tiers.reduce((sum, t) => sum + Number(d[`${t.key}_count`]), 0)
      : null,
    kocCap:
      budget == null
        ? null
        : Math.round((cents(budget) * Number(d.koc_percent)) / 100) / 100,
    balance:
      total == null || budget == null
        ? null
        : (cents(budget) - cents(total)) / 100,
  };
}
export function scenarioPool(data) {
  const all = (data.kocs || [])
    .filter((k) => ['main', 'backup'].includes(k.group_type))
    .map((k) => {
      const profile = (data.koc_profiles || []).find((p) => p.id === k.koc_id);
      return {
        ...k,
        name: profile?.display_name || k.display_name || 'Chờ hồ sơ KOC',
        followers: optionalNumber(profile?.follower_count),
        fee: optionalNumber(
          k.final_fee_million ?? k.offered_fee_million ?? k.quoted_fee_million,
        ),
      };
    });
  return {
    tiers: tiers.map((t) => ({
      ...t,
      people: all.filter(
        (k) =>
          k.followers != null && k.followers >= t.min && k.followers < t.max,
      ),
    })),
    unknown: all.filter((k) => k.followers == null),
  };
}
export function scenarioWarnings(d, campaign, pool) {
  const c = scenarioCosts(d),
    rows = [];
  if (c.budget > Number(campaign.total_budget_million))
    rows.push(['high', 'Ngân sách phương án vượt tổng ngân sách chiến dịch.']);
  if (c.balance != null && c.balance < 0)
    rows.push(['high', 'Chi phí theo giả định đã vượt ngân sách phương án.']);
  if (c.fees != null && c.kocCap != null && c.fees > c.kocCap)
    rows.push([
      'high',
      'Phí KOC theo giả định vượt phần ngân sách dành cho KOC.',
    ]);
  if (c.total == null)
    rows.push([
      'medium',
      'Chưa đủ giả định chi phí để tính tổng; phần còn thiếu không được coi là 0.',
    ]);
  if (c.count != null && c.count < 3)
    rows.push([
      'medium',
      `Cơ cấu hiện có ${c.count} KOC; checklist triển khai yêu cầu ít nhất 3 KOC chính.`,
    ]);
  for (const t of pool.tiers)
    if (t.people.length < d[`${t.key}_count`])
      rows.push([
        'medium',
        `${t.title}: shortlist đang thiếu ${d[`${t.key}_count`] - t.people.length} hồ sơ so với phương án.`,
      ]);
  if (pool.unknown.length)
    rows.push([
      'medium',
      `${pool.unknown.length} hồ sơ chưa có số người theo dõi để phân nhóm.`,
    ]);
  if (d.ads_percent > 0)
    rows.push([
      'note',
      'Đối chiếu quyền chạy quảng cáo trong hợp đồng trước khi triển khai.',
    ]);
  return rows;
}
export function scenarioWhatIf(d) {
  const base = scenarioCosts(d);
  const changes = [
    ...tiers
      .filter(
        (t) =>
          optionalNumber(d[`${t.key}_count`]) != null &&
          d[`${t.key}_count`] < 1000,
      )
      .map((t) => [
        `Thêm 1 ${t.title.toLowerCase()}`,
        { ...d, [`${t.key}_count`]: Number(d[`${t.key}_count`]) + 1 },
      ]),
  ];
  if (Number(d.large_count) > 0)
    changes.push(['Bớt 1 KOC lớn', { ...d, large_count: d.large_count - 1 }]);
  if (Number(d.ads_percent) + 10 + Number(d.koc_percent) <= 100)
    changes.push([
      'Tăng quảng cáo thêm 10 điểm %',
      { ...d, ads_percent: Number(d.ads_percent) + 10 },
    ]);
  changes.push([
    `Đổi sang ${d.format === 'Video ngắn' ? 'Livestream' : 'Video ngắn'}`,
    {
      ...d,
      format: d.format === 'Video ngắn' ? 'Livestream' : 'Video ngắn',
      production_cost_million: null,
    },
  ]);
  return changes.map(([title, plan]) => {
    const next = scenarioCosts(plan);
    return {
      title,
      plan,
      total: next.total,
      delta:
        base.total == null || next.total == null
          ? null
          : (cents(next.total) - cents(base.total)) / 100,
    };
  });
}
