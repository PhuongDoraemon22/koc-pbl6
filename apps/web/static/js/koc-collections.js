import { api, escape as e, icons } from './ui.js';
import {readNumericInput} from './number-inputs.js';
import { date, number, safeLink, table } from './marketing/components.js';
import { updateKocSection } from './koc-live.js';

const endpoint = '/api/v1/operations/koc-collections';
const labels = {
  queued: 'Đang xếp hàng',
  running: 'Đang thu thập',
  preview: 'Chờ duyệt nguồn',
  committed: 'Đã nhập',
  cancelled: 'Đã hủy',
  failed: 'Chưa hoàn tất',
  uncertain: 'Cần kiểm tra Apify',
};
const stages = {
  history_new: 'Chờ lấy lịch sử',
  history_starting: 'Khởi chạy lịch sử',
  history_poll: 'Thu thập lịch sử 12 tháng',
  comments_new: 'Chờ lấy bình luận',
  comments_starting: 'Khởi chạy bình luận',
  comments_poll: 'Thu thập mẫu bình luận',
  prepare: 'Kiểm tra nguồn',
  done: 'Hoàn tất xử lý',
};
const states = {
  ready: 'Đã tính',
  missing: 'Thiếu dữ liệu',
  pending: 'Chờ dữ liệu / AI',
};
const numeric = (key, label, min, max, value, step = 1) =>
  `<label>${label}<input class="inp" type="number" name="${key}" min="${min}" max="${max}" value="${value}" step="${step}" required></label>`;

export class KocCollections {
  constructor(parent) {
    this.parent = parent;
    this.dialog = document.createElement('dialog');
    this.dialog.className =
      'workbench-dialog operation-dialog koc-import-dialog koc-collection-dialog';
    document.body.append(this.dialog);
    parent.main.addEventListener('click', (event) => {
      if (!parent.active) return;
      if (event.target.closest('[data-collection-new]')) this.open();
      const row = event.target.closest('[data-collection-open]');
      if (row) this.openJob(row.dataset.collectionOpen);
      if (event.target.closest('[data-collection-reload]')) this.render();
    });
    this.dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      this.canLeave();
    });
    this.dialog.addEventListener('input', () => {
      this.dirty = true;
      this.total();
    });
    this.dialog.addEventListener('submit', (event) => {
      event.preventDefault();
      this.create();
    });
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('[data-collection-close]')) this.canLeave();
      if (event.target.closest('[data-collection-refresh]')) this.refresh();
      const decision = event.target.closest('[data-collection-decision]');
      if (decision) this.decide(decision.dataset.collectionDecision);
    });
    window.addEventListener('beforeunload', (event) => {
      if (
        this.busy ||
        (this.dialog.open && !this.job && (this.dirty || this.pending))
      ) {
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
      !this.job &&
      (this.dirty || this.pending) &&
      !confirm(
        this.pending
          ? 'Yêu cầu có thể đã gửi. Đóng và kiểm tra lịch sử trước khi tạo tác vụ mới?'
          : 'Bỏ thông tin chưa gửi?',
      )
    )
      return false;
    this.cancel();
    this.dialog.close();
    this.dirty = false;
    return true;
  }
  async render({ background = false } = {}) {
    const revision = (this.catalogRevision = (this.catalogRevision || 0) + 1);
    const slot = this.parent.main.querySelector('[data-koc-collections]');
    if (!slot) return;
    try {
      const data = await api(endpoint);
      if (
        !slot.isConnected ||
        !this.parent.active ||
        revision !== this.catalogRevision
      )
        return;
      this.enabled = data.enabled;
      this.cap = Math.min(5, data.max_charge_usd);
      this.worker = data.worker;
      updateKocSection(
        slot,
        `<div class="studio-section-title"><h2>Thu thập sâu KOC</h2><div><button type="button" class="btn o" data-collection-reload><i data-lucide="refresh-cw"></i>Cập nhật</button><button type="button" class="btn" data-collection-new ${this.enabled ? '' : 'disabled'}><i data-lucide="layers"></i>Thu thập sâu</button></div></div>${this.enabled ? '' : '<p class="wb tint-d">Cần bật Apify và tổng giới hạn backend từ 1 USD.</p>'}${data.worker ? `<p class="wb ${data.worker.status === 'running' ? '' : 'tint-d'}" data-collection-worker role="status">${e(data.worker.message)}</p>` : ''}${table(
          ['Tài khoản', 'Trạng thái', 'Tiến độ', 'Ngày tạo', ''],
          data.items.map((j) => [
            e('@' + j.input.username),
            e(labels[j.status]),
            e(stages[j.stage]),
            date(j.created_at),
            `<button class="studio-icon" type="button" data-collection-open="${j.id}" title="Xem tác vụ thu thập" aria-label="Xem tác vụ thu thập"><i data-lucide="scan-eye"></i></button>`,
          ]),
        )}`,
      );
      return true;
    } catch (error) {
      if (
        slot.isConnected &&
        this.parent.active &&
        revision === this.catalogRevision &&
        (!background || !slot.kocMarkup)
      )
        updateKocSection(
          slot,
          `<h2>Thu thập sâu KOC</h2><p class="form-error">${e(error.message)}</p><button type="button" class="btn o" data-collection-reload><i data-lucide="refresh-cw"></i>Thử lại</button>`,
        );
      return false;
    }
  }
  header() {
    return '<div class="dialog-title"><h2>Thu thập sâu KOC</h2><button class="icon-btn" type="button" data-collection-close title="Đóng" aria-label="Đóng"><i data-lucide="x"></i></button></div>';
  }
  open(suggestion = {}) {
    if (!this.parent.canLeave() || !this.enabled) return;
    this.job = null;
    this.pending = null;
    this.decision = null;
    this.dirty = false;
    this.expectedId = suggestion.platform_user_id || null;
    this.dialog.innerHTML =
      this.header() +
      `<form class="koc-import-upload"><p>Mặc định lấy tối đa 50 bài và 30 bình luận để kiểm tra dữ liệu ban đầu. Có thể tăng giới hạn khi cần khảo sát sâu hơn.</p><label>Tài khoản TikTok<input class="inp" name="username" maxlength="250" value="${e(suggestion.handle || '')}" placeholder="@username" required></label><label>Ngành hàng<input class="inp" name="category" minlength="2" maxlength="100" value="${e(suggestion.category || '')}" required></label><div class="workbench-form-grid">${numeric('max_history_posts', 'Tối đa bài trong 12 tháng', 20, 500, 50)}${numeric('comment_posts', 'Số bài gần đây lấy bình luận', 1, 10, 3)}${numeric('comments_per_post', 'Tối đa bình luận mỗi bài', 1, 50, 10)}</div><div class="workbench-form-grid">${numeric('history_max_charge_usd', 'Trần lượt lịch sử (USD)', 0.5, this.cap - 0.5, 0.5, 0.01)}${numeric('comments_max_charge_usd', 'Trần lượt bình luận (USD)', 0.5, this.cap - 0.5, 0.5, 0.01)}</div><output class="wb tint-d" data-collection-total></output><label class="studio-check koc-import-consent"><input type="checkbox" name="acknowledge_cost" required><span>Tôi xác nhận tổng giới hạn chi phí cho hai lượt Apify và quyền thu thập nguồn công khai. Dữ liệu chưa được cấp quyền train AI.</span></label><button class="btn" type="submit"><i data-lucide="layers"></i>Tạo tác vụ</button></form><p class="form-error" data-collection-error role="alert" hidden></p>`;
    this.total();
    this.dialog.showModal();
    icons();
  }
  total() {
    const box = this.dialog.querySelector('[data-collection-total]');
    if (!box) return;
    const total = ['history_max_charge_usd', 'comments_max_charge_usd'].reduce(
      (sum, key) =>
        sum + (readNumericInput(this.dialog.querySelector(`[name=${key}]`))??0),
      0,
    );
    box.textContent = `Tổng giới hạn: ${number(total)} USD / ${number(this.cap)} USD tối đa`;
  }
  setBusy(value) {
    this.busy = value;
    this.dialog.setAttribute('aria-busy', String(value));
    this.dialog.querySelectorAll('input,button').forEach((node) => {
      node.disabled = !!(
        value ||
        (!this.job && this.pending && node.matches('input'))
      );
    });
  }
  error(error) {
    const box = this.dialog.querySelector('[data-collection-error]');
    box.textContent = error.message;
    box.hidden = false;
  }
  async create() {
    if (this.busy) return;
    if (!this.pending) {
      const form = new FormData(this.dialog.querySelector('form'));
      const data = {
        request_id: crypto.randomUUID(),
        username: form.get('username'),
        category: form.get('category'),
        expected_platform_user_id: this.expectedId,
        acknowledge_cost: form.has('acknowledge_cost'),
      };
      for (const key of [
        'max_history_posts',
        'comment_posts',
        'comments_per_post',
        'history_max_charge_usd',
        'comments_max_charge_usd',
      ])
        data[key] = Number(form.get(key));
      if (
        data.history_max_charge_usd + data.comments_max_charge_usd >
        this.cap
      ) {
        this.error(new Error('Tổng giới hạn vượt mức backend cho phép.'));
        return;
      }
      this.pending = data;
    }
    this.setBusy(true);
    try {
      this.job = await api(endpoint, { method: 'POST', data: this.pending });
      this.pending = null;
      this.dirty = false;
      this.paint();
      await this.render();
    } catch (error) {
      if ([403, 409, 422].includes(error.status)) this.pending = null;
      this.error(error);
    } finally {
      this.setBusy(false);
      this.schedule();
    }
  }
  async openJob(id) {
    if (!this.parent.canLeave()) return;
    this.job = null;
    this.pending = null;
    this.decision = null;
    this.dirty = false;
    const version = this.version;
    this.dialog.innerHTML =
      this.header() +
      '<p>Đang tải tác vụ...</p><p class="form-error" data-collection-error role="alert" hidden></p>';
    this.dialog.showModal();
    icons();
    this.setBusy(true);
    try {
      const job = await api(`${endpoint}/${id}`);
      if (!this.dialog.open || version !== this.version) return;
      this.job = job;
      this.paint();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
      this.schedule();
    }
  }
  schedule() {
    clearTimeout(this.timer);
    if (this.dialog.open && ['queued', 'running'].includes(this.job?.status))
      this.timer = setTimeout(() => {
        if (document.hidden) this.schedule();
        else this.refresh();
      }, 5000);
  }
  async refresh() {
    if (this.busy || !this.job) return;
    this.setBusy(true);
    try {
      this.job = await api(`${endpoint}/${this.job.id}`);
      this.paint();
      await this.render();
    } catch (error) {
      this.error(error);
    } finally {
      this.setBusy(false);
      this.schedule();
    }
  }
  async decide(action) {
    if (this.busy || !this.job) return;
    const acknowledged = !!this.dialog.querySelector(
      '[name=collection_acknowledge]',
    )?.checked;
    if (action === 'commit' && !acknowledged) {
      this.error(
        new Error('Cần xác nhận nguồn và quyền hiển thị trước khi nhập.'),
      );
      return;
    }
    if (
      action === 'cancel' &&
      !confirm(
        'Dừng hoặc hủy tác vụ? Chi phí đã phát sinh không được hoàn tác.',
      )
    )
      return;
    if (this.decision && this.decision.action !== action) {
      this.error(
        new Error('Cập nhật tác vụ để xác định kết quả thao tác trước.'),
      );
      return;
    }
    this.decision ||= {
      request_id: crypto.randomUUID(),
      expected_updated_at: this.job.updated_at,
      action,
      acknowledge_display_rights: acknowledged,
    };
    this.setBusy(true);
    try {
      await api(`${endpoint}/${this.job.id}/commands`, {
        method: 'POST',
        data: this.decision,
      });
      this.decision = null;
      this.job = await api(`${endpoint}/${this.job.id}`);
      this.paint();
      await this.render();
      await this.parent.refreshData();
    } catch (error) {
      if ([403, 409, 422].includes(error.status)) this.decision = null;
      this.error(error);
    } finally {
      this.setBusy(false);
      this.schedule();
    }
  }
  paint() {
    const j = this.job,
      r = j.report,
      d = j.evidence;
    const value = (n, suffix = '') =>
      n == null ? 'Chưa đủ dữ liệu' : number(n) + suffix;
    let body = '';
    if (r)
      body = `<h3>Dữ liệu đã thu thập</h3>${table(['Lịch sử 12 tháng', 'Bài trong 90 ngày', 'Bình luận', 'Bài có bình luận'], [[number(r.counts.history_posts), number(r.counts.recent_posts), number(r.counts.comments), number(r.counts.comment_posts)]])}<p class="wb tint-d">Nguồn là mẫu thu thập, chưa xác minh đủ 90 ngày hoặc 12 tháng.${r.history_at_limit ? ' Đã chạm giới hạn bài.' : ''} Chưa cấp quyền train AI.</p>${d.comments_error ? `<p class="wb tint-d">${e(d.comments_error)}</p>` : ''}<h3>Chỉ số từ nguồn</h3>${table(
        ['Chỉ số', 'Giá trị'],
        [
          ['ER trung vị', value(r.sample.er_percent, '%')],
          ['AF thô', value(r.sample.af_raw)],
          ['Bài đủ đầu vào ER', number(r.sample.er_sample_count)],
        ],
      )}<h3>Mức độ sẵn sàng</h3>${table(
        ['Chỉ số', 'Trạng thái', 'Điều kiện'],
        r.metrics.map((m) => [e(m.title), e(states[m.state]), e(m.reason)]),
      )}<details><summary>Lịch sử nội dung (${number(r.counts.history_posts)})</summary>${table(
        ['Ngày đăng', 'Nội dung', 'Lượt xem'],
        d.history.map((p) => [
          date(p.published_at),
          safeLink(p.source_url, p.caption || p.post_key),
          value(p.views),
        ]),
      )}</details><details><summary>Mẫu bình luận (${number(r.counts.comments)})</summary>${table(
        ['Bình luận', 'Ngày đăng', 'Nguồn'],
        d.comments.map((c) => [
          e(c.text),
          date(c.published_at),
          safeLink(c.source_url, 'Bài gốc'),
        ]),
      )}</details>`;
    const active = ['queued', 'running'].includes(j.status);
    const worker = j.worker || this.worker;
    const elapsed = Math.max(
      0,
      Math.floor((Date.now() - new Date(j.created_at).getTime()) / 60000),
    );
    const stale =
      active && Date.now() - new Date(j.updated_at).getTime() > 120000;
    const progress = active
      ? `<p data-collection-progress>Đã chờ ${number(elapsed)} phút · Cập nhật gần nhất: ${e(new Date(j.updated_at).toLocaleString('vi-VN'))}</p>${worker ? `<p class="wb ${worker.status === 'running' ? '' : 'tint-d'}" data-collection-worker role="status">${e(worker.message)}</p>` : ''}${stale ? '<p class="wb tint-d" data-collection-stalled>Hơn 2 phút chưa có bước xử lý mới. Kiểm tra trạng thái bộ xử lý và lượt Apify trước khi tạo lại tác vụ.</p>' : ''}`
      : '';
    this.dialog.innerHTML =
      this.header() +
      `<div class="koc-import-summary"><strong>@${e(j.input.username)}</strong><span class="chip">${e(labels[j.status])}</span><span>${e(stages[j.stage])}</span></div>${progress}${j.cancel_requested && j.status === 'running' ? '<p class="wb tint-d">Đã yêu cầu dừng; chờ worker đối chiếu lượt đang chạy.</p>' : ''}${j.message ? `<p class="wb tint-d">${e(j.message)}</p>` : ''}${[
        j.history_run_id,
        j.comments_run_id,
      ]
        .filter(Boolean)
        .map((id, i) =>
          safeLink(
            'https://console.apify.com/actors/runs/' + id,
            i ? 'Lượt bình luận' : 'Lượt lịch sử',
          ),
        )
        .join(
          ' · ',
        )}<p>Tổng giới hạn đã xác nhận: ${number(j.input.history_max_charge_usd + j.input.comments_max_charge_usd)} USD</p>${body}<p class="form-error" data-collection-error role="alert" hidden></p><footer class="koc-import-actions">${j.status === 'preview' && r?.can_commit ? '<label class="studio-check koc-import-consent"><input type="checkbox" name="collection_acknowledge"><span>Tôi xác nhận đã kiểm tra nguồn và quyền hiển thị dữ liệu này.</span></label><button class="btn" type="button" data-collection-decision="commit"><i data-lucide="check-check"></i>Duyệt và nhập</button>' : ''}${j.status === 'preview' && !r?.can_commit ? '<p class="wb tint-d">Chưa có bài hợp lệ trong 90 ngày để nhập theo bộ chỉ số hiện tại.</p>' : ''}<button class="btn o" type="button" data-collection-refresh><i data-lucide="refresh-cw"></i>Cập nhật</button>${!['committed', 'cancelled'].includes(j.status) && !j.cancel_requested ? '<button class="btn o" type="button" data-collection-decision="cancel"><i data-lucide="square"></i>Dừng / hủy</button>' : ''}</footer>`;
    icons();
  }
}
