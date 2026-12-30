import { escape as e } from '../ui.js';
import { campaignCoverArt } from './campaign-cover-art.js';

const mounted = new Map();
let observer;

// Equally sized albums and one continuous ledge per row, sized to the container.
export function shelfPlan(width, compact, total) {
  const pattern = compact
    ? width >= 640
      ? [3]
      : [2]
    : width >= 1080
      ? [4, 5]
      : width >= 820
        ? [4]
        : width >= 620
          ? [3]
          : [2];
  const capacity = Math.max(...pattern);
  const gutter = width >= 1080 ? 34 : width >= 620 ? 28 : 18;
  const inset = width <= 540 ? 18 : width <= 800 ? 28 : 48;
  const bookWidth = Math.min(
    236,
    Math.max(70, (width - inset * 2 - gutter * (capacity - 1)) / capacity),
  );
  const rows = [];
  for (let offset = 0; offset < total;) {
    const count = Math.min(
      pattern[rows.length % pattern.length],
      total - offset,
    );
    rows.push(count);
    offset += count;
  }
  return { rows, bookWidth, gutter };
}

function arrange(shelf, state) {
  if (!shelf.isConnected || !shelf.clientWidth) return;
  const plan = shelfPlan(
    shelf.clientWidth,
    shelf.classList.contains('campaign-shelf--home'),
    state.items.length,
  );
  const signature = `${plan.rows.join(',')}/${plan.bookWidth}/${plan.gutter}`;
  if (state.signature === signature) return;
  state.signature = signature;
  shelf.style.setProperty('--shelf-book-width', `${plan.bookWidth}px`);
  shelf.style.setProperty('--shelf-book-gap', `${plan.gutter}px`);
  const fragment = document.createDocumentFragment();
  const focused = shelf.contains(document.activeElement)
    ? document.activeElement
    : null;
  let start = 0;
  for (const count of plan.rows) {
    const row = document.createElement('div');
    row.className = 'shelf-row';
    row.setAttribute('role', 'presentation');
    row.dataset.count = count;
    row.style.setProperty('--shelf-row-count', count);
    row.innerHTML =
      '<span class="shelf-wall-light" aria-hidden="true"></span><span class="shelf-floor-shadow" aria-hidden="true"></span><span class="shelf-platform" aria-hidden="true"></span>';
    row.append(...state.items.slice(start, start + count));
    fragment.append(row);
    start += count;
  }
  shelf.replaceChildren(fragment);
  if (focused?.isConnected) focused.focus({ preventScroll: true });
}

export function releaseCampaignShelves(container) {
  for (const shelf of mounted.keys()) {
    if (!shelf.isConnected || container.contains(shelf)) {
      observer?.unobserve(shelf);
      cancelAnimationFrame(mounted.get(shelf).frame);
      mounted.delete(shelf);
    }
  }
}

export function mountCampaignShelves(container) {
  for (const shelf of mounted.keys()) {
    if (!shelf.isConnected) {
      observer?.unobserve(shelf);
      cancelAnimationFrame(mounted.get(shelf).frame);
      mounted.delete(shelf);
    }
  }
  observer ||= new ResizeObserver((entries) => {
    for (const { target } of entries) {
      const state = mounted.get(target);
      if (state && !state.frame)
        state.frame = requestAnimationFrame(() => {
          state.frame = 0;
          if (mounted.has(target)) arrange(target, state);
        });
    }
  });
  for (const shelf of container.querySelectorAll('.campaign-shelf')) {
    if (mounted.has(shelf)) continue;
    const state = { items: [...shelf.querySelectorAll('.shelf-item')] };
    mounted.set(shelf, state);
    arrange(shelf, state);
    observer.observe(shelf);
  }
}

export function campaignShelf(
  rows,
  { badge, url, brand, edit, collection, catalog },
  compact = false,
) {
  if (!rows.length)
    return '<div class="studio-empty"><i data-lucide="book-open"></i><p>Kệ đang chờ câu chuyện đầu tiên của bạn.</p><a class="btn" href="#/new-campaign">Tạo chiến dịch</a></div>';
  const artwork = campaignCoverArt(rows, { collection, catalog });
  return `<div class="campaign-shelf ${compact ? 'campaign-shelf--home' : ''}" role="list" aria-label="Kệ trưng bày chiến dịch">${rows
    .map((row) => {
      const seed = [...row.id].reduce((sum, ch) => sum + ch.charCodeAt(0), 0);
      const [art, ink, typography] = artwork.get(row.id);
      const year = row.start_date?.slice(0, 4) || 'STUDIO';
      const titleSize =
        row.name.length > 40
          ? 'long'
          : row.name.length > 24
            ? 'medium'
            : 'short';
      const words = row.name.trim().split(/\s+/);
      const accent = words
        .splice(-Math.min(2, words.length > 2 ? 2 : 1))
        .join(' ');
      const title = `${e(words.join(' '))}${words.length ? ' ' : ''}<span class="shelf-title-accent">${e(accent)}</span>`;
      return `<article class="shelf-item" role="listitem" data-art="${art}" data-ink="${ink}" data-type="${typography}" data-title-size="${titleSize}" data-lean="${seed % 3}">
      <a class="shelf-cover" href="${url(row.id)}" aria-label="Mở chiến dịch ${e(row.name)}" title="${e(row.name)}">
        <span class="shelf-cover-front"><span class="shelf-cover-art"><img src="/static/images/campaign-covers/${art}-v1.jpg" alt="" loading="lazy" decoding="async" width="1254" height="1254"></span><span class="shelf-cover-shade"></span>
        <span class="shelf-cover-top">${e(brand(row))}</span><span class="shelf-cover-ornament" aria-hidden="true"></span><span class="shelf-cover-title">${title}</span>
        <span class="shelf-cover-label"><span>${e(year)} / KOC.AI STUDIO</span><span>Bìa minh họa</span></span></span>
      </a>
      <div class="shelf-quick-actions">${edit?.(row) || ''}<a class="studio-icon" href="#/new-campaign?source=${encodeURIComponent(row.id)}" aria-label="Nhân bản cấu hình ${e(row.name)}" title="Nhân bản cấu hình"><i data-lucide="copy-plus" aria-hidden="true"></i></a></div>
      <div class="shelf-caption">${badge(row.status)}</div>
    </article>`;
    })
    .join(
      '',
    )}</div><p class="shelf-display-note">Bìa minh họa sáng tạo · Chọn một bìa để mở chiến dịch.</p>`;
}
