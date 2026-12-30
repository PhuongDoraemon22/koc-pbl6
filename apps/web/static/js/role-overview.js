import { api, escape as e, icons } from './ui.js';
import { clayBars, clayDonut, clayBudgetBars, chartNumber as num } from './clay-charts.js';
import { date, label } from './marketing/components.js';
import { timeline } from './marketing/campaign-portfolio.js';

const array = value => Array.isArray(value) ? value : [];
const n = value => Math.max(0, Number(value) || 0);
const icon = name => `<i data-lucide="${name}" aria-hidden="true"></i>`;
const sum = (rows, field) => rows.reduce((total, row) => total + n(row[field]), 0);
const section = (title, body, detail = '', action = '', kind = '') => `<section class="dashboard-panel ${kind}"><header><div><h2>${e(title)}</h2>${detail ? `<p>${e(detail)}</p>` : ''}</div>${action}</header>${body}</section>`;
const jump = (view, title, symbol = 'arrow-up-right') => `<button type="button" class="dashboard-link" data-overview-view="${view}">${e(title)}${icon(symbol)}</button>`;
const metric = (symbol, title, value, detail, tone) => `<article class="dashboard-metric dashboard-tone-${tone}"><span>${icon(symbol)}</span><p>${e(title)}</p><strong>${value}</strong><small>${e(detail)}</small></article>`;
const roles = { marketing: 'Marketing', marketing_manager: 'Quản lý Marketing', business_admin: 'Quản trị doanh nghiệp', system_admin: 'Admin hệ thống' };
const roleRows = members => Object.entries(roles).map(([role, title]) => ({ label: title, value: members.filter(row => row.role === role).length }));
const emptyList = text => `<p class="dashboard-list-empty">${e(text)}</p>`;
const action = (view, title, symbol, primary = false) => `<button type="button" class="btn ${primary ? '' : 'o'}" data-overview-view="${view}">${icon(symbol)}${e(title)}</button>`;
const focus = (count, title, description, view, cta, symbol = 'clipboard-check') => `<section class="dashboard-focus"><span class="dashboard-focus-icon">${icon(symbol)}</span><div><span class="dashboard-overline">VÙNG ƯU TIÊN</span><h2>${e(title)}</h2><p>${e(description)}</p></div><strong>${num(count)}</strong>${action(view, cta, 'arrow-up-right')}</section>`;

function welcome(snapshot) {
  const config = {
    marketing_manager: { title: 'Không gian quản lý', heading: 'Cùng đội ngũ,', emphasis: 'giữ nhịp chiến dịch.', copy: 'Nhìn rõ tiến độ. Quyết định đúng lúc. Dành sự chú ý cho những việc cả đội đang cần bạn.', symbol: 'compass', note: 'Cùng nhìn về một hướng', actions: [['campaign-review', 'Duyệt hồ sơ', 'clipboard-check'], ['analysis', 'Xem hiệu quả', 'chart-no-axes-combined']] },
    business_admin: { title: 'Tổng quan doanh nghiệp', heading: 'Một tầm nhìn.', emphasis: 'Cả đội cùng tiến.', copy: 'Kết nối đội ngũ, thương hiệu và nguồn lực trong một không gian. Mỗi quyết định, một bước tiến.', symbol: 'building-2', note: 'Nguồn lực cho ý tưởng hay', actions: [['members', 'Quản lý đội ngũ', 'users-round'], ['campaign-review', 'Hồ sơ cần duyệt', 'clipboard-check']] },
    system_admin: { title: 'Toàn cảnh hệ thống', heading: 'Nền tảng vững vàng.', emphasis: 'Kết nối đi xa.', copy: 'Một góc nhìn rõ ràng về doanh nghiệp, hồ sơ và dữ liệu. Giữ cho mỗi kết nối bắt đầu thật tốt.', symbol: 'shield-check', note: 'Chăm chút từng kết nối', actions: [['applications', 'Xét duyệt đăng ký', 'file-check-2'], ['koc-data', 'Kho dữ liệu KOC', 'database']] },
  }[snapshot.profile.role];
  const now = new Date();
  const hour = now.getHours();
  const greeting = hour < 11 ? 'Chào buổi sáng' : hour < 14 ? 'Chào buổi trưa' : hour < 18 ? 'Chào buổi chiều' : 'Chào buổi tối';
  const today = new Intl.DateTimeFormat('vi-VN', { weekday: 'long', day: 'numeric', month: 'long' }).format(now);
  return `<section class="dashboard-welcome" aria-label="${config.title}">
    <div class="dashboard-welcome-copy"><span class="dashboard-welcome-label">${icon(config.symbol)}${e(config.title)}</span>
      <p class="dashboard-greeting">${greeting}, <b>${e(snapshot.profile.full_name || 'bạn')}</b></p>
      <h1>${config.heading}<em>${config.emphasis}</em></h1><p class="dashboard-welcome-description">${config.copy}</p>
      <div class="dashboard-welcome-actions">${config.actions.map(([view, title, symbol], index) => action(view, title, symbol, index === 0)).join('')}</div>
    </div>
    <div class="dashboard-welcome-art" aria-hidden="true"><span class="dashboard-art-orbit"></span><span class="dashboard-art-glyph">${icon(config.symbol)}</span><img class="clay-character-woman" src="/static/images/clay-creator-v1.png" alt="" width="1536" height="1024"><img class="clay-character-man" src="/static/images/clay-creator-male-v1.png" alt="" width="1536" height="1024"><span class="dashboard-art-note">${icon('sparkles')}${config.note}</span></div>
    <footer class="dashboard-welcome-footer"><span>${icon(snapshot.company ? 'building-2' : 'orbit')}${e(snapshot.company?.name || 'KOC.AI Studio / Quản trị nền tảng')}</span><time datetime="${now.toLocaleDateString('en-CA')}">${icon('calendar-days')}${e(today)}</time></footer>
  </section>`;
}

function campaignGroups(rows) {
  return [
    { label: 'Chuẩn bị', value: rows.filter(row => ['draft', 'planning', 'koc_search', 'shortlisted', 'negotiating', 'revision_required'].includes(row.status)).length },
    { label: 'Chờ phê duyệt', value: rows.filter(row => ['waiting_approval', 'waiting_high_approval'].includes(row.status)).length },
    { label: 'Đã duyệt / đang chạy', value: rows.filter(row => ['approved', 'running'].includes(row.status)).length },
    { label: 'Đã hoàn thành', value: rows.filter(row => ['completed', 'analyzed', 'closed'].includes(row.status)).length },
    { label: 'Giai đoạn khác', value: rows.filter(row => !['draft', 'planning', 'koc_search', 'shortlisted', 'negotiating', 'revision_required', 'waiting_approval', 'waiting_high_approval', 'approved', 'running', 'completed', 'analyzed', 'closed'].includes(row.status)).length },
  ];
}

function workflow(rows, admin = false) {
  const steps = admin ? [
    ['files', 'Đã tiếp nhận', ['pending_review', 'active', 'rejected', 'suspended']],
    ['clipboard-check', 'Đang xét duyệt', ['pending_review']],
    ['circle-check', 'Đã chấp thuận', ['active']],
    ['file-warning', 'Cần xem lại', ['rejected']],
  ] : [
    ['lightbulb', 'Chuẩn bị', ['draft', 'planning', 'koc_search', 'shortlisted', 'negotiating', 'revision_required']],
    ['clipboard-check', 'Phê duyệt', ['waiting_approval', 'waiting_high_approval']],
    ['megaphone', 'Triển khai', ['approved', 'running']],
    ['flag', 'Hoàn tất', ['completed', 'analyzed', 'closed']],
  ];
  return `<ol class="dashboard-workflow">${steps.map(([symbol, title, states], index) => `<li><span>${icon(symbol)}</span><b>${e(title)}</b><strong>${num(rows.filter(row => states.includes(row.status)).length)}</strong>${index < steps.length - 1 ? icon('chevron-right') : ''}</li>`).join('')}</ol>`;
}

function applicationWeek(applications) {
  const formatter = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' });
  const now = new Date();
  return Array.from({ length: 7 }, (_, index) => {
    const day = new Date(now.getTime() - (6 - index) * 86400000);
    const key = formatter.format(day);
    return { label: new Intl.DateTimeFormat('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', day: '2-digit', month: '2-digit' }).format(day), value: applications.filter(row => row.created_at && !Number.isNaN(Date.parse(row.created_at)) && formatter.format(new Date(row.created_at)) === key).length };
  });
}

export class RoleOverview {
  constructor(main) {
    this.main = main;
    this.version = 0;
    main.addEventListener('click', event => {
      const shortcut = event.target.closest('[data-overview-view]');
      if (shortcut) document.querySelector(`.workspace-nav [data-view="${shortcut.dataset.overviewView}"]`)?.click();
      if (event.target.closest('[data-overview-retry]') && this.snapshot) this.render(this.snapshot);
    });
  }

  cancel() { ++this.version; }

  async render(snapshot) {
    const version = ++this.version;
    this.snapshot = snapshot;
    const role = snapshot.profile.role;
    this.main.innerHTML = `<div class="role-overview" data-role-dashboard="${role}">${welcome(snapshot)}<div data-role-overview-body aria-live="polite" aria-busy="true"><div class="studio-loading" role="status">${icon('loader-circle')}Đang tổng hợp không gian của bạn...</div></div></div>`;
    icons();
    const tasks = [api('/api/v1/operations')];
    if (role !== 'system_admin') tasks.push(api('/api/v1/studio/portfolio'));
    const results = await Promise.allSettled(tasks);
    if (version !== this.version) return;
    if (results.some(result => result.status === 'rejected' && result.reason?.status === 401)) {
      location.assign('/auth/login');
      return;
    }
    const workspace = results[0].status === 'fulfilled' ? results[0].value : null;
    const portfolio = results[1]?.status === 'fulfilled' ? results[1].value : null;
    const target = this.main.querySelector('[data-role-overview-body]');
    if (!target) return;
    target.setAttribute('aria-busy', 'false');
    target.innerHTML = role === 'system_admin' ? this.system(snapshot, workspace) : this.company(snapshot, workspace, portfolio);
    if (results.some(result => result.status === 'rejected')) target.insertAdjacentHTML('beforeend', `<div class="dashboard-source-error"><p>Một phần số liệu chưa tải được. Các mục đã có dữ liệu vẫn hiển thị bên trên.</p><button type="button" class="btn o s" data-overview-retry>${icon('refresh-cw')}Tải lại số liệu</button></div>`);
    icons();
  }

  system(snapshot, workspace) {
    const companies = array(workspace?.companies || snapshot.companies), members = array(workspace?.members), applications = array(snapshot.applications), legal = array(workspace?.legal);
    const companyTotal = workspace?.counts?.companies ?? snapshot.stats.companies;
    const peopleTotal = workspace?.counts?.members ?? snapshot.stats.users;
    const companyGroups = ['active', 'suspended', 'pending_review', 'rejected'].map(status => ({ label: { active: 'Đang hoạt động', suspended: 'Tạm khóa', pending_review: 'Chờ xác minh', rejected: 'Từ chối' }[status], value: companies.filter(row => row.status === status).length }));
    const companyOther = companies.filter(row => !['active', 'suspended', 'pending_review', 'rejected'].includes(row.status)).length;
    if (companyOther) companyGroups.push({ label: 'Trạng thái khác', value: companyOther });
    const pending = applications.filter(row => row.status === 'pending_review').slice(0, 5);
    const queue = pending.map(row => `<article class="dashboard-task"><span>${icon('file-check-2')}</span><div><b>${e(row.company_name)}</b><small>Đăng ký doanh nghiệp · ${date(row.created_at)}</small></div><button class="btn o s" type="button" data-review="${e(row.id)}">Xem hồ sơ</button></article>`).join('') || emptyList('Chưa có hồ sơ chờ duyệt trong danh sách gần đây.');
    return `<div class="dashboard-metrics">${metric('clipboard-check', 'Đăng ký chờ duyệt', num(snapshot.stats.pending), 'Cần đối chiếu hồ sơ', 0)}${metric('building-2', 'Doanh nghiệp', num(companyTotal), 'Trên toàn nền tảng', 1)}${metric('users-round', 'Người dùng', num(peopleTotal), 'Hồ sơ tài khoản', 2)}${metric('files', 'Giấy tờ cập nhật', workspace ? num(legal.length) : '—', 'Trong phạm vi đang tải', 3)}</div>
      ${focus(snapshot.stats.pending, 'Một khởi đầu cần bạn xác minh', 'Đối chiếu hồ sơ trước khi mở không gian làm việc cho doanh nghiệp.', 'applications', 'Đến hồ sơ đăng ký', 'file-check-2')}
      <div class="dashboard-chart-grid dashboard-priority-grid">
        ${section('Hộp thư xét duyệt', queue, 'Tối đa 5 hồ sơ chờ trong danh sách gần đây', jump('applications', 'Tất cả hồ sơ'), 'dashboard-queue-panel')}
        ${section('Những kết nối trên nền tảng', clayDonut(companyGroups, { unit: 'doanh nghiệp' }), `${num(companies.length)} / ${num(companyTotal)} doanh nghiệp trong phạm vi hiển thị`, jump('tenants', 'Doanh nghiệp'))}
      </div>
      <div class="dashboard-section-label"><span>${icon('chart-no-axes-combined')}NHỊP NỀN TẢNG</span><p>Các hồ sơ và tài khoản trong phạm vi hiển thị</p></div>
      <div class="dashboard-chart-grid">
        ${section('Đăng ký trong 7 ngày', clayBars(applicationWeek(applications), { unit: 'hồ sơ', empty: 'Chưa có hồ sơ đăng ký trong 7 ngày gần đây.', label: 'Hồ sơ đăng ký mới theo ngày' }), `Từ ${num(applications.length)} hồ sơ gần đây`, jump('applications', 'Xem hồ sơ'))}
        ${section('Đội ngũ trên nền tảng', clayBars(roleRows(members), { unit: 'người', label: 'Người dùng theo vai trò' }), `${num(members.length)} / ${num(peopleTotal)} hồ sơ người dùng đang hiển thị`, jump('system-users', 'Người dùng'))}
      </div>
      ${section('Từ đăng ký đến kết nối', workflow(applications, true), 'Trạng thái của các hồ sơ gần đây', '', 'dashboard-flow-panel')}
      ${this.shortcuts([['koc-data', 'database', 'Kho dữ liệu KOC', 'Chăm chút hồ sơ, nguồn và chất lượng dữ liệu.'], ['ai-data', 'tags', 'Kiểm tra nhãn nội dung', 'Đối chiếu bài nguồn và quản lý các bản ghi đã duyệt.'], ['health', 'activity', 'Sức khỏe hệ thống', 'Mở kiểm tra tình trạng các dịch vụ.'], ['tenants', 'building-2', 'Doanh nghiệp', 'Theo dõi trạng thái từng không gian.'], ['policies', 'settings-2', 'Chính sách nền tảng', 'Thiết lập các nguyên tắc dùng chung.'], ['audit', 'scroll-text', 'Nhật ký hệ thống', 'Tra cứu các thay đổi đã ghi nhận.']], 'Chăm sóc nền tảng', 'Dữ liệu rõ ràng. Vận hành có trật tự.')}
      ${this.updates(workspace, snapshot)}`;
  }

  company(snapshot, workspace, portfolio) {
    const manager = snapshot.profile.role === 'marketing_manager';
    const campaigns = array(portfolio?.items || snapshot.campaigns), members = array(workspace?.members || snapshot.members), brands = array(workspace?.brands);
    const total = portfolio?.total ?? campaigns.length;
    const budget = portfolio?.budget_million ?? sum(campaigns, 'total_budget_million');
    const budgetRows = [...campaigns].filter(row => row.finance).sort((a, b) => n(b.total_budget_million) - n(a.total_budget_million)).slice(0, 3).map(row => ({ label: row.name, planned: n(row.total_budget_million), committed: n(row.finance.commitment_million) + n(row.finance.expenses_million) }));
    const budgetChart = portfolio ? clayBudgetBars(budgetRows) : clayBars([], { empty: 'Chưa tải được dữ liệu cam kết và chi phí. Vui lòng tải lại số liệu.' });
    const brandRows = brands.map(brand => ({ label: brand.name, value: sum(campaigns.filter(row => row.brand_id === brand.id), 'total_budget_million') })).sort((a, b) => b.value - a.value).slice(0, 5);
    const waiting = campaigns.filter(row => ['waiting_approval', 'waiting_high_approval', 'revision_required'].includes(row.status)).slice(0, 5);
    const queue = waiting.map(row => `<article class="dashboard-task"><span>${icon('clipboard-check')}</span><div><b>${e(row.name)}</b><small>${e(label(row.status))} · ${num(row.total_budget_million)} triệu</small></div><a class="btn o s" href="#/campaign/dashboard?campaign=${encodeURIComponent(row.id)}">Xem hồ sơ</a></article>`).join('') || emptyList('Chưa có chiến dịch cần quyết định trong danh mục.');
    const kpis = manager ? metric('megaphone', 'Chiến dịch', num(total), 'Trong danh mục của đội', 0) + metric('clipboard-check', 'Hồ sơ chờ duyệt', num(portfolio?.pending ?? snapshot.stats.pending), 'Cần theo dõi phê duyệt', 1) + metric('activity', 'Đang triển khai', num(portfolio?.running ?? snapshot.stats.running), 'Chiến dịch đang chạy', 2) + metric('shield-alert', 'Cảnh báo mở', num(snapshot.stats.risks), 'Cần theo dõi và xử lý', 3) : metric('wallet', 'Ngân sách kế hoạch', `${num(budget)}<small>triệu đồng</small>`, 'Tổng ngân sách danh mục', 0) + metric('megaphone', 'Chiến dịch', num(total), 'Trong doanh nghiệp', 1) + metric('users-round', 'Nhân sự', num(members.length), 'Đội ngũ của doanh nghiệp', 2) + metric('clipboard-check', 'Đang chờ duyệt', num(portfolio?.pending ?? snapshot.stats.pending), 'Hồ sơ chiến dịch', 3);
    const extra = manager ? section('Cam kết theo chiến dịch', budgetChart, 'Tối đa 3 chiến dịch có ngân sách lớn nhất', jump('portfolio', 'Danh mục')) : section('Ngân sách theo thương hiệu', clayBars(brandRows, { unit: 'triệu đồng', empty: 'Gắn thương hiệu vào chiến dịch để xem phân bổ ngân sách.', label: 'Ngân sách chiến dịch theo thương hiệu' }), '5 thương hiệu có ngân sách kế hoạch lớn nhất', jump('brands', 'Thương hiệu'));
    const distribution = section('Bức tranh chiến dịch', clayDonut(campaignGroups(campaigns), { unit: 'chiến dịch' }), `${num(campaigns.length)} / ${num(total)} chiến dịch đang hiển thị`, jump('portfolio', 'Danh mục'));
    const decisions = section('Bàn làm việc hôm nay', queue, 'Tối đa 5 chiến dịch chờ duyệt hoặc cần chỉnh sửa', jump('campaign-review', 'Hồ sơ duyệt'), 'dashboard-queue-panel');
    const calendar = section('Lịch triển khai', campaigns.length ? timeline(campaigns.slice(0, 6), snapshot.profile) : emptyList('Chưa có chiến dịch để hiển thị lịch.'), 'Tối đa 6 chiến dịch trong danh mục', jump('portfolio', 'Tất cả chiến dịch'));
    const team = section('Mỗi người, một thế mạnh', clayDonut(roleRows(members).filter(row => row.label !== 'Admin hệ thống'), { unit: 'thành viên' }), 'Phân bố vai trò trong doanh nghiệp', jump('members', 'Nhân sự'));
    return `<div class="dashboard-metrics">${kpis}</div>
      ${focus(portfolio?.pending ?? snapshot.stats.pending, manager ? 'Giữ nhịp cho những ý tưởng đang chờ' : 'Tiếp nguồn lực cho bước tiến tiếp theo', manager ? 'Xem hồ sơ, ngân sách và điều kiện trước khi chốt hướng đi cho cả đội.' : 'Đối chiếu các hồ sơ trình duyệt với nguồn lực của doanh nghiệp.', 'campaign-review', 'Mở bàn phê duyệt')}
      <div class="dashboard-chart-grid dashboard-priority-grid">${manager ? decisions + distribution : distribution + decisions}</div>
      <div class="dashboard-section-label"><span>${icon(manager ? 'compass' : 'wallet')}${manager ? 'THEO SÁT NHỊP TRIỂN KHAI' : 'NGUỒN LỰC & ĐỘI NGŨ'}</span><p>${manager ? 'Tiến độ và ngân sách trong cùng một góc nhìn' : 'Phân bổ rõ ràng để cả đội cùng tiến'}</p></div>
      <div class="dashboard-chart-grid">${extra}${manager ? calendar : team}</div>
      ${manager ? section('Từ kế hoạch đến dấu ấn', workflow(campaigns), `${num(campaigns.length)} chiến dịch trong phạm vi hiển thị`, '', 'dashboard-flow-panel') : section('Ngân sách & cam kết', budgetChart, 'Tối đa 3 chiến dịch có ngân sách kế hoạch lớn nhất', jump('rules', 'Quy tắc ngân sách'), 'dashboard-finance-panel')}
      ${manager ? `<section class="dashboard-attention"><span>${icon('shield-alert')}</span><div><h2>Để những tín hiệu được nhìn thấy</h2><p><b>${num(snapshot.stats.risks)}</b> cảnh báo mở trong tổng quan. Xem bằng chứng và theo dõi việc xử lý.</p></div>${action('risks', 'Theo dõi rủi ro', 'arrow-up-right')}</section>` : calendar}
      ${this.shortcuts(manager ? [['campaign-review', 'clipboard-check', 'Phê duyệt chiến dịch', 'Hồ sơ, ngân sách và điều kiện triển khai.'], ['payments-review', 'wallet', 'Duyệt thanh toán', 'Theo dõi các khoản cần xét duyệt.'], ['content-review', 'list-checks', 'Duyệt nội dung', 'Giữ nội dung đúng hướng trước khi đăng.'], ['monitoring', 'git-compare-arrows', 'Theo dõi sau duyệt', 'Kiểm tra việc thực hiện các điều kiện.'], ['weekly', 'calendar-range', 'Báo cáo của đội', 'Xem lại kết quả và nhịp làm việc.'], ['audit', 'scroll-text', 'Lịch sử quyết định', 'Tra cứu các mốc đã được ghi nhận.']] : [['members', 'users-round', 'Đội ngũ', 'Mời thành viên và sắp xếp vai trò.'], ['brands', 'palette', 'Thương hiệu', 'Giữ chất riêng cho mỗi thương hiệu.'], ['budget-limits', 'chart-pie', 'Hạn mức nhóm', 'Phân bổ nguồn lực cho từng nhóm.'], ['legal', 'files', 'Hồ sơ pháp lý', 'Theo dõi giấy tờ của doanh nghiệp.'], ['rules', 'sliders-horizontal', 'Quy tắc ngân sách', 'Thiết lập điều kiện và cấp phê duyệt.'], ['permissions', 'key-round', 'Vai trò & quyền', 'Đúng trách nhiệm, đúng không gian.']], manager ? 'Điều hành trong tầm tay' : 'Một doanh nghiệp, nhiều kết nối', manager ? 'Mở nhanh đúng việc bạn cần xử lý.' : 'Chăm chút nguồn lực cho hành trình dài hơn.')}
      ${this.updates(workspace, snapshot)}`;
  }

  shortcuts(items, title, description) {
    return section(title, `<div class="dashboard-shortcuts">${items.map(([view, symbol, title, detail]) => `<button type="button" data-overview-view="${view}"><span>${icon(symbol)}</span><div><b>${e(title)}</b><small>${e(detail)}</small></div>${icon('arrow-up-right')}</button>`).join('')}</div>`, description, '', 'dashboard-tools-panel');
  }

  updates(workspace, snapshot) {
    const updates = array(workspace?.notifications || snapshot.notifications).slice(0, 4);
    const activity = array(workspace?.audit).slice(0, 5);
    const actions = { create: 'Tạo hồ sơ mới', update: 'Cập nhật thông tin', approve: 'Phê duyệt hồ sơ', reject: 'Từ chối hồ sơ', campaign_submit: 'Gửi chiến dịch phê duyệt', brand_save: 'Cập nhật thương hiệu', member_update: 'Cập nhật nhân sự' };
    return `<div class="dashboard-chart-grid">${section('Cập nhật gần đây', updates.map(row => `<article class="dashboard-notice">${icon('bell')}<div><b>${e(row.title)}</b><p>${e(row.body || '')}</p><time>${date(row.created_at)}</time></div></article>`).join('') || emptyList('Chưa có thông báo mới.'), '', jump('notifications', 'Hộp thư'))}${section('Nhịp hoạt động', activity.map(row => `<article class="dashboard-notice">${icon('circle-check')}<div><b>${e(actions[row.action] || 'Cập nhật hồ sơ')}</b><time>${date(row.created_at)}</time></div></article>`).join('') || emptyList('Chưa có hoạt động gần đây.'), 'Những thay đổi đã được ghi nhận', jump('audit', 'Nhật ký'))}</div>`;
  }
}
