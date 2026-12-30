import { api, busy, initializeUI, showError, toast, validateFields } from './ui.js';

initializeUI();
const form = document.querySelector('#register-form');
const next = document.querySelector('#next-step');
const previous = document.querySelector('#previous-step');
const send = document.querySelector('#send-code');
const tokenInput = document.querySelector('#verification-token');
const status = document.querySelector('#verification-status');
const stepCopy = [
  ['Thông tin doanh nghiệp', 'Thông tin pháp lý dùng để đối chiếu hồ sơ đăng ký.'],
  ['Người đại diện', 'Thông tin người đại diện và tài khoản quản trị doanh nghiệp.'],
  ['Giấy tờ xác minh', 'Hồ sơ pháp lý để Admin hệ thống đối chiếu và xét duyệt.'],
  ['Xác minh & hoàn tất', 'Xác nhận email và các cam kết trước khi gửi hồ sơ.'],
];
let step = 0;
let codeSent = false;
let confirmationNeeded = true;
let verifiedEmail = '';
let sentEmail = '';
let locked = false;

const value = (name) => form.elements.namedItem(name).value.trim();
const password = () => form.elements.namedItem('password').value;
const isStrong = (text) =>
  text.length >= 8 &&
  text.length <= 128 &&
  /[a-z]/.test(text) &&
  /[A-Z]/.test(text) &&
  /\d/.test(text) &&
  /[^\w\s]/.test(text);

function renderStep() {
  form.querySelectorAll('[data-step]').forEach((fieldset) => {
    fieldset.hidden = Number(fieldset.dataset.step) !== step;
  });
  document.querySelectorAll('[data-step-indicator]').forEach((indicator) => {
    const index = Number(indicator.dataset.stepIndicator);
    indicator.className = index < step ? 'dn' : index === step ? 'cu' : '';
    if (index === step) indicator.setAttribute('aria-current', 'step');
    else indicator.removeAttribute('aria-current');
    indicator.querySelector('button').disabled = index >= step;
  });
  document.querySelector('#step-title').textContent = stepCopy[step][0];
  document.querySelector('#step-description').textContent = stepCopy[step][1];
  document.querySelector('#step-count').textContent = `Bước 0${step + 1} / 04`;
  previous.querySelector('span').textContent = step ? 'Quay lại' : 'Đăng nhập';
  next.querySelector('span').textContent = step === 3 ? 'Gửi hồ sơ' : 'Tiếp tục';
  next.classList.toggle('y', step === 3);
  next.querySelector('i,svg')?.setAttribute('data-lucide', step === 3 ? 'send' : 'arrow-right');
  document.querySelector('#verification-email').textContent = value('email');
  const authorized = value('representative_position') === 'Người được uỷ quyền';
  document.querySelector('#upload-uq').hidden = !authorized;
  form.elements.namedItem('uq').required = authorized;
  showError('');
  iconsAfterStep();
}

function iconsAfterStep() {
  window.lucide?.createIcons();
}

function validateStep() {
  const fields = form.querySelector(`[data-step="${step}"]`).querySelectorAll('input,select');
  if (!validateFields(fields)) return false;
  if (
    step === 0 &&
    /@(gmail\.com|yahoo\.com(?:\.vn)?|outlook\.com|hotmail\.com|icloud\.com)$/i.test(
      value('company_email'),
    )
  ) {
    showError('Dùng email theo tên miền doanh nghiệp, không dùng Gmail/Yahoo/Outlook.');
    return false;
  }
  if (step === 1) {
    if (
      value('email').split('@')[1].toLowerCase() !==
      value('company_email').split('@')[1].toLowerCase()
    ) {
      showError('Email đăng nhập phải cùng tên miền với email doanh nghiệp.');
      return false;
    }
    if (!form.elements.namedItem('password').disabled) {
      if (!isStrong(password())) {
        showError('Mật khẩu cần chữ hoa, chữ thường, số, ký tự đặc biệt và ít nhất 8 ký tự.');
        return false;
      }
      if (password() !== form.elements.namedItem('confirm_password').value) {
        showError('Mật khẩu nhập lại chưa khớp.');
        return false;
      }
    }
  }
  return true;
}

function changeStep(destination) {
  step = destination;
  renderStep();
  const title = document.querySelector('#step-title');
  title.focus({ preventScroll: true });
  title.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

document.querySelectorAll('[data-step-link]').forEach((button) =>
  button.addEventListener('click', () => {
    const destination = Number(button.dataset.stepLink);
    if (!locked && destination < step) changeStep(destination);
  }),
);

previous.addEventListener('click', () => {
  if (locked) return;
  if (step === 0) {
    location.assign('/auth/login');
    return;
  }
  changeStep(step - 1);
});

send.addEventListener('click', async () => {
  if (locked) return;
  showError('');
  busy(send, true, 'Đang gửi...');
  next.disabled = true;
  locked = true;
  try {
    const email = value('email').toLowerCase();
    if (codeSent && sentEmail === email) {
      await api('/api/v1/auth/register/resend', { method: 'POST', data: { email } });
      toast('Đã gửi lại mã xác minh.');
    } else {
      const result = await api('/api/v1/auth/register/start', {
        method: 'POST',
        data: {
          email,
          password: password(),
          full_name: value('full_name'),
        },
      });
      confirmationNeeded = result.requires_confirmation;
      if (!confirmationNeeded) verifiedEmail = email;
      codeSent = true;
      sentEmail = email;
      toast(result.message);
    }
    tokenInput.hidden = tokenInput.disabled = !confirmationNeeded;
    tokenInput.required = confirmationNeeded;
    status.textContent = confirmationNeeded
      ? 'Kiểm tra mã trong email, kể cả thư mục thư rác.'
      : 'Email đã được xác nhận. Bạn có thể gửi hồ sơ.';
  } catch (error) {
    showError(error.message);
  } finally {
    busy(send, false);
    send.textContent = confirmationNeeded ? (codeSent ? 'Gửi lại mã' : 'Gửi mã') : 'Đã xác minh';
    send.disabled = !confirmationNeeded;
    next.disabled = false;
    locked = false;
  }
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (locked || !validateStep()) return;
  if (step < 3) {
    changeStep(step + 1);
    return;
  }
  const email = value('email').toLowerCase();
  if (!codeSent || sentEmail !== email) {
    showError('Hãy gửi mã và xác minh email trước khi nộp hồ sơ.');
    return;
  }
  locked = true;
  busy(next, true, 'Đang gửi...');
  previous.disabled = send.disabled = true;
  try {
    if (confirmationNeeded && verifiedEmail !== email) {
      await api('/api/v1/auth/register/verify', {
        method: 'POST',
        data: { email, token: tokenInput.value.trim() },
      });
      verifiedEmail = email;
    }
    const data = new FormData(form);
    data.delete('password');
    data.delete('confirm_password');
    if (value('representative_position') !== 'Người được uỷ quyền') data.delete('uq');
    const result = await api('/api/v1/auth/register', { method: 'POST', form: data });
    form.reset();
    location.assign(result.redirect);
  } catch (error) {
    showError(error.message);
  } finally {
    locked = false;
    busy(next, false);
    previous.disabled = false;
    send.disabled = verifiedEmail === email;
  }
});

form.addEventListener('input', (event) => {
  if (event.target.name === 'password') {
    document.querySelector('#password-strength').textContent = isStrong(password())
      ? 'Mật khẩu mạnh'
      : 'Tối thiểu 8 ký tự, chữ hoa, chữ thường, số, ký tự đặc biệt';
    const score = [
      password().length >= 8,
      /[a-z]/.test(password()) && /[A-Z]/.test(password()),
      /\d/.test(password()),
      /[^\w\s]/.test(password()),
    ].filter(Boolean).length;
    document
      .querySelectorAll('.password-meter span')
      .forEach((segment, index) => segment.classList.toggle('passed', index < score));
    document.querySelector('.password-meter').classList.toggle('strong', isStrong(password()));
  }
  if (['email', 'password'].includes(event.target.name) && codeSent) {
    codeSent = false;
    confirmationNeeded = true;
    verifiedEmail = '';
    sentEmail = '';
    send.disabled = false;
    send.textContent = 'Gửi mã';
    tokenInput.hidden = false;
    tokenInput.disabled = false;
    tokenInput.value = '';
    tokenInput.required = false;
    status.textContent = '';
    for (const name of ['password', 'confirm_password']) {
      form.elements.namedItem(name).disabled = false;
      form.elements.namedItem(name).required = true;
    }
  }
});

form.addEventListener('change', (event) => {
  if (event.target.name === 'representative_position') renderStep();
  if (event.target.type !== 'file') return;
  const file = event.target.files[0];
  const label = document.querySelector(`[data-file-label="${event.target.name}"]`);
  if (
    file &&
    (!/\.(pdf|jpe?g|png)$/i.test(file.name) || !file.size || file.size > 5 * 1024 * 1024)
  ) {
    event.target.value = '';
    label.textContent = 'PDF, JPG, PNG · Tối đa 5 MB';
    updateUpload(event.target);
    showError('Chỉ nhận tệp PDF, JPG, PNG có nội dung và không vượt quá 5 MB.');
    return;
  }
  label.textContent = file
    ? `${file.name} · ${Math.ceil(file.size / 1024)} KB`
    : 'PDF, JPG, PNG · Tối đa 5 MB';
  updateUpload(event.target);
  showError('');
});

function updateUpload(input) {
  const selected = input.files.length > 0;
  const zone = input.closest('[data-upload-zone]');
  zone.classList.toggle('has-file', selected);
  zone.classList.remove('invalid');
  zone.querySelector('[data-file-action]').textContent = selected ? 'Đổi tệp' : 'Chọn tệp';
  zone.querySelector('[data-remove-file]').hidden = !selected;
}

document.querySelectorAll('[data-upload-zone]').forEach((zone) => {
  zone.addEventListener('dragover', (event) => {
    event.preventDefault();
    zone.classList.add('is-dragging');
  });
  zone.addEventListener('dragleave', (event) => {
    if (!zone.contains(event.relatedTarget)) zone.classList.remove('is-dragging');
  });
  zone.addEventListener('drop', (event) => {
    event.preventDefault();
    zone.classList.remove('is-dragging');
    if (event.dataTransfer.files.length !== 1) {
      showError('Mỗi loại giấy tờ chỉ chọn một tệp.');
      return;
    }
    const input = zone.querySelector('input[type=file]');
    input.files = event.dataTransfer.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  });
  zone.querySelector('[data-remove-file]').addEventListener('click', () => {
    const input = zone.querySelector('input[type=file]');
    input.value = '';
    input.dispatchEvent(new Event('change', { bubbles: true }));
  });
});

document
  .querySelector('[data-open-policy]')
  .addEventListener('click', () => document.querySelector('#policy-dialog').showModal());
renderStep();
api('/api/v1/auth/me')
  .then(({ profile }) => {
    if (profile.company_id || profile.role !== 'marketing') {
      location.assign('/app');
      return;
    }
    form.elements.namedItem('email').value = profile.email;
    form.elements.namedItem('full_name').value = profile.full_name;
    codeSent = true;
    confirmationNeeded = false;
    sentEmail = verifiedEmail = profile.email.toLowerCase();
    tokenInput.disabled = tokenInput.hidden = true;
    send.disabled = true;
    send.textContent = 'Đã xác minh';
    for (const name of ['password', 'confirm_password']) {
      form.elements.namedItem(name).disabled = true;
      form.elements.namedItem(name).required = false;
    }
    status.textContent = 'Email đã được xác nhận. Bạn có thể gửi hồ sơ.';
  })
  .catch(() => {});
