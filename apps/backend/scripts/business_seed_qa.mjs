// Runs only in ephemeral PostgreSQL. Fixtures below never reach Supabase or AI datasets.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';

const db = new PGlite({ extensions: { pgcrypto } });
let checks = 0;
const check = (condition, message) => {
  assert.ok(condition, message);
  checks++;
};
const value = async (sql, params = []) => (await db.query(sql, params)).rows[0].value;
const seed = await readFile(
  new URL('../../../database/supabase/005_seed_business_demo.sql', import.meta.url),
  'utf8',
);
const digest = async (table) =>
  value(
    `select md5(coalesce(jsonb_agg(to_jsonb(t) order by t.id)::text,'[]')) as value from public.${table} t`,
  );
const rejectedSeed = async (sql, message) => {
  await assert.rejects(() => db.exec(sql), new RegExp(message));
  await db.exec('rollback');
  checks++;
};
try {
  await db.exec(`
    create role anon; create role authenticated; create role service_role bypassrls;
    create schema auth; create schema storage; create schema extensions;
    create table auth.users(id uuid primary key, email text, raw_user_meta_data jsonb default '{}', email_confirmed_at timestamptz);
    create function auth.uid() returns uuid language sql stable as
      $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
    grant usage on schema auth to authenticated, service_role;
    create table storage.buckets(id text primary key, name text, public boolean, file_size_limit bigint, allowed_mime_types text[]);
  `);
  for (const name of ['001_init_schema.sql', '003_auth_onboarding.sql']) {
    await db.exec(
      await readFile(new URL(`../../../database/supabase/${name}`, import.meta.url), 'utf8'),
    );
  }
  await rejectedSeed(seed, '004_member_invitations');
  await db.exec(
    await readFile(
      new URL('../../../database/supabase/004_member_invitations.sql', import.meta.url),
      'utf8',
    ),
  );
  await rejectedSeed(seed, 'create_demo_accounts');
  check(
    (await value('select count(*) as value from campaigns')) === 0,
    'Failed preflight must not leave rows',
  );
  const company = randomUUID(),
    other = randomUUID(),
    batch = randomUUID();
  const demoMetadata = {
    is_demo: true,
    demo_batch_id: batch,
    purpose: 'ui_and_business_flow_testing_not_ai_training',
  };
  await db.query(
    "insert into companies(id,name,status,metadata) values ($1,'Demo QA','active',$2),($3,'Unrelated company','active','{}')",
    [company, demoMetadata, other],
  );
  const profiles = [];
  for (const role of ['marketing', 'marketing_manager', 'business_admin', 'system_admin']) {
    const id = randomUUID();
    profiles.push({ id, role });
    await db.query('insert into auth.users(id,email,email_confirmed_at) values ($1,$2,now())', [
      id,
      `${role}@example.org`,
    ]);
    await db.query('update profiles set role=$2::app_role,company_id=$3,metadata=$4 where id=$1', [
      id,
      role,
      role === 'system_admin' ? null : company,
      demoMetadata,
    ]);
  }
  const otherCampaign = randomUUID();
  await db.query(
    "insert into campaigns(id,company_id,name,objective) values ($1,$2,'Do not touch','Unrelated campaign')",
    [otherCampaign, other],
  );
  // Existing source/model fixtures are deliberately recognizable and must remain byte-for-byte unchanged.
  const kocs = [randomUUID(), randomUUID(), randomUUID()];
  for (const id of kocs) {
    await db.query(
      "insert into koc_profiles(id,display_name,metadata) values ($1,'Isolated QA source fixture, not a genuine KOC',$2)",
      [id, { isolated_qa_fixture: true }],
    );
  }
  await db.exec(
    "insert into ai_model_versions(name,task,version,metrics) values ('isolated_qa','qa','0','{\"sentinel\":true}')",
  );
  const protectedTables = [
    'companies',
    'profiles',
    'koc_profiles',
    'industry_memory',
    'campaign_actual_results',
    'koc_performance_results',
    'ai_model_versions',
    'ai_datasets',
    'ai_training_runs',
    'ai_predictions',
    'prediction_deviations',
    'company_legal_documents',
    'system_announcements',
  ];
  const protectedBefore = Object.fromEntries(
    await Promise.all(protectedTables.map(async (name) => [name, await digest(name)])),
  );
  const otherBefore = await value('select to_jsonb(t) as value from campaigns t where id=$1', [
    otherCampaign,
  ]);
  await db.exec(seed);
  const expected = {
    brands: 3,
    campaigns: 14,
    campaign_milestones: 42,
    campaign_scenarios: 28,
    content_items: 28,
    content_compliance_checks: 28,
    approval_packets: 9,
    approval_decisions: 11,
    approval_questions: 9,
    approval_conditions: 9,
    sla_records: 9,
    delegations: 2,
    budget_requests: 5,
    brand_safety_flags: 5,
    risk_assignments: 4,
    alert_dismissals: 1,
    invitations: 5,
    notifications: 12,
    company_registration_applications: 1,
    audit_logs: 1,
    campaign_kocs: 0,
    company_koc_relationships: 0,
    negotiation_offers: 0,
    koc_contracts: 0,
    payments: 0,
    approval_koc_decisions: 0,
  };
  for (const [table, count] of Object.entries(expected)) {
    const actual =
      table === 'company_registration_applications'
        ? await value(
            'select count(*) as value from company_registration_applications where created_company_id=$1',
            [company],
          )
        : await value(`select count(*) as value from ${table} where company_id=$1`, [company]);
    check(actual === count, `${table}: expected ${count}, got ${actual}`);
  }
  check(
    (await value('select count(distinct status) as value from campaigns where company_id=$1', [
      company,
    ])) === 14,
  );
  check(
    (await value(
      'select count(*) as value from campaigns where company_id=$1 and actual_revenue_million is not null',
      [company],
    )) === 0,
  );
  check(
    (await value(
      'select count(*) as value from campaign_scenarios where confidence_score is not null or predicted_views_min is not null',
    )) === 0,
  );
  check(
    (await value(
      "select count(*) as value from invitations where expires_at-created_at <> interval '7 days'",
    )) === 0,
  );
  check(
    (await value(
      'select count(*) as value from approval_packets where resolved_at < submitted_at',
    )) === 0,
  );
  check(
    (await value(
      "select count(*) as value from campaigns where company_id=$1 and (metadata->>'exclude_from_ai_training')::boolean",
      [company],
    )) === 14,
  );
  const statuses =
    await db.query(`select case when accepted_at is not null then 'accepted' when revoked_at is not null then 'revoked'
    when expires_at<=now() then 'expired' else 'pending' end as status,count(*) as n from invitations group by 1`);
  check(statuses.rows.find((row) => row.status === 'pending').n === 2);
  check(statuses.rows.length === 4);
  for (const name of protectedTables)
    check((await digest(name)) === protectedBefore[name], `${name} was mutated`);
  check(
    JSON.stringify(
      await value('select to_jsonb(t) as value from campaigns t where id=$1', [otherCampaign]),
    ) === JSON.stringify(otherBefore),
  );
  // Verify a human edit, a code rotation and an intentionally deleted child survive a rerun.
  await db.query(
    "update campaigns set name='User edited demo campaign' where id=pg_temp.pbl6_demo_id($1,'campaign:1')",
    [company],
  );
  const owner = profiles.find((row) => row.role === 'business_admin').id;
  const invite = await value("select pg_temp.pbl6_demo_id($1,'invitation:1') as value", [company]);
  await db.query("select manage_company_invitation($1,'resend',$2,null,null,null,'manual')", [
    owner,
    invite,
  ]);
  await db.query(
    "delete from campaign_milestones where id=pg_temp.pbl6_demo_id($1,'milestone:1:1')",
    [company],
  );
  const tables = (
    await db.query("select tablename from pg_tables where schemaname='public' order by tablename")
  ).rows.map((row) => row.tablename);
  const beforeRerun = Object.fromEntries(
    await Promise.all(tables.map(async (name) => [name, await digest(name)])),
  );
  await db.exec(seed);
  for (const name of tables)
    check((await digest(name)) === beforeRerun[name], `Rerun changed ${name}`);
  await rejectedSeed(
    seed.replace('v_company uuid := null;', `v_company uuid := '${other}'::uuid;`),
    'khong phai demo',
  );
  await rejectedSeed(
    seed.replace(
      "v_real_koc_ids uuid[] := '{}'::uuid[];",
      `v_real_koc_ids uuid[] := array['${randomUUID()}'::uuid];`,
    ),
    'UUID KOC',
  );
  await rejectedSeed(
    seed.replace(
      "v_real_koc_ids uuid[] := '{}'::uuid[];",
      `v_real_koc_ids uuid[] := array['${kocs[0]}'::uuid,'${kocs[0]}'::uuid];`,
    ),
    'UUID KOC',
  );
  const optional = seed.replace(
    "v_real_koc_ids uuid[] := '{}'::uuid[];",
    `v_real_koc_ids uuid[] := array[${kocs.map((id) => `'${id}'::uuid`).join(',')}];`,
  );
  await db.exec(optional);
  for (const [table, count] of Object.entries({
    campaign_kocs: 3,
    company_koc_relationships: 3,
    negotiation_offers: 6,
    koc_contracts: 3,
    payments: 3,
    approval_koc_decisions: 3,
    content_items: 31,
  })) {
    check(
      (await value(`select count(*) as value from ${table} where company_id=$1`, [company])) ===
        count,
      `Optional ${table}`,
    );
  }
  for (const name of protectedTables)
    check((await digest(name)) === protectedBefore[name], `Optional seed mutated ${name}`);
  check(
    (await value('select count(*) as value from campaign_kocs where fit_score is not null')) === 0,
  );
  check((await value('select count(*) as value from payments where paid_at is not null')) === 0);
  const beforeOptionalRerun = Object.fromEntries(
    await Promise.all(tables.map(async (name) => [name, await digest(name)])),
  );
  await db.exec(optional);
  for (const name of tables)
    check((await digest(name)) === beforeOptionalRerun[name], `Optional rerun changed ${name}`);
  console.log(
    `Business seed QA passed: ${checks} checks. Full SQL migrations, all seeded tables, reruns, tenant guard, optional existing-KOC references and untouched AI/source data. Ephemeral DB only.`,
  );
} finally {
  await db.close();
}
