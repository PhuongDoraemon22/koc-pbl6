import assert from 'node:assert/strict';
import { randomUUID as uuid } from 'node:crypto';

export async function collectionChecks(db, rpc, actors) {
  const fail = (fn, text) =>
    assert.rejects(fn, (e) => e.message.includes(text));
  const data = {
    username: 'deep.qa',
    category: 'Kiểm thử',
    max_history_posts: 20,
    comment_posts: 2,
    comments_per_post: 5,
    history_max_charge_usd: 0.5,
    comments_max_charge_usd: 0.5,
    acknowledge_cost: true,
    expected_platform_user_id: null,
  };
  const create = (request = uuid(), payload = data, actor = 'system_admin') =>
    rpc(actor, 'koc_collection_create', {
      p_request: request,
      p_data: payload,
    });
  const service = async (name, args = {}) => {
    await db.exec('set role service_role');
    try {
      return (
        await db.query(
          `select ${name}(${Object.keys(args)
            .map((k, i) => `${k}=>$${i + 1}`)
            .join(',')}) as data`,
          Object.values(args),
        )
      ).rows[0].data;
    } finally {
      await db.exec('reset role');
    }
  };
  const due = () =>
    db.exec(
      "update koc_collections set next_poll_at=now()-interval '1 second'",
    );
  const claim = (lease) => service('koc_collection_claim', { p_lease: lease });
  const step = (job, lease, action, payload) =>
    service('koc_collection_step', {
      p_job: job.id,
      p_lease: lease,
      p_action: action,
      p_data: payload,
    });
  const decide = (
    job,
    action,
    ack = false,
    request = uuid(),
    actor = 'system_admin',
  ) =>
    rpc(actor, 'koc_collection_decide', {
      p_job: job.id,
      p_request: request,
      p_version: job.updated_at,
      p_action: action,
      p_acknowledge: ack,
    });
  for (const actor of ['marketing', 'marketing_manager', 'business_admin']) {
    await fail(() => create(uuid(), data, actor), 'workspace_forbidden');
    await fail(() => rpc(actor, 'koc_collection_list'), 'workspace_forbidden');
  }
  await fail(
    () => rpc('system_admin', 'koc_collection_claim', { p_lease: uuid() }),
    'permission denied',
  );
  const request = uuid(),
    job = await create(request);
  assert.equal(job.status, 'queued');
  assert.equal((await create(request)).id, job.id);
  await fail(
    () => create(request, { ...data, max_history_posts: 25 }),
    'workspace_duplicate',
  );
  await fail(
    () => rpc('other_admin', 'koc_collection_list', { p_job: job.id }),
    'workspace_record',
  );
  const lease = uuid(),
    claimed = await claim(lease);
  assert.equal(claimed.stage, 'history_starting');
  assert.equal(await claim(uuid()), null);
  await fail(
    () => step(job, uuid(), 'started', { run_id: 'HistoryRam123' }),
    'workspace_stale',
  );
  await step(job, lease, 'started', { run_id: 'HistoryRam123' });
  await due();
  const next = uuid();
  assert.equal((await claim(next)).stage, 'history_poll');
  const observed = new Date(Date.now() - 3600000).toISOString();
  const published = new Date(Date.now() - 86400000 * 5).toISOString();
  const old = new Date(Date.now() - 86400000 * 200).toISOString();
  const profile = {
    platform_user_id: '719999999900001',
    handle: 'deep.qa',
    display_name: 'Deep RAM only',
    bio: '<img src=x onerror=alert(1)>',
    profile_url: 'https://www.tiktok.com/@deep.qa',
    follower_count: 10000,
  };
  const post = (key, stamp) => ({
    platform_user_id: profile.platform_user_id,
    post_key: key,
    published_at: stamp,
    source_url: `https://www.tiktok.com/@deep.qa/video/${key}`,
    caption: 'RAM only',
    views: 10000,
    likes: 600,
    comments: 120,
    shares: 40,
    saves: 20,
  });
  const recent = post('729999999900001', published),
    older = post('729999999900002', old);
  const payload = {
    schema_version: 1,
    provider: 'apify/clockworks-tiktok',
    file_name: 'collection-history.json',
    file_sha256: 'c'.repeat(64),
    observed_at: observed,
    category: data.category,
    source_url: '',
    profiles: [profile],
    posts: [recent],
    warnings: [],
    input_rows: 2,
  };
  const evidence = {
    profile,
    history: [recent, older],
    recent_payload: payload,
    history_observed_at: observed,
    history_input_rows: 2,
    comment_urls: [recent.source_url],
    comments: [],
    warnings: [],
  };
  await step(job, next, 'history', evidence);
  await due();
  const commentsLease = uuid();
  assert.equal((await claim(commentsLease)).stage, 'comments_starting');
  await step(job, commentsLease, 'started', { run_id: 'CommentsRam123' });
  await due();
  const readLease = uuid();
  assert.equal((await claim(readLease)).stage, 'comments_poll');
  const comment = {
    comment_key: '739999999900001',
    post_key: recent.post_key,
    text: '<script>public fixture only</script>',
    published_at: new Date(Date.now() - 86400000).toISOString(),
    observed_at: observed,
    likes: 5,
    source_url: recent.source_url,
  };
  await step(job, readLease, 'comments', {
    comments: [comment],
    comment_warnings: [],
    comments_observed_at: observed,
  });
  await due();
  const readyLease = uuid();
  assert.equal((await claim(readyLease)).stage, 'prepare');
  await step(job, readyLease, 'preview', {
    can_commit: true,
    exclude_from_ai_training: true,
    counts: {
      history_posts: 2,
      recent_posts: 1,
      comments: 1,
      comment_posts: 1,
    },
    metrics: [],
  });
  const preview = await rpc('system_admin', 'koc_collection_list', {
    p_job: job.id,
  });
  assert.equal(
    (await db.query('select count(*)::int n from koc_content_history')).rows[0]
      .n,
    0,
  );
  await fail(() => decide(preview, 'commit'), 'workspace_invalid');
  await fail(
    () => decide(preview, 'commit', true, uuid(), 'other_admin'),
    'workspace_record',
  );
  // Failure after the existing import RPC must roll back every published source.
  await db.query(
    "update koc_collections set evidence=jsonb_set(evidence,'{comments,0,post_key}','\"unrelated\"') where id=$1",
    [job.id],
  );
  await fail(() => decide(preview, 'commit', true), 'workspace_invalid');
  assert.equal(
    (
      await db.query(
        'select count(*)::int n from koc_profiles where platform_user_id=$1',
        [profile.platform_user_id],
      )
    ).rows[0].n,
    0,
  );
  assert.equal(
    (await db.query('select count(*)::int n from koc_content_history')).rows[0]
      .n,
    0,
  );
  await db.query(
    "update koc_collections set evidence=jsonb_set(evidence,'{comments,0,post_key}',to_jsonb($2::text)) where id=$1",
    [job.id, recent.post_key],
  );
  const commitRequest = uuid(),
    result = await decide(preview, 'commit', true, commitRequest);
  assert.ok(result.koc_id);
  assert.deepEqual(
    await decide(preview, 'commit', true, commitRequest),
    result,
  );
  await fail(
    () => decide(preview, 'commit', false, commitRequest),
    'workspace_duplicate',
  );
  assert.equal(
    (
      await db.query(
        'select count(*)::int n from koc_content_history where koc_id=$1',
        [result.koc_id],
      )
    ).rows[0].n,
    2,
  );
  assert.equal(
    (
      await db.query(
        'select count(*)::int n from koc_post_observations where koc_id=$1',
        [result.koc_id],
      )
    ).rows[0].n,
    1,
  );
  assert.equal(
    (
      await db.query(
        'select count(*)::int n from koc_comment_observations where koc_id=$1',
        [result.koc_id],
      )
    ).rows[0].n,
    1,
  );
  const summary = await rpc('marketing', 'koc_collection_summary', {
    p_koc: result.koc_id,
  });
  assert.equal(summary.report.counts.history_posts, 2);
  assert.ok(!JSON.stringify(summary).includes('HistoryRam123'));
  assert.ok(!JSON.stringify(summary).includes('created_by'));
  for (const table of [
    'koc_collections',
    'koc_content_history',
    'koc_comment_observations',
  ]) {
    await db.exec('set role authenticated');
    try {
      await fail(() => db.exec(`select * from ${table}`), 'permission denied');
    } finally {
      await db.exec('reset role');
    }
  }
  const cancelled = await create();
  assert.equal(cancelled.pinned_platform_user_id, profile.platform_user_id);
  const cancelRequest = uuid();
  assert.equal(
    (await decide(cancelled, 'cancel', false, cancelRequest)).status,
    'cancelled',
  );
  assert.equal(
    (await decide(cancelled, 'cancel', false, cancelRequest)).status,
    'cancelled',
  );
  await due();
  assert.equal(await claim(uuid()), null);
  const lost = await create();
  await claim(uuid());
  await db.query(
    "update koc_collections set lease_until=now()-interval '1 second' where id=$1",
    [lost.id],
  );
  await claim(uuid());
  assert.equal(
    (await rpc('system_admin', 'koc_collection_list', { p_job: lost.id }))
      .status,
    'uncertain',
  );
  await due();
  assert.equal(await claim(uuid()), null);
  const disabled = await create(uuid(), { ...data, username: 'disabled.qa' });
  await db.exec("select set_config('request.jwt.claim.sub','',false)");
  await db.query('update profiles set is_active=false where id=$1', [
    actors.system_admin,
  ]);
  await claim(uuid());
  assert.equal(
    (
      await db.query('select status from koc_collections where id=$1', [
        disabled.id,
      ])
    ).rows[0].status,
    'cancelled',
  );
  await db.exec("select set_config('request.jwt.claim.sub','',false)");
  await db.query('update profiles set is_active=true where id=$1', [
    actors.system_admin,
  ]);
}
