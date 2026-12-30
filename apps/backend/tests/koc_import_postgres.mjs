// Import permissions and transactions in disposable PostgreSQL; no external writes.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID as uuid } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';

const db = new PGlite({ extensions: { pgcrypto } });
await db.exec(`create role anon; create role authenticated; create role service_role bypassrls;
  create schema auth; create schema storage; create schema extensions;
  create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
  create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
  grant usage on schema auth to authenticated;
  create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
for (const file of [
  '001_init_schema.sql',
  '003_auth_onboarding.sql',
  '004_member_invitations.sql',
  '006_campaign_workflows.sql',
  '007_role_workspaces.sql',
  '008_manual_business_workflows.sql',
  '009_marketing_home.sql',
  '010_campaign_parity.sql',
  '011_scenario_workbench.sql',
  '012_koc_workspace.sql',
  '013_koc_metrics.sql',
  '014_business_completion.sql',
  '015_koc_data_import.sql',
  '015_koc_data_import.sql',
  '016_koc_scans.sql',
  '016_koc_scans.sql',
  '017_koc_discovery.sql',
  '017_koc_discovery.sql',
  '018_koc_collections.sql',
  '018_koc_collections.sql',
]) {
  await db.exec(
    await readFile(
      new URL('../../../database/supabase/' + file, import.meta.url),
      'utf8',
    ),
  );
}
const company = uuid(),
  actors = {};
await db.query(
  "insert into companies(id,name,status) values($1,'Import RAM QA','active')",
  [company],
);
for (const role of [
  'system_admin',
  'marketing',
  'marketing_manager',
  'business_admin',
  'other_admin',
]) {
  const id = uuid();
  actors[role] = id;
  await db.query(
    'insert into auth.users(id,email,email_confirmed_at) values($1,$2,now())',
    [id, role + '@qa.invalid'],
  );
  await db.query(
    'update profiles set role=$2::app_role,company_id=$3 where id=$1',
    [
      id,
      role === 'other_admin' ? 'system_admin' : role,
      role.includes('admin') && role !== 'business_admin' ? null : company,
    ],
  );
}
async function rpc(actor, name, args = {}) {
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [
    actors[actor],
  ]);
  await db.exec('set role authenticated');
  try {
    return (
      await db.query(
        `select ${name}(${Object.keys(args)
          .map((key, i) => key + '=> $' + (i + 1))
          .join(',')}) as data`,
        Object.values(args),
      )
    ).rows[0].data;
  } finally {
    await db.exec('reset role');
  }
}
const reject = async (fn, marker) =>
  assert.rejects(fn, (error) => error.message.includes(marker));
const observed = new Date(Date.now() - 3600 * 1000).toISOString();
const published = new Date(Date.now() - 86400 * 1000).toISOString();
const profile = (id = '710000000000001', handle = 'import.qa') => ({
  platform_user_id: id,
  handle,
  display_name: 'Imported QA only',
  bio: '<img src=x onerror=alert(1)>',
  profile_url: 'https://www.tiktok.com/@' + handle,
  follower_count: 10000,
});
const post = (id = '720000000000001', uid = '710000000000001') => ({
  platform_user_id: uid,
  post_key: id,
  published_at: published,
  source_url: 'https://www.tiktok.com/@import.qa/video/' + id,
  caption: 'Actual test data only in RAM',
  views: 10000,
  likes: 600,
  comments: 120,
  shares: 40,
  saves: null,
});
const payload = (changes = {}) => ({
  schema_version: 1,
  provider: 'apify/clockworks-tiktok',
  file_name: 'qa.json',
  file_sha256: 'a'.repeat(64),
  observed_at: observed,
  category: 'QA ngành',
  source_url: 'https://console.apify.com/actors/runs/qa',
  profiles: [profile()],
  posts: [post()],
  warnings: [],
  input_rows: 1,
  ...changes,
});
const prepare = (data = payload(), actor = 'system_admin', request = uuid()) =>
  rpc(actor, 'koc_import_prepare', { p_request: request, p_data: data });
const decide = (
  batch,
  action = 'commit',
  ack = true,
  request = uuid(),
  actor = 'system_admin',
) =>
  rpc(actor, 'koc_import_decide', {
    p_batch: batch.id,
    p_request: request,
    p_version: batch.updated_at,
    p_action: action,
    p_acknowledge: ack,
  });
const count = async (table) =>
  (await db.query(`select count(*)::int as n from ${table}`)).rows[0].n;
const request = uuid();
const batch = await prepare(payload(), 'system_admin', request);
assert.equal(batch.can_commit, true);
assert.equal(await count('koc_profiles'), 0);
assert.equal(await count('koc_post_observations'), 0);
assert.equal((await prepare(payload(), 'system_admin', request)).id, batch.id);
await reject(
  () => prepare(payload({ category: 'Changed' }), 'system_admin', request),
  'workspace_duplicate',
);
for (const role of ['marketing', 'marketing_manager', 'business_admin']) {
  await reject(() => prepare(payload(), role), 'workspace_forbidden');
  await reject(
    () => rpc(role, 'koc_import_catalog', { p_query: { page: 1 } }),
    'workspace_forbidden',
  );
  await reject(
    () => decide(batch, 'commit', true, uuid(), role),
    'workspace_forbidden',
  );
}
await reject(
  () => rpc('other_admin', 'koc_import_detail', { p_batch: batch.id }),
  'workspace_record',
);
await reject(() => decide(batch, 'commit', false), 'workspace_invalid');
const decision = uuid();
const result = await decide(batch, 'commit', true, decision);
assert.equal(result.profiles_created, 1);
assert.equal(result.observations_inserted, 1);
assert.deepEqual(await decide(batch, 'commit', true, decision), result);
await reject(() => decide(batch, 'commit', true), 'workspace_import_state');
const koc = (await db.query('select * from koc_profiles')).rows[0];
assert.equal(koc.avg_fee_million, null);
assert.equal(koc.engagement_rate, null);
assert.equal(koc.metadata.exclude_from_ai_training, true);
assert.equal(
  (await db.query('select * from koc_post_observations')).rows[0].saves,
  null,
);
assert.equal(
  (await db.query('select * from koc_post_observations')).rows[0]
    .followers_at_post,
  null,
);
const publicProfile = await rpc('marketing', 'koc_profile_workspace', {
  p_koc: koc.id,
});
assert.equal(publicProfile.profile.content_stats.posts.length, 1);
assert.equal(publicProfile.profile.content_stats.posts[0].engagements, null);
assert.equal('import_batches' in publicProfile, false);
assert.equal(
  (await rpc('system_admin', 'koc_import_catalog', { p_query: { page: 1 } }))
    .total,
  1,
);
const duplicate = await prepare();
assert.equal((await decide(duplicate)).observations_skipped, 1);
assert.equal(await count('koc_profile_observations'), 1);
const conflict = await prepare(
  payload({ posts: [{ ...post(), views: 9000 }] }),
);
await reject(() => decide(conflict), 'workspace_import_conflict');
assert.equal(await count('koc_post_observations'), 1);
const newer = new Date(Date.now() - 1800 * 1000).toISOString();
const updated = await prepare(
  payload({
    observed_at: newer,
    profiles: [{ ...profile(), follower_count: 12000 }],
    posts: [{ ...post(), views: 11000, saves: 5 }],
  }),
);
await decide(updated);
assert.equal(
  (await db.query('select follower_count from koc_profiles')).rows[0]
    .follower_count,
  12000,
);
assert.equal(await count('koc_post_observations'), 2);
const historical = await prepare(
  payload({
    observed_at: new Date(Date.now() - 7200 * 1000).toISOString(),
    profiles: [{ ...profile(), follower_count: 8000 }],
  }),
);
await decide(historical);
assert.equal(
  (await db.query('select follower_count from koc_profiles')).rows[0]
    .follower_count,
  12000,
);
const a = await prepare(
  payload({ observed_at: new Date(Date.now() - 900 * 1000).toISOString() }),
);
const b = await prepare(
  payload({ observed_at: new Date(Date.now() - 600 * 1000).toISOString() }),
);
await decide(a);
await reject(() => decide(b), 'workspace_import_stale');
const unknown = await prepare(
  payload({
    profiles: [
      { ...profile('710000000000002', 'unknown.qa'), follower_count: null },
    ],
    posts: [post('720000000000002', '710000000000002')],
  }),
);
await decide(unknown);
const unknownRow = (
  await db.query("select * from koc_profiles where handle='unknown.qa'")
).rows[0];
assert.equal(unknownRow.follower_count, null);
const unknownMetrics = await rpc('marketing', 'koc_metric_inputs', {
  p_koc: unknownRow.id,
});
assert.equal(unknownMetrics.cohort.tier, null);
assert.equal(unknownMetrics.cohort.eligible, false);
assert.equal(unknownMetrics.members.length, 1);
const micro = await rpc('marketing', 'manual_koc_directory', {
  p_query: { tiers: ['micro'] },
});
assert.ok(!micro.items.some((row) => row.id === unknownRow.id));
const beforeRollback = await count('koc_profiles');
const rollback = await prepare(
  payload({
    profiles: [profile(), profile('710000000000003', 'rollback.qa')],
    posts: [
      { ...post(), views: 123 },
      post('720000000000003', '710000000000003'),
    ],
  }),
);
await reject(() => decide(rollback), 'workspace_import_conflict');
assert.equal(await count('koc_profiles'), beforeRollback);
assert.equal(
  (await rpc('system_admin', 'koc_import_detail', { p_batch: rollback.id }))
    .status,
  'pending',
);
const cancelled = await prepare(
  payload({ observed_at: new Date(Date.now() - 300 * 1000).toISOString() }),
);
assert.equal((await decide(cancelled, 'cancel', false)).status, 'cancelled');
const expired = await prepare();
await db.query(
  "update koc_import_batches set expires_at=now()-interval '1 second' where id=$1",
  [expired.id],
);
await reject(() => decide(expired), 'workspace_import_state');
await reject(() => prepare(payload({ fit_score: 99 })), 'workspace_invalid');
await reject(
  () => prepare(payload({ posts: [{ ...post(), views: -1 }] })),
  'workspace_invalid',
);
await reject(
  () => prepare(payload({ source_url: 'https://evil.invalid/' })),
  'workspace_invalid',
);
await reject(
  () =>
    prepare(
      payload({
        profiles: [profile('710000000000009', 'import.qa')],
        posts: [post('720000000000009', '710000000000009')],
      }),
    ),
  'workspace_import_collision',
);
await db.exec('set role authenticated');
try {
  for (const table of [
    'koc_import_batches',
    'koc_profile_observations',
    'koc_posts',
    'koc_post_observations',
  ]) {
    await reject(() => db.exec('select * from ' + table), 'permission denied');
    await reject(() => db.exec('delete from ' + table), 'permission denied');
  }
  await reject(
    () => db.query('select validate_koc_import($1)', [payload()]),
    'permission denied',
  );
} finally {
  await db.exec('reset role');
}
const { scanChecks } = await import('./koc_scan_checks.mjs');
assert.equal(
  (
    await db.query(
      "select count(*)::int as n from koc_profiles where metadata->>'ingestion_provider'='apify/clockworks-tiktok' and metadata->>'source_url' like 'https://console.apify.com/%'",
    )
  ).rows[0].n,
  0,
);
await scanChecks(db, rpc, actors, batch.id);
const { discoveryChecks } = await import('./koc_discovery_checks.mjs');
await discoveryChecks(db, rpc, actors);
const { collectionChecks } = await import('./koc_collection_checks.mjs');
await collectionChecks(db, rpc, actors);
await db.query('update profiles set is_active=false where id=$1', [
  actors.system_admin,
]);
await reject(() => prepare(), 'workspace_forbidden');
assert.equal(await count('ai_predictions'), 0);
assert.equal(await count('ai_datasets'), 0);
await db.close();
console.log(
  'KOC import SQL passed: replay, RBAC, atomic writes, retries, history, conflicts, nullable facts and no AI writes.',
);
