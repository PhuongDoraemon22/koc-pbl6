import { escape as e, icons, toast } from '../ui.js';

// Curated visual prompts. These assets are inspiration, not KOC or campaign data.
const pieces = [
  {
    id: 'moodboard',
    type: 'video',
    title: 'Từ mảnh ghép đến ý tưởng',
    label: 'Chuyển động · 6 giây',
    image: 'creative-moodboard-video.jpg',
    alt: 'Bàn tay sắp xếp ảnh và ghi chú trên bảng cảm hứng',
    prompt:
      'Mở đầu bằng một cận cảnh bàn tay. Để từng chi tiết xuất hiện, rồi lùi máy để hé lộ cả câu chuyện.',
    color: 'mint',
    credit: 'cottonbro studio / Pexels',
    source:
      'https://www.pexels.com/video/sticking-notes-over-photographs-on-a-mood-board-3831871/',
  },
  {
    id: 'behind-scenes',
    type: 'photo',
    title: 'Hậu trường cũng là câu chuyện',
    label: 'Góc quay · Đời thường',
    image: 'creator-recording-photo.jpg',
    alt: 'Người sáng tạo đang ghi hình bằng điện thoại',
    prompt:
      'Quay lại một khoảnh khắc trước khi bấm máy: chuẩn bị, thử sai hay bật cười. Đôi khi điều tự nhiên nhất lại khiến người xem ở lại.',
    color: 'peach',
    credit: 'Mizuno K / Pexels',
    source:
      'https://www.pexels.com/photo/woman-using-smartphone-for-recording-13929766/',
  },
  {
    id: 'own-style',
    type: 'photo',
    title: 'Một khung hình, một chất riêng',
    label: 'Màu sắc · Chân dung',
    image: 'creator-style-photo.jpg',
    alt: 'Chân dung người sáng tạo với trang phục và màu sắc nổi bật',
    prompt:
      'Chọn một màu chủ đạo, một biểu cảm và một chi tiết bất ngờ. Thử kể thông điệp chỉ bằng một khung hình, trước khi thêm lời.',
    color: 'lavender',
    credit: 'Anna Shvets / Pexels',
    source:
      'https://www.pexels.com/photo/young-black-woman-looking-at-camera-5325630/',
  },
];
const icon = (name) => `<i data-lucide="${name}" aria-hidden="true"></i>`;

export function welcomeCollage() {
  return `<div class="clay-hero-art" aria-hidden="true"><img class="clay-character-woman" src="/static/images/clay-creator-v1.png" alt="" width="1536" height="1024" fetchpriority="high"><img class="clay-character-man" src="/static/images/clay-creator-male-v1.png" alt="" width="1536" height="1024"></div>`;
}

export class InspirationShelf {
  constructor(container) {
    this.container = container;
    container.addEventListener('click', (event) => this.click(event));
    document.addEventListener('visibilitychange', () => {
      if (document.hidden)
        this.container.querySelector('.inspiration-dialog video')?.pause();
    });
  }

  markup(userId) {
    this.key = `koc-studio-inspiration:${userId}`;
    this.filter = 'all';
    this.saved = new Set();
    this.collapsed = false;
    try {
      const stored = JSON.parse(localStorage.getItem(this.key) || '{}');
      this.saved = new Set(
        Array.isArray(stored.saved)
          ? stored.saved.filter((id) => pieces.some((p) => p.id === id))
          : [],
      );
      this.collapsed = stored.collapsed === true;
    } catch {}
    return `<section class="home-inspiration" aria-labelledby="home-inspiration-title">
      <details class="inspiration-shelf" ${this.collapsed ? '' : 'open'}>
        <summary><div><p class="studio-eyebrow">NHÌN MỘT CHÚT, NẢY MỘT Ý</p><h2 id="home-inspiration-title">Góc cảm hứng${icon('sparkles')}</h2><p>Một khung hình, một câu chuyện mới.</p></div><span class="inspiration-fold"><span class="inspiration-fold-open">Thu gọn</span><span class="inspiration-fold-closed">Mở góc cảm hứng</span>${icon('chevron-down')}</span></summary>
        <div class="inspiration-filters" role="group" aria-label="Lọc cảm hứng"></div>
        <div class="inspiration-grid" aria-live="polite" tabindex="0" role="region" aria-label="Bộ sưu tập ảnh và video cảm hứng"></div>
        <p class="inspiration-note"><span class="inspiration-swipe">Vuốt ngang để xem thêm · </span>Ảnh & video cảm hứng · Ghim riêng trên trình duyệt này.</p>
      </details>
      <dialog class="inspiration-dialog" aria-labelledby="inspiration-preview-title"><div class="inspiration-dialog-head"><span class="chip">Góc cảm hứng</span><button class="studio-icon" data-inspiration-close aria-label="Đóng xem trước">${icon('x')}</button></div><div class="inspiration-preview"></div></dialog>
    </section>`;
  }

  mount() {
    const shelf = this.container.querySelector('.inspiration-shelf');
    shelf.addEventListener('toggle', () => {
      this.collapsed = !shelf.open;
      this.persist();
    });
    const dialog = this.container.querySelector('.inspiration-dialog');
    dialog.addEventListener('close', () => this.clearPreview(dialog));
    dialog.addEventListener('click', (event) => {
      if (event.target !== dialog) return;
      const bounds = dialog.getBoundingClientRect();
      if (
        event.clientX < bounds.left ||
        event.clientX > bounds.right ||
        event.clientY < bounds.top ||
        event.clientY > bounds.bottom
      )
        dialog.close();
    });
    this.paint();
  }

  persist() {
    try {
      localStorage.setItem(
        this.key,
        JSON.stringify({ saved: [...this.saved], collapsed: this.collapsed }),
      );
    } catch {}
  }

  paint() {
    const section = this.container.querySelector('.home-inspiration');
    section.querySelector('.inspiration-filters').innerHTML = [
      ['all', 'Tất cả'],
      ['photo', 'Ảnh'],
      ['video', 'Video'],
      ['saved', `Đã ghim (${this.saved.size})`],
    ]
      .map(
        ([id, title]) =>
          `<button data-inspiration-filter="${id}" aria-pressed="${this.filter === id}">${e(title)}</button>`,
      )
      .join('');
    const visible = pieces.filter(
      (p) =>
        this.filter === 'all' ||
        p.type === this.filter ||
        (this.filter === 'saved' && this.saved.has(p.id)),
    );
    section.querySelector('.inspiration-grid').innerHTML =
      visible
        .map(
          (
            p,
          ) => `<article class="card inspiration-tile" data-color="${p.color}">
      <button class="inspiration-open" data-inspiration-open="${p.id}" aria-label="${p.type === 'video' ? 'Xem video' : 'Xem ảnh'}: ${e(p.title)}"><span class="inspiration-image"><img src="/static/images/${p.image}" alt="${e(p.alt)}" loading="lazy" width="600" height="400"><span class="inspiration-media-label">${icon(p.type === 'video' ? 'play' : 'image')}${p.type === 'video' ? 'Video · 00:06' : 'Ảnh cảm hứng'}</span>${p.type === 'video' ? `<span class="inspiration-play">${icon('play')}</span>` : ''}</span><span class="inspiration-caption"><small>${e(p.label)}</small><b>${e(p.title)}</b></span></button>
      <button class="inspiration-pin" data-inspiration-pin="${p.id}" aria-pressed="${this.saved.has(p.id)}" aria-label="${this.saved.has(p.id) ? 'Bỏ ghim' : 'Ghim'}: ${e(p.title)}" title="${this.saved.has(p.id) ? 'Bỏ ghim' : 'Ghim cảm hứng'}">${icon('bookmark')}</button>
    </article>`,
        )
        .join('') ||
      '<p class="home-empty inspiration-empty">Bạn chưa ghim cảm hứng nào. Chọn biểu tượng đánh dấu trên ảnh hoặc video bạn thích nhé.</p>';
    icons();
  }

  open(id) {
    const piece = pieces.find((p) => p.id === id);
    if (!piece) return;
    const dialog = this.container.querySelector('.inspiration-dialog');
    this.clearPreview(dialog);
    this.current = piece;
    dialog.querySelector('.inspiration-preview').innerHTML =
      `<div class="inspiration-preview-media">${
        piece.type === 'video'
          ? `<video controls playsinline preload="none" poster="/static/images/${piece.image}" aria-label="${e(piece.alt)}"><source src="/static/videos/creative-moodboard.mp4" type="video/mp4">Trình duyệt chưa hỗ trợ video. <a href="/static/videos/creative-moodboard.mp4">Mở video</a>.</video>`
          : `<img src="/static/images/${piece.image}" alt="${e(piece.alt)}" width="900" height="600">`
      }</div><div class="inspiration-preview-copy"><p class="studio-eyebrow">${e(piece.label)}</p><h2 id="inspiration-preview-title">${e(piece.title)}</h2><p>${e(piece.prompt)}</p>${piece.type === 'video' ? '<p class="inspiration-video-description">Video không lời: bàn tay ghép ảnh và ghi chú lên bảng ý tưởng.</p>' : ''}<div class="inspiration-preview-actions"><button class="btn o" data-inspiration-copy>${icon('copy')}Sao chép gợi ý</button><a class="btn" href="#/new-campaign">${icon('plus')}Tạo chiến dịch</a></div><a class="inspiration-credit" href="${piece.source}" target="_blank" rel="noopener noreferrer">${e(piece.credit)}${icon('external-link')}</a></div>`;
    icons();
    dialog.showModal();
  }

  clearPreview(dialog) {
    const video = dialog.querySelector('video');
    if (video) {
      video.pause();
      video.querySelector('source')?.remove();
      video.removeAttribute('src');
      video.load();
    }
    dialog.querySelector('.inspiration-preview').replaceChildren();
    this.current = null;
  }

  cancel() {
    const dialog = this.container.querySelector('.inspiration-dialog');
    if (!dialog) return;
    this.clearPreview(dialog);
    if (dialog.open) dialog.close();
  }

  async click(event) {
    const open = event.target.closest('[data-inspiration-open]');
    if (open) this.open(open.dataset.inspirationOpen);
    const filter = event.target.closest('[data-inspiration-filter]');
    if (filter) {
      this.filter = filter.dataset.inspirationFilter;
      this.paint();
      this.container
        .querySelector(`[data-inspiration-filter="${this.filter}"]`)
        .focus();
    }
    const pin = event.target.closest('[data-inspiration-pin]');
    if (pin) {
      const id = pin.dataset.inspirationPin;
      this.saved.has(id) ? this.saved.delete(id) : this.saved.add(id);
      this.persist();
      this.paint();
      (
        this.container.querySelector(`[data-inspiration-pin="${id}"]`) ||
        this.container.querySelector('[data-inspiration-filter="saved"]')
      ).focus();
    }
    if (event.target.closest('[data-inspiration-close]'))
      this.container.querySelector('.inspiration-dialog').close();
    if (event.target.closest('[data-inspiration-copy]') && this.current) {
      try {
        await navigator.clipboard.writeText(this.current.prompt);
        toast('Đã sao chép gợi ý sáng tạo.');
      } catch {
        toast('Chưa sao chép được. Bạn có thể chọn đoạn gợi ý để sao chép.');
      }
    }
  }
}
