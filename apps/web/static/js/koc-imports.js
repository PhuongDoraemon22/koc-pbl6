import { api, escape as e, icons, toast } from './ui.js';
import { clayIllustration } from './clay-illustrations.js';
import { KocScans } from './koc-scans.js';
import { KocDiscovery } from './koc-discovery.js';
import { KocCollections } from './koc-collections.js';
import { updateKocSection } from './koc-live.js';
import {
  date,
  empty,
  number,
  safeLink,
  table,
} from './marketing/components.js';

const endpoint = '/api/v1/operations/koc-imports';
const states = {
  pending: 'Chờ xác nhận',
  committed: 'Đã nhập',
  cancelled: 'Đã hủy',
};
const stamp = (value) =>
  value ? new Date(value).toLocaleString('vi-VN') : 'Chưa có';

export class KocImports {
  constructor(main) {
    this.main = main;
    this.scans = new KocScans(this);
    this.discovery = new KocDiscovery(this);
    this.collections = new KocCollections(this);
    this.query = { page: 1, page_size: 10, search: '' };
    this.revision = 0;
    this.dialog = document.createElement('dialog');
    this.dialog.className =
      'workbench-dialog operation-dialog koc-import-dialog koc-file-dialog';
    document.body.append(this.dialog);
    main.addEventListener('click', (event) => {
      if (!this.active) return;
      if (event.target.closest('[data-koc-import-new]')) this.open();
      if (event.target.closest('[data-koc-import-public]')) this.openPublic();
      const batch = event.target.closest('[data-koc-import-batch]');
      if (batch) this.openBatch(batch.dataset.kocImportBatch);
      const page = event.target.closest('[data-koc-import-page]');
      if (page && !page.disabled) {
        this.query.page = Math.max(
          1,
          (this.catalog?.page || this.query.page) +
            Number(page.dataset.kocImportPage),
        );
        this.refreshData();
      }
      if (event.target.closest('[data-koc-import-retry]')) this.refreshPage();
    });
    main.addEventListener('submit', (event) => {
      if (!this.active || !event.target.matches('[data-koc-import-search]'))
        return;
      event.preventDefault();
      this.query = {
        page: 1,
        page_size: Number(new FormData(event.target).get('page_size')),
        search: new FormData(event.target).get('search').trim(),
      };
      this.refreshData();
    });
    main.addEventListener('change', (event) => {
      if (!this.active || !event.target.matches('[data-koc-import-size]'))
        return;
      this.query = {
        ...this.query,
        page: 1,
        page_size: Number(event.target.value),
      };
      this.refreshData();
    });
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('[data-koc-import-close]')) this.close();
      if (event.target.closest('[data-koc-import-choose]'))
        this.dialog.querySelector('[name=file]').click();
      const decision = event.target.closest('[data-koc-import-decision]');
      if (decision) this.decide(decision.dataset.kocImportDecision);
      const expand = event.target.closest('[data-koc-import-expand]');
      if (expand) {
        this.expanded ||= {};
        this.expanded[expand.dataset.kocImportExpand] =
          !this.expanded[expand.dataset.kocImportExpand];
        this.paintBatch();
      }
    });
    this.dialog.addEventListener('submit', (event) => {
      if (event.target.matches('[data-koc-public-preview]')) {
        event.preventDefault();this.previewPublic();return;
      }
      if (!event.target.matches('[data-koc-import-upload]')) return;
      event.preventDefault();
      this.preview();
    });
    this.dialog.addEventListener('input', () => {
      this.dirty = true;
      this.prepareRequest = null;
    });
    this.dialog.addEventListener('change', () => {
      this.dirty = true;
      this.prepareRequest = null;
      const name = this.dialog.querySelector('[data-koc-import-filename]');
      if (name)
        name.textContent =
          this.dialog.querySelector('[name=file]')?.files[0]?.name ||
          'Chưa chọn tệp';
    });
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.close();
    });
    window.addEventListener('beforeunload', (event) => {
      if (this.dialog.open && (this.busy || (this.dirty && !this.batch))) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
    document.addEventListener('visibilitychange', () => {
      if (!this.active) return;
      if (document.hidden) clearTimeout(this.liveTimer);
      else this.refreshPage();
    });
    window.addEventListener('focus', () => {
      if (this.active && !document.hidden) this.refreshPage();
    });
  }
  cancel() {
    clearTimeout(this.liveTimer);
    this.refreshing = null;
    this.scans.cancel();
    this.discovery.cancel();
    this.collections.cancel();
    this.active = false;
    this.revision++;
  }
  canLeave() {
    if (!this.collections.canLeave()) return false;
    if (!this.discovery.canLeave()) return false;
    if (!this.scans.canLeave()) return false;
    if (this.busy) return false;
    if (
      this.dialog.open &&
      this.dirty &&
      !this.batch &&
      !confirm('Bỏ tệp và thông tin chưa kiểm tra?')
    )
      return false;
    this.dialog.close();
    this.dirty = false;
    this.modalVersion = (this.modalVersion || 0) + 1;
    return true;
  }
  close() {
    this.canLeave();
  }
  header(title) {
    return `<div class="dialog-title"><h2>${e(title)}</h2><button class="icon-btn" type="button" data-koc-import-close title="Đóng" aria-label="Đóng"><i data-lucide="x"></i></button></div>`;
  }
  async render() {
    this.active = true;
    this.revision++;
    this.refreshing = null;
    clearTimeout(this.liveTimer);
    this.main.innerHTML = `<header class="studio-page-heading clay-illustrated-heading"><div><p class="studio-eyebrow">Nguồn dữ liệu</p><h1>Kho dữ liệu KOC</h1><small data-koc-import-sync role="status">Đang cập nhật dữ liệu...</small></div>${clayIllustration('creators')}<button type="button" class="btn o" data-koc-import-public><i data-lucide="link"></i>Lấy từ link miễn phí</button><button type="button" class="btn" data-koc-import-new><i data-lucide="file-up"></i>Nhập JSON Apify</button></header><section class="operation-section" data-koc-discovery></section><section class="operation-section" data-koc-scans></section><section class="operation-section" data-koc-collections></section><form data-koc-import-search class="koc-import-toolbar"><label>Tìm hồ sơ<input class="inp" name="search" type="search" maxlength="100" value="${e(this.query.search)}"></label><label>Hồ sơ mỗi trang<select class="inp" name="page_size" data-koc-import-size><option value="10" ${this.query.page_size === 10 ? 'selected' : ''}>10 hồ sơ</option><option value="20" ${this.query.page_size === 20 ? 'selected' : ''}>20 hồ sơ</option></select></label><button type="submit" class="btn o"><i data-lucide="search"></i>Tìm</button><span data-koc-import-total></span></form><section class="operation-section" data-koc-import-profiles><h2>Hồ sơ đã nhập</h2><p>Đang tải...</p></section><section class="operation-section" data-koc-import-batches><h2>Lô nhập gần đây của tôi</h2><p>Đang tải...</p></section>`;
    icons();
    await this.refreshPage();
  }
  scheduleRefresh() {
    clearTimeout(this.liveTimer);
    if (this.active && !document.hidden)
      this.liveTimer = setTimeout(() => this.refreshPage(), 5000);
  }
  async refreshPage() {
    if (!this.active || document.hidden) return;
    if (this.refreshing) return this.refreshing;
    clearTimeout(this.liveTimer);
    const revision = this.revision;
    const pending = Promise.allSettled([
      this.refreshData(),
      this.scans.render({ background: true }),
      this.discovery.render({ background: true }),
      this.collections.render({ background: true }),
    ]);
    this.refreshing = pending;
    const results = await pending;
    if (this.refreshing !== pending) return;
    this.refreshing = null;
    if (!this.active || this.revision !== revision) return;
    const status = this.main.querySelector('[data-koc-import-sync]');
    if (status)
      status.textContent = results.every(
        (r) => r.status === 'fulfilled' && r.value !== false,
      )
        ? `Dữ liệu tự cập nhật · ${new Date().toLocaleTimeString('vi-VN')}`
        : 'Kết nối tạm gián đoạn. Dữ liệu đang hiển thị được giữ lại và sẽ tự cập nhật khi kết nối trở lại.';
    this.scheduleRefresh();
  }
  async refreshData() {
    if (!this.active) return;
    const revision = this.revision;
    const request = (this.dataRevision = (this.dataRevision || 0) + 1);
    try {
      const data = await api(endpoint + '?' + new URLSearchParams(this.query));
      if (
        !this.active ||
        revision !== this.revision ||
        request !== this.dataRevision
      )
        return;
      this.query.page = data.page;
      this.catalog = data;
      this.main.querySelector('[data-koc-import-total]').textContent =
        `${number(data.total)} hồ sơ`;
      updateKocSection(
        this.main.querySelector('[data-koc-import-profiles]'),
        `<h2>Hồ sơ đã nhập</h2>${table(
          [
            'KOC',
            'ID TikTok',
            'Ngành',
            'Followers',
            'Thời điểm thu thập',
            'Bản đo',
          ],
          data.items.map((k) => [
            `<b>${e(k.display_name)}</b><br><small>@${e(k.handle)}</small>`,
            e(k.platform_user_id),
            e(k.categories.join(', ')),
            number(k.follower_count),
            stamp(k.observed_at),
            number(k.observations),
          ]),
        )}<nav class="studio-pagination koc-import-pagination" aria-label="Phân trang hồ sơ KOC"><span>${number(data.total ? (data.page - 1) * data.page_size + 1 : 0)}–${number(Math.min(data.page * data.page_size, data.total))} / ${number(data.total)} hồ sơ</span><div><span>Trang ${number(data.page)}/${number(Math.max(1, Math.ceil(data.total / data.page_size)))}</span><button type="button" class="btn o s" data-koc-import-page="-1" ${data.page <= 1 ? 'disabled' : ''} aria-label="Trang trước"><i data-lucide="chevron-left"></i>Trước</button><button type="button" class="btn o s" data-koc-import-page="1" ${data.page * data.page_size >= data.total ? 'disabled' : ''} aria-label="Trang sau">Sau<i data-lucide="chevron-right"></i></button></div></nav>`,
      );
      updateKocSection(
        this.main.querySelector('[data-koc-import-batches]'),
        `<h2>Lô nhập gần đây của tôi</h2>${table(
          ['Tệp', 'Hồ sơ', 'Bài đăng', 'Trạng thái', 'Ngày tạo', ''],
          data.batches.map((b) => [
            e(b.file_name),
            number(b.profile_count),
            number(b.post_count),
            e(states[b.status] || b.status),
            stamp(b.created_at),
            `<button type="button" class="studio-icon" data-koc-import-batch="${b.id}" title="Xem lô nhập" aria-label="Xem lô nhập"><i data-lucide="file-search"></i></button>`,
          ]),
        )}`,
      );
      return true;
    } catch (error) {
      if (
        !this.active ||
        revision !== this.revision ||
        request !== this.dataRevision
      )
        return;
      for (const key of ['profiles', 'batches']) {
        const slot = this.main.querySelector(`[data-koc-import-${key}]`);
        if (slot && !slot.kocMarkup)
          updateKocSection(
            slot,
            empty(error.message) +
              '<button type="button" class="btn o" data-koc-import-retry><i data-lucide="refresh-cw"></i>Thử lại</button>',
          );
      }
      return false;
    }
  }
  open() {
    if (this.busy || !this.canLeave()) return;
    this.batch = null;
    this.pending = null;
    this.prepareRequest = null;
    this.dirty = false;
    this.dialog.innerHTML =
      this.header('Nhập dữ liệu KOC') +
      `<form data-koc-import-upload class="koc-import-upload"><label for="koc-import-file">Tệp JSON nguồn TikTok</label><div class="koc-import-file"><input class="sr-only" id="koc-import-file" name="file" type="file" accept=".json,application/json" required><button type="button" class="btn o" data-koc-import-choose><i data-lucide="folder-open"></i>Chọn tệp</button><span data-koc-import-filename>Chưa chọn tệp</span></div><label>Nguồn dữ liệu<select class="inp" name="provider"><option value="apify/clockworks-tiktok">Apify / Clockworks</option><option value="tiktok/public-web">Trang TikTok công khai · miễn phí</option></select></label><div class="workbench-form-grid"><label>Ngành hàng<input class="inp" name="category" minlength="2" maxlength="100" required></label><label>Thời điểm dữ liệu được thu thập<input class="inp" name="observed_at" type="datetime-local" step="1" required></label></div><label>Link nguồn thu thập<input class="inp" name="source_url" type="url" maxlength="500" placeholder="Link TikTok hoặc run/dataset Apify, khớp nguồn đã chọn"></label><button type="submit" class="btn"><i data-lucide="scan-line"></i>Kiểm tra và xem trước</button></form><p class="form-error" data-koc-import-error role="alert" hidden></p><div data-koc-import-issues aria-live="polite"></div>`;
    this.dialog.showModal();
    icons();
  }
  openPublic() {
    if (this.busy || !this.canLeave()) return;
    this.batch=null;this.pending=null;this.prepareRequest=null;this.dirty=false;
    this.dialog.innerHTML=this.header('Lấy dữ liệu từ link TikTok')+`<form data-koc-public-preview class="koc-import-upload"><p>Dán link bài đăng công khai để lấy thông tin KOC và bản đo hiện tại, miễn phí. Bạn xem lại dữ liệu trước khi xác nhận nhập.</p><label>Link bài TikTok<input class="inp" type="url" name="url" required maxlength="500" placeholder="https://www.tiktok.com/@taikhoan/video/ID"></label><label>Ngành hàng của hồ sơ<input class="inp" name="category" required minlength="2" maxlength="100" placeholder="Ví dụ: Giày dép"></label><p class="studio-muted">Dữ liệu chỉ được dùng train sau khi tạo dataset và duyệt nhãn. Link cần đăng nhập hoặc không còn công khai có thể không lấy được.</p><button class="btn" type="submit"><i data-lucide="scan-line"></i>Lấy và xem trước</button></form><p class="form-error" data-koc-import-error role="alert" hidden></p><div data-koc-import-issues aria-live="polite"></div>`;
    this.dialog.showModal();icons();
  }
  async previewPublic() {
    if (this.busy) return;
    const form=this.dialog.querySelector('form');if(!form.reportValidity())return;
    const data=Object.fromEntries(new FormData(form));
    this.prepareRequest ||= crypto.randomUUID();data.request_id=this.prepareRequest;
    this.dialog.querySelector('[data-koc-import-error]').hidden=true;this.setBusy(true);
    try {
      const result=await api(endpoint+'/public-video/preview',{method:'POST',data});
      if (!result.can_prepare) this.dialog.querySelector('[data-koc-import-issues]').innerHTML=`<h3>Dữ liệu chưa hợp lệ</h3>${table(['Dòng','Lỗi'],result.errors.map(r=>[number(r.row),e(r.message)]))}`;
      else {this.batch=result.batch;this.dirty=false;this.pending=null;this.paintBatch();await this.refreshData();}
    } catch(error) {this.error(error);}
    finally {this.setBusy(false);}
  }
  setBusy(value) {
    this.busy = value;
    this.dialog.setAttribute('aria-busy', String(value));
    this.dialog.querySelectorAll('button,input,select').forEach((node) => {
      node.disabled = value;
    });
  }
  error(error) {
    const box = this.dialog.querySelector('[data-koc-import-error]');
    box.hidden = false;
    box.textContent = error.message;
  }
  async preview() {
    if (this.busy) return;
    const form = new FormData(this.dialog.querySelector('form'));
    const observed = new Date(form.get('observed_at'));
    if (Number.isNaN(observed.valueOf())) return;
    form.set('observed_at', observed.toISOString());
    this.prepareRequest ||= crypto.randomUUID();
    form.set('request_id', this.prepareRequest);
    this.dialog.querySelector('[data-koc-import-error]').hidden = true;
    this.setBusy(true);
    try {
      const result = await api(endpoint + '/preview', { method: 'POST', form });
      if (!result.can_prepare) {
        this.dialog.querySelector('[data-koc-import-issues]').innerHTML =
          `<h3>Dữ liệu chưa hợp lệ</h3>${table(
            ['Dòng', 'Lỗi'],
            result.errors.map((r) => [number(r.row), e(r.message)]),
          )}`;
      } else {
        this.batch = result.batch;
        this.dirty = false;
        this.pending = null;
        this.paintBatch();
        await this.refreshData();
      }
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
    }
  }
  async openBatch(id) {
    if (this.busy || !this.canLeave()) return;
    const version = this.modalVersion;
    this.batch = null;
    this.pending = null;
    this.dialog.innerHTML =
      this.header('Lô nhập KOC') +
      '<p>Đang tải...</p><p class="form-error" data-koc-import-error role="alert" hidden></p>';
    this.dialog.showModal();
    icons();
    try {
      const batch = await api(endpoint + '/' + id);
      if (!this.dialog.open || version !== this.modalVersion) return;
      this.batch = batch;
      this.paintBatch();
    } catch (error) {
      if (this.dialog.open && version === this.modalVersion) this.error(error);
    }
  }
  paintBatch() {
    const b = this.batch;
    const acknowledge =
      this.dialog.querySelector('[name=acknowledge]')?.checked || false;
    if (this.expandedBatch !== b.id) {
      this.expandedBatch = b.id;
      this.expanded = {};
    }
    const profileLimit = this.expanded.profiles ? b.profiles.length : 20;
    const postLimit = this.expanded.posts ? b.posts.length : 20;
    const expandButton = (key, count) =>
      count > 20
        ? `<button type="button" class="btn o s" data-koc-import-expand="${key}"><i data-lucide="${this.expanded[key] ? 'minimize-2' : 'list'}"></i>${this.expanded[key] ? 'Thu gọn' : 'Xem toàn bộ'}</button>`
        : '';
    this.dialog.innerHTML =
      this.header('Lô nhập KOC') +
      `<div class="koc-import-summary"><span class="chip tint-${b.status === 'committed' ? 'c' : 'd'}">${e(b.status === 'pending' && !b.can_commit ? 'Hết hạn' : states[b.status])}</span><span class="chip tint-a">Chưa cấp quyền train AI</span><strong>${number(b.profile_count)} hồ sơ · ${number(b.post_count)} bài đăng</strong></div><dl class="koc-import-source"><dt>Tệp</dt><dd>${e(b.file_name)}</dd><dt>Ngành</dt><dd>${e(b.category)}</dd><dt>Thu thập</dt><dd>${stamp(b.observed_at)}</dd><dt>Hết hạn xác nhận</dt><dd>${stamp(b.expires_at)}</dd><dt>SHA-256</dt><dd>${e(b.file_sha256)}</dd></dl>${safeLink(b.source_url, 'Nguồn thu thập')}<section><div class="studio-section-title"><h3>Hồ sơ (${Math.min(profileLimit, b.profiles.length)}/${number(b.profile_count)})</h3>${expandButton('profiles', b.profiles.length)}</div>${table(
        ['Tên', 'Tài khoản', 'Followers', 'Bio'],
        b.profiles
          .slice(0, profileLimit)
          .map((p) => [
            e(p.display_name),
            e(p.handle),
            number(p.follower_count),
            e(p.bio || 'Chưa có'),
          ]),
      )}</section><section><div class="studio-section-title"><h3>Bài đăng (${Math.min(postLimit, b.posts.length)}/${number(b.post_count)})</h3>${expandButton('posts', b.posts.length)}</div>${table(
        ['Bài', 'Ngày đăng', 'Views', 'Likes', 'Comments', 'Shares', 'Saves'],
        b.posts
          .slice(0, postLimit)
          .map((p) => [
            safeLink(p.source_url, p.caption || p.post_key),
            date(p.published_at),
            ...['views', 'likes', 'comments', 'shares', 'saves'].map((key) =>
              number(p[key]),
            ),
          ]),
        'Chưa có bài đăng.',
        'koc-import-posts-table',
      )}</section>${
        b.warnings.length
          ? `<details><summary>${number(b.warnings.length)} lưu ý chất lượng</summary>${table(
              ['Dòng', 'Lưu ý'],
              b.warnings.map((w) => [number(w.row), e(w.message)]),
            )}</details>`
          : ''
      }<p class="form-error" data-koc-import-error role="alert" hidden></p>${b.can_commit ? `<footer class="koc-import-actions"><label class="studio-check koc-import-consent"><input type="checkbox" name="acknowledge" ${acknowledge ? 'checked' : ''}><span>Tôi xác nhận đã kiểm tra nguồn và quyền hiển thị dữ liệu này.</span></label><div class="campaign-row-actions"><button type="button" class="btn" data-koc-import-decision="commit"><i data-lucide="check-check"></i>Duyệt và nhập</button><button type="button" class="btn o" data-koc-import-decision="cancel"><i data-lucide="x"></i>Hủy lô</button></div></footer>` : ''}${b.response ? `<p class="wb tint-c">${number(b.response.profiles_created)} hồ sơ mới · ${number(b.response.observations_inserted)} bản đo mới · ${number(b.response.observations_skipped)} bản đo trùng bỏ qua</p>` : ''}`;
    this.dialog.scrollTop = 0;
    icons();
  }
  async decide(action) {
    if (this.busy || !this.batch?.can_commit) return;
    const acknowledge = this.dialog.querySelector('[name=acknowledge]').checked;
    if (action === 'commit' && !acknowledge) {
      this.error(
        new Error('Cần xác nhận đã kiểm tra nguồn và quyền hiển thị.'),
      );
      return;
    }
    if (this.pending && this.pending.action !== action) {
      this.error(
        new Error(
          'Hãy thử lại thao tác trước để xác định kết quả sau lỗi kết nối.',
        ),
      );
      return;
    }
    this.pending ||= {
      action,
      request_id: crypto.randomUUID(),
      expected_updated_at: this.batch.updated_at,
      acknowledge_display_rights: acknowledge,
    };
    this.setBusy(true);
    try {
      const result = await api(endpoint + '/' + this.batch.id + '/commands', {
        method: 'POST',
        data: this.pending,
      });
      this.batch = {
        ...this.batch,
        status: result.status,
        can_commit: false,
        response: result,
      };
      this.pending = null;
      this.dirty = false;
      this.paintBatch();
      toast(action === 'commit' ? 'Đã nhập dữ liệu KOC.' : 'Đã hủy lô nhập.');
      await this.refreshData();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
    }
  }
}
