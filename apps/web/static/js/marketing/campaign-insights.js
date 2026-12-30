// Shared manual campaign facts. No predictions or synthetic KOC data.
export const campaignStages = [
  'draft',
  'planning',
  'koc_search',
  'shortlisted',
  'negotiating',
  'waiting_approval',
  'approved',
  'running',
  'completed',
  'analyzed',
  'closed',
];
export const planningStates = [
  'draft',
  'planning',
  'koc_search',
  'shortlisted',
  'negotiating',
  'revision_required',
  'rejected',
];
export const campaignGroups = {
  active: [
    'draft',
    'planning',
    'koc_search',
    'shortlisted',
    'negotiating',
    'approved',
    'running',
    'revision_required',
  ],
  pending: ['waiting_approval', 'waiting_high_approval'],
  finished: ['completed', 'analyzed', 'closed'],
};
export function filterPortfolio(rows, filters, profile) {
  return rows.filter(
    (r) =>
      (!filters.owned || r.owner_id === profile.id) &&
      (!filters.status || r.status === filters.status) &&
      (!filters.group || campaignGroups[filters.group].includes(r.status)) &&
      r.name
        .toLocaleLowerCase('vi-VN')
        .includes(filters.search.trim().toLocaleLowerCase('vi-VN')),
  );
}
export const stageProgress = (status) =>
  Math.max(
    0,
    campaignStages.indexOf(
      status === 'waiting_high_approval' ? 'waiting_approval' : status,
    ),
  ) * 10;
export function campaignDestination(id, tab = 'overview') {
  const [view, target, panel] = {
    overview: ['campaign', 'dashboard'],
    brief: ['campaign', 'dashboard', 'targets'],
    budget: ['campaign', 'dashboard', 'expenses'],
    approval: ['campaign', 'packets'],
    kocs: ['kocs', 'shortlist'],
    content: ['content', 'posts'],
  }[tab] || ['campaign', 'dashboard'];
  return `#/${view}/${target}?campaign=${encodeURIComponent(id)}${panel ? `&panel=${panel}` : ''}`;
}
export function latestActual(
  rows = [],
  today = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date()),
) {
  return rows
    .filter(
      (r) =>
        r.source?.trim() &&
        r.measured_from &&
        r.measured_to >= r.measured_from &&
        r.measured_to <= today,
    )
    .sort(
      (a, b) =>
        b.measured_to.localeCompare(a.measured_to) ||
        (b.created_at || '').localeCompare(a.created_at || '') ||
        (b.id || '').localeCompare(a.id || ''),
    )[0];
}
const newest = (rows) =>
  [...rows].sort(
    (a, b) =>
      (b.created_at || '').localeCompare(a.created_at || '') ||
      (b.id || '').localeCompare(a.id || ''),
  )[0];
export function kocJourney(data) {
  return (data.kocs || []).map((k) => {
    const posts = (data.content || []).filter(
      (p) => p.campaign_koc_id === k.id,
    );
    const contract = newest(
      (data.contracts || []).filter((c) => c.campaign_koc_id === k.id),
    );
    const payments = (data.payments || []).filter(
      (p) => p.campaign_koc_id === k.id && p.status !== 'cancelled',
    );
    const passed = (p) =>
      ['passed', 'overridden'].includes(
        newest(
          (data.compliance || []).filter((h) => h.content_item_id === p.id),
        )?.status,
      );
    const signed = contract?.status === 'signed';
    const fee =
      k.negotiation_status === 'finalized' && k.final_fee_million != null;
    const sent =
      posts.length > 0 &&
      posts.every((p) => p.brief_sent_at && p.brief?.trim());
    const compliant = posts.length > 0 && posts.every(passed);
    const published =
      posts.length > 0 && posts.every((p) => p.status === 'published');
    const paid =
      payments.length > 0 && payments.every((p) => p.status === 'paid');
    const steps = [
      [fee, 'Chốt giá', 'collaboration/negotiation'],
      [sent, 'Gửi brief', 'content/briefs'],
      [signed, 'Ký hợp đồng', 'collaboration/contracts'],
      [compliant, 'Duyệt tuân thủ', 'content/compliance'],
      [published, 'Đăng nội dung', 'content/posts'],
      [paid, 'Thanh toán', 'collaboration/payments'],
    ];
    return {
      koc: k,
      posts,
      contract,
      payments,
      fee,
      sent,
      signed,
      compliant,
      published,
      paid,
      done: steps.filter(([done]) => done).length,
      next: steps.find(([done]) => !done) || [
        true,
        'Đánh giá hợp tác',
        'results/reviews',
      ],
      paidAmount: payments
        .filter((p) => p.status === 'paid')
        .reduce((sum, p) => sum + Number(p.amount_million), 0),
    };
  });
}
export const readinessDestination = {
  kocs: ['kocs/shortlist', 'Chọn KOC'],
  prices: ['collaboration/negotiation', 'Chốt giá'],
  briefs: ['content/briefs', 'Gửi brief'],
  contracts: ['collaboration/contracts', 'Mở hợp đồng'],
  deposits: ['collaboration/payments', 'Mở thanh toán'],
  compliance: ['content/compliance', 'Mở tuân thủ'],
  budget: ['campaign/dashboard', 'Xem ngân sách', 'expenses'],
  risks: ['collaboration/coordination', 'Xử lý rủi ro'],
};
