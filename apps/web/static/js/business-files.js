import { api, escape as e, toast } from './ui.js';
import { safeLink } from './marketing/components.js';

export function fileLink(reference) {
  return /^attachment:[0-9a-f-]{36}$/i.test(reference || '')
    ? `<button type="button" class="btn o s" data-private-file="${e(reference.slice(11))}" data-kind="campaign"><i data-lucide="file-down"></i>Mở tệp</button>`
    : safeLink(reference, 'Mở tệp');
}
document.addEventListener('click', async (event) => {
  const btn = event.target.closest('[data-private-file]');
  if (!btn) return;
  const tab = window.open('about:blank', '_blank');
  if (tab) tab.opener = null;
  btn.disabled = true;
  try {
    const result = await api(
      `/api/v1/files/${btn.dataset.kind}/${btn.dataset.privateFile}/url`,
      { method: 'POST' },
    );
    if (tab) tab.location = result.url;
    else toast('Hãy cho phép trình duyệt mở tệp.');
  } catch (error) {
    tab?.close();
    toast(error.message);
  } finally {
    btn.disabled = false;
  }
});
document.addEventListener('submit', async (event) => {
  const form = event.target.closest('[data-legal-upload]');
  if (!form) return;
  event.preventDefault();
  const button = form.querySelector('button'),
    error = form.querySelector('.form-error');
  button.disabled = true;
  error.hidden = true;
  try {
    await api('/api/v1/operations/documents', {
      method: 'POST',
      form: new FormData(form),
    });
    form.reset();
    toast('Đã nộp giấy tờ mới để Admin hệ thống đối chiếu.');
    document.dispatchEvent(new CustomEvent('legal-changed'));
  } catch (caught) {
    error.textContent = caught.message;
    error.hidden = false;
  } finally {
    button.disabled = false;
  }
});
