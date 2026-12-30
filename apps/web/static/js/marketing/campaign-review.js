import { api, escape as e, icons, invalidateApi } from '../ui.js';
import { CampaignActions } from './campaign-actions.js';
import { campaignWorkflowView } from './campaign-views.js';
import { empty } from './components.js';
import { AIAssistant } from './ai-assistant.js';

export class CampaignReview {
  constructor(main) {
    this.main = main;
    this.ai = new AIAssistant(main);
    this.version = 0;
    this.tab = 'packets';
    this.actions = new CampaignActions(main, async () => this.render(this.snapshot));
    main.addEventListener('change', (event) => {
      if (event.target.matches('[data-review-campaign]')) {
        this.selected = event.target.value;
        this.render(this.snapshot);
      }
    });
    main.addEventListener('click', (event) => {
      const btn = event.target.closest('[data-review-tab]');
      if (btn) {
        this.tab = btn.dataset.reviewTab;
        // Tabs are presentations of the same workflow, already loaded here.
        if (this.data && Date.now() - this.loadedAt < 15000 && this.main.querySelector('#campaign-review-body')) {
          this.main.querySelectorAll('[data-review-tab]').forEach(button => {
            const active = button.dataset.reviewTab === this.tab;
            button.classList.toggle('on', active);
            button.setAttribute('aria-pressed', String(active));
          });
          this.main.querySelector('#campaign-review-body').innerHTML = campaignWorkflowView(this.data, this.tab);
          icons();
        }
        else this.render(this.snapshot);
      }
      if (event.target.closest('[data-review-refresh]')) {
        invalidateApi();
        this.render(this.snapshot);
      }
    });
  }
  cancel() {
    this.version++;
  }
  async render(snapshot) {
    this.snapshot = snapshot;
    const version = ++this.version;
    this.main.innerHTML = '<div class="studio-loading" role="status">Đang tải hồ sơ chiến dịch...</div>';
    try {
      const portfolio = await api('/api/v1/studio/portfolio');
      if (version !== this.version) return;
      const route = new URLSearchParams(location.hash.split('?')[1] || '');
      const requested = route.get('campaign');
      const newRoute = location.hash !== this.appliedHash;
      const tab = location.hash.split('?')[0].split('/')[2];
      if (newRoute && ['packets', 'budget', 'questions'].includes(tab)) this.tab = tab;
      this.selected =
        (newRoute ? requested : '') ||
        this.selected ||
        portfolio.items.find((c) =>
          ['waiting_approval', 'waiting_high_approval'].includes(c.status),
        )?.id ||
        portfolio.items[0]?.id;
      this.appliedHash = location.hash;
      if (!this.selected) {
        this.main.innerHTML = empty('Chưa có chiến dịch trong doanh nghiệp.');
        return;
      }
      const flow = await api(`/api/v1/studio/campaigns/${this.selected}/workflow`);
      if (version !== this.version) return;
      this.data = {
        flow,
        campaign: flow.campaign,
        profileId: snapshot.profile.id,
        today: new Intl.DateTimeFormat('en-CA', {
          timeZone: 'Asia/Ho_Chi_Minh',
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
        }).format(new Date()),
        brands: [],
        kocs: [],
        koc_profiles: [],
        koc_decisions: [],
        rules: flow.rules || [],
      };
      this.portfolio = portfolio;
      this.loadedAt = Date.now();
      this.actions.bind(this.data);
      this.paint();
    } catch (error) {
      if (version !== this.version) return;
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      this.main.innerHTML =
        empty(error.message) +
        '<button type="button" class="btn o" data-review-refresh><i data-lucide="refresh-cw"></i>Thử lại</button>';
      icons();
    }
  }
  paint() {
      this.main.innerHTML = `<section class="campaign-review-shell"><h1>Duyệt chiến dịch & ngân sách</h1><div class="workbench-context"><label>Chiến dịch<select class="inp" data-review-campaign>${this.portfolio.items.map((c) => `<option value="${c.id}" ${c.id === this.selected ? 'selected' : ''}>${e(c.name)}</option>`).join('')}</select></label><button class="studio-icon" type="button" data-review-refresh title="Cập nhật" aria-label="Cập nhật"><i data-lucide="refresh-cw"></i></button></div><nav class="tabs" aria-label="Nội dung duyệt chiến dịch">${[
        ['packets', 'Hồ sơ duyệt'],
        ['budget', 'Ngân sách & điều kiện'],
        ['questions', 'Trao đổi'],
      ]
        .map(
          ([key, title]) =>
            `<button type="button" data-review-tab="${key}" aria-pressed="${this.tab === key}" class="${this.tab === key ? 'on' : ''}">${title}</button>`,
        )
        .join(
          '',
        )}</nav><div id="campaign-review-body">${campaignWorkflowView(this.data, this.tab)}</div></section>`;
      icons();
      this.ai.mount(this.main.querySelector('.campaign-review-shell'),{mode:'approval',campaign:this.data.campaign});
  }
}
