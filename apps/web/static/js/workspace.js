import {
  api,
  busy,
  escape as e,
  icons,
  initializeUI,
  showError,
  toast,
} from './ui.js';
import { CampaignReview } from './marketing/campaign-review.js';
import { RoleWorkspace, operationViews } from './role-workspace.js';
import { RoleOverview } from './role-overview.js';

initializeUI();
const content = document.querySelector('#workspace-content');
const campaignReview = new CampaignReview(content);
const operations = new RoleWorkspace(content);
const roleOverview = new RoleOverview(content);
const dialog = document.querySelector('#review-dialog');
let snapshot;
let view = 'overview';
let disposeMembers;
let renderVersion = 0;
const roles = {
  marketing: 'Marketing',
  marketing_manager: 'Quản lý Marketing',
  business_admin: 'Quản trị doanh nghiệp',
  system_admin: 'Admin hệ thống',
};
const statuses = {
  pending_review: ['Chờ xét duyệt', 'd'],
  active: ['Đã duyệt', 'c'],
  rejected: ['Từ chối', 'e'],
  suspended: ['Tạm khoá', 'e'],
  draft: ['Bản nháp', 'a'],
  planning: ['Lập kế hoạch', 'a'],
  koc_search: ['Tìm KOC', 'f'],
  shortlisted: ['Đã chọn KOC', 'c'],
  negotiating: ['Đàm phán', 'b'],
  waiting_approval: ['Chờ duyệt', 'd'],
  waiting_high_approval: ['Chờ duyệt cấp cao', 'd'],
  approved: ['Đã duyệt', 'c'],
  running: ['Đang chạy', 'c'],
  completed: ['Hoàn thành', 'c'],
  analyzed: ['Đã phân tích', 'f'],
  closed: ['Đã đóng', 'a'],
  revision_required: ['Cần bổ sung', 'b'],
};
const date = (value) =>
  value
    ? new Intl.DateTimeFormat('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }).format(
        new Date(value),
      )
    : '—';
const number = (value) => new Intl.NumberFormat('vi-VN').format(value || 0);
const chip = (status) => {
  const [label, color] = statuses[status] || [status, 'a'];
  return `<span class="chip tint-${color}">${e(label)}</span>`;
};
const heading = (title, subtitle = '') =>
  `<div class="top"><div><h1>${e(title)}</h1>${subtitle ? `<p>${e(subtitle)}</p>` : ''}</div></div>`;
const welcomeBanner = (title, description) =>
  `<section class="clay-role-welcome"><div><span class="clay-pill"><i data-lucide="sparkles" aria-hidden="true"></i>MỌI THỨ Ở ĐÚNG CHỖ</span><h2>${e(title)}</h2><p>${e(description)}</p></div><div class="clay-role-art" aria-hidden="true"><img class="clay-character-woman" src="/static/images/clay-creator-v1.png" alt="" width="1536" height="1024"><img class="clay-character-man" src="/static/images/clay-creator-male-v1.png" alt="" width="1536" height="1024"></div></section>`;
const empty = (message, icon = 'inbox') =>
  `<div class="empty-state"><i data-lucide="${icon}"></i><div>${e(message)}</div></div>`;
const kpis = (items) =>
  `<div class="grid g4 mar">${items.map(([label, value, detail, color]) => `<div class="card kpi tint-${color}"><span>${e(label)}</span><div class="n">${e(value)}</div><small>${e(detail)}</small></div>`).join('')}</div>`;

function hashView() {
  const target = location.hash.slice(2).split('?')[0];
  if (['ai-retraining', 'ai-monitoring'].includes(target) &&
      document.querySelector(`[data-view="${target}"]`)) return target;
  if (location.hash.startsWith('#/campaign/') &&
      ['marketing_manager', 'business_admin'].includes(snapshot?.profile.role))
    return 'campaign-review';
  return null;
}

function applicationsTable() {
  const rows = snapshot.applications || [];
  if (!rows.length) return empty('Chưa có hồ sơ đăng ký doanh nghiệp.');
  return `<div class="tb"><table><thead><tr><th>Doanh nghiệp</th><th>MST</th><th>Ngày nộp</th><th>Trạng thái</th><th></th></tr></thead><tbody>${rows.map((row) => `<tr><td><b>${e(row.company_name)}</b></td><td>${e(row.tax_code)}</td><td>${date(row.created_at)}</td><td>${chip(row.status)}</td><td><button class="btn o s" data-review="${e(row.id)}">Xem hồ sơ</button></td></tr>`).join('')}</tbody></table></div>`;
}

function campaignTable() {
  const rows = snapshot.campaigns || [];
  if (!rows.length) return empty('Chưa có chiến dịch.', 'megaphone');
  return `<div class="tb"><table><thead><tr><th>Tên chiến dịch</th><th>Ngân sách</th><th>Giai đoạn</th><th>Thời gian</th></tr></thead><tbody>${rows.map((row) => `<tr><td><b>${e(row.name)}</b></td><td>${number(row.total_budget_million)} triệu</td><td>${chip(row.status)}</td><td>${date(row.start_date)} – ${date(row.end_date)}</td></tr>`).join('')}</tbody></table></div>`;
}

function companyDetails() {
  const company = snapshot.company;
  if (!company) return empty('Chưa có thông tin doanh nghiệp.');
  return `<dl class="review-details">${[
    ['Tên doanh nghiệp', company.name],
    ['Tên pháp lý', company.legal_name],
    ['Mã số thuế', company.tax_code],
    ['Ngành hàng', company.industry],
    ['Email', company.email],
    ['Điện thoại', company.phone],
    ['Địa chỉ', company.address],
  ]
    .map(([label, value]) => `<dt>${e(label)}</dt><dd>${e(value || '—')}</dd>`)
    .join('')}</dl>`;
}

function onboarding() {
  const application = snapshot.application;
  if (!application)
    return (
      heading('Hoàn tất đăng ký doanh nghiệp', snapshot.profile.email) +
      `<div class="card"><h3>Email đã được xác minh</h3><p>Bạn chưa nộp hồ sơ doanh nghiệp.</p><a class="btn" href="/auth/register">Hoàn tất hồ sơ</a></div>`
    );
  return (
    heading(application.company_name, `Mã hồ sơ: ${application.id}`) +
    `<div class="card">${chip(application.status)}<div class="life mar"><span class="dn">Đã nộp</span><span class="${application.status === 'pending_review' ? 'cu' : 'dn'}">Đang xét duyệt</span><span class="${application.status !== 'pending_review' ? 'cu' : ''}">Có kết quả</span></div><p>${application.status === 'pending_review' ? 'Hồ sơ đang chờ Admin hệ thống đối chiếu giấy tờ.' : 'Hồ sơ đã có kết quả xét duyệt.'}</p>${application.review_note ? `<div class="wb tint-e"><b>Lý do từ quản trị:</b> ${e(application.review_note)}</div>` : ''}<dl class="review-details"><dt>Ngày nộp</dt><dd>${date(application.created_at)}</dd><dt>Email doanh nghiệp</dt><dd>${e(application.email)}</dd><dt>Mã số thuế</dt><dd>${e(application.tax_code)}</dd></dl><button class="btn o" data-refresh><i data-lucide="refresh-cw"></i>Cập nhật trạng thái</button></div>`
  );
}

function overview() {
  const profile = snapshot.profile;
  if (snapshot.mode === 'onboarding') return onboarding();
  if (snapshot.mode === 'system_admin')
    return (
      heading(
        'Xét duyệt doanh nghiệp',
        `Chào ${profile.full_name}, đây là không gian quản trị hệ thống.`,
      ) +
      welcomeBanner('Một nền tảng, nhiều kết nối.', 'Theo dõi hồ sơ, doanh nghiệp và dữ liệu trong không gian quản trị của bạn.') +
      kpis([
        [
          'Hồ sơ chờ duyệt',
          number(snapshot.stats.pending),
          'Đăng ký doanh nghiệp',
          'd',
        ],
        ['Doanh nghiệp', number(snapshot.stats.companies), 'Đã được tạo', 'a'],
        ['Người dùng', number(snapshot.stats.users), 'Hồ sơ tài khoản', 'c'],
        ['Thông báo', number(snapshot.notifications.length), 'Gần đây', 'f'],
      ]) +
      `<div class="card mar"><h3>Hồ sơ đăng ký</h3>${applicationsTable()}</div>`
    );
  const intro =
    snapshot.mode === 'marketing'
      ? `Chào ${profile.full_name}, hôm nay kể chuyện gì?`
      : `Chào ${profile.full_name}`;
  const banner = welcomeBanner('Cả đội cùng một nhịp.', 'Nhìn rõ ưu tiên, theo dõi chiến dịch và đưa ra quyết định có cơ sở.');
  return (
    heading(intro, `${snapshot.company.name} · ${roles[profile.role]}`) +
    banner +
    kpis([
      [
        'Chiến dịch chạy',
        number(snapshot.stats.running),
        'Đang triển khai',
        'a',
      ],
      [
        'Hồ sơ chờ duyệt',
        number(snapshot.stats.pending),
        'Phê duyệt chiến dịch',
        'd',
      ],
      ['Cảnh báo mở', number(snapshot.stats.risks), 'Cần theo dõi', 'e'],
      ['Nhân sự', number(snapshot.members.length), 'Trong doanh nghiệp', 'c'],
    ]) +
    `<div class="card mar"><h3>Chiến dịch gần đây</h3>${campaignTable()}</div>`
  );
}

function render() {
  if (!snapshot) return;
  const keepDashboard = view === 'overview' && snapshot.mode !== 'onboarding';
  document.body.classList.toggle('product-ux-surface', !keepDashboard);
  disposeMembers?.();
  disposeMembers = null;
  const version = ++renderVersion;
  document
    .querySelectorAll('[data-view]')
    .forEach((button) =>
      button.classList.toggle('on', button.dataset.view === view),
    );
  document.querySelectorAll('.workspace-nav-group').forEach((group) => {
    group.open = !!group.querySelector('.nv.on');
  });
  showError('', '#workspace-error');
  campaignReview.cancel();
  operations.cancel();
  roleOverview.cancel();
  if (
    view === 'campaign-review' &&
    ['marketing_manager', 'business_admin'].includes(snapshot.profile.role)
  ) {
    campaignReview.render(snapshot);
  } else if (operationViews.has(view) && snapshot.mode !== 'onboarding') {
    operations.render(view, snapshot);
  } else if (view === 'applications')
    content.innerHTML =
      heading(
        'Xét duyệt đăng ký',
        'Đối chiếu hồ sơ trước khi cấp tài khoản doanh nghiệp.',
      ) + `<div class="card">${applicationsTable()}</div>`;
  else if (view === 'notifications')
    content.innerHTML =
      heading('Thông báo') +
      (snapshot.notifications.length
        ? snapshot.notifications
            .map(
              (row) =>
                `<article class="card mar"><h3>${e(row.title)}</h3><p>${e(row.body)}</p><small>${date(row.created_at)}</small></article>`,
            )
            .join('')
        : `<div class="card">${empty('Chưa có thông báo.', 'bell')}</div>`);
  else if (view === 'company')
    content.innerHTML =
      heading('Thông tin doanh nghiệp') +
      `<div class="card">${companyDetails()}</div>`;
  else if (view === 'members' && snapshot.profile.role === 'business_admin') {
    content.innerHTML = '<div class="loading-state">Đang tải nhân sự...</div>';
    import(document.querySelector('.app').dataset.membersModule)
      .then(({ mountMembers }) => {
        if (version === renderVersion)
          disposeMembers = mountMembers(content, snapshot.company);
      })
      .catch(() => {
        if (version === renderVersion)
          content.innerHTML = `${empty('Chưa tải được giao diện nhân sự.')}<button class="btn o" data-refresh><i data-lucide="refresh-cw"></i>Thử lại</button>`;
        icons();
      });
  } else if (view === 'overview' && snapshot.mode !== 'onboarding') {
    roleOverview.render(snapshot);
  } else content.innerHTML = overview();
  icons();
}

async function load() {
  // Start overview reads together instead of waiting for the dashboard response first.
  const shell = document.querySelector('.app');
  if (view === 'overview' && shell.dataset.workspaceActive === 'true' && !location.hash.startsWith('#/campaign/')) {
    api('/api/v1/operations').catch(() => {});
    if (['marketing_manager', 'business_admin'].includes(shell.dataset.role))
      api('/api/v1/studio/portfolio').catch(() => {});
  }
  try {
    snapshot = await api('/api/v1/dashboard');
    view = hashView() || view;
    if (snapshot.profile.role !== document.querySelector('.app').dataset.role) {
      location.reload();
      return;
    }
    render();
  } catch (error) {
    if (error.status === 401) {
      location.assign('/auth/login');
      return;
    }
    content.innerHTML = `<div class="card">${empty('Chưa tải được dữ liệu.')}<button class="btn o" data-refresh><i data-lucide="refresh-cw"></i>Thử lại</button></div>`;
    showError(error.message, '#workspace-error');
    icons();
  }
}

function openReview(id) {
  const row = snapshot.applications.find((item) => item.id === id);
  if (!row) return;
  document.querySelector('#review-content').innerHTML =
    `<h3>${e(row.company_name)}</h3><p>${chip(row.status)}</p><dl class="review-details">${[
      ['Mã số thuế', row.tax_code],
      ['Địa chỉ', row.address],
      ['Email doanh nghiệp', row.email],
      ['Điện thoại', row.phone],
      ['Người đại diện', row.representative_name],
      ['Chức danh', row.representative_position],
      ['CCCD', '••••••••' + (row.identity_last4 || '')],
    ]
      .map(
        ([label, value]) => `<dt>${e(label)}</dt><dd>${e(value || '—')}</dd>`,
      )
      .join('')}</dl><h3 class="mar">Giấy tờ</h3>${Object.entries(
      row.documents || {},
    )
      .map(
        ([key, document]) =>
          `<div class="wb upload-row"><div><b>${e(document.label || key)}</b><small>${e(document.name)}</small></div><button type="button" class="btn o s" data-document="${e(key)}" data-application="${e(row.id)}">Mở tệp</button></div>`,
      )
      .join(
        '',
      )}${row.status === 'pending_review' ? `<form id="review-form" data-application="${e(row.id)}"><label class="checkbox-row"><input type="checkbox" name="tax_checked">Đã đối chiếu mã số thuế và tên pháp lý doanh nghiệp</label><label class="checkbox-row"><input type="checkbox" name="documents_checked">Các giấy tờ bắt buộc đã được đối chiếu và hợp lệ</label><label for="review-note">Ghi chú / lý do từ chối</label><textarea id="review-note" class="inp" name="note" maxlength="2000" rows="3"></textarea><div id="review-error" class="form-error mar" role="alert" hidden></div><div class="review-actions"><button class="btn r" type="submit" value="reject">Từ chối</button><button class="btn y" type="submit" value="approve">Phê duyệt</button></div></form>` : `<p>${e(row.review_note || '')}</p>`}`;
  icons();
  dialog.showModal();
}

document.addEventListener('click', async (event) => {
  const nav = event.target.closest('[data-view]');
  if (nav) {
    if (!campaignReview.actions.canLeave() || !operations.canLeave()) return;
    view = nav.dataset.view;
    if (['ai-retraining', 'ai-monitoring'].includes(view))
      history.replaceState(null, '', location.pathname + location.search + '#/' + view);
    else if (view !== 'campaign-review' && hashView())
      history.replaceState(null, '', location.pathname + location.search);
    acceptedCampaignHash = location.hash;
    document
      .querySelectorAll('[data-view]')
      .forEach((item) => item.classList.toggle('on', item === nav));
    document.querySelector('#sidebar').classList.remove('open');
    document
      .querySelector('#menu-toggle')
      .setAttribute('aria-expanded', 'false');
    render();
  }
  if (event.target.closest('[data-refresh]')) await load();
  const review = event.target.closest('[data-review]');
  if (review) openReview(review.dataset.review);
  const doc = event.target.closest('[data-document]');
  if (doc) {
    const tab = window.open('about:blank', '_blank');
    if (tab) tab.opener = null;
    busy(doc, true, 'Đang mở...');
    try {
      const result = await api(
        `/api/v1/admin/registrations/${encodeURIComponent(doc.dataset.application)}/documents/${encodeURIComponent(doc.dataset.document)}`,
        { method: 'POST' },
      );
      if (tab) tab.location = result.url;
      else toast('Hãy cho phép trình duyệt mở cửa sổ để xem giấy tờ.');
    } catch (error) {
      tab?.close();
      toast(error.message);
    } finally {
      busy(doc, false);
    }
  }
});

document.addEventListener('submit', async (event) => {
  const form = event.target.closest('#review-form');
  if (!form) return;
  event.preventDefault();
  const button = event.submitter;
  const data = {
    decision: button.value,
    note: form.elements.note.value.trim(),
    documents_checked: form.elements.documents_checked.checked,
    tax_checked: form.elements.tax_checked.checked,
  };
  if (
    data.decision === 'approve' &&
    (!data.documents_checked || !data.tax_checked)
  ) {
    showError('Cần xác nhận đã đối chiếu MST và giấy tờ.', '#review-error');
    return;
  }
  if (data.decision === 'reject' && !data.note) {
    showError('Vui lòng nhập lý do từ chối.', '#review-error');
    return;
  }
  const buttons = form.querySelectorAll('[type=submit]');
  buttons.forEach((item) => {
    item.disabled = true;
  });
  busy(button, true);
  try {
    const result = await api(
      `/api/v1/admin/registrations/${form.dataset.application}/review`,
      {
        method: 'POST',
        data,
      },
    );
    dialog.close();
    toast(result.message);
    await load();
  } catch (error) {
    showError(error.message, '#review-error');
  } finally {
    busy(button, false);
    buttons.forEach((item) => {
      item.disabled = false;
    });
  }
});

document.querySelector('#logout').addEventListener('click', async (event) => {
  if (!campaignReview.actions.canLeave(false) || !operations.canLeave()) return;
  const button = event.currentTarget;
  busy(button, true, 'Đang đăng xuất...');
  try {
    const result = await api('/api/v1/auth/logout', { method: 'POST' });
    campaignReview.actions.close(true);
    location.assign(result.redirect);
  } catch (error) {
    toast(error.message);
  } finally {
    busy(button, false);
  }
});
document.querySelector('#menu-toggle').addEventListener('click', (event) => {
  const open = document.querySelector('#sidebar').classList.toggle('open');
  event.currentTarget.setAttribute('aria-expanded', String(open));
});

let acceptedCampaignHash = location.hash;
window.addEventListener('hashchange', () => {
  if (!campaignReview.actions.canLeave() || !operations.canLeave()) {
    history.replaceState(
      null,
      '',
      location.pathname + location.search + acceptedCampaignHash,
    );
    return;
  }
  acceptedCampaignHash = location.hash;
  const target = hashView();
  if (target) {
    view = target;
    render();
  }
});
document.addEventListener('click', (event) => {
  if (
    window.innerWidth <= 860 &&
    !event.target.closest('#sidebar,#menu-toggle')
  ) {
    document.querySelector('#sidebar').classList.remove('open');
    document
      .querySelector('#menu-toggle')
      .setAttribute('aria-expanded', 'false');
  }
});
document.querySelectorAll('[data-theme]').forEach((button) =>
  button.addEventListener('click', () => {
    document.documentElement.dataset.theme = button.dataset.theme;
    try {
      localStorage.setItem('koc-theme', button.dataset.theme);
    } catch {}
  }),
);
try {
  const theme = localStorage.getItem('koc-theme');
  if (['light', 'dark', 'forest'].includes(theme))
    document.documentElement.dataset.theme = theme;
} catch {}
load();
