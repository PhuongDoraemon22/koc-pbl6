import { api, icons, toast } from './ui.js';

export function accountSecurity() {
  return `<section class="operation-section"><h2>Bảo mật tài khoản</h2><form data-account-security class="workbench-form"><div class="workbench-form-grid"><label>Mật khẩu hiện tại<input class="inp" name="current_password" type="password" required maxlength="128" autocomplete="current-password"></label><label>Mật khẩu mới<input class="inp" name="new_password" type="password" minlength="8" maxlength="128" autocomplete="new-password"></label><label>Nhập lại mật khẩu mới<input class="inp" name="confirmation" type="password" maxlength="128" autocomplete="new-password"></label></div><div class="form-error mar" hidden role="alert"></div><div class="campaign-row-actions mar"><button class="btn" type="submit" value="password"><i data-lucide="key-round"></i>Đổi mật khẩu</button><button class="btn o" type="submit" value="revoke-others"><i data-lucide="log-out"></i>Đăng xuất thiết bị khác</button></div></form></section>`;
}

document.addEventListener('submit', async (event) => {
  const form = event.target.closest('[data-account-security]');
  if (!form) return;
  event.preventDefault();
  const action = event.submitter.value,
    error = form.querySelector('.form-error'),
    values = Object.fromEntries(new FormData(form));
  if (
    action === 'password' &&
    (!values.new_password || values.new_password !== values.confirmation)
  ) {
    error.textContent = 'Mật khẩu mới và phần nhập lại chưa khớp.';
    error.hidden = false;
    return;
  }
  const buttons = form.querySelectorAll('button');
  buttons.forEach((b) => (b.disabled = true));
  error.hidden = true;
  try {
    const result = await api(`/api/v1/auth/account/${action}`, {
      method: 'POST',
      data: {
        current_password: values.current_password,
        ...(action === 'password' ? { new_password: values.new_password } : {}),
      },
    });
    form.reset();
    toast(result.message);
  } catch (caught) {
    error.textContent = caught.message;
    error.hidden = false;
  } finally {
    buttons.forEach((b) => (b.disabled = false));
    icons();
  }
});
