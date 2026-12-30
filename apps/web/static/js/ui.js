import {initializeNumericInputs} from './number-inputs.js';

export function icons() {
  window.lucide?.createIcons();
}

export function toast(message) {
  const element = document.querySelector('#toast');
  element.textContent = message;
  element.style.display = 'block';
  clearTimeout(element.hideTimer);
  element.hideTimer = setTimeout(() => {
    element.style.display = 'none';
  }, 4500);
}

export function showError(message, selector = '#form-error') {
  const element = document.querySelector(selector);
  if (!element) {
    toast(message);
    return;
  }
  element.textContent = message;
  element.hidden = !message;
  if (message) element.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// Only reuse read models briefly, in this document. Never persist account data.
const reads = new Map();
const pendingReads = new Map();
let dataVersion = 0;
const reusableRead = path => /^\/api\/v1\/(operations$|studio\/(home$|portfolio$|workbench(?:\?|$)|campaigns\/[^/?]+\/(?:manual|workflow)$))/.test(path);
export function invalidateApi() {
  ++dataVersion;
  reads.clear();
  pendingReads.clear();
}

export async function api(path, { method = 'GET', data, form, fresh = false } = {}) {
  method = method.toUpperCase();
  const read = method === 'GET';
  if (!read || fresh) invalidateApi();
  const version = dataVersion;
  const cached = reads.get(path);
  if (read && cached && cached.until > Date.now()) return structuredClone(cached.value);
  if (read && pendingReads.has(path)) return structuredClone(await pendingReads.get(path));
  const request = requestApi(path, { method, data, form });
  if (read) pendingReads.set(path, request);
  try {
    const result = await request;
    if (read && version === dataVersion && reusableRead(path)) {
      if (reads.size >= 24) reads.delete(reads.keys().next().value);
      reads.set(path, { value: structuredClone(result), until: Date.now() + 15000 });
    }
    return result;
  } catch (error) {
    if (error.status === 401 || error.status === 403) invalidateApi();
    throw error;
  } finally {
    if (pendingReads.get(path) === request) pendingReads.delete(path);
    if (!read) invalidateApi();
  }
}

async function requestApi(path, { method, data, form }) {
  const csrf =
    document.cookie
      .split('; ')
      .find((value) => value.startsWith('koc_csrf='))
      ?.split('=')
      .slice(1)
      .join('=') || '';
  const headers = { 'X-CSRF-Token': decodeURIComponent(csrf) };
  if (data !== undefined) headers['Content-Type'] = 'application/json';
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 90000);
  try {
    const response = await fetch(path, {
      method,
      headers,
      credentials: 'same-origin',
      body: form || (data !== undefined ? JSON.stringify(data) : undefined),
      signal: controller.signal,
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok)
      throw new ApiError(result.message || 'Có lỗi khi xử lý yêu cầu.', response.status);
    return result;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      error.name === 'AbortError'
        ? 'Yêu cầu mất quá nhiều thời gian. Vui lòng thử lại.'
        : 'Không kết nối được máy chủ. Vui lòng thử lại.',
      0,
    );
  } finally {
    clearTimeout(timer);
  }
}

export function busy(button, value, label = 'Đang xử lý...') {
  if (value) {
    button.originalContent = button.innerHTML;
    button.innerHTML =
      '<i data-lucide="loader-circle" class="is-spinning" aria-hidden="true"></i><span></span>';
    button.querySelector('span').textContent = label;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    icons();
  } else {
    button.innerHTML = button.originalContent || button.innerHTML;
    button.disabled = false;
    button.removeAttribute('aria-busy');
    icons();
  }
}

export function validateFields(fields) {
  const patternMessages = {
    tax_code: 'Mã số thuế gồm 10 số hoặc 13 số cho chi nhánh.',
    phone: 'Số điện thoại gồm 10 số và bắt đầu bằng 0.',
    identity_number: 'Số CCCD phải gồm 12 số.',
  };
  for (const input of fields) {
    if (input.disabled || input.closest('[hidden]')) continue;
    input.removeAttribute('aria-invalid');
    input.closest('.document-upload')?.classList.remove('invalid');
    if (input.checkValidity()) continue;
    let message = 'Thông tin chưa hợp lệ. Hãy kiểm tra lại trường này.';
    if (input.validity.valueMissing) {
      message =
        input.type === 'checkbox'
          ? 'Bạn cần đồng ý các cam kết trước khi gửi hồ sơ.'
          : input.type === 'file'
            ? 'Bạn chưa chọn đủ giấy tờ bắt buộc.'
            : 'Vui lòng điền đầy đủ các trường bắt buộc.';
    } else if (input.validity.typeMismatch) message = 'Email chưa đúng định dạng.';
    else if (input.validity.patternMismatch)
      message = patternMessages[input.name] || 'Mã xác minh phải gồm 6 đến 8 chữ số.';
    else if (input.validity.tooShort) message = `Trường này cần ít nhất ${input.minLength} ký tự.`;
    input.setAttribute('aria-invalid', 'true');
    input.closest('.document-upload')?.classList.add('invalid');
    showError(message);
    input.focus({ preventScroll: true });
    return false;
  }
  return true;
}

export function escape(value) {
  return String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char],
  );
}

export function initializeUI() {
  initializeNumericInputs();
  icons();
  window.addEventListener('load', icons, { once: true });
  window.addEventListener('focus', invalidateApi);
  document.addEventListener('visibilitychange', () => { if (document.hidden) invalidateApi(); });
  document.addEventListener('click', event => {
    if (event.target.closest('[data-refresh], [data-review-refresh], [data-operations-retry], [data-overview-retry], [data-wb="retry"], [data-action="refresh"], [data-action="retry-list"]')) invalidateApi();
  }, true);
  document.addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-password]');
    if (toggle) {
      const input = document.getElementById(toggle.dataset.password);
      const visible = input.type === 'password';
      input.type = visible ? 'text' : 'password';
      toggle.title = toggle.ariaLabel = visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu';
      toggle.setAttribute('aria-pressed', String(visible));
      toggle.innerHTML = `<i data-lucide="${visible ? 'eye-off' : 'eye'}"></i>`;
      icons();
    }
    if (event.target.closest('[data-close-dialog]')) event.target.closest('dialog')?.close();
  });
  document.addEventListener('input', (event) => {
    event.target.removeAttribute('aria-invalid');
  });
  document.querySelectorAll('dialog').forEach((dialog) =>
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) {
        const bounds = dialog.getBoundingClientRect();
        if (
          event.clientX < bounds.left ||
          event.clientX > bounds.right ||
          event.clientY < bounds.top ||
          event.clientY > bounds.bottom
        )
          dialog.close();
      }
    }),
  );
}
