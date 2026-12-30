import {
  api,
  busy,
  escape as e,
  icons,
  initializeUI,
  showError,
  toast,
} from './ui.js';
import { MarketingWorkbench } from './marketing/workbench.js';
import { MarketingHome } from './marketing/home.js';
import { clayIllustration } from './clay-illustrations.js';
import {
  campaignShelf,
  mountCampaignShelves,
  releaseCampaignShelves,
} from './marketing/campaign-shelf.js';
import { StudioToolMenu } from './marketing/tool-menu.js';
import {
  campaignDestination,
  planningStates,
  filterPortfolio,
} from './marketing/campaign-insights.js';
import {
  portfolioMetrics,
  timeline,
  campaignHealth,
} from './marketing/campaign-portfolio.js';
import {
  canEditCampaign,
  editCampaignUrl,
  groups,
  workbenchRoute,
} from './marketing/navigation.js';

initializeUI();
const toolMenu = new StudioToolMenu();
const main = document.querySelector('#studio-content');
const homeDashboard = new MarketingHome(main);
const accountMenu = document.querySelector('#studio-account');
const workbench = new MarketingWorkbench(main, async (row, editing) => {
  location.hash = campaignDestination(row.id).slice(1);
  await load();
  toast(
    editing ? 'Đã lưu thay đổi chiến dịch.' : 'Đã lưu bản nháp chiến dịch.',
  );
});
const statusLabels = {
  draft: ['Bản nháp', 'lavender'],
  planning: ['Lập kế hoạch', 'lavender'],
  koc_search: ['Tìm KOC', 'blue'],
  shortlisted: ['Đã chọn KOC', 'mint'],
  negotiating: ['Đàm phán', 'peach'],
  waiting_approval: ['Chờ duyệt', 'yellow'],
  waiting_high_approval: ['Chờ duyệt cấp cao', 'yellow'],
  approved: ['Đã duyệt', 'mint'],
  running: ['Đang chạy', 'mint'],
  completed: ['Hoàn thành', 'blue'],
  analyzed: ['Đã phân tích', 'blue'],
  closed: ['Đã đóng', 'lavender'],
  revision_required: ['Cần bổ sung', 'peach'],
  rejected: ['Từ chối', 'pink'],
  waiting: ['Chờ duyệt', 'yellow'],
  open: ['Cần xử lý', 'yellow'],
  reopened: ['Cần xử lý lại', 'peach'],
  reported: ['Đã báo cáo', 'blue'],
  confirmed: ['Đã xác nhận', 'mint'],
  cancelled: ['Đã hủy', 'lavender'],
  not_assigned: ['Chưa giao người', 'lavender'],
  assigned: ['Đã giao', 'blue'],
  submitted: ['Đã nộp', 'yellow'],
  needs_revision: ['Cần chỉnh sửa', 'peach'],
  published: ['Đã đăng', 'mint'],
};
const campaignStates = Object.keys(statusLabels).slice(0, 14);
const photos = [
  ['creative-moodboard-photo.jpg', 'Bảng ý tưởng sáng tạo'],
  ['creator-recording-photo.jpg', 'Quá trình sản xuất nội dung'],
  ['creator-camera-photo.jpg', 'Góc nhìn của người sáng tạo'],
];
const number = (value) =>
  new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(
    Number(value) || 0,
  );
const money = (value) => `${number(value)} triệu`;
function date(value) {
  if (!value) return 'Chưa đặt lịch';
  const parsed = new Date(
    value.includes('T') ? value : `${value}T00:00:00+07:00`,
  );
  return Number.isNaN(parsed.valueOf())
    ? 'Chưa đặt lịch'
    : new Intl.DateTimeFormat('vi-VN', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'Asia/Ho_Chi_Minh',
      }).format(parsed);
}
const badge = (value) => {
  const [label, tone] = statusLabels[value] || ['Chưa cập nhật', 'lavender'];
  return `<span class="studio-status chip" data-tone="${tone}"><span></span>${e(label)}</span>`;
};
const empty = (title, icon = 'inbox') =>
  `<div class="studio-empty"><i data-lucide="${icon}"></i><p>${e(title)}</p></div>`;
const spinner = () =>
  '<div class="studio-loading" role="status"><i data-lucide="loader-circle" class="is-spinning"></i>Đang tải...</div>';
const link = (id, tab = 'overview') => campaignDestination(id, tab);
const brand = (row) =>
  snapshot?.brands.find((item) => item.id === row.brand_id)?.name ||
  'Chưa chọn thương hiệu';
const photo = (row) => {
  const seedIndex = Number(row.metadata?.seed_index);
  const index =
    Number.isInteger(seedIndex) && seedIndex > 0
      ? seedIndex - 1
      : [...row.id].reduce((sum, char) => sum + char.charCodeAt(0), 0);
  return photos[index % photos.length];
};
const image = (row, className = '') => {
  const [file, label] = photo(row);
  return `<img class="${className}" src="/static/images/${file}" alt="Ảnh cảm hứng: ${label}" loading="lazy" width="600" height="400">`;
};

let portfolio;
let snapshot,
  routeVersion = 0,
  listVersion = 0,
  searchTimer,
  loading = false;
const filters = {
  search: '',
  status: '',
  group: '',
  owned: false,
  page: 1,
  mode: 'shelf',
};
let listResult;
try {
  const mode = localStorage.getItem('koc-campaign-layout');
  if (['shelf', 'gallery', 'list', 'board', 'timeline'].includes(mode))
    filters.mode = mode;
  const theme = localStorage.getItem('koc-theme');
  if (['light', 'dark', 'forest'].includes(theme))
    document.documentElement.dataset.theme = theme;
} catch {}

function route() {
  const current = workbenchRoute(location.hash);
  if (current) return { ...current, id: null, workbench: true };
  const [path, query = ''] = location.hash.replace(/^#\/?/, '').split('?');
  const parts = path.split('/');
  if (parts[0] === 'campaigns' && parts[1]) {
    return {
      ...workbenchRoute(campaignDestination(parts[1], parts[2])),
      workbench: true,
      id: null,
    };
  }
  const view = ['campaigns', 'notifications'].includes(parts[0])
    ? parts[0]
    : 'overview';
  return {
    view,
    id: view === 'campaigns' ? parts[1] : null,
    layout: new URLSearchParams(query).get('view'),
    campaignId: new URLSearchParams(query).get('campaign') || '',
  };
}

function updateShell() {
  const current = route();
  const keepDashboard =
    (!current.workbench && current.view === 'overview') ||
    (current.workbench && current.view === 'campaign' && current.tab === 'dashboard');
  document.body.classList.toggle('product-ux-surface', !keepDashboard);
  toolMenu.update(current);
  document.querySelectorAll('[data-studio-view]').forEach((nav) => {
    const active =
      nav.dataset.studioView ===
      (['campaign', 'new-campaign', 'edit-campaign'].includes(current.view)
        ? 'campaigns'
        : current.view);
    if (active) nav.setAttribute('aria-current', 'page');
    else nav.removeAttribute('aria-current');
  });
  const count = snapshot.notifications.filter((row) => !row.read_at).length;
  const unread = document.querySelector('#studio-unread');
  unread.textContent = count;
  unread.hidden = !count;
  document.title = `${groups[current.view]?.title || { overview: 'Không gian của tôi', notifications: 'Thông báo', account: 'Tài khoản', 'new-campaign': 'Tạo chiến dịch', 'edit-campaign': 'Chỉnh sửa bản nháp', campaigns: 'Chiến dịch' }[current.view]} | KOC.AI`;
}

const shelf = (rows, compact = false) =>
  campaignShelf(
    rows,
    {
      badge,
      url: link,
      brand,
      edit: editIcon,
      collection: snapshot?.company.id,
      catalog: [...(snapshot?.campaigns || []), ...(portfolio?.items || [])],
    },
    compact,
  );

function editIcon(row, extra = '') {
  return canEditCampaign(row, snapshot?.profile)
    ? `<a class="studio-icon ${extra}" href="${editCampaignUrl(row.id)}" title="Sửa bản nháp" aria-label="Sửa bản nháp ${e(row.name)}"><i data-lucide="pencil"></i></a>`
    : '';
}

function card(row) {
  const tab = [
    'waiting_approval',
    'waiting_high_approval',
    'revision_required',
  ].includes(row.status)
    ? 'approval'
    : row.status === 'running'
      ? 'content'
      : 'brief';
  return `<article class="campaign-tile card" data-tone="${statusLabels[row.status]?.[1] || 'lavender'}"><a href="${link(row.id)}" class="campaign-cover" aria-label="Xem chiến dịch ${e(row.name)}">${image(row)}<span class="cover-caption">Ảnh cảm hứng</span></a>${editIcon(row, 'campaign-edit')}<div class="campaign-tile-body"><div class="campaign-byline"><span>${e(brand(row))}</span>${badge(row.status)}</div><h3><a href="${link(row.id)}">${e(row.name)}</a></h3><p>${e(row.objective || 'Chưa có mục tiêu.')}</p><div class="campaign-facts"><span><i data-lucide="calendar-days"></i>${date(row.start_date)}</span><span>${money(row.total_budget_million)}</span></div><div class="campaign-tile-actions"><a class="studio-text-button" href="${link(row.id)}">Bảng điều khiển<i data-lucide="arrow-up-right"></i></a><a class="studio-icon" href="#/new-campaign?source=${row.id}" title="Nhân bản cấu hình" aria-label="Nhân bản cấu hình ${e(row.name)}"><i data-lucide="copy-plus"></i></a></div><a class="campaign-next" href="${link(row.id, tab)}">${tab === 'approval' ? 'Xem hồ sơ duyệt' : tab === 'content' ? 'Xem lịch nội dung' : 'Xem brief'}<i data-lucide="arrow-up-right"></i></a></div></article>`;
}

function library() {
  main.innerHTML = `<div class="campaign-library"><header class="studio-page-heading clay-illustrated-heading"><div><p class="studio-eyebrow">${e(snapshot.company.name)}</p><h1>Kệ chiến dịch</h1><p class="campaign-library-description">Những ý tưởng đang thành hình. Chọn một bìa để tiếp tục.</p></div>${clayIllustration('campaigns')}<div class="studio-heading-actions"><button type="button" class="studio-icon" data-action="refresh" title="Cập nhật dữ liệu" aria-label="Cập nhật dữ liệu"><i data-lucide="refresh-cw"></i></button><a class="studio-command btn" href="#/new-campaign"><i data-lucide="plus"></i>Tạo chiến dịch</a></div></header><div class="campaign-toolbar"><label class="studio-search"><i data-lucide="search"></i><span class="sr-only">Tìm tên chiến dịch</span><input type="search" id="campaign-search" maxlength="100" placeholder="Tìm tên chiến dịch..." value="${e(filters.search)}"></label><label class="campaign-view-choice" for="campaign-layout">Cách xem<select id="campaign-layout">${[
    ['shelf', 'Kệ trưng bày'],
    ['gallery', 'Thẻ chi tiết'],
    ['list', 'Danh sách'],
    ['board', 'Tiến trình'],
    ['timeline', 'Lịch Gantt'],
  ]
    .map(
      ([mode, title]) =>
        `<option value="${mode}" ${filters.mode === mode ? 'selected' : ''}>${title}</option>`,
    )
    .join('')}</select></label></div>
    <details class="campaign-filter-details" ${filters.status || filters.owned ? 'open' : ''}><summary><i data-lucide="sliders-horizontal"></i>Lọc theo trạng thái & người phụ trách</summary><div class="campaign-filter-fields"><label for="campaign-status">Trạng thái<select class="inp" id="campaign-status"><option value="">Tất cả trạng thái</option>${campaignStates.map((state) => `<option value="${state}" ${state === filters.status ? 'selected' : ''}>${statusLabels[state][0]}</option>`).join('')}</select></label><label class="studio-check"><input type="checkbox" id="campaign-owned" ${filters.owned ? 'checked' : ''}>Tôi phụ trách</label><button class="studio-text-button" data-action="clear-campaign-filters">Xóa bộ lọc</button></div></details>
    <div id="campaign-results" aria-live="polite"></div><footer class="studio-pagination"><span id="campaign-total"></span><div><button class="studio-icon" type="button" data-action="previous" title="Trang trước" aria-label="Trang trước"><i data-lucide="chevron-left"></i></button><span id="campaign-page"></span><button class="studio-icon" type="button" data-action="next" title="Trang sau" aria-label="Trang sau"><i data-lucide="chevron-right"></i></button></div></footer><details class="campaign-overview"><summary>Tổng quan danh mục</summary><div id="campaign-portfolio-summary"></div></details></div>`;
  main.querySelector('.campaign-toolbar').insertAdjacentHTML(
    'afterend',
    `<div class="campaign-group-filters" role="group" aria-label="Nhóm trạng thái">${[
      ['', 'Tất cả'],
      ['active', 'Đang làm'],
      ['pending', 'Chờ duyệt'],
      ['finished', 'Hoàn thành'],
    ]
      .map(
        ([id, title]) =>
          `<button class="btn o s" data-campaign-group="${id}" aria-pressed="${filters.group === id}">${title}</button>`,
      )
      .join('')}</div>`,
  );
  loadCampaigns();
}

function paintCampaigns() {
  const target = document.querySelector('#campaign-results');
  if (!target || !listResult) return;
  releaseCampaignShelves(target);
  const rows =
    filters.mode === 'timeline' && portfolio
      ? filterPortfolio(portfolio.items, filters, snapshot.profile)
      : listResult.items;
  const footer = main.querySelector('.studio-pagination');
  footer.querySelector('div').hidden = filters.mode === 'timeline';
  if (filters.mode === 'timeline')
    document.querySelector('#campaign-total').textContent =
      `${number(rows.length)} chiến dịch trên toàn bộ danh mục phù hợp bộ lọc`;
  else
    document.querySelector('#campaign-total').textContent =
      `${listResult.total ? (listResult.page - 1) * 12 + 1 : 0}–${Math.min(listResult.page * 12, listResult.total)} / ${number(listResult.total)} chiến dịch`;
  if (!rows.length)
    target.innerHTML = empty('Chưa có chiến dịch phù hợp.', 'search');
  else if (filters.mode === 'list') {
    target.innerHTML = `<div class="studio-table-scroll card" tabindex="0" role="region" aria-label="Danh sách chiến dịch"><table class="studio-table"><thead><tr><th>Chiến dịch</th><th>Trạng thái</th><th>Ngân sách</th><th>Thời gian</th><th><span class="sr-only">Chi tiết</span></th></tr></thead><tbody>${rows.map((row) => `<tr><td><a class="campaign-list-name" href="${link(row.id)}">${image(row)}<span><b>${e(row.name)}</b><small>${e(brand(row))}</small></span></a></td><td>${badge(row.status)}</td><td>${money(row.total_budget_million)}</td><td>${date(row.start_date)}<small class="studio-muted">${date(row.end_date)}</small></td><td><a class="studio-icon" href="${link(row.id)}" title="Xem chiến dịch" aria-label="Xem ${e(row.name)}"><i data-lucide="arrow-up-right"></i></a></td></tr>`).join('')}</tbody></table></div>`;
    target.querySelectorAll('tbody tr').forEach((element, index) => {
      const cell = element.lastElementChild;
      const row = rows[index],
        finance = portfolio?.items.find((c) => c.id === row.id)?.finance;
      cell.innerHTML = `<div class="campaign-row-actions">${cell.innerHTML}${editIcon(row)}<a class="studio-icon" href="#/new-campaign?source=${row.id}" title="Nhân bản cấu hình" aria-label="Nhân bản cấu hình ${e(row.name)}"><i data-lucide="copy-plus"></i></a>${row.owner_id === snapshot.profile.id && planningStates.includes(row.status) ? `<button class="studio-icon" data-catalog-schedule="${row.id}" title="Đổi lịch chiến dịch" aria-label="Đổi lịch ${e(row.name)}"><i data-lucide="calendar-cog"></i></button>` : ''}</div>`;
      element.children[2].insertAdjacentHTML(
        'afterend',
        `<td>${finance ? money(Number(finance.commitment_million) + Number(finance.expenses_million)) : 'Chưa tải'}</td><td>${finance?.readiness_percent != null ? finance.readiness_percent + '%' : 'Chưa tải'}</td>`,
      );
      element
        .querySelector('.campaign-list-name small')
        .insertAdjacentHTML(
          'beforeend',
          `<br>${e(row.metadata?.planning?.platform || 'Chưa đặt nền tảng')}`,
        );
    });
    target
      .querySelector('thead th:nth-child(3)')
      .insertAdjacentHTML(
        'afterend',
        '<th>Cam kết & chi phí</th><th>Sẵn sàng</th>',
      );
    target
      .querySelector('.studio-table')
      .classList.add('campaign-catalog-table');
  } else if (filters.mode === 'timeline') {
    target.innerHTML = portfolio
      ? timeline(rows, snapshot.profile)
      : '<p class="wb tint-d">Chưa tải được toàn bộ lịch trình. Hãy thử tải lại.</p>';
  } else if (filters.mode === 'board') {
    const groups = [
      [
        'Chuẩn bị',
        'lavender',
        ['draft', 'planning', 'revision_required', 'rejected'],
      ],
      ['Chọn người', 'peach', ['koc_search', 'shortlisted', 'negotiating']],
      [
        'Phê duyệt',
        'yellow',
        ['waiting_approval', 'waiting_high_approval', 'approved'],
      ],
      ['Triển khai', 'mint', ['running', 'completed', 'analyzed', 'closed']],
    ];
    target.innerHTML = `<div class="studio-board" tabindex="0" role="region" aria-label="Tiến trình chiến dịch">${groups
      .map(([title, tone, states]) => {
        const items = rows.filter((row) => states.includes(row.status));
        return `<section class="studio-board-column" data-tone="${tone}"><h2>${title}<span>${items.length}</span></h2>${items.map(card).join('') || '<p class="board-empty">Chưa có chiến dịch</p>'}</section>`;
      })
      .join('')}</div>`;
  } else if (filters.mode === 'shelf') {
    target.innerHTML = shelf(rows);
  } else
    target.innerHTML = `<div class="campaign-gallery">${rows.map(card).join('')}</div>`;
  mountCampaignShelves(target);
  target.querySelectorAll('.campaign-tile').forEach((tile, index) => {
    const id =
      tile.querySelector('.campaign-edit')?.href ||
      tile.querySelector('h3 a')?.href;
    const row = rows.find((r) => id?.includes(r.id)) || rows[index];
    tile
      .querySelector('.campaign-facts')
      ?.insertAdjacentHTML('afterend', campaignHealth(row, portfolio));
  });
  icons();
}

async function loadCampaigns() {
  const target = document.querySelector('#campaign-results');
  if (!target) return;
  releaseCampaignShelves(target);
  listResult = null;
  const request = ++listVersion,
    version = routeVersion;
  target.innerHTML = spinner();
  target.setAttribute('aria-busy', 'true');
  document
    .querySelectorAll('[data-action="previous"],[data-action="next"]')
    .forEach((item) => {
      item.disabled = true;
    });
  icons();
  try {
    const query = new URLSearchParams({
      search: filters.search,
      status: filters.status,
      group: filters.group,
      owned: filters.owned,
      page: filters.page,
      page_size: 12,
    });
    const [catalog, totals] = await Promise.allSettled([
      api(`/api/v1/studio/campaigns?${query}`),
      api('/api/v1/studio/portfolio'),
    ]);
    if (request !== listVersion || version !== routeVersion) return;
    if (catalog.status === 'rejected') throw catalog.reason;
    if (totals.status === 'rejected' && totals.reason.status === 401) throw totals.reason;
    portfolio = totals.status === 'fulfilled' ? totals.value : null;
    document.querySelector('#campaign-portfolio-summary').innerHTML = portfolio
      ? portfolioMetrics(portfolio) : '';
    const data = catalog.value;
    listResult = data;
    filters.page = data.page;
    document.querySelector('#campaign-total').textContent =
      `${data.total ? (data.page - 1) * 12 + 1 : 0}–${Math.min(data.page * 12, data.total)} / ${number(data.total)} chiến dịch`;
    document.querySelector('#campaign-page').textContent =
      `Trang ${data.page} / ${Math.max(1, Math.ceil(data.total / 12))}`;
    document.querySelector('[data-action="previous"]').disabled =
      data.page <= 1;
    document.querySelector('[data-action="next"]').disabled =
      data.page * 12 >= data.total;
    paintCampaigns();
  } catch (error) {
    if (request !== listVersion || version !== routeVersion) return;
    if (error.status === 401) {
      location.assign('/auth/login');
      return;
    }
    target.innerHTML = `${empty(error.message, 'circle-alert')}<button type="button" class="studio-command btn" data-action="retry-list"><i data-lucide="refresh-cw"></i>Thử lại</button>`;
    document.querySelector('#campaign-total').textContent = '';
    icons();
  } finally {
    if (request === listVersion && version === routeVersion)
      target.removeAttribute('aria-busy');
  }
}

function render() {
  if (!snapshot) return;
  workbench.cancel();
  homeDashboard.cancel();
  ++routeVersion;
  const current = route();
  ++listVersion;
  clearTimeout(searchTimer);
  updateShell();
  if (current.workbench) workbench.render(current, snapshot);
  else if (current.view === 'campaigns') {
    if (
      ['shelf', 'gallery', 'list', 'board', 'timeline'].includes(current.layout)
    )
      filters.mode = current.layout;
    library();
  } else if (current.view === 'notifications')
    workbench.renderNotifications(snapshot);
  else homeDashboard.render(snapshot, (rows) => shelf(rows, true));
  icons();
}

async function load() {
  if (loading) return;
  loading = true;
  showError('', '#studio-error');
  document.querySelectorAll('[data-action="refresh"]').forEach((button) => {
    button.disabled = true;
  });
  const current = route();
  if (current.view === 'overview' && !current.workbench) {
    api('/api/v1/studio/home').catch(() => {});
    api('/api/v1/operations').catch(() => {});
  }
  try {
    snapshot = await api('/api/v1/studio');
    render();
  } catch (error) {
    if (error.status === 401) {
      location.assign('/auth/login');
      return;
    }
    snapshot = null;
    ++routeVersion;
    ++listVersion;
    main.innerHTML = `${empty('Chưa mở được không gian làm việc.', 'circle-alert')}<button class="studio-command btn" type="button" data-action="refresh"><i data-lucide="refresh-cw"></i>Thử lại</button>`;
    showError(error.message, '#studio-error');
    icons();
  } finally {
    loading = false;
    document.querySelectorAll('[data-action="refresh"]').forEach((button) => {
      button.disabled = false;
    });
  }
}

document.addEventListener('click', async (event) => {
  if (!event.target.closest('#studio-account')) accountMenu.open = false;
  const action = event.target.closest('[data-action]')?.dataset.action;
  if (action === 'refresh') load();
  if (action === 'retry-list') loadCampaigns();
  if (action === 'clear-campaign-filters') {
    Object.assign(filters, {
      search: '',
      status: '',
      group: '',
      owned: false,
      page: 1,
    });
    document.querySelector('#campaign-search').value = '';
    document.querySelector('#campaign-status').value = '';
    document.querySelector('#campaign-owned').checked = false;
    main
      .querySelectorAll('[data-campaign-group]')
      .forEach((button) =>
        button.setAttribute(
          'aria-pressed',
          String(button.dataset.campaignGroup === ''),
        ),
      );
    clearTimeout(searchTimer);
    loadCampaigns();
  }
  if (action === 'search') {
    if (route().view !== 'campaigns' || route().id) {
      location.hash = '/campaigns';
    } else document.querySelector('#campaign-search')?.focus();
    setTimeout(() => document.querySelector('#campaign-search')?.focus(), 50);
  }
  if (action === 'previous' || action === 'next') {
    filters.page += action === 'next' ? 1 : -1;
    loadCampaigns();
  }
  const group = event.target.closest('[data-campaign-group]');
  if (group) {
    filters.group = group.dataset.campaignGroup;
    filters.status = '';
    filters.page = 1;
    main.querySelector('#campaign-status').value = '';
    main
      .querySelectorAll('[data-campaign-group]')
      .forEach((b) => b.setAttribute('aria-pressed', String(b === group)));
    loadCampaigns();
  }
  const schedule = event.target.closest('[data-catalog-schedule]');
  if (schedule && !schedule.disabled) {
    const version = routeVersion;
    schedule.disabled = true;
    try {
      const flow = await api(
        `/api/v1/studio/campaigns/${schedule.dataset.catalogSchedule}/workflow`,
      );
      if (version !== routeVersion) return;
      workbench.campaignActions.bind(
        {
          flow,
          campaign: flow.campaign,
          today: snapshot.today,
          profileId: snapshot.profile.id,
        },
        async () => {
          workbench.clear();
          await loadCampaigns();
        },
      );
      workbench.campaignActions.open('schedule');
    } catch (error) {
      toast(error.message);
    } finally {
      schedule.disabled = false;
    }
  }
  const theme = event.target.closest('[data-theme]');
  if (theme) {
    document.documentElement.dataset.theme = theme.dataset.theme;
    try {
      localStorage.setItem('koc-theme', theme.dataset.theme);
    } catch {}
  }
});
document.addEventListener('input', (event) => {
  if (event.target.id !== 'campaign-search') return;
  filters.search = event.target.value;
  filters.page = 1;
  ++listVersion;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadCampaigns, 300);
});
document.addEventListener('change', (event) => {
  if (event.target.id === 'campaign-layout') {
    filters.mode = event.target.value;
    try {
      localStorage.setItem('koc-campaign-layout', filters.mode);
    } catch {}
    paintCampaigns();
    return;
  }
  if (!['campaign-status', 'campaign-owned'].includes(event.target.id)) return;
  filters.status = document.querySelector('#campaign-status').value;
  if (event.target.id === 'campaign-status') {
    filters.group = '';
    main
      .querySelectorAll('[data-campaign-group]')
      .forEach((b) =>
        b.setAttribute('aria-pressed', String(b.dataset.campaignGroup === '')),
      );
  }
  filters.owned = document.querySelector('#campaign-owned').checked;
  filters.page = 1;
  clearTimeout(searchTimer);
  loadCampaigns();
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && accountMenu.open) {
    accountMenu.open = false;
    accountMenu.querySelector('summary').focus();
  }
});
document.querySelector('#logout').addEventListener('click', async (event) => {
  if (
    !workbench.ai.canLeave() ||
    !workbench.wizard.canLeave(false) ||
    !workbench.campaignActions.canLeave(false) ||
    !workbench.scenarios.canLeave(false) ||
    !workbench.kocs.canLeave(false) ||
    !workbench.manual.forms.canLeave() ||
    !workbench.manual.imports.canLeave() ||
    !workbench.personalForms.canLeave()
  )
    return;
  const button = event.currentTarget;
  busy(button, true, 'Đang đăng xuất...');
  try {
    const result = await api('/api/v1/auth/logout', { method: 'POST' });
    workbench.wizard.reset();
    workbench.campaignActions.close(true);
    location.assign(result.redirect);
  } catch (error) {
    toast(error.message);
  } finally {
    busy(button, false);
  }
});
let routeIndex = Number.isInteger(history.state?.kocRouteIndex)
  ? history.state.kocRouteIndex
  : 0;
let acceptedHash = location.hash,
  restoringRoute = false;
history.replaceState({ ...history.state, kocRouteIndex: routeIndex }, '');
document.addEventListener(
  'click',
  (event) => {
    const anchor = event.target.closest('a[href]');
    if (anchor?.classList.contains('skip-link')) {
      event.preventDefault();
      const target = document.getElementById('main');
      target.tabIndex = -1;
      target.focus();
      return;
    }
    if (
      !anchor ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      anchor.target === '_blank' ||
      anchor.hasAttribute('download')
    )
      return;
    const target = new URL(anchor.href, location.href);
    if (
      target.origin === location.origin &&
      target.pathname === location.pathname &&
      target.search === location.search &&
      target.hash !== location.hash &&
      (!workbench.ai.canLeave() ||
        !workbench.wizard.canLeave() ||
        !workbench.campaignActions.canLeave() ||
        !workbench.scenarios.canLeave() ||
        !workbench.kocs.canLeave() ||
        !workbench.manual.forms.canLeave() ||
        !workbench.manual.imports.canLeave() ||
        !workbench.personalForms.canLeave())
    )
      event.preventDefault();
  },
  true,
);
window.addEventListener('campaign-changed', async () => {
  portfolio = null;
  try {
    snapshot = await api('/api/v1/studio');
    updateShell();
  } catch {}
});
window.addEventListener('campaign-panel-changed', () => {
  acceptedHash = location.hash;
});
window.addEventListener('hashchange', () => {
  if (restoringRoute) {
    restoringRoute = false;
    return;
  }
  const targetIndex = history.state?.kocRouteIndex;
  const traversing =
    Number.isInteger(targetIndex) && targetIndex !== routeIndex;
  if (
    !workbench.ai.canLeave() ||
    !workbench.wizard.canLeave() ||
    !workbench.campaignActions.canLeave() ||
    !workbench.scenarios.canLeave() ||
    !workbench.kocs.canLeave() ||
    !workbench.manual.forms.canLeave() ||
    !workbench.manual.imports.canLeave() ||
    !workbench.personalForms.canLeave()
  ) {
    if (traversing) {
      restoringRoute = true;
      history.go(routeIndex - targetIndex);
    } else
      history.replaceState(
        { ...history.state, kocRouteIndex: routeIndex },
        '',
        location.pathname + location.search + acceptedHash,
      );
    return;
  }
  routeIndex = traversing ? targetIndex : routeIndex + 1;
  acceptedHash = location.hash;
  history.replaceState({ ...history.state, kocRouteIndex: routeIndex }, '');
  accountMenu.open = false;
  render();
  window.scrollTo({ top: 0, behavior: 'instant' });
});
load();
