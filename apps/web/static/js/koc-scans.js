import { api, escape as e, icons } from './ui.js';
import { date, number, safeLink, table } from './marketing/components.js';
import { refreshRunningJobs, updateKocSection } from './koc-live.js';

const endpoint = '/api/v1/operations/koc-scans';
const labels = {
  created: 'Chờ khởi chạy',
  starting: 'Đang tạo run',
  running: 'Đang quét',
  preview: 'Đã có dữ liệu',
  failed: 'Chưa hoàn tất',
  uncertain: 'Cần kiểm tra trên Apify',
};
const active = (job) => ['created', 'starting', 'running'].includes(job.status);
export { labels as scanLabels, active as scanActive };

export class KocScans {
  constructor(parent) {
    this.parent = parent;
    this.dialog = document.createElement('dialog');
    this.dialog.className =
      'workbench-dialog operation-dialog koc-import-dialog koc-scan-dialog';
    document.body.append(this.dialog);
    parent.main.addEventListener('click', (event) => {
      if (!parent.active) return;
      if (event.target.closest('[data-koc-scan-new]')) this.open();
      const job = event.target.closest('[data-koc-scan-open]');
      if (job)
        this.open(this.items.find((x) => x.id === job.dataset.kocScanOpen));
      if (event.target.closest('[data-koc-scan-reload]')) this.render();
    });
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.canLeave();
    });
    this.dialog.addEventListener('input', () => {
      this.dirty = true;
      this.requestId = null;
    });
    this.dialog.addEventListener('submit', (event) => {
      event.preventDefault();
      this.start();
    });
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('[data-koc-scan-close]')) this.canLeave();
      if (event.target.closest('[data-koc-scan-refresh]')) this.refresh();
      if (
        event.target.closest('[data-koc-scan-stop]') &&
        confirm('Dừng run này? Chi phí đã phát sinh không được hoàn tác.')
      )
        this.refresh(true);
      if (event.target.closest('[data-koc-scan-batch]'))
        this.parent.openBatch(this.job.batch_id);
    });
    window.addEventListener('beforeunload', (event) => {
      if (this.busy || (this.dialog.open && this.dirty && !this.job)) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
  }
  cancel() {
    clearTimeout(this.timer);
    this.catalogRevision = (this.catalogRevision || 0) + 1;
    this.version = (this.version || 0) + 1;
  }
  canLeave() {
    if (this.busy) return false;
    if (
      this.dialog.open &&
      this.dirty &&
      !this.job &&
      !confirm('Bỏ thông tin quét chưa gửi?')
    )
      return false;
    this.cancel();
    this.dialog.close();
    this.dirty = false;
    return true;
  }
  async render({ background = false } = {}) {
    const revision = (this.catalogRevision = (this.catalogRevision || 0) + 1);
    const slot = this.parent.main.querySelector('[data-koc-scans]');
    if (!slot) return;
    try {
      const data = await api(endpoint);
      if (
        !slot.isConnected ||
        !this.parent.active ||
        revision !== this.catalogRevision
      )
        return;
      let ok = true;
      if (background && Date.now() - (this.lastAdvance || 0) >= 5000) {
        this.lastAdvance = Date.now();
        const progress = await refreshRunningJobs(
          data.items,
          this.dialog.open ? this.job?.id : null,
          this.pollCursor,
        );
        data.items = progress.items;
        this.pollCursor = progress.cursor;
        ok = progress.ok;
      }
      if (
        !slot.isConnected ||
        !this.parent.active ||
        revision !== this.catalogRevision
      )
        return;
      this.enabled = data.enabled;
      this.cap = Math.min(5, data.max_charge_usd);
      this.items = data.items;
      updateKocSection(
        slot,
        `<div class="studio-section-title"><h2>Quét tài khoản TikTok</h2><button type="button" class="btn" data-koc-scan-new ${this.enabled ? '' : 'disabled'}><i data-lucide="radar"></i>Quét TikTok</button></div>${this.enabled ? '' : '<p class="wb tint-d">Chưa cấu hình Apify ở backend.</p>'}${table(
          ['Tài khoản', 'Trạng thái', 'Ngày tạo', 'Nguồn', ''],
          data.items.map((job) => [
            e('@' + job.input.username),
            e(labels[job.status]),
            date(job.created_at),
            job.run_id
              ? safeLink(
                  'https://console.apify.com/actors/runs/' + job.run_id,
                  'Run Apify',
                )
              : 'Chưa có',
            `<button type="button" class="studio-icon" data-koc-scan-open="${job.id}" title="Xem tiến độ và chỉ số" aria-label="Xem tiến độ và chỉ số"><i data-lucide="scan-eye"></i></button>`,
          ]),
        )}`,
      );
      return ok;
    } catch (error) {
      if (
        slot.isConnected &&
        this.parent.active &&
        revision === this.catalogRevision &&
        (!background || !slot.kocMarkup)
      )
        updateKocSection(
          slot,
          `<h2>Quét tài khoản TikTok</h2><p class="form-error">${e(error.message)}</p><button type="button" class="btn o" data-koc-scan-reload><i data-lucide="refresh-cw"></i>Thử lại</button>`,
        );
      return false;
    }
  }
  title() {
    return `<div class="dialog-title"><h2>Quét TikTok</h2><button type="button" class="icon-btn" data-koc-scan-close title="Đóng" aria-label="Đóng"><i data-lucide="x"></i></button></div>`;
  }
  open(job = null) {
    if (!this.parent.canLeave()) return;
    this.job = job;
    this.dirty = false;
    this.requestId = null;
    if (job) this.paint();
    else
      this.dialog.innerHTML =
        this.title() +
        `<form class="koc-import-upload"><label>Tài khoản TikTok<input class="inp" name="username" maxlength="250" placeholder="@username hoặc https://www.tiktok.com/@username" required></label><label>Ngành hàng<input class="inp" name="category" minlength="2" maxlength="100" required></label><div class="workbench-form-grid"><label>Tối đa bài trong 90 ngày<input class="inp" name="max_posts" type="number" min="20" max="500" step="1" value="200" required></label><label>Giới hạn chi phí (USD)<input class="inp" name="max_charge_usd" type="number" min="0.05" max="${this.cap}" step="0.01" value="${this.cap}" required></label></div><label class="studio-check koc-import-consent"><input type="checkbox" name="acknowledge_cost" required><span>Tôi đồng ý chi phí Apify trong giới hạn đã chọn và đã kiểm tra quyền thu thập dữ liệu công khai.</span></label><button type="submit" class="btn"><i data-lucide="radar"></i>Bắt đầu quét</button></form><p class="form-error" data-koc-scan-error role="alert" hidden></p>`;
    this.dialog.showModal();
    icons();
    if (job && active(job)) this.schedule();
  }
  setBusy(busy) {
    this.busy = busy;
    this.dialog.setAttribute('aria-busy', String(busy));
    this.dialog.querySelectorAll('input,button').forEach((node) => {
      node.disabled = busy;
    });
  }
  error(error) {
    const box = this.dialog.querySelector('[data-koc-scan-error]');
    box.hidden = false;
    box.textContent = error.message;
  }
  async start() {
    if (this.busy) return;
    const form = new FormData(this.dialog.querySelector('form'));
    this.requestId ||= crypto.randomUUID();
    const data = {
      request_id: this.requestId,
      username: form.get('username'),
      category: form.get('category'),
      max_posts: Number(form.get('max_posts')),
      max_charge_usd: Number(form.get('max_charge_usd')),
      acknowledge_cost: form.has('acknowledge_cost'),
    };
    this.setBusy(true);
    this.dialog.querySelector('[data-koc-scan-error]').hidden = true;
    try {
      this.job = await api(endpoint, { method: 'POST', data });
      this.dirty = false;
      this.paint();
      await this.render();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
      this.schedule();
    }
  }
  schedule() {
    clearTimeout(this.timer);
    if (this.dialog.open && this.job && active(this.job))
      this.timer = setTimeout(() => {
        if (document.hidden) this.schedule();
        else this.refresh();
      }, 5000);
  }
  async refresh(stop = false) {
    if (this.busy || !this.job) return;
    clearTimeout(this.timer);
    this.setBusy(true);
    try {
      this.job = await api(
        `${endpoint}/${this.job.id}/${stop ? 'stop' : 'refresh'}`,
        { method: 'POST' },
      );
      this.paint();
      await this.render();
      if (this.job.batch_id) await this.parent.refreshData();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
      this.schedule();
    }
  }
  paint() {
    const job = this.job,
      report = job.report;
    const value = (v, suffix = '') =>
      v == null
        ? 'Chưa đủ dữ liệu'
        : new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 4 }).format(
            v,
          ) + suffix;
    this.dialog.innerHTML =
      this.title() +
      `<div class="koc-import-summary"><strong>@${e(job.input.username)}</strong><span class="chip tint-${job.status === 'preview' ? 'c' : 'd'}">${e(labels[job.status])}</span></div>${job.run_id ? safeLink('https://console.apify.com/actors/runs/' + job.run_id, 'Run Apify') : ''}${job.message ? `<p class="wb tint-d">${e(job.message)}</p>` : ''}${
        report
          ? `<h3>Chỉ số từ nguồn vừa quét</h3>${table(
              ['Chỉ số', 'Giá trị'],
              [
                ['Followers tại lần quét', value(report.follower_count)],
                ['ER trung vị', value(report.sample.er_percent, '%')],
                ['AF thô', value(report.sample.af_raw)],
                [
                  'Bài đã thu được trong 90 ngày',
                  number(report.sample.post_count_90d),
                ],
                [
                  'Bài đủ dữ liệu ER / mẫu gần nhất',
                  `${number(report.sample.er_sample_count)} / ${number(report.sample.sample_count)}`,
                ],
              ],
            )}<p class="wb tint-d">${report.at_limit ? 'Đã chạm giới hạn số bài. ' : ''}Chưa xác minh độ bao phủ 90 ngày. Chưa cấp quyền train AI.</p><h3>Đầu vào còn thiếu</h3>${table(
              ['Chỉ số', 'Trạng thái'],
              report.missing.map((m) => [e(m.metric), e(m.reason)]),
            )}`
          : ''
      }<p class="form-error" data-koc-scan-error role="alert" hidden></p><footer class="koc-import-actions"><div class="campaign-row-actions">${job.batch_id ? '<button type="button" class="btn" data-koc-scan-batch><i data-lucide="file-check"></i>Xem lô dữ liệu</button>' : ''}${active(job) ? '<button type="button" class="btn o" data-koc-scan-refresh><i data-lucide="refresh-cw"></i>Cập nhật</button>' : ''}${job.status === 'running' ? '<button type="button" class="btn o" data-koc-scan-stop><i data-lucide="square"></i>Dừng quét</button>' : ''}</div></footer>`;
    this.dialog.scrollTop = 0;
    icons();
  }
}
