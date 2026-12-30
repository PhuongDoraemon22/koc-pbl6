import { api, busy, escape as e, icons, toast } from './ui.js';

const roles = {
  marketing: 'Marketing',
  marketing_manager: 'Quản lý Marketing',
  business_admin: 'Quản trị doanh nghiệp',
};
const states = {
  active: ['Đang hoạt động', 'success'],
  inactive: ['Đã khóa', 'danger'],
  pending: ['Chờ kích hoạt', 'warning'],
  accepted: ['Đã kích hoạt', 'success'],
  expired: ['Hết hạn', 'danger'],
  revoked: ['Đã thu hồi', ''],
};
const deliveries = {
  manual: 'Chưa gửi email',
  pending: 'Đang gửi email',
  sent: 'Máy chủ email đã nhận',
  failed: 'Gửi email thất bại',
  unknown: 'Chưa rõ trạng thái gửi',
  superseded: 'Lời mời đã thay đổi',
};
const date = (value) =>
  value
    ? new Intl.DateTimeFormat('vi-VN', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'Asia/Ho_Chi_Minh',
      }).format(new Date(value))
    : '-';
const status = (value) =>
  `<span class="people-status" data-tone="${e(states[value]?.[1] || '')}">${e(states[value]?.[0] || value)}</span>`;
const tool = (action, icon, title, id = '') =>
  `<button type="button" class="people-icon" data-people-action="${action}" data-id="${e(id)}" title="${e(title)}" aria-label="${e(title)}"><i data-lucide="${icon}"></i></button>`;

export function mountMembers(container, company) {
  container.replaceChildren(document.querySelector('#members-template').content.cloneNode(true));
  const $ = (selector) => container.querySelector(selector);
  const listeners = new AbortController();
  const on = (element, event, callback) =>
    element.addEventListener(event, callback, { signal: listeners.signal });
  const results = $('.people-results');
  const inviteDialog = $('#people-invite-dialog');
  const shareDialog = $('#people-share-dialog');
  const confirmDialog = $('#people-confirm-dialog');
  const form = $('#people-invite-form');
  const search = $('[name="people-search"]');
  const role = $('[name="people-role"]');
  const filter = $('[name="people-status"]');
  const notice = $('.people-notice');
  let view = 'members',
    page = 1,
    result = null,
    version = 0,
    timer,
    disposed = false;
  let mutating = false,
    confirmation = null;
  $('.people-company').textContent = company?.name || '';

  function errorAt(selector, message = '') {
    const element = $(selector);
    element.textContent = message;
    element.hidden = !message;
  }

  function filters() {
    const options =
      view === 'members' ? ['active', 'inactive'] : ['pending', 'accepted', 'expired', 'revoked'];
    filter.innerHTML =
      '<option value="">Tất cả trạng thái</option>' +
      options.map((value) => `<option value="${value}">${states[value][0]}</option>`).join('');
    role.querySelector('[value="business_admin"]').hidden = view !== 'members';
  }

  function controls(loading) {
    const total = result?.total || 0;
    $('[data-people-action="previous"]').disabled = loading || page <= 1;
    $('[data-people-action="next"]').disabled = loading || page * 10 >= total;
    $('[data-people-action="refresh"]').disabled = loading;
    $('[data-people-total]').textContent = loading
      ? 'Đang tải...'
      : `${total ? (page - 1) * 10 + 1 : 0}–${Math.min(page * 10, total)} / ${total} ${view === 'members' ? 'thành viên' : 'lời mời'}`;
    $('[data-people-page]').textContent = `Trang ${page} / ${Math.max(1, Math.ceil(total / 10))}`;
    $('#people-panel').setAttribute('aria-busy', String(loading));
  }

  function table() {
    if (!result.items.length) {
      const filtered = search.value || role.value || filter.value;
      results.innerHTML = `<div class="people-empty"><i data-lucide="${view === 'members' ? 'users' : 'mail'}"></i><b>${filtered ? 'Không có kết quả phù hợp' : view === 'members' ? 'Chưa có thành viên' : 'Chưa có lời mời'}</b><p>${filtered ? 'Thử tên, email hoặc bộ lọc khác.' : view === 'invitations' ? 'Đội ngũ tiếp theo của bạn bắt đầu từ một lời mời.' : 'Danh sách nhân sự của doanh nghiệp sẽ hiển thị tại đây.'}</p>${!filtered && view === 'invitations' ? '<button type="button" class="btn o" data-people-action="invite"><i data-lucide="user-plus"></i>Mời thành viên</button>' : ''}</div>`;
      return;
    }
    const invitations = view === 'invitations';
    results.innerHTML = `<div class="people-table-wrap" tabindex="0" role="region" aria-label="${invitations ? 'Danh sách lời mời' : 'Danh sách thành viên'}"><table class="people-table"><thead><tr><th scope="col">${invitations ? 'Người được mời' : 'Thành viên'}</th><th scope="col">Vai trò</th><th scope="col">Trạng thái</th><th scope="col">${invitations ? 'Hết hạn' : 'Tham gia'}</th>${invitations ? '<th scope="col"><span class="sr-only">Thao tác</span></th>' : ''}</tr></thead><tbody>${result.items.map((row) => `<tr><td><div class="people-person"><div class="people-avatar" aria-hidden="true">${e((row.full_name || row.email).slice(0, 1).toUpperCase())}</div><div><b>${e(row.full_name || row.email)}</b><small>${e(row.email)}</small></div></div></td><td>${e(roles[row.role] || row.role)}</td><td>${status(row.status)}${invitations && ['pending', 'expired'].includes(row.status) ? `<small class="people-delivery">${e(deliveries[row.delivery_status] || '')}</small>` : ''}</td><td class="people-date">${date(invitations ? row.expires_at : row.created_at)}</td>${invitations ? `<td><div class="people-row-actions">${row.status === 'pending' && row.activation_url ? tool('share', 'link', 'Xem liên kết kích hoạt', row.id) : ''}${['pending', 'expired'].includes(row.status) ? tool('resend', 'refresh-cw', 'Cấp lại lời mời', row.id) + tool('revoke', 'mail-x', 'Thu hồi lời mời', row.id) : ''}</div></td>` : ''}</tr>`).join('')}</tbody></table></div>`;
  }

  async function load() {
    const request = ++version;
    controls(true);
    results.innerHTML =
      '<div class="people-empty"><i class="is-spinning" data-lucide="loader-circle"></i><p>Đang tải danh sách...</p></div>';
    icons();
    const query = new URLSearchParams({
      view,
      page,
      page_size: 10,
      search: search.value.trim(),
      role: role.value,
      status: filter.value,
    });
    try {
      const data = await api(`/api/v1/members?${query}`);
      if (disposed || request !== version) return;
      result = data;
      page = data.page;
      for (const [key, count] of Object.entries(data.counts)) {
        const badge = $(`[data-count="${key}"]`);
        if (badge) badge.textContent = count;
      }
      notice.hidden = view !== 'invitations' || data.delivery_mode !== 'manual';
      notice.textContent =
        'Chưa bật gửi email tự động. Lời mời được chia sẻ bằng liên kết kích hoạt.';
      table();
      controls(false);
    } catch (error) {
      if (disposed || request !== version) return;
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      result = null;
      notice.hidden = true;
      results.innerHTML = `<div class="people-empty" role="alert"><i data-lucide="circle-alert"></i><b>Chưa tải được danh sách</b><p>${e(error.message)}</p><button class="btn o" type="button" data-people-action="refresh"><i data-lucide="refresh-cw"></i>Thử lại</button></div>`;
      controls(false);
    }
    icons();
  }

  function changeTab(next, reset = true) {
    view = next;
    page = 1;
    if (reset) {
      search.value = '';
      role.value = '';
    }
    filters();
    container.querySelectorAll('[data-people-tab]').forEach((tab) => {
      const selected = tab.dataset.peopleTab === view;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
    });
    $('#people-panel').setAttribute('aria-labelledby', `people-${view}-tab`);
    clearTimeout(timer);
    load();
  }

  function share(row, message = '') {
    $('#people-share-content').innerHTML =
      `<div class="people-share-recipient"><b>${e(row.full_name || row.email)}</b><small>${e(row.email)} · ${e(roles[row.role])}</small></div><p>${e(message || deliveries[row.delivery_status] || '')}</p>${row.activation_url ? `<div class="people-share-fields"><label for="people-share-url">Liên kết kích hoạt</label><div class="people-copy-field"><input class="inp" id="people-share-url" readonly value="${e(row.activation_url)}">${tool('copy-url', 'copy', 'Sao chép liên kết')}</div><label for="people-share-code">Mã mời</label><div class="people-copy-field"><input class="inp" id="people-share-code" readonly value="${e(row.invite_code)}">${tool('copy-code', 'copy', 'Sao chép mã mời')}</div><p class="people-expiry"><i data-lucide="clock-3"></i>Hết hạn: ${date(row.expires_at)}</p></div>` : ''}`;
    const feedback = document.createElement('p');
    feedback.id = 'people-copy-feedback';
    feedback.role = 'status';
    feedback.hidden = true;
    $('#people-share-content').append(feedback);
    icons();
    shareDialog.showModal();
  }

  async function copy(selector) {
    const input = $(selector);
    const feedback = $('#people-copy-feedback');
    feedback.hidden = false;
    try {
      await navigator.clipboard.writeText(input.value);
      feedback.textContent = 'Đã sao chép.';
    } catch {
      input.focus();
      input.select();
      feedback.textContent = 'Trình duyệt chưa cho phép sao chép. Liên kết hoặc mã đã được chọn.';
    }
  }

  async function confirm(button) {
    if (!confirmation || mutating) return;
    const { action, row } = confirmation;
    mutating = true;
    busy(button, true);
    errorAt('#people-confirm-error');
    try {
      const response = await api(
        `/api/v1/members/invitations/${encodeURIComponent(row.id)}/${action}`,
        { method: 'POST' },
      );
      if (disposed) return;
      confirmDialog.close();
      mutating = false;
      if (action === 'resend') share(response.invitation, response.message);
      else toast(response.message);
      await load();
    } catch (error) {
      if (!disposed) errorAt('#people-confirm-error', error.message);
    } finally {
      mutating = false;
      busy(button, false);
    }
  }

  on(container, 'click', (event) => {
    const tab = event.target.closest('[data-people-tab]');
    if (tab) changeTab(tab.dataset.peopleTab);
    const close = event.target.closest('[data-people-close]');
    if (close && !mutating) close.closest('dialog').close();
    const button = event.target.closest('[data-people-action]');
    if (!button || button.disabled) return;
    const action = button.dataset.peopleAction;
    const row = result?.items.find((item) => item.id === button.dataset.id);
    if (action === 'refresh') load();
    if (action === 'previous') {
      page--;
      load();
    }
    if (action === 'next') {
      page++;
      load();
    }
    if (action === 'invite') {
      form.reset();
      errorAt('#people-invite-error');
      inviteDialog.showModal();
    }
    if (action === 'share' && row) share(row);
    if (action === 'copy-url') copy('#people-share-url');
    if (action === 'copy-code') copy('#people-share-code');
    if (action === 'confirm') confirm(button);
    if (['resend', 'revoke'].includes(action) && row) {
      confirmation = { action, row };
      errorAt('#people-confirm-error');
      $('#people-confirm-title').textContent =
        action === 'resend' ? 'Cấp lại lời mời?' : 'Thu hồi lời mời?';
      $('#people-confirm-message').textContent =
        action === 'resend'
          ? `Cấp mã mới có hiệu lực 7 ngày cho ${row.email}. Liên kết và mã cũ sẽ mất hiệu lực.`
          : `${row.email} sẽ không thể sử dụng liên kết và mã mời này nữa.`;
      $('[data-people-action="confirm"]').textContent =
        action === 'resend' ? 'Cấp lại lời mời' : 'Thu hồi';
      confirmDialog.showModal();
    }
  });

  on($('.people-tabs'), 'keydown', (event) => {
    if (!['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const next =
      event.key === 'Home'
        ? 'members'
        : event.key === 'End'
          ? 'invitations'
          : view === 'members'
            ? 'invitations'
            : 'members';
    changeTab(next);
    $(`[data-people-tab="${next}"]`).focus();
  });
  on(search, 'input', () => {
    ++version;
    clearTimeout(timer);
    timer = setTimeout(() => {
      page = 1;
      load();
    }, 300);
  });
  for (const select of [role, filter])
    on(select, 'change', () => {
      page = 1;
      clearTimeout(timer);
      load();
    });
  for (const dialog of [inviteDialog, shareDialog, confirmDialog])
    on(dialog, 'cancel', (event) => {
      if (mutating) event.preventDefault();
    });

  on(form, 'submit', async (event) => {
    event.preventDefault();
    if (mutating) return;
    errorAt('#people-invite-error');
    const email = form.elements.email;
    email.value = email.value.trim();
    if (!email.checkValidity()) {
      errorAt(
        '#people-invite-error',
        email.value ? 'Email chưa đúng định dạng.' : 'Vui lòng nhập email người được mời.',
      );
      email.setAttribute('aria-invalid', 'true');
      email.focus();
      return;
    }
    const data = Object.fromEntries(new FormData(form));
    const button = form.querySelector('[type="submit"]');
    mutating = true;
    form.querySelector('fieldset').disabled = true;
    busy(button, true, 'Đang tạo...');
    try {
      const response = await api('/api/v1/members/invitations', { method: 'POST', data });
      if (disposed) return;
      inviteDialog.close();
      changeTab('invitations');
      share(response.invitation, response.message);
    } catch (error) {
      if (!disposed) errorAt('#people-invite-error', error.message);
    } finally {
      mutating = false;
      form.querySelector('fieldset').disabled = false;
      busy(button, false);
    }
  });

  filters();
  icons();
  load();
  return () => {
    disposed = true;
    ++version;
    clearTimeout(timer);
    listeners.abort();
    for (const dialog of [inviteDialog, shareDialog, confirmDialog]) dialog.close();
  };
}
