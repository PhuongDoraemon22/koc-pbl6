export const groups = {
  ai: {
    title: 'AI hỗ trợ Marketing',
    tabs: {
      tools: 'Trợ lý AI',
    },
  },
  kocs: {
    title: 'Khám phá KOC',
    tabs: {
      discover: 'Tìm kiếm',
      shortlist: 'Danh sách chọn',
      relationships: 'Quan hệ KOC',
    },
  },
  campaign: {
    title: 'Chiến dịch',
    tabs: {
      dashboard: 'Bảng điều khiển',
      scenarios: 'Kịch bản',
      readiness: 'Sẵn sàng triển khai',
      packets: 'Hồ sơ duyệt',
      budget: 'Xin ngân sách & điều kiện',
      questions: 'Trao đổi phê duyệt',
    },
  },
  collaboration: {
    title: 'Hợp tác',
    tabs: {
      dossiers: 'Hồ sơ hợp tác',
      coordination: 'Điều phối',
      negotiation: 'Đàm phán',
      contracts: 'Hợp đồng',
      payments: 'Thanh toán',
    },
  },
  content: {
    title: 'Nội dung',
    tabs: {
      briefs: 'Brief',
      posts: 'Bài đăng',
      compliance: 'Tuân thủ',
      calendar: 'Lịch triển khai',
    },
  },
  results: {
    title: 'Kết quả',
    tabs: {
      overview: 'Tổng hợp',
      performance: 'Số liệu KOC',
      reviews: 'Đánh giá KOC',
      reports: 'Báo cáo',
      memory: 'Bộ nhớ doanh nghiệp',
    },
  },
};

export function workbenchRoute(hash) {
  const [path, query = ''] = hash.replace(/^#\/?/, '').split('?');
  const [view, tab] = path.split('/');
  if (
    !Object.hasOwn(groups, view) &&
    !['new-campaign', 'edit-campaign', 'account'].includes(view)
  )
    return null;
  return {
    view,
    panel: ['overview', 'expenses', 'targets', 'notes'].includes(
      new URLSearchParams(query).get('panel'),
    )
      ? new URLSearchParams(query).get('panel')
      : '',
    tab: Object.hasOwn(groups[view]?.tabs || {}, tab)
      ? tab
      : Object.keys(groups[view]?.tabs || {})[0],
    campaign: new URLSearchParams(query).get('campaign') || '',
    source: new URLSearchParams(query).get('source') || '',
  };
}

export const canEditCampaign = (row, profile) =>
  row?.status === 'draft' && row.owner_id === profile?.id;
export const editCampaignUrl = (id) =>
  `#/edit-campaign?campaign=${encodeURIComponent(id)}`;
