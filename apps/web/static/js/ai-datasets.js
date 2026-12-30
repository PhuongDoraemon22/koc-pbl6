import { api, escape as e, icons, toast } from './ui.js';
import { number, date, empty } from './marketing/components.js';
import { clayIllustration } from './clay-illustrations.js';

const base = '/api/v1/operations/ai-datasets';
const states = {
  draft: 'Chờ kiểm tra nhãn',
  ready: 'Đã duyệt bộ dữ liệu',
  revoked: 'Đã thu hồi',
};
const splitNames = {
  train: 'Mẫu xây dựng',
  validation: 'Mẫu đối chiếu',
  test: 'Mẫu kiểm tra',
};

export class AIDatasets {
  constructor(main) {
    this.main = main;
    this.sequence = 0;
    this.selected = new Set();
    this.sourceCategories = new Map();
    this.query = { days: 365, search: '', page: 1, page_size: 10 };
    this.draft = {
      name: 'Ngành nội dung KOC',
      version: 'v1',
      labels: '',
    };
    main.addEventListener('click', (event) => {
      const b = event.target.closest('[data-ai-action]');
      if (!this.active || !b || b.disabled) return;
      const action = b.dataset.aiAction;
      if (this.busy && !['audit', 'datasets', 'open', 'page', 'refresh', 'audit-page'].includes(action)) return;
      if (
        ['audit', 'datasets', 'open', 'page', 'refresh'].includes(action) &&
        !this.canLeave()
      )
        return;
      if (action === 'audit') this.loadAudit();
      if (action === 'datasets') this.loadCatalog();
      if (action === 'open') this.loadDataset(b.dataset.id);
      if (action === 'page')
        this.loadDataset(this.dataset.id, Number(b.dataset.page));
      if (action === 'audit-page') {
        this.query.page = Number(b.dataset.page);
        this.loadAudit();
      }
      if (action === 'refresh')
        this.dataset
          ? this.loadDataset(this.dataset.id, this.dataset.page)
          : this.loadAudit();
      if (action === 'export') this.download();
    });
    main.addEventListener('change', (event) => {
      if (!this.active) return;
      const input = event.target;
      if (input.matches('[data-ai-audit-size]')) {
        this.query = { ...this.query, page: 1, page_size: Number(input.value) };
        this.loadAudit();
        return;
      }
      if (input.matches('[data-ai-select]')) {
        if (input.checked && this.selected.size >= 50) {
          input.checked = false;
          toast('Mỗi bộ dữ liệu chọn tối đa 50 KOC.');
          return;
        }
        input.checked
          ? this.selected.add(input.value)
          : this.selected.delete(input.value);
        this.main.querySelector('[data-ai-selected]').textContent =
          this.selected.size;
        this.paintLabelPreview();
      }
    });
    main.addEventListener('input', (event) => {
      if (!this.active) return;
      if (
        event.target.closest(
          '[data-ai-labels], [data-ai-approve], [data-ai-revoke]',
        )
      )
        this.dirty = true;
      if (event.target.closest('[data-ai-create]')) {
        this.draft[event.target.name] = event.target.value;
        this.dirty = true;
      }
    });
    main.addEventListener('submit', (event) => {
      const form = event.target;
      if (!this.active || !form.matches('[data-ai-form]')) return;
      event.preventDefault();
      if (this.busy) return;
      const values = Object.fromEntries(new FormData(form));
      if (form.dataset.aiForm === 'search') {
        if (Number(values.days) !== this.query.days) this.selected.clear();
        this.query = {
          days: Number(values.days),
          search: values.search,
          page: 1,
          page_size: Number(values.page_size),
        };
        this.loadAudit();
      }
      if (form.dataset.aiForm === 'create') this.create(values);
      if (form.dataset.aiForm === 'labels')
        this.command('label', {
          items: this.dataset.items.map((row) => ({
            id: row.id,
            label: values['label-' + row.id] || null,
            excluded: values['exclude-' + row.id] === 'on',
          })),
        });
      if (form.dataset.aiForm === 'approve')
        this.command('approve', {
          rights_note: values.rights_note,
          rights_reference: values.rights_reference,
          acknowledge_rights: values.acknowledge_rights === 'on',
          acknowledge_labels: values.acknowledge_labels === 'on',
        });
      if (form.dataset.aiForm === 'revoke')
        this.command('revoke', { reason: values.reason });
    });
  }
  cancel() {
    this.sequence++;
    this.active = false;
  }
  canLeave() {
    if (!this.active) return true;
    if (this.saving) return false;
    return (
      !this.dirty ||
      confirm('Phần đang nhập chưa được lưu. Bạn muốn rời màn hình này?')
    );
  }
  render() {
    this.active = true;
    this.busy = false;
    this.dirty = false;
    this.dataset = null;
    return this.loadAudit();
  }
  shell(body) {
    this.main.innerHTML = `<div class="ai-data"><header class="studio-page-heading clay-illustrated-heading"><div><p class="studio-eyebrow">HỒ SƠ NGUỒN & NHÃN</p><h1>Dữ liệu KOC</h1><p>Đối chiếu bài nguồn, sửa nhãn và quản lý các bản ghi đã được duyệt.</p></div>${clayIllustration('datasets')}<button class="btn o s" data-ai-action="refresh"><i data-lucide="refresh-cw"></i>Cập nhật</button></header><nav class="ai-tabs" aria-label="Dữ liệu KOC"><button class="btn ${this.tab === 'audit' ? '' : 'o'} s" data-ai-action="audit" aria-pressed="${this.tab === 'audit'}">Kiểm tra dữ liệu</button><button class="btn ${this.tab === 'datasets' ? '' : 'o'} s" data-ai-action="datasets" aria-pressed="${this.tab === 'datasets'}">Dataset của tôi</button></nav><p class="form-error" role="alert" data-ai-error hidden></p>${body}</div>`;
    icons();
  }
  error(error) {
    this.main.querySelector('.ai-data .studio-loading')?.remove();
    if (error.status === 401) {
      location.assign('/auth/login');
      return;
    }
    let target = this.main.querySelector('[data-ai-error]');
    if (!target) {
      this.shell('');
      target = this.main.querySelector('[data-ai-error]');
    }
    target.textContent = error.message;
    target.hidden = false;
  }
  async load(fn, paint) {
    const sequence = ++this.sequence;
    this.busy = true;
    this.shell(
      '<p class="studio-loading" role="status">Đang đọc dữ liệu...</p>',
    );
    try {
      const data = await fn();
      if (!this.active || sequence !== this.sequence) return;
      this.dirty = false;
      paint(data);
    } catch (error) {
      if (this.active && sequence === this.sequence) this.error(error);
    } finally {
      if (sequence === this.sequence) this.busy = false;
    }
  }
  loadAudit() {
    this.tab = 'audit';
    this.dataset = null;
    return this.load(
      () => api(base + '/audit?' + new URLSearchParams(this.query)),
      (data) => {
        this.audit = data;
        this.paintAudit();
      },
    );
  }
  loadCatalog() {
    this.tab = 'datasets';
    this.dataset = null;
    return this.load(
      () => api(base),
      (data) => this.paintCatalog(data),
    );
  }
  loadDataset(id, page = 1) {
    this.tab = 'datasets';
    return this.load(
      () => api(`${base}/${id}?page=${page}`),
      (data) => {
        this.dataset = data;
        this.paintDetail();
      },
    );
  }
  paintLabelPreview() {
    const target = this.main.querySelector('[data-ai-profile-labels]');
    if (!target) return;
    const labels = new Map();
    for (const id of this.selected)
      for (const raw of this.sourceCategories.get(id) || []) {
        const label = raw.trim().normalize('NFC');
        if (label.length >= 2 && label.length <= 100)
          labels.set(label.toLocaleLowerCase('vi'), label);
      }
    target.textContent = !this.selected.size
      ? 'Chọn KOC ở trên để xem bộ ngành được lấy từ hồ sơ.'
      : labels.size
        ? `Ngành từ hồ sơ đã chọn: ${[...labels.values()].join(' · ')}`
        : 'Các hồ sơ đã chọn chưa có ngành. Bổ sung trong hồ sơ hoặc nhập bộ nhãn tùy chỉnh bên dưới.';
  }
  paintAudit() {
    const a = this.audit,
      c = a.counts;
    this.query.page = a.page;
    this.query.page_size = a.page_size;
    for (const row of a.items)
      this.sourceCategories.set(row.id, row.categories || []);
    const cards = [
      ['Hồ sơ trong kho', c.profiles],
      ['Bài có caption hợp lệ', c.usable_posts],
      ['Caption khác nhau', c.unique_texts],
      ['Bình luận quan sát', c.comments],
    ];
    this.shell(
      `<div class="ai-metrics">${cards.map(([label, value], i) => `<div class="card tint-${['a', 'c', 'd', 'f'][i]}"><span>${label}</span><strong>${number(value)}</strong></div>`).join('')}</div><p class="wb tint-d">“Caption hợp lệ” là đạt kiểm tra kỹ thuật. Quyền sử dụng nội dung được quản lý riêng theo từng phiên bản dữ liệu.</p><details class="ai-quality card"><summary>Chất lượng nguồn trong ${a.days} ngày</summary><dl>${[
        ['Bài sau gộp snapshot', c.posts],
        ['Snapshot trùng bài', c.duplicate_observations],
        ['Caption trùng nội dung', c.duplicate_texts],
        ['Caption thiếu hoặc quá ngắn', c.missing_caption],
        ['Bài sai nguồn/ngày hoặc caption quá dài', c.invalid_posts],
        ['Bài minh họa bị loại', c.demo_posts],
        ['Hồ sơ minh họa bị loại', c.demo_profiles],
        ['Hồ sơ chưa có followers', c.missing_followers],
        ['Hồ sơ chưa có ngành gợi ý', c.missing_categories],
      ]
        .map(([k, v]) => `<div><dt>${k}</dt><dd>${number(v)}</dd></div>`)
        .join(
          '',
        )}</dl><p>Caption dưới 10 hoặc trên 10.000 ký tự không được chọn. Bình luận hiện chỉ dùng để thống kê, chưa tham gia phân tích ngành. Số tổng thuộc toàn kho theo cửa sổ ngày; tìm kiếm bên dưới lọc danh sách KOC.</p></details><section class="card ai-section"><h2>1. Chọn nguồn KOC</h2><form class="ai-filters" data-ai-form="search"><label>Tìm KOC<input class="inp" name="search" value="${e(this.query.search)}" maxlength="100" placeholder="Tên hoặc tài khoản"></label><label>Lịch sử<select class="inp" name="days">${[90, 180, 365].map((d) => `<option value="${d}" ${d === this.query.days ? 'selected' : ''}>${d} ngày</option>`).join('')}</select></label><label>KOC mỗi trang<select class="inp" name="page_size" data-ai-audit-size>${[10, 20].map((size) => `<option value="${size}" ${size === this.query.page_size ? 'selected' : ''}>${size} KOC</option>`).join('')}</select></label><button class="btn o s" type="submit">Áp dụng</button></form><p><b data-ai-selected>${this.selected.size}</b>/50 KOC được chọn · Chỉ caption đủ điều kiện được sao chép; nội dung trùng chỉ giữ một mẫu.</p><div class="ai-koc-list">${a.items.map((row) => `<label class="ai-koc"><input type="checkbox" data-ai-select value="${row.id}" ${this.selected.has(row.id) ? 'checked' : ''} ${!row.usable_posts ? 'disabled' : ''}><span><b>${e(row.display_name)}</b><small>${e(row.handle || '')} · ${e(row.platform)}</small><small>Ngành: ${e((row.categories || []).join(' · ') || 'Chưa có')}</small></span><span>${number(row.usable_posts)} caption<small>${number(row.posts)} bài · ${number(row.missing_caption)} thiếu caption</small></span></label>`).join('') || empty('Chưa có nguồn phù hợp. Nhập và duyệt nguồn tại Kho dữ liệu KOC trước.')}</div><nav class="ai-pagination" data-ai-audit-pages aria-label="Phân trang chọn nguồn KOC"><span>${number(a.total ? (a.page - 1) * a.page_size + 1 : 0)}–${number(Math.min(a.page * a.page_size, a.total))} / ${number(a.total)} KOC phù hợp</span><div><span>Trang ${number(a.page)}/${number(Math.max(1, Math.ceil(a.total / a.page_size)))}</span><button type="button" class="btn o s" data-ai-action="audit-page" data-page="${a.page - 1}" ${a.page <= 1 ? 'disabled' : ''}>Trước</button><button type="button" class="btn o s" data-ai-action="audit-page" data-page="${a.page + 1}" ${a.page * a.page_size >= a.total ? 'disabled' : ''}>Sau</button></div></nav></section><section class="card ai-section"><h2>2. Tạo bộ dữ liệu nháp</h2><p>Tác vụ đầu tiên: phân loại ngành nội dung từ caption. Hệ thống lấy ngành đã có trong hồ sơ để điền sẵn cho các caption. Bạn chỉ cần kiểm tra, sửa nhãn hoặc loại mẫu trước khi duyệt.</p><form data-ai-form="create" data-ai-create><div class="ai-form-grid"><label>Tên bộ dữ liệu<input class="inp" name="name" required minlength="2" maxlength="100" value="${e(this.draft.name)}"></label><label>Phiên bản<input class="inp" name="version" required pattern="v[1-9][0-9]{0,5}" value="${e(this.draft.version)}"></label></div><p data-ai-profile-labels></p><details><summary>Bộ nhãn tùy chỉnh (tùy chọn)</summary><label>Các nhãn ngành, mỗi dòng một nhãn<textarea class="inp" name="labels" rows="4" placeholder="Để trống để tự lấy ngành từ hồ sơ KOC">${e(this.draft.labels)}</textarea></label><p>Chỉ nhập khi muốn dùng bộ nhãn riêng, gồm 1–20 ngành. Ngành hồ sơ không có trong bộ này sẽ để trống để bạn chọn lại.</p></details><p>Tối đa 1.000 caption khác nhau mỗi phiên bản. Mỗi KOC nằm trọn trong một tập để tránh trùng người giữa xây dựng, đối chiếu và kiểm tra. Dataset ít dữ liệu vẫn có thể lưu nháp.</p><button class="btn" type="submit"><i data-lucide="layers"></i>Tạo bộ dữ liệu</button></form></section>`,
    );
    this.paintLabelPreview();
  }
  paintCatalog(data) {
    this.shell(
      `<section class="card ai-section"><h2>Các phiên bản dữ liệu</h2><p>Đang hiển thị ${data.items.length}/${number(data.total)} phiên bản gần nhất của bạn.</p><div class="ai-datasets">${data.items.map((d) => `<article><div><h3>${e(d.name)} <span class="chip tint-a">${e(d.version)}</span></h3><p>${e(states[d.status])} · ${number(d.quality.total)} mẫu · ${number(d.quality.reviewed ?? 0)} đã kiểm tra</p><small>Tạo ${date(d.created_at)}</small></div><button class="btn o s" data-ai-action="open" data-id="${d.id}">Mở phiên bản</button></article>`).join('') || empty('Chưa có bộ dữ liệu. Hãy chọn nguồn trong Kiểm tra dữ liệu để tạo phiên bản đầu tiên.')}</div></section>`,
    );
  }
  paintDetail() {
    const d = this.dataset,
      q = d.quality,
      editable = d.status === 'draft';
    const requirements = [
      [
        'Mọi mẫu giữ lại đã được gán nhãn',
        q.labeled === q.total && q.total > 0,
      ],
      [
        'Mọi mẫu giữ lại đã được kiểm tra và xác nhận',
        q.reviewed === q.total && q.total > 0,
      ],
      ['Có ít nhất 3 KOC độc lập', q.kocs >= 3],
      ['Tập xây dựng có ít nhất 2 nhãn ngành', q.train_classes >= 2],
      [
        'Cả ba tập đều có dữ liệu',
        q.train > 0 && q.validation > 0 && q.test > 0,
      ],
    ];
    this.shell(
      `<section class="card ai-section"><div class="ai-detail-heading"><div><h2>${e(d.name)} <span class="chip tint-a">${e(d.version)}</span></h2><p><b>${e(states[d.status])}</b> · ${number(q.total)} mẫu giữ lại · ${number(q.excluded)} loại khỏi tập</p></div><button class="btn o s" data-ai-action="datasets">Danh sách dataset</button></div><div class="ai-splits">${[
        ['train', q.train],
        ['validation', q.validation],
        ['test', q.test],
      ]
        .map(
          ([key, value]) =>
            `<span class="chip tint-${key === 'train' ? 'c' : key === 'validation' ? 'd' : 'f'}">${splitNames[key]}: ${number(value)}</span>`,
        )
        .join(
          '',
        )}</div><p>${number(q.reviewed ?? 0)}/${number(q.total)} mẫu đã kiểm tra · ${number(q.labeled)} có nhãn · ${number(q.kocs)} KOC · ${number(q.classes)} ngành</p>${editable ? `<p class="ai-suggestion">${number(q.prefilled ?? 0)} mẫu đã tự điền nhãn từ hồ sơ, còn ${number(q.pending_review ?? q.total)} mẫu cần kiểm tra. Xem lại từng trang rồi bấm Lưu và xác nhận trang này.</p>` : ''}<div class="ai-label-counts">${Object.entries(
        q.label_counts,
      )
        .map(
          ([label, n]) => `<span class="chip">${e(label)}: ${number(n)}</span>`,
        )
        .join(
          '',
        )}</div><details><summary>Nguồn và dấu vân tay phiên bản</summary><p class="ai-digest">SHA-256: ${e(d.snapshot_digest)}</p><p>Chia tập theo KOC, không theo từng bài. Không chứa dữ liệu chiến dịch riêng hoặc bình luận. Thay đổi nguồn sau khi tạo không sửa bản chụp này.</p></details></section><section class="card ai-section"><h2>3. Kiểm tra nhãn</h2><p>Nhãn đã được điền theo ngành đầu tiên trong hồ sơ KOC. Đọc caption, giữ nhãn nếu đúng, đổi ngành nếu cần hoặc loại mẫu. Hồ sơ thiếu ngành hoặc ngành ngoài bộ nhãn sẽ để trống.</p><form data-ai-form="labels" data-ai-labels><div class="ai-samples">${d.items.map((row, i) => `<article class="ai-sample"><div><div class="ai-sample-meta"><b>Mẫu ${(d.page - 1) * 25 + i + 1}</b><span class="chip tint-a">${splitNames[row.split]}</span><span class="chip tint-${row.excluded ? 'f' : row.annotated_at && row.label ? 'c' : 'd'}">${row.excluded ? 'Đã loại' : row.annotated_at && row.label ? 'Đã kiểm tra' : row.label ? 'Tự điền · Chờ kiểm tra' : 'Cần chọn nhãn'}</span></div><p class="ai-group">${e(row.creator_name || row.creator_handle || 'KOC chưa có tên')} · ${date(row.source.published_at)}</p><details><summary>${e(row.caption.slice(0, 120))}${row.caption.length > 120 ? '…' : ''}</summary><p class="ai-caption">${e(row.caption)}</p></details><p class="ai-suggestion">Ngành trong hồ sơ: ${e(row.suggested_label || 'Chưa có')}</p><a href="${e(row.source.url)}" target="_blank" rel="noopener noreferrer">Xem bài nguồn</a></div><div class="ai-sample-controls"><label>Nhãn ngành<select class="inp" name="label-${row.id}" ${editable ? '' : 'disabled'}><option value="">Chưa gán nhãn</option>${d.input.labels.map((label) => `<option value="${e(label)}" ${row.label === label ? 'selected' : ''}>${e(label)}</option>`).join('')}</select></label><label class="ai-check"><input type="checkbox" name="exclude-${row.id}" ${row.excluded ? 'checked' : ''} ${editable ? '' : 'disabled'}>Loại mẫu</label></div></article>`).join('')}</div>${editable ? '<button class="btn" type="submit">Lưu và xác nhận trang này</button>' : ''}</form><div class="ai-pagination"><span>Trang ${d.page} · ${number(d.total)} mẫu trong bản chụp</span><div><button class="btn o s" data-ai-action="page" data-page="${d.page - 1}" ${d.page <= 1 ? 'disabled' : ''}>Trước</button><button class="btn o s" data-ai-action="page" data-page="${d.page + 1}" ${d.page * 25 >= d.total ? 'disabled' : ''}>Sau</button></div></section><section class="card ai-section"><h2>4. Duyệt dữ liệu</h2><ul class="ai-requirements">${requirements.map(([text, met]) => `<li><i data-lucide="${met ? 'circle-check' : 'circle-dashed'}"></i>${text}</li>`).join('')}</ul><p class="wb tint-d">Duyệt phiên bản chỉ cho phép xuất dữ liệu đã kiểm tra; dữ liệu chưa được xác minh độc lập sẽ không dùng để khẳng định chất lượng kết quả.</p>${editable ? `<form data-ai-form="approve" data-ai-approve><label>Cơ sở cho phép sử dụng dữ liệu trong phiên bản này<textarea class="inp" name="rights_note" required minlength="20" maxlength="2000" rows="3" placeholder="Ghi rõ phạm vi nguồn, mục đích và căn cứ đã đối chiếu."></textarea></label><label>Mã hồ sơ hoặc tài liệu đối chiếu<input class="inp" name="rights_reference" required minlength="5" maxlength="500" placeholder="Ví dụ: mã thỏa thuận hoặc tài liệu cấp phép"></label><label class="ai-check"><input type="checkbox" name="acknowledge_rights" required>Tôi đã đối chiếu quyền dùng toàn bộ các mẫu giữ lại cho mục đích phân tích ngành.</label><label class="ai-check"><input type="checkbox" name="acknowledge_labels" required>Tôi đã kiểm tra nhãn và cách chia tập của phiên bản này.</label><p>Xác nhận do Admin ghi nhận; cờ loại trừ của dữ liệu gốc được giữ nguyên.</p><button class="btn" type="submit" ${q.can_approve ? '' : 'disabled'}>Duyệt bản dữ liệu</button></form>` : d.status === 'ready' ? `<p>Đã duyệt ${date(d.reviewed_at)} · Tài liệu: ${e(d.rights_reference)}</p><button class="btn" data-ai-action="export"><i data-lucide="download"></i>Xuất bản dữ liệu đã duyệt</button><details class="ai-revoke"><summary>Thu hồi quyền sử dụng phiên bản</summary><form data-ai-form="revoke" data-ai-revoke><label>Lý do<textarea class="inp" name="reason" required minlength="10" maxlength="1000" rows="2"></textarea></label><button class="btn o" type="submit">Thu hồi bản dữ liệu</button></form></details>` : '<p>Phiên bản đã thu hồi và không thể xuất tiếp. Các bản đã tải xuống cần được quản lý, thu hồi riêng.</p>'}</section>`,
    );
  }
  async mutate(key, fn, onSuccess) {
    const sequence = this.sequence;
    this.busy = true;
    this.saving = true;
    const controls = [
      ...this.main.querySelectorAll('button,input,select,textarea'),
    ].map((el) => [el, el.disabled]);
    controls.forEach(([el]) => (el.disabled = true));
    try {
      const result = await fn();
      if (!this.active || sequence !== this.sequence) return;
      this.dirty = false;
      this.pending = null;
      await onSuccess(result);
    } catch (error) {
      if (this.active && sequence === this.sequence) this.error(error);
    } finally {
      if (this.active && sequence === this.sequence) {
        this.busy = false;
        this.saving = false;
        controls.forEach(([el, disabled]) => {
          if (el.isConnected) el.disabled = disabled;
        });
      }
    }
  }
  requestId(key) {
    if (this.pending?.key !== key)
      this.pending = { key, id: crypto.randomUUID() };
    return this.pending.id;
  }
  create(values) {
    if (!this.selected.size) {
      this.error(new Error('Chọn ít nhất một KOC có caption hợp lệ.'));
      return;
    }
    const data = {
      name: values.name,
      version: values.version,
      days: this.query.days,
      koc_ids: [...this.selected].sort(),
      labels: values.labels.trim()
        ? values.labels
            .split(/\r?\n/)
            .map((s) => s.trim())
            .filter(Boolean)
        : null,
    };
    data.request_id = this.requestId(JSON.stringify(data));
    return this.mutate(
      'create',
      () => api(base, { method: 'POST', data }),
      (result) => {
        this.dataset = result;
        this.tab = 'datasets';
        this.paintDetail();
        toast(
          'Đã tạo bản nháp và điền nhãn từ hồ sơ. Kiểm tra rồi xác nhận từng trang.',
        );
      },
    );
  }
  command(action, payload) {
    const page = this.dataset.page;
    const data = {
      expected_updated_at: this.dataset.updated_at,
      action,
      payload,
    };
    data.request_id = this.requestId(
      JSON.stringify({ dataset: this.dataset.id, ...data }),
    );
    return this.mutate(
      action,
      () =>
        api(`${base}/${this.dataset.id}/commands`, { method: 'POST', data }),
      async (result) => {
        this.dataset = result;
        if (page > 1) {
          try {
            this.dataset = await api(`${base}/${result.id}?page=${page}`);
          } catch (error) {
            this.paintDetail();
            this.error(error);
            return;
          }
        }
        this.paintDetail();
        toast(
          action === 'label'
            ? 'Đã lưu và xác nhận các mẫu trên trang này.'
            : action === 'approve'
              ? 'Đã duyệt phiên bản dữ liệu.'
              : 'Đã thu hồi phiên bản dữ liệu.',
        );
      },
    );
  }
  async download() {
    try {
      const response = await fetch(`${base}/${this.dataset.id}/export`, {
        credentials: 'same-origin',
      });
      if (!response.ok)
        throw new Error(
          (await response.json()).message || 'Chưa xuất được dataset.',
        );
      const url = URL.createObjectURL(await response.blob()),
        a = document.createElement('a');
      a.href = url;
      a.download = `dataset-${this.dataset.id}-${this.dataset.version}.jsonl`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      this.error(error);
    }
  }
}
