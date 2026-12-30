import assert from 'node:assert/strict';
import { randomUUID as uuid } from 'node:crypto';

export async function scanChecks(db, rpc, actors, batchId) {
  const data = {
    username: 'import.qa',
    category: 'Kiểm thử',
    max_posts: 200,
    max_charge_usd: 0.5,
    acknowledge_cost: true,
  };
  const fail = (fn, marker) =>
    assert.rejects(fn, (error) => error.message.includes(marker));
  for (const actor of ['marketing', 'marketing_manager', 'business_admin']) {
    await fail(
      () => rpc(actor, 'koc_scan_create', { p_request: uuid(), p_data: data }),
      'workspace_forbidden',
    );
    await fail(() => rpc(actor, 'koc_scan_list'), 'workspace_forbidden');
  }
  const request = uuid();
  const job = await rpc('system_admin', 'koc_scan_create', {
    p_request: request,
    p_data: data,
  });
  assert.equal(job.status, 'created');
  assert.ok(!('lease_id' in job));
  assert.deepEqual(
    await rpc('system_admin', 'koc_scan_create', {
      p_request: request,
      p_data: data,
    }),
    job,
  );
  await fail(
    () =>
      rpc('system_admin', 'koc_scan_create', {
        p_request: request,
        p_data: { ...data, max_posts: 100 },
      }),
    'workspace_duplicate',
  );
  await fail(
    () => rpc('other_admin', 'koc_scan_list', { p_scan: job.id }),
    'workspace_record',
  );
  await fail(
    () =>
      rpc('other_admin', 'koc_scan_claim', {
        p_scan: job.id,
        p_lease: uuid(),
        p_kind: 'start',
      }),
    'workspace_record',
  );
  const lease = uuid();
  const claim = await rpc('system_admin', 'koc_scan_claim', {
    p_scan: job.id,
    p_lease: lease,
    p_kind: 'start',
  });
  assert.equal(claim.acquired, true);
  assert.equal(
    (
      await rpc('system_admin', 'koc_scan_claim', {
        p_scan: job.id,
        p_lease: uuid(),
        p_kind: 'start',
      })
    ).acquired,
    false,
  );
  await fail(
    () =>
      rpc('system_admin', 'koc_scan_update', {
        p_scan: job.id,
        p_lease: uuid(),
        p_data: { status: 'running', run_id: 'RunForRam123' },
      }),
    'workspace_stale',
  );
  await rpc('system_admin', 'koc_scan_update', {
    p_scan: job.id,
    p_lease: lease,
    p_data: { status: 'running', run_id: 'RunForRam123' },
  });
  assert.equal(
    (
      await rpc('system_admin', 'koc_scan_claim', {
        p_scan: job.id,
        p_lease: uuid(),
        p_kind: 'start',
      })
    ).acquired,
    false,
  );
  const refresh = uuid();
  await rpc('system_admin', 'koc_scan_claim', {
    p_scan: job.id,
    p_lease: refresh,
    p_kind: 'refresh',
  });
  await fail(
    () =>
      rpc('system_admin', 'koc_scan_update', {
        p_scan: job.id,
        p_lease: refresh,
        p_data: { status: 'preview', batch_id: uuid() },
      }),
    'workspace_record',
  );
  await rpc('system_admin', 'koc_scan_update', {
    p_scan: job.id,
    p_lease: refresh,
    p_data: {
      status: 'preview',
      batch_id: batchId,
      report: { exclude_from_ai_training: true },
    },
  });
  const done = await rpc('system_admin', 'koc_scan_list', { p_scan: job.id });
  assert.equal(done.batch_id, batchId);
  assert.equal(done.status, 'preview');
  assert.equal(
    (
      await rpc('system_admin', 'koc_scan_claim', {
        p_scan: job.id,
        p_lease: uuid(),
        p_kind: 'refresh',
      })
    ).acquired,
    false,
  );
  const uncertain = await rpc('system_admin', 'koc_scan_create', {
    p_request: uuid(),
    p_data: data,
  });
  await rpc('system_admin', 'koc_scan_claim', {
    p_scan: uncertain.id,
    p_lease: uuid(),
    p_kind: 'start',
  });
  await db.query(
    "update koc_scans set lease_until=now()-interval '1 second' where id=$1",
    [uncertain.id],
  );
  const retry = await rpc('system_admin', 'koc_scan_claim', {
    p_scan: uncertain.id,
    p_lease: uuid(),
    p_kind: 'start',
  });
  assert.equal(retry.acquired, false);
  assert.equal(retry.job.status, 'uncertain');
  for (const patch of [
    { username: 'https://evil.invalid' },
    { max_posts: 501 },
    { max_posts: 20.5 },
    { max_charge_usd: 9 },
    { acknowledge_cost: false },
  ]) {
    await fail(
      () =>
        rpc('system_admin', 'koc_scan_create', {
          p_request: uuid(),
          p_data: { ...data, ...patch },
        }),
      'workspace_invalid',
    );
  }
  await db.exec('set role authenticated');
  try {
    await fail(() => db.exec('select * from koc_scans'), 'permission denied');
  } finally {
    await db.exec('reset role');
  }
  console.log(
    'KOC scan SQL passed: durable leases, at-most-once dispatch, expiry, RBAC, caps, ownership and no direct writes.',
  );
}
