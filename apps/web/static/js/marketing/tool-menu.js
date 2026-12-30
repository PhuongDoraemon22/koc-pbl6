import { escape as e, icons } from '../ui.js';
import { groups } from './navigation.js';

const descriptions = {
  ai: ['sparkles', 'Trợ lý AI', 'Gợi ý KOC, nội dung, chiến dịch và kết quả'],
  campaign: ['clipboard-list', 'Lên kế hoạch', 'Brief, kịch bản và phê duyệt'],
  kocs: ['users-round', 'Tìm & chọn KOC', 'Khám phá, shortlist và quan hệ'],
  collaboration: ['handshake', 'Hợp tác', 'Đàm phán, hợp đồng và thanh toán'],
  content: ['clapperboard', 'Sản xuất nội dung', 'Bài đăng, tuân thủ và lịch'],
  results: [
    'chart-no-axes-combined',
    'Đo lường',
    'Số liệu, đánh giá và báo cáo',
  ],
};
const normalize = (value) =>
  value
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd');

export class StudioToolMenu {
  constructor() {
    this.dialog = document.querySelector('#studio-tools');
    this.search = this.dialog.querySelector('input');
    document.querySelectorAll('[data-studio-tools]').forEach((button) => {
      button.addEventListener('click', () => {
        this.search.value = '';
        this.paint();
        document.querySelector('#studio-account').open = false;
        this.dialog.showModal();
        this.setExpanded(true);
        this.search.focus();
      });
    });
    this.dialog.addEventListener('close', () => this.setExpanded(false));
    this.dialog.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        this.dialog.close();
      }
    });
    this.dialog.addEventListener('click', (event) => {
      if (event.target.closest('a')) this.dialog.close();
    });
    this.search.addEventListener('input', () => this.paint());
  }

  setExpanded(open) {
    document
      .querySelectorAll('[data-studio-tools]')
      .forEach((button) => button.setAttribute('aria-expanded', String(open)));
  }

  update(current) {
    this.current = current;
    const active = [
      'ai',
      'campaign',
      'collaboration',
      'content',
      'results',
      'account',
    ].includes(current.view);
    document.querySelectorAll('[data-studio-tools]').forEach((button) => {
      button.classList.toggle('is-current', active);
      button.setAttribute(
        'aria-label',
        active
          ? `Công cụ: ${groups[current.view]?.title || (current.view.startsWith('ai-') ? 'AI & dữ liệu' : 'Tài khoản')}`
          : 'Tất cả công cụ Marketing',
      );
    });
    if (this.dialog.open) this.dialog.close();
  }

  paint() {
    const query = normalize(this.search.value.trim());
    const campaign = this.current?.campaign;
    const suffix = /^[0-9a-f-]{36}$/i.test(campaign || '')
      ? `?campaign=${encodeURIComponent(campaign)}`
      : '';
    this.dialog.querySelector('.studio-tool-groups').innerHTML =
      Object.entries(descriptions)
        .map(([key, [symbol, title, description]]) => {
          const links =
            key === 'ai'
              ? [['tools', 'Trợ lý AI']].filter(([, label]) =>
                  normalize(`${title} ${label}`).includes(query),
                )
              : Object.entries(groups[key]?.tabs || {}).filter(([, label]) =>
                  normalize(`${title} ${label}`).includes(query),
                );
          if (!links.length) return '';
          const items = links
            .map(([tab, label]) => {
              const href = key === 'ai' ? '#/ai/tools' : `#/${key}/${tab}${suffix}`;
              const current = this.current?.view === key && this.current?.tab === tab;
              return `<a href="${href}" ${current ? 'aria-current="page"' : ''}>${e(label)}<i data-lucide="arrow-up-right" aria-hidden="true"></i></a>`;
            })
            .join('');
          return `<section class="studio-tool-group"><h3><i data-lucide="${symbol}" aria-hidden="true"></i>${title}</h3><p>${description}</p><nav aria-label="${title}">${items}</nav></section>`;
        })
        .join('') ||
      '<p class="home-empty" role="status">Chưa tìm thấy công cụ phù hợp. Thử tên như “lịch”, “hợp đồng” hoặc “báo cáo”.</p>';
    this.dialog.querySelector('.studio-tool-shortcuts').innerHTML = [
      ['plus', 'Tạo chiến dịch', '#/new-campaign'],
      ['gantt-chart', 'Lịch chiến dịch', '#/campaigns?view=timeline'],
      ['bell', 'Thông báo', '#/notifications'],
    ]
      .filter(([, label]) => normalize(label).includes(query))
      .map(
        ([symbol, label, href]) =>
          `<a class="btn o s" href="${href}"><i data-lucide="${symbol}" aria-hidden="true"></i>${label}</a>`,
      )
      .join('');
    if (this.dialog.querySelector('.studio-tool-shortcuts').childElementCount)
      this.dialog.querySelector('.studio-tool-groups > .home-empty')?.remove();
    icons();
  }
}
