import assert from 'node:assert/strict';
import test from 'node:test';
import { clayBars, clayDonut, clayBudgetBars, clayRing } from '../static/js/clay-charts.js';
import { RoleOverview } from '../static/js/role-overview.js';

test('charts keep source totals and escape labels', () => {
  const html = clayDonut([{ label: '<img src=x onerror=alert(1)>', value: 2 }, { label: 'Other', value: 3 }]);
  assert.match(html, /<strong>5<\/strong>/);
  assert.match(html, /40%/);
  assert.ok(!html.includes('<img'));
  assert.match(clayBars([{ label: 'One', value: 1 }, { label: 'Four', value: 4 }]), /--bar-height:25%/);
});

test('missing and zero data produce explicit empty charts', () => {
  assert.match(clayDonut([]), /is-empty/);
  assert.ok(!clayBars([{ label: 'Zero', value: 0 }]).includes('dashboard-column-well'));
  assert.ok(!clayBudgetBars([]).includes('dashboard-budget-row'));
});

test('a single full circle and tiny positive sectors remain finite and visible', () => {
  const single = clayRing([{ label: 'All', value: 1 }]);
  assert.equal((single.match(/<path /g) || []).length, 1);
  assert.ok(!/NaN|Infinity/.test(single));
  const split = clayRing([{ label: 'Large', value: 999999 }, { label: 'Small', value: 1 }]);
  assert.equal((split.match(/<path /g) || []).length, 2);
  const ids = html => [...html.matchAll(/linearGradient id="([^"]+)"/g)].map(match => match[1]);
  assert.ok(ids(single).every(id => !ids(split).includes(id)));
  assert.ok(!clayRing([{ value: 1, color: '\"><script>alert(1)</script>' }]).includes('<script>'));
});

const snapshot = {
  profile: { role: 'system_admin', full_name: 'QA' }, company: null,
  stats: { pending: 1, companies: 1, users: 2 }, notifications: [],
  applications: [{ status: 'pending_review' }, { status: 'active' }, { status: 'rejected' }],
};

test('approved registrations use the existing active status', () => {
  const renderer = Object.create(RoleOverview.prototype);
  const html = renderer.system(snapshot, { companies: [{ status: 'active' }], members: [], legal: [] });
  const workflow = html.match(/<ol class="dashboard-workflow">(.*?)<\/ol>/s)[1];
  assert.deepEqual([...workflow.matchAll(/<strong>(\d+)<\/strong>/g)].map(match => Number(match[1])), [3, 1, 1, 1]);
});

test('unavailable finance is not displayed as zero commitments', () => {
  const renderer = Object.create(RoleOverview.prototype);
  const html = renderer.company({ ...snapshot, profile: { role: 'marketing_manager' }, campaigns: [{ name: 'QA', total_budget_million: 100 }], members: [] }, null, null);
  assert.ok(!html.includes('dashboard-budget-row'));
  assert.ok(html.includes('dashboard-chart-empty'));
});

test('a late overview response cannot replace a subsequently selected page', async () => {
  globalThis.window = {};
  globalThis.document = { cookie: '' };
  let resolveResponse;
  globalThis.fetch = () => new Promise(resolve => { resolveResponse = resolve; });
  const main = { innerHTML: '', addEventListener() {}, querySelector() { throw new Error('Stale response reached the current page'); } };
  const view = new RoleOverview(main);
  const pending = view.render(snapshot);
  view.cancel();
  main.innerHTML = 'The user selected another page';
  resolveResponse({ ok: true, json: async () => ({}) });
  await pending;
  assert.equal(main.innerHTML, 'The user selected another page');
});
