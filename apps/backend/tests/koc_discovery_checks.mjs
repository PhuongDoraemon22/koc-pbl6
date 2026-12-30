import assert from 'node:assert/strict';
import { randomUUID as uuid } from 'node:crypto';

export async function discoveryChecks(db, rpc, actors) {
  const who = 'system_admin';
  const fail = (fn, marker) =>
    assert.rejects(fn, (e) => e.message.includes(marker));
  const input = {
    queries: ['review mỹ phẩm', 'skincare'],
    category: 'Làm đẹp',
    limit_per_query: 10,
    max_charge_usd: 0.5,
    acknowledge_cost: true,
  };
  const counts = async () =>
    (
      await db.query(
        'select (select count(*) from koc_profiles)::int kocs,(select count(*) from koc_post_observations)::int posts',
      )
    ).rows[0];
  const before = await counts();
  for (const actor of ['marketing', 'marketing_manager', 'business_admin'])
    await fail(
      () =>
        rpc(actor, 'koc_discovery_create', {
          p_request: uuid(),
          p_data: input,
        }),
      'workspace_forbidden',
    );
  const request = uuid();
  const job = await rpc(who, 'koc_discovery_create', {
    p_request: request,
    p_data: input,
  });
  assert.equal(job.kind, 'discovery');
  assert.deepEqual(
    await rpc(who, 'koc_discovery_create', {
      p_request: request,
      p_data: input,
    }),
    job,
  );
  await fail(
    () => rpc('other_admin', 'koc_discovery_list', { p_scan: job.id }),
    'workspace_record',
  );
  assert.ok(!(await rpc(who, 'koc_scan_list')).some((j) => j.id === job.id));
  let lease = uuid();
  await rpc(who, 'koc_scan_claim', {
    p_scan: job.id,
    p_lease: lease,
    p_kind: 'start',
  });
  await rpc(who, 'koc_scan_update', {
    p_scan: job.id,
    p_lease: lease,
    p_data: { status: 'running', run_id: 'DiscoveryForSql' },
  });
  lease = uuid();
  await rpc(who, 'koc_scan_claim', {
    p_scan: job.id,
    p_lease: lease,
    p_kind: 'refresh',
  });
  const candidate = (id, handle) => ({
    platform_user_id: id,
    handle,
    display_name: 'Candidate RAM only',
    bio: '<img src=x>',
    profile_url: 'https://www.tiktok.com/@' + handle,
    follower_count: null,
    sources: [
      {
        url: 'https://www.tiktok.com/@' + handle + '/video/720000000000009',
        query: 'skincare',
      },
    ],
  });
  const result = {
    candidates: [
      candidate('710000000000091', 'candidate.one'),
      candidate('710000000000092', 'candidate.two'),
    ],
    warnings: [],
    observed_at: new Date().toISOString(),
    rows_count: 3,
  };
  await fail(
    () =>
      rpc(who, 'koc_discovery_finish', {
        p_scan: job.id,
        p_lease: uuid(),
        p_data: result,
      }),
    'workspace_stale',
  );
  await fail(
    () =>
      rpc(who, 'koc_discovery_finish', {
        p_scan: job.id,
        p_lease: lease,
        p_data: {
          ...result,
          candidates: [
            { ...result.candidates[0], profile_url: 'https://evil.invalid' },
          ],
        },
      }),
    'workspace_invalid',
  );
  await rpc(who, 'koc_discovery_finish', {
    p_scan: job.id,
    p_lease: lease,
    p_data: result,
  });
  assert.deepEqual(await counts(), before);
  let detail = await rpc(who, 'koc_discovery_list', { p_scan: job.id });
  assert.equal(detail.candidates.length, 2);
  assert.ok(
    detail.candidates.every(
      (c) =>
        c.follower_count === null &&
        c.status === 'candidate' &&
        c.exclude_from_ai_training,
    ),
  );
  const ids = detail.candidates.map((c) => c.id);
  const command = (
    action,
    payload,
    request = uuid(),
    version = detail.job.updated_at,
  ) =>
    rpc(who, 'koc_candidate_command', {
      p_scan: job.id,
      p_request: request,
      p_version: version,
      p_action: action,
      p_data: payload,
    });
  const review = uuid();
  const selected = await command('review', { ids, status: 'selected' }, review);
  assert.deepEqual(
    await command('review', { ids, status: 'selected' }, review),
    selected,
  );
  await fail(
    () => command('review', { ids, status: 'dismissed' }, review),
    'workspace_duplicate',
  );
  await fail(
    () => command('review', { ids, status: 'dismissed' }),
    'workspace_stale',
  );
  detail = await rpc(who, 'koc_discovery_list', { p_scan: job.id });
  await command('review', { ids: [ids[0]], status: 'dismissed' });
  detail = await rpc(who, 'koc_discovery_list', { p_scan: job.id });
  await fail(
    () =>
      command('launch', {
        ids,
        max_posts: 20,
        total_max_charge_usd: 0.5,
        acknowledge_cost: true,
      }),
    'workspace_invalid',
  );
  await command('review', { ids, status: 'selected' });
  detail = await rpc(who, 'koc_discovery_list', { p_scan: job.id });
  const other = await rpc(who, 'koc_scan_create', {
    p_request: uuid(),
    p_data: {
      username: 'active.blocker',
      category: 'Test',
      max_posts: 20,
      max_charge_usd: 0.1,
      acknowledge_cost: true,
    },
  });
  const beforeRollback = (
    await db.query('select count(*)::int n from koc_scans')
  ).rows[0].n;
  await fail(
    () =>
      command('launch', {
        ids,
        max_posts: 20,
        total_max_charge_usd: 0.51,
        acknowledge_cost: true,
      }),
    'workspace_limit',
  );
  assert.equal(
    (await db.query('select count(*)::int n from koc_scans')).rows[0].n,
    beforeRollback,
  );
  assert.ok(
    (await rpc(who, 'koc_discovery_list', { p_scan: job.id })).candidates.every(
      (c) => !c.last_scan_id,
    ),
  );
  await db.query("update koc_scans set status='failed' where id=$1", [
    other.id,
  ]);
  const launch = uuid(),
    payload = {
      ids,
      max_posts: 20,
      total_max_charge_usd: 0.51,
      acknowledge_cost: true,
    };
  const launched = await command('launch', payload, launch);
  assert.equal(launched.scan_ids.length, 2);
  assert.equal(launched.per_scan_max_charge_usd, 0.25);
  assert.equal(launched.allocated_max_charge_usd, 0.5);
  assert.deepEqual(await command('launch', payload, launch), launched);
  for (const id of launched.scan_ids) {
    const child = await rpc(who, 'koc_scan_list', { p_scan: id });
    assert.equal(child.kind, 'profile');
    assert.ok(
      result.candidates.some(
        (c) => c.platform_user_id === child.expected_platform_user_id,
      ),
    );
    assert.equal(child.status, 'created');
  }
  assert.deepEqual(await counts(), before);
  await db.exec('set role authenticated');
  try {
    for (const table of ['koc_discovery_candidates', 'koc_discovery_commands'])
      await fail(() => db.exec('select * from ' + table), 'permission denied');
  } finally {
    await db.exec('reset role');
  }
  console.log(
    'Discovery SQL passed: replay, private staging, no KOC/AI writes, review/receipts, stable-ID handoff, total budget and atomic rollback.',
  );
}
