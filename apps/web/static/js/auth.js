import { api, busy, initializeUI, showError, validateFields } from './ui.js';

initializeUI();
const form = document.querySelector('form[data-endpoint]');
if (form.id === 'activate-form') {
  const fragment = new URLSearchParams(location.hash.slice(1));
  for (const [key, field] of [
    ['email', 'email'],
    ['code', 'invite_code'],
    ['name', 'full_name'],
  ]) {
    const value = fragment.get(key);
    if (value)
      form.elements[field].value = value.slice(
        0,
        form.elements[field].maxLength > 0 ? form.elements[field].maxLength : 254,
      );
  }
  if (location.hash) history.replaceState(null, '', location.pathname + location.search);
  form.elements.has_account.addEventListener('change', (event) => {
    const existing = event.target.checked;
    document.querySelector('#activation-password-label').textContent = existing
      ? 'Mật khẩu hiện tại'
      : 'Đặt mật khẩu';
    document.querySelector('#activation-confirm').hidden = existing;
    form.elements.confirm_password.disabled = existing;
    form.elements.password.autocomplete = existing ? 'current-password' : 'new-password';
  });
}
form.noValidate = true;
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (form.dataset.submitting) return;
  showError('');
  if (!validateFields(form.querySelectorAll('input'))) return;
  const data = Object.fromEntries(new FormData(form));
  if ('confirm_password' in data && data.password !== data.confirm_password) {
    showError('Mật khẩu nhập lại chưa khớp.');
    return;
  }
  delete data.confirm_password;
  delete data.has_account;
  const button = form.querySelector('[type=submit]');
  form.dataset.submitting = 'true';
  busy(button, true, form.id === 'login-form' ? 'Đang đăng nhập...' : 'Đang kích hoạt...');
  try {
    const result = await api(form.dataset.endpoint, { method: 'POST', data });
    button.querySelector('span').textContent = 'Đang mở không gian của bạn...';
    location.assign(result.redirect);
  } catch (error) {
    showError(error.message);
    delete form.dataset.submitting;
    busy(button, false);
  }
});
