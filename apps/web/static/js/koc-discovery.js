import { api, escape as e, icons } from './ui.js';
import { date, number, safeLink, table } from './marketing/components.js';
import { scanLabels, scanActive } from './koc-scans.js';
import { refreshRunningJobs, updateKocSection } from './koc-live.js';

const endpoint = '/api/v1/operations/koc-discovery';
const states = {
  candidate: 'Ứng viên',
  selected: 'Đã chọn',
  dismissed: 'Bỏ qua',
};
const scanState = (job) =>
  job.status === 'preview' ? 'Danh sách sẵn sàng' : scanLabels[job.status];

export class KocDiscovery {
  constructor(parent) {
    this.parent = parent;
    this.dialog = document.createElement('dialog');
    this.dialog.className =
      'workbench-dialog operation-dialog koc-import-dialog koc-discovery-dialog';
    document.body.append(this.dialog);
    parent.main.addEventListener('click', (event) => {
      if (!parent.active) return;
      if (event.target.closest('[data-discovery-new]')) this.open();
      if (event.target.closest('[data-discovery-reload]')) this.render();
      const job = event.target.closest('[data-discovery-open]');
      if (job) this.open(job.dataset.discoveryOpen);
    });
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.canLeave();
    });
    this.dialog.addEventListener('input', (event) => {
      if (event.target.matches('[data-discovery-filter]')) {
        this.search = event.target.value;
        this.paintRows();
        return;
      }
      if (event.target.closest('form')) this.dirty = true;
    });
    this.dialog.addEventListener('change', (event) => {
      if (event.target.matches('[data-discovery-status]')) {
        this.filter = event.target.value;
        this.paintRows();
      }
      if (event.target.matches('[data-candidate-select]'))
        this.review(
          event.target.dataset.candidateSelect,
          event.target.checked ? 'selected' : 'candidate',
        );
    });
    this.dialog.addEventListener('submit', (event) => {
      event.preventDefault();
      this.submit(event.target.dataset.discoveryForm);
    });
    this.dialog.addEventListener('click', (event) => {
      const deep = event.target.closest('[data-discovery-deep]');
      if (deep && !this.busy) {
        const row = this.rows.find((r) => r.id === deep.dataset.discoveryDeep);
        if (row)
          this.parent.collections.open({
            ...row,
            category: this.job.input.category,
          });
      }
      if (event.target.closest('[data-discovery-close]')) this.canLeave();
      if (event.target.closest('[data-discovery-refresh]')) this.refresh();
      if (
        event.target.closest('[data-discovery-stop]') &&
        confirm('Dừng tìm kiếm? Chi phí đã phát sinh không được hoàn tác.')
      )
        this.refresh(true);
      if (event.target.closest('[data-discovery-launch-form]'))
        this.launchForm();
      if (event.target.closest('[data-discovery-back]')) {
        this.dirty = false;
        this.paint();
      }
      const status = event.target.closest('[data-candidate-status]');
      if (status)
        this.review(status.dataset.id, status.dataset.candidateStatus);
      const scan = event.target.closest('[data-discovery-scan]');
      if (scan) this.openScan(scan.dataset.discoveryScan);
    });
    window.addEventListener('beforeunload', (event) => {
      if (this.busy || (this.dialog.open && (this.dirty || this.pending))) {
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
      (this.dirty || this.pending) &&
      !confirm(
        this.pending
          ? 'Yêu cầu có thể đã gửi. Đóng và kiểm tra lịch sử trước khi tạo lượt mới?'
          : 'Bỏ nội dung chưa gửi?',
      )
    )
      return false;
    this.cancel();
    this.dialog.close();
    this.dirty = false;
    this.pending = null;
    return true;
  }
  async render({ background = false } = {}) {
    const revision = (this.catalogRevision = (this.catalogRevision || 0) + 1);
    const slot = this.parent.main.querySelector('[data-koc-discovery]');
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
      updateKocSection(
        slot,
        `<div class="studio-section-title"><h2>Tìm ứng viên</h2><button type="button" class="btn" data-discovery-new ${this.enabled ? '' : 'disabled'}><i data-lucide="users-round"></i>Tìm theo từ khóa</button></div>${this.enabled ? '' : '<p class="wb tint-d">Chưa cấu hình Apify ở backend.</p>'}${table(
          ['Từ khóa', 'Ngành', 'Trạng thái', 'Ứng viên', 'Ngày tạo', ''],
          data.items.map((job) => [
            e(job.input.queries.join(' · ')),
            e(job.input.category),
            e(scanState(job)),
            number(job.report?.candidate_count),
            date(job.created_at),
            `<button class="studio-icon" type="button" data-discovery-open="${job.id}" title="Xem danh sách ứng viên" aria-label="Xem danh sách ứng viên"><i data-lucide="list-filter"></i></button>`,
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
          `<h2>Tìm ứng viên</h2><p class="form-error">${e(error.message)}</p><button type="button" class="btn o" data-discovery-reload><i data-lucide="refresh-cw"></i>Thử lại</button>`,
        );
      return false;
    }
  }
  title(text = 'Tìm ứng viên') {
    return `<div class="dialog-title"><h2>${e(text)}</h2><button class="icon-btn" type="button" data-discovery-close title="Đóng" aria-label="Đóng"><i data-lucide="x"></i></button></div>`;
  }
  consent(label) {
    return `<label class="studio-check koc-import-consent"><input type="checkbox" name="acknowledge_cost" required><span>${label}</span></label>`;
  }
  async open(id = null) {
    if (!this.parent.canLeave()) return;
    this.job = null;
    this.rows = [];
    this.pending = null;
    this.dirty = false;
    this.search = '';
    this.filter = 'all';
    if (id) {
      const version = this.version;
      this.dialog.innerHTML =
        this.title() +
        '<p>Đang tải...</p><p class="form-error" data-discovery-error role="alert" hidden></p>';
      this.dialog.showModal();
      icons();
      try {
        const data = await api(endpoint + '/' + id);
        if (!this.dialog.open || this.version !== version) return;
        this.job = data.job;
        this.rows = data.candidates;
        this.paint();
        this.schedule();
      } catch (error) {
        if (this.dialog.open && this.version === version) this.error(error);
      }
      return;
    }
    this.dialog.innerHTML =
      this.title() +
      `<form class="koc-import-upload" data-discovery-form="create"><label>Từ khóa<textarea class="inp" name="queries" rows="4" maxlength="504" placeholder="review mỹ phẩm&#10;skincare Việt Nam" required></textarea></label><label>Ngành hàng<input class="inp" name="category" minlength="2" maxlength="100" required></label><div class="workbench-form-grid"><label>Tối đa video mỗi từ khóa<input class="inp" type="number" name="limit_per_query" min="1" max="20" value="10" step="1" required></label><label>Giới hạn lượt tìm (USD)<input class="inp" type="number" name="max_charge_usd" min="0.05" max="${this.cap}" step="0.01" value="${this.cap}" required></label></div>${this.consent('Tôi đồng ý chi phí lượt tìm trên Apify và đã kiểm tra quyền thu thập dữ liệu công khai.')}<button type="submit" class="btn"><i data-lucide="search"></i>Tìm ứng viên</button></form><p class="form-error" data-discovery-error role="alert" hidden></p>`;
    this.dialog.showModal();
    icons();
  }
  setBusy(value) {
    this.busy = value;
    this.dialog.setAttribute('aria-busy', String(value));
    this.dialog
      .querySelectorAll('button,input,select,textarea')
      .forEach((node) => {
        if (value) {
          node.dataset.discoveryDisabled = String(node.disabled);
          node.disabled = true;
        } else {
          node.disabled =
            (node.dataset.discoveryDisabled === undefined
              ? node.disabled
              : node.dataset.discoveryDisabled === 'true') ||
            (!!this.pending &&
              !!node.closest('form') &&
              node.type !== 'submit');
          delete node.dataset.discoveryDisabled;
        }
      });
  }
  error(error) {
    const box = this.dialog.querySelector('[data-discovery-error]');
    box.hidden = false;
    box.textContent = error.message;
  }
  async submit(action) {
    if (this.busy) return;
    const form = new FormData(this.dialog.querySelector('form'));
    const data =
      action === 'create'
        ? {
            request_id: crypto.randomUUID(),
            queries: String(form.get('queries'))
              .split(/\r?\n/)
              .map((s) => s.trim())
              .filter(Boolean),
            category: form.get('category'),
            limit_per_query: Number(form.get('limit_per_query')),
            max_charge_usd: Number(form.get('max_charge_usd')),
            acknowledge_cost: form.has('acknowledge_cost'),
          }
        : {
            request_id: crypto.randomUUID(),
            expected_updated_at: this.job.updated_at,
            ids: this.rows
              .filter((r) => r.status === 'selected')
              .map((r) => r.id),
            max_posts: Number(form.get('max_posts')),
            total_max_charge_usd: Number(form.get('total_max_charge_usd')),
            acknowledge_cost: form.has('acknowledge_cost'),
          };
    this.pending ||= { action, data };
    this.setBusy(true);
    this.dialog.querySelector('[data-discovery-error]').hidden = true;
    try {
      const result = await api(
        action === 'create' ? endpoint : `${endpoint}/${this.job.id}/launch`,
        { method: 'POST', data: this.pending.data },
      );
      this.pending = null;
      this.dirty = false;
      if (action === 'create') {
        this.job = result;
        this.paint();
        if (result.status === 'preview') {
          const detail = await api(endpoint + '/' + result.id);
          this.job = detail.job;
          this.rows = detail.candidates;
          this.paint();
        }
        this.schedule();
      } else {
        this.launched = result.jobs;
        this.dialog.innerHTML =
          this.title('Lượt quét đã tạo') +
          `<p>Tổng giới hạn: ${number(result.allocated_max_charge_usd)} USD · ${number(result.per_scan_max_charge_usd)} USD mỗi tài khoản</p>${table(
            ['Tài khoản', 'Trạng thái', ''],
            result.jobs.map((job) => [
              e('@' + job.input.username),
              e(scanLabels[job.status]),
              `<button type="button" class="studio-icon" data-discovery-scan="${job.id}" title="Xem tiến độ" aria-label="Xem tiến độ"><i data-lucide="scan-eye"></i></button>`,
            ]),
          )}<p class="form-error" data-discovery-error role="alert" hidden></p>`;
      }
      await this.render();
      await this.parent.scans.render();
      icons();
    } catch (error) {
      if (error.status && error.status < 500) this.pending = null;
      this.error(error);
    } finally {
      this.setBusy(false);
    }
  }
  schedule() {
    clearTimeout(this.timer);
    if (this.dialog.open && this.job && scanActive(this.job))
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
      if (scanActive(this.job))
        await api(
          `/api/v1/operations/koc-scans/${this.job.id}/${stop ? 'stop' : 'refresh'}`,
          { method: 'POST' },
        );
      const data = await api(endpoint + '/' + this.job.id);
      this.job = data.job;
      this.rows = data.candidates;
      this.paint();
      await this.render();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
      this.schedule();
    }
  }
  paint() {
    const job = this.job;
    this.dialog.innerHTML =
      this.title() +
      `<div class="koc-import-summary"><span class="chip tint-${job.status === 'preview' ? 'c' : 'd'}">${e(scanState(job))}</span><strong>${e(job.input.category)}</strong></div><p>${e(job.input.queries.join(' · '))}</p>${job.run_id ? safeLink('https://console.apify.com/actors/runs/' + job.run_id, 'Run Apify') : ''}${job.message ? `<p class="wb tint-d">${e(job.message)}</p>` : ''}${
        job.status === 'preview'
          ? `<p class="wb tint-d">Ứng viên chưa xác minh · Chưa đưa vào kho KOC hoặc train AI</p><div class="koc-import-toolbar"><label>Tìm tài khoản<input class="inp" data-discovery-filter type="search" value="${e(this.search)}"></label><label>Trạng thái<select class="inp" data-discovery-status>${[['all', 'Tất cả'], ...Object.entries(states)].map(([v, label]) => `<option value="${v}" ${this.filter === v ? 'selected' : ''}>${label}</option>`).join('')}</select></label></div><div data-discovery-rows></div>${
              job.report.warnings.length
                ? `<details><summary>${number(job.report.warnings.length)} lưu ý chất lượng</summary>${table(
                    ['Dòng', 'Lưu ý'],
                    job.report.warnings.map((w) => [
                      number(w.row),
                      e(w.message),
                    ]),
                  )}</details>`
                : ''
            }`
          : ''
      }<p class="form-error" data-discovery-error role="alert" hidden></p><footer class="koc-import-actions"><div class="campaign-row-actions">${job.status === 'preview' ? '<span data-discovery-selected></span><button type="button" class="btn" data-discovery-launch-form><i data-lucide="radar"></i>Quét đã chọn</button>' : ''}<button type="button" class="btn o" data-discovery-refresh><i data-lucide="refresh-cw"></i>Cập nhật</button>${job.status === 'running' ? '<button type="button" class="btn o" data-discovery-stop><i data-lucide="square"></i>Dừng tìm</button>' : ''}</div></footer>`;
    this.paintRows();
    icons();
  }
  paintRows() {
    const slot = this.dialog.querySelector('[data-discovery-rows]');
    if (!slot) return;
    const query = this.search.toLocaleLowerCase('vi');
    const rows = this.rows.filter(
      (r) =>
        (this.filter === 'all' || r.status === this.filter) &&
        `${r.display_name} ${r.handle} ${r.bio || ''}`
          .toLocaleLowerCase('vi')
          .includes(query),
    );
    slot.innerHTML = table(
      [
        'Chọn',
        'Tài khoản',
        'Followers',
        'Bio',
        'Nguồn tìm thấy',
        'Trạng thái',
        '',
      ],
      rows.map((r) => [
        `<input type="checkbox" data-candidate-select="${r.id}" aria-label="Chọn ${e(r.handle)}" ${r.status === 'selected' ? 'checked' : ''} ${r.status === 'dismissed' ? 'disabled' : ''}>`,
        `<b>${e(r.display_name)}</b><br>${safeLink(r.profile_url, '@' + r.handle)}`,
        number(r.follower_count),
        e(r.bio || 'Chưa có'),
        r.sources
          .map((s, i) => safeLink(s.url, s.query || 'Video ' + (i + 1)))
          .join('<br>'),
        `<span class="chip">${e(states[r.status])}</span>${r.last_scan_id ? `<br><button type="button" class="btn o s" data-discovery-scan="${r.last_scan_id}"><i data-lucide="scan-eye"></i>${e(scanLabels[r.scan_status] || 'Xem lượt quét')}</button>` : ''}`,
        `<div class="campaign-row-actions"><button type="button" class="studio-icon" data-discovery-deep="${r.id}" ${this.parent.collections.enabled ? '' : 'disabled'} title="Thu thập sâu KOC" aria-label="Thu thập sâu KOC"><i data-lucide="layers"></i></button><button type="button" class="studio-icon" data-candidate-status="${r.status === 'dismissed' ? 'candidate' : 'dismissed'}" data-id="${r.id}" title="${r.status === 'dismissed' ? 'Khôi phục ứng viên' : 'Bỏ qua ứng viên'}" aria-label="${r.status === 'dismissed' ? 'Khôi phục ứng viên' : 'Bỏ qua ứng viên'}"><i data-lucide="${r.status === 'dismissed' ? 'rotate-ccw' : 'eye-off'}"></i></button></div>`,
      ]),
      'Chưa có ứng viên phù hợp.',
      'koc-candidates-table',
    );
    const selected = this.rows.filter((r) => r.status === 'selected').length;
    this.dialog.querySelector('[data-discovery-selected]').textContent =
      `${selected} đã chọn`;
    this.dialog.querySelector('[data-discovery-launch-form]').disabled =
      !selected || selected > 2 || !this.enabled;
    this.dialog.querySelector('[data-discovery-launch-form]').title =
      selected > 2
        ? 'Mỗi đợt quét tối đa 2 tài khoản'
        : 'Quét chi tiết các tài khoản đã chọn';
    icons();
  }
  async review(id, status) {
    if (this.busy || this.pending) return;
    this.setBusy(true);
    try {
      await api(`${endpoint}/${this.job.id}/review`, {
        method: 'POST',
        data: {
          request_id: crypto.randomUUID(),
          expected_updated_at: this.job.updated_at,
          ids: [id],
          status,
        },
      });
      const data = await api(endpoint + '/' + this.job.id);
      this.job = data.job;
      this.rows = data.candidates;
      this.paint();
    } catch (error) {
      try {
        const data = await api(endpoint + '/' + this.job.id);
        this.job = data.job;
        this.rows = data.candidates;
        this.paint();
      } catch {
        /* Keep the last loaded list if reconciling the review fails. */
      }
      this.error(error);
    } finally {
      this.setBusy(false);
      this.paintRows();
    }
  }
  launchForm() {
    if (this.busy) return;
    const selected = this.rows.filter((r) => r.status === 'selected');
    if (!selected.length || selected.length > 2) return;
    this.pending = null;
    this.dirty = false;
    this.dialog.innerHTML =
      this.title('Quét ứng viên đã chọn') +
      `<p>${e(selected.map((r) => '@' + r.handle).join(' · '))}</p><form class="koc-import-upload" data-discovery-form="launch"><div class="workbench-form-grid"><label>Tối đa bài mỗi tài khoản<input type="number" class="inp" name="max_posts" min="20" max="500" value="200" step="1" required></label><label>Tổng giới hạn quét chi tiết (USD)<input type="number" class="inp" name="total_max_charge_usd" min="${selected.length * 0.05}" max="${this.cap}" value="${this.cap}" step="0.01" required></label></div>${this.consent('Tôi đồng ý chi phí quét chi tiết, tách khỏi lượt tìm; tổng giới hạn được chia đều cho các tài khoản đã chọn.')}<div class="campaign-row-actions"><button type="submit" class="btn"><i data-lucide="radar"></i>Bắt đầu quét</button><button type="button" class="btn o" data-discovery-back><i data-lucide="arrow-left"></i>Quay lại</button></div></form><p class="form-error" data-discovery-error role="alert" hidden></p>`;
    this.dialog.scrollTop = 0;
    icons();
  }
  async openScan(id) {
    if (this.busy) return;
    this.setBusy(true);
    try {
      const job = await api('/api/v1/operations/koc-scans/' + id);
      this.setBusy(false);
      this.parent.scans.open(job);
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
    }
  }
}
