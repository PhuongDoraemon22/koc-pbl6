import assert from 'node:assert/strict';
import test from 'node:test';
import { api, invalidateApi } from '../static/js/ui.js';

globalThis.document = { cookie: 'koc_csrf=csrf-test' };
const reply = (data, status = 200) => ({ ok: status < 400, status, json: async () => data });

test('parallel readers share one request and receive independent objects', async () => {
  invalidateApi();
  let calls = 0;
  globalThis.fetch = async () => { calls++; return reply({ rows: [1] }); };
  const [first, second] = await Promise.all([api('/api/v1/operations'), api('/api/v1/operations')]);
  first.rows.push(2);
  assert.deepEqual(second.rows, [1]);
  assert.deepEqual((await api('/api/v1/operations')).rows, [1]);
  assert.equal(calls, 1);
});

test('writes and explicit refresh invalidate reads, preserving credentials and CSRF', async () => {
  invalidateApi();
  let calls = 0;
  globalThis.fetch = async (path, options) => {
    calls++;
    assert.equal(options.credentials, 'same-origin');
    assert.equal(options.headers['X-CSRF-Token'], 'csrf-test');
    return reply({ call: calls });
  };
  await api('/api/v1/operations');
  await api('/api/v1/operations/commands', { method: 'POST', data: { action: 'save' } });
  assert.equal((await api('/api/v1/operations')).call, 3);
  assert.equal((await api('/api/v1/operations', { fresh: true })).call, 4);
});

test('authorization failures clear earlier reads and are never cached', async () => {
  invalidateApi();
  let calls = 0;
  globalThis.fetch = async path => {
    calls++;
    return path.endsWith('/denied') ? reply({ message: 'Denied' }, 403) : reply({ call: calls });
  };
  await api('/api/v1/operations');
  await assert.rejects(api('/denied'), error => error.status === 403);
  assert.equal((await api('/api/v1/operations')).call, 3);
});

test('a response from before logout or a write cannot repopulate cached reads', async () => {
  invalidateApi();
  let finish;
  globalThis.fetch = () => new Promise(resolve => { finish = resolve; });
  const pending = api('/api/v1/operations');
  invalidateApi();
  finish(reply({ old: true }));
  await pending;
  globalThis.fetch = async () => reply({ old: false });
  assert.equal((await api('/api/v1/operations')).old, false);
});

test('read reuse expires and live health data is always requested', async () => {
  invalidateApi();
  const originalNow = Date.now;
  let now = originalNow(), calls = 0;
  Date.now = () => now;
  globalThis.fetch = async () => reply({ call: ++calls });
  try {
    await api('/api/v1/operations');
    now += 16000;
    assert.equal((await api('/api/v1/operations')).call, 2);
    await api('/api/v1/operations/health');
    assert.equal((await api('/api/v1/operations/health')).call, 4);
  } finally { Date.now = originalNow; }
});

test('failed reads remain retryable', async () => {
  invalidateApi();
  globalThis.fetch = async () => reply({ message: 'Unavailable' }, 503);
  await assert.rejects(api('/api/v1/studio/portfolio'), error => error.status === 503);
  globalThis.fetch = async () => reply({ items: [] });
  assert.deepEqual(await api('/api/v1/studio/portfolio'), { items: [] });
});

test('role pages start independent reads together and weekly reports omit unused campaign data', async () => {
  invalidateApi();
  document.addEventListener = () => {};
  globalThis.window = {};
  const { RoleWorkspace } = await import('../static/js/role-workspace.js');
  const calls = [], finish = new Map();
  globalThis.fetch = path => {
    calls.push(path);
    if (path.endsWith('/manual')) return Promise.resolve(reply({ campaign: {} }));
    return new Promise(resolve => finish.set(path, resolve));
  };
  const view = Object.create(RoleWorkspace.prototype);
  view.sequence = 0;
  view.main = { innerHTML: '' };
  view.manual = { bind() {} };
  view.paint = () => { view.painted = true; };
  const pending = view.render('manual', {});
  assert.deepEqual(calls, ['/api/v1/operations', '/api/v1/studio/portfolio']);
  finish.get('/api/v1/operations')(reply({ profile: {}, today: '2026-10-30' }));
  finish.get('/api/v1/studio/portfolio')(reply({ items: [{ id: 'campaign' }] }));
  await pending;
  assert.equal(view.painted, true);
  assert.equal(calls.at(-1), '/api/v1/studio/campaigns/campaign/manual');

  invalidateApi();
  calls.length = 0;
  globalThis.fetch = async path => { calls.push(path); return reply({ today: '2026-10-30' }); };
  view.weekFrom = '2026-10-26';
  await view.render('weekly', {});
  assert.deepEqual(calls, ['/api/v1/operations', '/api/v1/operations/weekly?start=2026-10-26']);
});
