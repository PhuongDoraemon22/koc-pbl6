import assert from 'node:assert/strict';
import {
  campaignHeader,
  campaignProgress,
} from '../../web/static/js/marketing/campaign-chrome.js';
const campaign = {
  id: 'campaign-a',
  name: 'Thử một hướng mới <img src=x>',
  status: 'draft',
  owner_id: 'owner',
  brand_id: 'brand',
  start_date: '2026-10-01',
  end_date: '2026-10-31',
};
const data = {
  campaign,
  campaigns: [campaign],
  brands: [{ id: 'brand', name: 'Thương hiệu <b>' }],
};
const snapshot = {
  company: { name: 'Công ty <script>' },
  profile: { id: 'owner' },
};
const header = campaignHeader(data, snapshot, { tab: 'dashboard' });
assert.doesNotMatch(header, /<img src=x>|<script>|Thương hiệu <b>/);
for (const tab of [
  'dashboard',
  'scenarios',
  'readiness',
  'packets',
  'budget',
  'questions',
])
  assert.ok(header.includes(`#/campaign/${tab}?campaign=campaign-a`));
assert.match(header, /#\/edit-campaign\?campaign=campaign-a/);
assert.match(header, /#\/new-campaign\?source=campaign-a/);
assert.equal((header.match(/<option /g) || []).length, 1);
assert.doesNotMatch(
  campaignHeader(
    { ...data, campaign: { ...campaign, status: 'running' } },
    snapshot,
    { tab: 'dashboard' },
  ),
  /Sửa bản nháp/,
);
const stage = campaignProgress({ ...campaign, status: 'koc_search' }, true, [
  'planning',
  'shortlisted',
]);
assert.match(
  stage,
  /campaign-next-stage[^>]*data-campaign-do="transition" data-value="shortlisted"/,
);
assert.match(stage, /data-campaign-do="transition" data-value="planning"/);
assert.equal((stage.match(/data-campaign-do="transition"/g) || []).length, 2);
assert.equal((stage.match(/<li /g) || []).length, 11);
assert.doesNotMatch(
  campaignProgress(campaign, false, ['planning']),
  /data-campaign-do/,
);
assert.match(
  campaignProgress({ ...campaign, status: 'waiting_high_approval' }),
  /Giai đoạn hiện tại · 6\/11/,
);
assert.doesNotMatch(
  campaignProgress({ ...campaign, status: 'rejected' }),
  /Giai đoạn hiện tại · [0-9]/,
);
assert.match(
  campaignHeader({ ...data, campaign: null, campaigns: [] }, snapshot, {
    tab: 'dashboard',
  }),
  /Tạo chiến dịch/,
);
console.log(
  'Campaign chrome passed: six routes, current identity, permissions, transition preservation and read-only stage history.',
);
