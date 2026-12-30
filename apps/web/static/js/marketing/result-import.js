import { api, escape as e, icons, toast } from '../ui.js';
import { table, number } from './components.js';

export class ResultImport {
  constructor(context, changed) {
    this.context = context;
    this.changed = changed;
    this.dialog = document.createElement('dialog');
    this.dialog.className =
      'workbench-dialog operation-dialog result-import-dialog';
    document.body.append(this.dialog);
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.close();
    });
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('[data-import-close]')) this.close();
      if (event.target.closest('[data-import-confirm]')) this.commit();
      if (event.target.closest('[data-import-file]'))
        this.dialog.querySelector('[name=file]').click();
    });
    this.dialog.addEventListener('submit', (event) => {
      event.preventDefault();
      this.preview();
    });
    this.dialog.addEventListener('change', () => {
      this.previewData = null;
      this.dialog.querySelector('[data-import-preview]').innerHTML = '';
      this.dialog.querySelector('[data-import-name]').textContent =
        this.dialog.querySelector('[name=file]').files[0]?.name ||
        'Chưa chọn tệp';
    });
  }
  canLeave() {
    if (this.busy) return false;
    if (
      this.dialog.open &&
      this.previewData &&
      !confirm('Bỏ dữ liệu đang chờ nhập?')
    )
      return false;
    this.dialog.close();
    this.previewData = null;
    return true;
  }
  close() {
    this.canLeave();
  }
  open(kind) {
    const data = this.context();
    if (!data?.can_manage || data.campaign.status === 'closed') return;
    this.data = data;
    this.kind = kind;
    this.previewData = null;
    this.dialog.innerHTML = `<div class="dialog-title"><h2>${kind === 'performance' ? 'Nhập số liệu KOC từ tệp' : 'Nhập kết quả từ tệp'}</h2><button type="button" class="icon-btn" data-import-close aria-label="Đóng" title="Đóng"><i data-lucide="x"></i></button></div><form class="workbench-form"><div class="campaign-row-actions"><a class="btn o" href="/api/v1/studio/campaigns/${data.campaign.id}/import-template?kind=${kind}"><i data-lucide="file-down"></i>Mẫu Excel</a></div><label>Tệp CSV / Excel<input class="inp" type="file" name="file" accept=".csv,.xlsx" required></label><button type="submit" class="btn"><i data-lucide="scan-line"></i>Kiểm tra dữ liệu</button></form><p class="form-error" data-import-error role="alert" hidden></p><div data-import-preview></div>`;
    const file = this.dialog.querySelector('[name=file]');
    file.className = 'sr-only';
    file.id = 'result-import-file';
    file.closest('label').htmlFor = file.id;
    const picker = document.createElement('div');
    picker.className = 'result-import-file';
    picker.innerHTML =
      '<button type="button" class="btn o" data-import-file><i data-lucide="folder-open"></i>Chọn tệp</button><span data-import-name>Chưa chọn tệp</span>';
    file.closest('label').append(picker);
    this.dialog
      .querySelector('[data-import-preview]')
      .setAttribute('aria-live', 'polite');
    this.dialog.showModal();
    icons();
  }
  setBusy(value) {
    this.busy = value;
    this.dialog
      .querySelectorAll('button,input')
      .forEach((node) => (node.disabled = value));
    this.dialog.setAttribute('aria-busy', String(value));
  }
  error(error) {
    const box = this.dialog.querySelector('[data-import-error]');
    box.hidden = false;
    box.textContent = error.message;
  }
  async preview() {
    if (this.busy) return;
    const form = this.dialog.querySelector('form'),
      values = new FormData(form);
    this.dialog.querySelector('[data-import-error]').hidden = true;
    this.previewData = null;
    this.setBusy(true);
    try {
      const result = await api(
        `/api/v1/studio/campaigns/${this.data.campaign.id}/import-preview?kind=${this.kind}`,
        { method: 'POST', form: values },
      );
      const target = this.dialog.querySelector('[data-import-preview]');
      if (result.errors.length)
        target.innerHTML = table(
          ['Dòng', 'Lỗi'],
          result.errors.map((r) => [number(r.row), e(r.message)]),
        );
      else {
        this.previewData = result;
        this.request = crypto.randomUUID();
        target.innerHTML = `<h3>${number(result.count)} bản đo hợp lệ</h3>${table(
          ['Từ ngày', 'Đến ngày', 'Lượt xem', 'Tương tác', 'Đơn hàng', 'Nguồn'],
          result.rows
            .slice(0, 8)
            .map((r) => [
              e(r.measured_from),
              e(r.measured_to),
              number(r.views),
              number(r.engagements),
              number(r.orders),
              e(r.source),
            ]),
        )}<button type="button" class="btn" data-import-confirm><i data-lucide="upload"></i>Nhập ${number(result.count)} bản đo</button>`;
      }
      icons();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
    }
  }
  async commit() {
    if (this.busy || !this.previewData) return;
    this.setBusy(true);
    try {
      await api(`/api/v1/studio/campaigns/${this.data.campaign.id}/commands`, {
        method: 'POST',
        data: {
          action: 'results_import',
          request_id: this.request,
          expected_updated_at: this.previewData.expected_updated_at,
          payload: { kind: this.kind, rows: this.previewData.rows },
        },
      });
      this.previewData = null;
      this.dialog.close();
      toast('Đã nhập dữ liệu.');
      await this.changed();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
    }
  }
}
