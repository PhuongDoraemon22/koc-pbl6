import { escape as e } from '../ui.js';
import { date, label } from './components.js';
import { canEditCampaign, editCampaignUrl, groups } from './navigation.js';
import { campaignStages, stageProgress } from './campaign-insights.js';

const menuIcon = '<i data-lucide="chevron-down" aria-hidden="true"></i>';

export function campaignHeader(data, snapshot, current) {
  const campaign = data.campaign;
  const tabs = groups.campaign.tabs;
  const approvalTabs = ['packets', 'budget', 'questions'];
  const url = (tab) =>
    `#/campaign/${tab}${campaign ? '?campaign=' + encodeURIComponent(campaign.id) : ''}`;
  const campaigns = [campaign, ...(data.campaigns || [])].filter(
    (row, index, rows) =>
      row && rows.findIndex((item) => item?.id === row.id) === index,
  );
  const brand = data.brands?.find((row) => row.id === campaign?.brand_id)?.name;
  return `<nav class="workbench-breadcrumb" aria-label="Vị trí hiện tại"><a href="#/campaigns"><i data-lucide="library" aria-hidden="true"></i>Kệ chiến dịch</a><span aria-hidden="true">/</span><span aria-current="page">${e(tabs[current.tab])}</span></nav>
    <header class="campaign-workspace-heading"><div class="campaign-identity"><p class="studio-eyebrow">${e(snapshot.company.name)}</p><h1>${e(campaign?.name || 'Chiến dịch')}</h1>${campaign ? `<div class="campaign-identity-meta">${brand ? `<span>${e(brand)}</span><span aria-hidden="true">·</span>` : ''}<span><i data-lucide="calendar-days" aria-hidden="true"></i>${date(campaign.start_date)} – ${date(campaign.end_date)}</span></div>` : '<p>Chọn một chiến dịch để tiếp tục công việc.</p>'}</div>
    <div class="campaign-workspace-actions">${campaigns.length ? `<details class="campaign-switcher" data-workbench-menu><summary>Đổi chiến dịch${menuIcon}</summary><div class="campaign-menu-content"><label>Chiến dịch đang mở<select class="inp" data-wb="campaign">${campaigns.map((row) => `<option value="${e(row.id)}" ${row.id === campaign?.id ? 'selected' : ''}>${e(row.name)}</option>`).join('')}</select></label></div></details>` : ''}
    <button class="studio-icon" type="button" data-wb="retry" title="Cập nhật dữ liệu" aria-label="Cập nhật dữ liệu"><i data-lucide="refresh-cw"></i></button>
    ${campaign ? `<details class="campaign-actions-menu" data-workbench-menu><summary>Thao tác${menuIcon}</summary><div class="campaign-menu-content workbench-context">${canEditCampaign(campaign, snapshot.profile) ? `<a href="${editCampaignUrl(campaign.id)}" title="Sửa bản nháp"><i data-lucide="pencil" aria-hidden="true"></i>Sửa bản nháp</a>` : ''}<a href="#/new-campaign?source=${encodeURIComponent(campaign.id)}" title="Nhân bản cấu hình chiến dịch"><i data-lucide="copy-plus" aria-hidden="true"></i>Nhân bản cấu hình</a><a href="#/new-campaign"><i data-lucide="plus" aria-hidden="true"></i>Tạo chiến dịch mới</a></div></details>` : '<a class="btn" href="#/new-campaign"><i data-lucide="plus"></i>Tạo chiến dịch</a>'}</div></header>
    <nav class="workbench-tabs campaign-workspace-tabs" aria-label="Chiến dịch">${['dashboard', 'scenarios', 'readiness'].map((tab) => `<a href="${url(tab)}" ${current.tab === tab ? 'aria-current="page"' : ''}>${e(tabs[tab])}</a>`).join('')}<details class="campaign-section-menu" data-workbench-menu ${approvalTabs.includes(current.tab) ? 'data-current="true"' : ''}><summary>Phê duyệt${menuIcon}</summary><div class="campaign-menu-content">${approvalTabs.map((tab) => `<a href="${url(tab)}" ${current.tab === tab ? 'aria-current="page"' : ''}>${e(tabs[tab])}</a>`).join('')}</div></details></nav>`;
}

export function campaignProgress(campaign, canManage = false, allowed = []) {
  const status =
    campaign.status === 'waiting_high_approval'
      ? 'waiting_approval'
      : campaign.status;
  const index = campaignStages.indexOf(status);
  const changes = canManage ? allowed : [];
  const next = changes.find(
    (state) => stageProgress(state) > stageProgress(campaign.status),
  );
  const alternatives = changes.filter((state) => state !== next);
  const transition = (state, primary) =>
    `<button type="button" class="${primary ? 'btn s campaign-next-stage' : ''}" data-campaign-do="transition" data-value="${state}">${primary ? 'Tiếp theo: ' : ''}${e(label(state))}<i data-lucide="${primary ? 'arrow-right' : 'undo-2'}" aria-hidden="true"></i></button>`;
  return `<section class="campaign-progress" aria-label="Tiến trình chiến dịch"><div class="campaign-stage-main"><div class="campaign-stage-current"><span class="campaign-stage-mark" aria-hidden="true"><i data-lucide="flag"></i></span><div><p>Giai đoạn hiện tại${index >= 0 ? ` · ${index + 1}/${campaignStages.length}` : ''}</p><h2>${e(label(campaign.status))}</h2></div></div><div class="campaign-stage-actions">${alternatives.length ? `<details class="campaign-transition-menu" data-workbench-menu><summary>Đổi giai đoạn${menuIcon}</summary><div class="campaign-menu-content">${alternatives.map((state) => transition(state, false)).join('')}</div></details>` : ''}${next ? transition(next, true) : ''}</div></div>
    <details class="campaign-stage-history"><summary>Xem lộ trình chiến dịch</summary><ol class="campaign-stage-list">${campaignStages.map((state, i) => `<li ${state === status ? 'aria-current="step"' : ''} data-complete="${stageProgress(state) < stageProgress(campaign.status)}"><span>${i + 1}</span><b>${e(label(state))}</b></li>`).join('')}</ol></details></section>`;
}
