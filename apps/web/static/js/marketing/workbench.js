import { api, escape as e, icons, toast } from '../ui.js';
import { clayIllustration } from '../clay-illustrations.js';
import {
  canEditCampaign,
  editCampaignUrl,
  groups,
  workbenchRoute,
} from './navigation.js';
import { CampaignWizard } from './campaign-wizard.js';
import { CampaignActions } from './campaign-actions.js';
import { ScenarioWorkbench } from './scenarios.js';
import { KocWorkspace } from './koc-workspace.js';
import { AIAssistant } from './ai-assistant.js';
import { aiCenter } from './ai-center.js';
import { campaignLifecycle } from './lifecycle.js';
import { ManualWorkflows } from './manual-workflows.js';
import { accountSecurity } from '../account-security.js';
import { OperationForms, actionButton } from '../operations-forms.js';
import { date, empty, fact, heading, money, table } from './components.js';
import { campaignHeader } from './campaign-chrome.js';
import {
  campaignView,
  collaborationView,
  contentView,
  reportData,
  resultsView,
} from './workbench-views.js';

export class MarketingWorkbench {
  constructor(main, created) {
    this.main = main;
    this.ai = new AIAssistant(main, {
      context: () => {
        const manual=this.data?.manual||{};
        const profiles=new Map((manual.koc_profiles||[]).map(row=>[String(row.id),row]));
        const kocOptions=(manual.kocs||[]).map(row=>{
          const id=String(row.koc_id||row.koc?.id||'');
          const profile=profiles.get(id)||row.koc||row;
          return {id,display_name:profile.display_name||row.display_name||'KOC',handle:profile.handle||row.handle||''};
        }).filter(row=>row.id);
        return {campaign:this.data?.campaign,profile:this.snapshot?.profile,
          canManageContent:!!manual.can_manage,kocOptions};
      },
      changed: async () => {
        this.clear();
        await this.render(this.current, this.snapshot);
        window.dispatchEvent(new CustomEvent('campaign-changed'));
      },
      scenario: proposal => this.scenarios.importProposal(proposal),
      profile: id => this.kocs.openProfile(id,{ai:true}),
      recommendations: (rows, context) => this.kocs.showRecommendations(rows, context),
      discoveryScope: () => this.kocs.discoveryScope(),
      beforeChange: ()=>this.scenarios.canLeave(false),
      showMap: ()=>this.main.querySelector('#koc-price-map')?.scrollIntoView({block:'start',behavior:'smooth'}),
      content: proposal => {
        if (!proposal?.text || proposal.campaign_id !== this.data?.campaign?.id || !this.data?.manual?.can_manage) return false;
        this.manual.forms.open('content_save', '', {}, {
          title: (proposal.title || `Nội dung ${this.data.campaign.name}`).slice(0, 300),
          brief: proposal.kind === 'caption' ? this.data.campaign.brief || '' : proposal.text.slice(0, 6000),
          caption: proposal.kind === 'caption' ? proposal.text.slice(0, 6000) : '',
          platform: proposal.platform || this.data.campaign.metadata?.planning?.platform || 'TikTok',
        });
        return true;
      },
    });
    this.personalForms = new OperationForms(
      main,
      () =>
        this.personal
          ? {
              scope: 'workspace',
              data: this.personal,
              endpoint: '/api/v1/operations/commands',
              options: (source) =>
                source === 'catalog' ? this.catalogOptions() : [],
              defaults: (action, id) =>
                action === 'crm_save'
                  ? this.personal.relationships.find(
                      (row) => row.id === id,
                    ) || { stage: 'new' }
                  : action === 'preference_save'
                    ? {
                        ...(this.personal.preferences.find(
                          (x) => x.koc_id === id,
                        ) || {}),
                        koc_id: id,
                      }
                    : {},
            }
          : null,
      async () => {
        this.clear();
        if (this.current?.view === 'notifications')
          await this.renderNotifications(this.snapshot);
        else if (this.current?.view === 'overview')
          window.dispatchEvent(new CustomEvent('campaign-changed'));
        else await this.render(this.current, this.snapshot);
      },
    );
    this.manual = new ManualWorkflows(main, async () => {
      this.clear();
      await this.render(this.current, this.snapshot);
    });
    this.campaignActions = new CampaignActions(main, async (reload) => {
      this.current = { ...this.current, panel: this.campaignActions.panel };
      if (reload) {
        this.clear();
        await this.render(this.current, this.snapshot);
        window.dispatchEvent(new CustomEvent('campaign-changed'));
      } else this.paintBody();
    });
    this.scenarios = new ScenarioWorkbench(main, async () => {
      this.clear();
      await this.render(this.current, this.snapshot);
      window.dispatchEvent(new CustomEvent('campaign-changed'));
    });
    this.kocs = new KocWorkspace(this);
    this.version = 0;
    this.cache = new Map();
    this.selected = '';
    this.wizard = new CampaignWizard(
      main,
      async (row, editing) => {
        this.clear();
        await created(row, editing);
      },
      () => {
        this.clear();
        this.render(workbenchRoute(location.hash), this.snapshot);
      },
    );
    main.addEventListener('click', (event) => this.click(event));
    main.addEventListener('change', (event) => this.change(event));
    main.addEventListener('input', (event) => {
      if (event.target.dataset.wb === 'scenario' && this.data?.campaign) {
        const percent = Number(event.target.value),
          total = Number(this.data.campaign.total_budget_million);
        main.querySelector('#scenario-percent').textContent = percent;
        main.querySelector('#scenario-allocation').innerHTML = fact([
          ['KOC', money((total * percent) / 100)],
          ['Ngân sách còn lại', money((total * (100 - percent)) / 100)],
        ]);
      }
    });
    document.addEventListener('click', (event) => {
      for (const menu of main.querySelectorAll(
        'details[data-workbench-menu][open]',
      )) {
        if (
          !menu.contains(event.target) ||
          (event.target.closest('a,button') && !event.target.closest('summary'))
        )
          menu.open = false;
      }
    });
    main.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape') return;
      const menu = main.querySelector('details[data-workbench-menu][open]');
      if (menu) {
        menu.open = false;
        menu.querySelector('summary').focus();
        event.preventDefault();
      }
    });
  }

  cancel() {
    this.version++;
  }
  clear() {
    this.cache.clear();
  }

  catalogOptions() {
    return [
      ...new Map([
        ...[...(this.kocs?.profiles?.values() || [])].map((k) => [
          k.id,
          k.display_name,
        ]),
        ...(this.data?.koc_profiles || []).map((k) => [k.id, k.display_name]),
        ...(this.personal?.relationships || []).map((k) => [
          k.koc_id,
          k.display_name,
        ]),
      ]).entries(),
    ];
  }

  async renderNotifications(snapshot) {
    this.current = { view: 'notifications' };
    this.snapshot = snapshot;
    const version = ++this.version;
    try {
      const data = await api('/api/v1/operations');
      if (version !== this.version) return;
      this.personal = data;
      const rows = [
        ...data.notifications.map((x) => ({ ...x, kind: 'notification' })),
        ...data.announcements.map((x) => ({ ...x, kind: 'announcement' })),
      ];
      this.main.innerHTML =
        heading('Hộp thư của bạn') +
        rows
          .map(
            (row) =>
              `<article class="card mar"><div class="studio-section-title"><h2>${e(row.title)}</h2>${row.is_read ? '<span class="chip tint-c">Đã đọc</span>' : actionButton('notification_read', 'Đánh dấu đã đọc', row.id, 'mail-check', { field: 'kind', value: row.kind })}</div><p class="brief-text">${e(row.body)}</p><time>${date(row.created_at)}</time></article>`,
          )
          .join('');
      if (!rows.length)
        this.main.insertAdjacentHTML(
          'beforeend',
          empty('Hộp thư chưa có thông báo.'),
        );
      icons();
    } catch (error) {
      if (version === this.version) this.main.innerHTML = empty(error.message);
    }
  }

  async loadAlerts(snapshot) {
    this.current = { view: 'overview' };
    this.snapshot = snapshot;
    const version = this.version,
      target = this.main.querySelector('#studio-alerts');
    if (!target) return;
    try {
      const data = await api('/api/v1/operations');
      if (version !== this.version || !target.isConnected) return;
      this.personal = data;
      target.innerHTML =
        heading(
          'Cảnh báo chủ động',
          data.dismissals.length
            ? actionButton(
                'alerts_restore',
                'Hiện lại cảnh báo',
                '',
                'rotate-ccw',
              )
            : '',
        ) +
        (data.alerts
          .map(
            (row) =>
              `<article class="wb"><h3>${e(row.title)}</h3><p>${e(row.body)}</p><div class="campaign-row-actions"><a class="btn o s" href="#/campaign/dashboard?campaign=${row.campaign_id}"><i data-lucide="arrow-up-right"></i>Mở chiến dịch</a>${actionButton('alerts_hide', 'Ẩn một ngày', '', 'eye-off', { field: 'key', value: row.key })}</div></article>`,
          )
          .join('') || empty('Chưa có cảnh báo cần xử lý.'));
      icons();
    } catch (error) {
      if (target.isConnected)
        target.innerHTML = `<p class="wb tint-d">${e(error.message)}</p>`;
    }
  }

  async render(current, snapshot) {
    this.cancel();
    this.current = current;
    this.snapshot = snapshot;
    const version = this.version;
    this.main.innerHTML =
      '<div class="studio-loading" role="status"><i data-lucide="loader-circle" class="is-spinning"></i>Đang tải...</div>';
    icons();
    try {
      if (current.view === 'account') {
        this.data = { campaign: null, campaigns: [], truncated: [] };
        this.paint();
        return;
      }
      const id =
        current.campaign ||
        (current.view === 'new-campaign' ? current.source : this.selected);
      if (
        id &&
        !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(
          id,
        )
      )
        throw new Error('Đường dẫn chiến dịch không hợp lệ.');
      if (current.view === 'edit-campaign') {
        if (!current.campaign)
          throw new Error('Bạn chưa chọn bản nháp cần sửa.');
        const data = await api(
          `/api/v1/studio/campaigns/${current.campaign}/draft`,
        );
        if (version !== this.version) return;
        this.selected = current.campaign;
        this.wizard.start(snapshot, data, '', current.campaign);
        return;
      }
      const key = id || 'default';
      const data =
        this.cache.get(key) ||
        (await api(
          `/api/v1/studio/workbench${id ? '?campaign_id=' + encodeURIComponent(id) : ''}`,
        ));
      if (version !== this.version) return;
      this.cache.set(key, data);
      this.data = data;
      const needsManual = data.campaign && ['kocs', 'collaboration', 'content', 'results'].includes(current.view);
      const [personal, manual] = await Promise.allSettled([
        current.view === 'kocs' ? api('/api/v1/studio/kocs') : null,
        needsManual ? api(`/api/v1/studio/campaigns/${data.campaign.id}/manual`) : null,
      ]);
      if (version !== this.version) return;
      for (const result of [personal, manual]) {
        if (result.status === 'rejected' && result.reason.status === 401) throw result.reason;
      }
      if (current.view === 'kocs') {
        this.personal = personal.status === 'fulfilled' ? personal.value : null;
        if (this.personal) delete data.kocError;
        else data.kocError = personal.reason.message;
      }
      if (needsManual) {
        if (manual.status === 'fulfilled') {
          data.manual = manual.value;
          this.manual.bind(data.manual, snapshot.profile);
          delete data.manualError;
        } else {
          data.manualError = manual.reason.message;
          delete data.manual;
          this.manual.data = null;
        }
      }
      if (current.view === 'campaign' && data.campaign) {
        try {
          data.flow = await api(
            `/api/v1/studio/campaigns/${data.campaign.id}/manual`,
          );
          if (version !== this.version) return;
          data.campaign = data.flow.campaign;
          for (const key of [
            'milestones',
            'scenarios',
            'budgets',
            'conditions',
            'approvals',
            'questions',
            'decisions',
            'sla',
            'kocs',
            'content',
            'compliance',
            'contracts',
            'payments',
            'actuals',
            'risks',
            'koc_decisions',
          ])
            data[key] = data.flow[key];
          data.profileId = snapshot.profile.id;
          data.today = snapshot.today;
          this.campaignActions.panel = current.panel || 'overview';
          if (current.tab === 'scenarios') this.scenarios.bind(data);
          delete data.flowError;
        } catch (error) {
          if (error.status === 401) throw error;
          delete data.flow;
          data.flowError = error.message;
        }
        if (version !== this.version) return;
      }
      this.selected = data.campaign?.id || '';
      if (current.view === 'kocs' && this.personal)
        await this.kocs.bind(data, this.personal);
      if (current.view === 'new-campaign') {
        this.wizard.start(snapshot, data, current.source);
        return;
      }
      this.month ||= snapshot.today.slice(0, 7);
      this.paint();
    } catch (error) {
      if (version !== this.version) return;
      if (error.status === 401) {
        location.assign('/auth/login');
        return;
      }
      this.main.innerHTML = `${empty(error.message)}<button type="button" class="btn" data-wb="retry"><i data-lucide="refresh-cw"></i>Thử lại</button>`;
      icons();
    }
  }

  paint() {
    const current = this.current,
      data = this.data,
      group = groups[current.view];
    const title = current.view === 'account' ? 'Tài khoản' : group.title;
    const scene = {
      kocs: 'creators',
      collaboration: 'teamwork',
      content: 'content',
      results: 'reports',
    }[current.view];
    const description = {
      kocs: 'Tìm người phù hợp, lưu vào danh sách chọn và theo dõi hợp tác.',
      collaboration: 'Theo dõi hồ sơ, thỏa thuận và thanh toán cùng KOC.',
      content: 'Giữ nhịp từ brief, bản nháp đến nội dung đã đăng.',
      results: 'Theo dõi số liệu có nguồn, tổng hợp kết quả và báo cáo.',
    }[current.view];
    const selection =
      current.view !== 'account' &&
      !(current.view === 'results' && current.tab === 'memory');
    if (current.view === 'campaign') {
      this.main.innerHTML = `<div class="campaign-workspace">${campaignHeader(data, this.snapshot, current)}${data.truncated.length ? '<p class="wb">Dữ liệu đang được giới hạn theo số bản ghi gần nhất, chưa phải toàn bộ lịch sử.</p>' : ''}<div id="workbench-body"></div></div>`;
      this.paintBody();
      return;
    }
    this.main.innerHTML = `<nav class="workbench-breadcrumb" aria-label="Vị trí hiện tại"><a href="#/campaigns"><i data-lucide="library" aria-hidden="true"></i>Kệ chiến dịch</a><span aria-hidden="true">/</span><span>${e(title)}</span>${group ? `<span aria-hidden="true">/</span><span aria-current="page">${e(group.tabs[current.tab])}</span>` : ''}</nav><header class="studio-page-heading${scene ? ' clay-illustrated-heading' : ''}"><div><p class="studio-eyebrow">${e(this.snapshot.company.name)}</p><h1>${title}</h1>${description ? `<p class="clay-heading-description">${e(description)}</p>` : ''}</div>${clayIllustration(scene)}<div class="studio-heading-actions"><button class="studio-icon" type="button" data-wb="retry" title="Cập nhật dữ liệu" aria-label="Cập nhật dữ liệu"><i data-lucide="refresh-cw"></i></button>${current.view === 'campaign' ? '<a class="btn" href="#/new-campaign"><i data-lucide="plus"></i>Tạo chiến dịch</a>' : ''}</div></header>${
      group
        ? `<nav class="workbench-tabs" aria-label="${title}">${Object.entries(
            group.tabs,
          )
            .map(
              ([key, text]) =>
                `<a href="#/${current.view}/${key}${this.selected ? '?campaign=' + this.selected : ''}" ${current.tab === key ? 'aria-current="page"' : ''}>${text}</a>`,
            )
            .join('')}</nav>`
        : ''
    }${selection ? `<div class="workbench-context"><label>Chiến dịch<select class="inp" data-wb="campaign"><option value="" ${this.selected ? '' : 'selected'} disabled>Chưa có chiến dịch</option>${data.campaigns.map((row) => `<option value="${e(row.id)}" ${row.id === this.selected ? 'selected' : ''}>${e(row.name)}</option>`).join('')}</select></label>${data.campaign ? `<a class="studio-text-button" href="#/campaigns/${this.selected}/overview">Chi tiết<i data-lucide="arrow-up-right"></i></a><a class="studio-icon" href="#/new-campaign?source=${this.selected}" title="Nhân bản cấu hình chiến dịch" aria-label="Nhân bản cấu hình chiến dịch"><i data-lucide="copy-plus"></i></a>` : '<a class="btn" href="#/new-campaign">Tạo chiến dịch</a>'}</div>` : ''}${data.truncated.length ? '<p class="wb">Dữ liệu đang được giới hạn theo số bản ghi gần nhất, chưa phải toàn bộ lịch sử.</p>' : ''}<div id="workbench-body"></div>`;
    this.paintBody();
    if (canEditCampaign(data.campaign, this.snapshot.profile)) {
      this.main
        .querySelector('.workbench-context')
        ?.insertAdjacentHTML(
          'beforeend',
          `<a class="studio-icon" href="${editCampaignUrl(data.campaign.id)}" title="Sửa bản nháp" aria-label="Sửa bản nháp"><i data-lucide="pencil"></i></a>`,
        );
      icons();
    }
  }

  paintBody() {
    const { view, tab } = this.current,
      data = this.data;
    const target = this.main.querySelector('#workbench-body');
    if (view === 'ai') {
      target.innerHTML = aiCenter(data, this.snapshot?.profile);
      icons();
      return;
    }
    if (view === 'kocs') {
      if (this.personal) this.kocs.mount(tab);
      else
        target.innerHTML = empty(data.kocError || 'Chưa tải được dữ liệu KOC.');
      icons();
      return;
    }
    if (view === 'campaign' && tab === 'scenarios' && data.flow) {
      this.campaignActions.bind(data);
      target.innerHTML = this.scenarios.render();
      this.scenarios.mount();
      this.ai.mount(target, { mode: 'planning', campaign: data.campaign });
      return;
    }
    if (data.manual && ['collaboration', 'content', 'results'].includes(view)) {
      target.innerHTML = this.manual.render(view, tab);
      if (view === 'results' && tab === 'overview') target.insertAdjacentHTML('afterbegin', campaignLifecycle(data.manual));
      if (view === 'content' || view === 'results') this.ai.mount(target, { mode: view, campaign: data.campaign });
      if (view === 'collaboration') this.ai.mount(target, { mode: 'negotiation', campaign: data.campaign });
      icons();
      return;
    }
    target.innerHTML =
      view === 'campaign'
        ? data.flow
          ? (this.campaignActions.bind(data), this.campaignActions.view(tab))
          : `<p class="wb tint-d" role="status">${e(data.flowError || '')}</p>` +
            campaignView(data, tab)
        : view === 'collaboration'
          ? collaborationView(data, tab)
          : view === 'content'
            ? contentView(data, tab, this.month)
            : view === 'results'
              ? resultsView(data, tab)
              : this.account();
    icons();
    if (data.manualError)
      target.insertAdjacentHTML(
        'afterbegin',
        `<p class="wb tint-d" role="status">${e(data.manualError)}</p>`,
      );
    if(view==='campaign'&&tab==='dashboard'&&data.campaign){
      const campaign=encodeURIComponent(data.campaign.id);
      target.insertAdjacentHTML('afterbegin',`<section class="card campaign-ai-entry"><h2>AI hỗ trợ chiến dịch</h2><p>Từ brief đến chọn KOC, phương án và nội dung. Bạn xem lại trước khi lưu hoặc gửi duyệt.</p><div class="campaign-row-actions"><a class="btn" href="#/campaign/scenarios?campaign=${campaign}"><i data-lucide="sparkles"></i>Gợi ý KOC & phương án</a><a class="btn o" href="#/content/posts?campaign=${campaign}">Viết nội dung & kịch bản</a><a class="btn o" href="#/kocs/discover?campaign=${campaign}">Khám phá KOC</a></div></section>`);icons();
    }
    if (view === 'content' || view === 'results') this.ai.mount(target, { mode: view, campaign: data.campaign });
    if (view === 'collaboration') this.ai.mount(target, { mode: 'negotiation', campaign: data.campaign });
  }

  account() {
    const profile = this.snapshot.profile;
    return `<div class="workbench-two-column"><section><h2>Thông tin tài khoản</h2>${fact(
      [
        ['Họ và tên', profile.full_name],
        ['Email', profile.email],
        ['Vai trò', 'Marketing'],
        ['Doanh nghiệp', this.snapshot.company.name],
        ['Trạng thái', profile.is_active ? 'Đang hoạt động' : 'Tạm khóa'],
      ],
    )}</section></div>${accountSecurity()}`;
  }

  change(event) {
    const action = event.target.dataset.wb;
    if (action === 'campaign') {
      if (!this.ai.canLeave() || !this.scenarios.canLeave() || !this.kocs.canLeave()) {
        event.target.value = this.data.campaign.id;
        return;
      }
      this.selected = event.target.value;
      location.hash = `/${this.current.view}/${this.current.tab}?campaign=${this.selected}`;
    }
    if (action === 'month' && /^\d{4}-\d{2}$/.test(event.target.value)) {
      this.month = event.target.value;
      this.paintBody();
    }
  }

  async click(event) {
    const button = event.target.closest('[data-wb]');
    if (!button || button.disabled) return;
    const action = button.dataset.wb;
    if (action === 'retry') {
      if (!this.ai.canLeave() || !this.scenarios.canLeave() || !this.kocs.canLeave()) return;
      this.clear();
      this.render(workbenchRoute(location.hash), this.snapshot);
    }
    if (action === 'copy') {
      try {
        await navigator.clipboard.writeText(
          this.data.content.find((item) => item.id === button.dataset.id)
            ?.brief || '',
        );
        toast('Đã sao chép brief.');
      } catch {
        toast('Trình duyệt chưa cho phép sao chép.');
      }
    }
    if (action === 'csv' || action === 'preview') {
      if (
        action === 'csv' &&
        this.data.rules[0]?.report_export_enabled === false
      )
        return;
      const [headers, rows] = reportData(this.data, button.dataset.report);
      if (action === 'preview') {
        this.main.querySelector('#report-preview').innerHTML =
          heading('Xem trước báo cáo') +
          table(
            headers,
            rows.map((row) => row.map(e)),
          );
        return;
      }
      // Neutralize spreadsheet formulas, including cells beginning with control characters.
      const cell = (value) => {
        let text = String(value ?? '');
        if (/^[\s]*[=+@-]/.test(text) || /^[\t\r\n]/.test(text))
          text = "'" + text;
        return '"' + text.replaceAll('"', '""') + '"';
      };
      const blob = new Blob(
        [
          '\ufeff' +
            [headers, ...rows]
              .map((row) => row.map(cell).join(','))
              .join('\r\n'),
        ],
        { type: 'text/csv;charset=utf-8' },
      );
      const url = URL.createObjectURL(blob),
        anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `kocai-${button.dataset.report}.csv`;
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
  }
}
