// Personal Studio contract checks in disposable PostgreSQL. No network writes.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID as uuid } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
const db = new PGlite({ extensions: { pgcrypto } });
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;
create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const files = [
  '001_init_schema.sql',
  '003_auth_onboarding.sql',
  '004_member_invitations.sql',
  '006_campaign_workflows.sql',
  '007_role_workspaces.sql',
  '008_manual_business_workflows.sql',
  '009_marketing_home.sql',
];
for (const file of [...files, files.at(-1)])
  await db.exec(
    await readFile(
      new URL(`../../../database/supabase/${file}`, import.meta.url),
      'utf8',
    ),
  );
const company = uuid(),
  foreign = uuid(),
  marketing = uuid(),
  teammate = uuid(),
  manager = uuid(),
  foreignActor = uuid();
await db.query(
  "insert into companies(id,name,status) values($1,'Home QA','active'),($2,'Other','active')",
  [company, foreign],
);
for (const [id, cid, role] of [
  [marketing, company, 'marketing'],
  [teammate, company, 'marketing'],
  [manager, company, 'marketing_manager'],
  [foreignActor, foreign, 'marketing'],
]) {
  await db.query('insert into auth.users(id,email) values($1,$2)', [
    id,
    `${id}@qa.test`,
  ]);
  await db.query(
    'update profiles set company_id=$2,role=$3::app_role where id=$1',
    [id, cid, role],
  );
}
const campaigns = [];
for (let i = 0; i < 16; i++) {
  const id = uuid();
  campaigns.push(id);
  await db.query(
    "insert into campaigns(id,company_id,owner_id,name,objective,status) values($1,$2,$3,$4,'Ephemeral QA','running')",
    [id, company, i < 14 ? marketing : teammate, `Campaign ${i}`],
  );
}
const cid = campaigns[0],
  assigned = campaigns[14];
await db.query(
  "insert into campaign_tasks(company_id,campaign_id,title,assigned_to,due_date) values($1,$2,'Assigned to me',$3,current_date),($1,$4,'Someone else',$5,current_date)",
  [company, assigned, marketing, cid, teammate],
);
await db.query(
  "insert into campaign_milestones(company_id,campaign_id,title,due_date,completed_at) values($1,$2,'Upcoming',current_date+1,null),($1,$2,'Done',current_date,now())",
  [company, cid],
);
await db.query(
  "insert into budget_requests(company_id,campaign_id,request_type,amount_million,reason,status,requested_by) values($1,$2,'add_budget',5,'QA','approved',$3)",
  [company, cid, marketing],
);
await db.query(
  "insert into content_items(company_id,campaign_id,title,platform,status) values($1,$2,'Needs revision','TikTok','needs_revision')",
  [company, cid],
);
const packet = uuid();
await db.query(
  "insert into approval_packets(id,company_id,campaign_id,snapshot,submitted_by) values($1,$2,$3,'{}',$4)",
  [packet, company, cid, marketing],
);
await db.query(
  "insert into sla_records(company_id,packet_id,started_at,due_at) values($1,$2,now()-interval '4 days',now()-interval '2 days')",
  [company, packet],
);
await db.query(
  "insert into approval_conditions(company_id,campaign_id,content,assigned_to,due_date) values($1,$2,'My assigned condition',$3,current_date-1)",
  [company, assigned, marketing],
);
const risk = uuid();
await db.query(
  "insert into brand_safety_flags(id,company_id,campaign_id,title,description) values($1,$2,$3,'Assigned risk','Ephemeral QA')",
  [risk, company, assigned],
);
await db.query(
  'insert into risk_assignments(company_id,risk_id,assigned_to,due_date) values($1,$2,$3,current_date-1)',
  [company, risk, marketing],
);
// Overlapping snapshots are replacements, not additive events. Latest period wins.
await db.query(
  "insert into campaign_actual_results(company_id,campaign_id,views,engagements,revenue_million,cost_million,source,measured_from,measured_to,created_at) values($1,$2,9000,900,100,10,'Old',current_date-10,current_date-2,now()-interval '1 day'),($1,$2,100,20,3,1,'Source',current_date-10,current_date-1,now()),($1,$3,50000,900,100,10,'Other owner',current_date-10,current_date-1,now()),($1,$4,25,5,null,null,'No cost',current_date-10,current_date-1,now()),($1,$5,999,999,9,9,'',current_date-10,current_date-1,now()),($1,$6,9999,9999,9,9,'Future',current_date,current_date+1,now())",
  [company, cid, campaigns[15], campaigns[1], campaigns[2], campaigns[3]],
);
await db.query(
  "insert into notifications(company_id,user_id,title) values($1,$2,'Personal'),($1,$3,'Other user')",
  [company, marketing, teammate],
);
await db.query(
  "insert into notifications(company_id,role,title) values($1,'marketing','Role announcement')",
  [company],
);
await db.query(
  "insert into notifications(company_id,role,title) select $1,'marketing','Unread '||n from generate_series(1,40) n",
  [company],
);
await db.query(
  "insert into notification_receipts(user_id,notification_id,kind) select $1,id,'notification' from notifications where company_id=$2 and title='Personal'",
  [marketing, company],
);
await db.query(
  "insert into audit_logs(company_id,actor_id,entity_table,action) values($1,$2,'campaigns','note_add'),($1,$3,'campaigns','secret_other_actor')",
  [company, marketing, teammate],
);
const home = async (actor = marketing) => {
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [
    actor,
  ]);
  await db.exec('set role authenticated');
  try {
    return (await db.query('select marketing_home() as data')).rows[0].data;
  } finally {
    await db.exec('reset role');
  }
};
const d = await home();
assert.equal(d.counts.campaigns, 14);
assert.equal(d.counts.running, 14);
assert.equal(d.recent_campaigns.length, 3);
assert.equal(d.metrics.measured_campaigns, 2);
assert.equal(d.metrics.views, 125);
assert.equal(d.metrics.er, 20);
assert.equal(d.metrics.roas, 3);
assert.equal(d.metrics.cpm, 10000000);
assert.equal(d.metrics.roas_campaigns, 1);
assert.equal(d.queue_counts.all, 6);
assert.deepEqual([...new Set(d.queue.map((x) => x.kind))].sort(), [
  'approval',
  'budget',
  'condition',
  'content',
  'risk',
  'task',
]);
assert.equal(
  d.queue.some((x) => x.title === 'Someone else'),
  false,
);
assert.equal(
  d.agenda.some((x) => x.title === 'Upcoming'),
  true,
);
assert.equal(d.quests.find((q) => q.key === 'milestones').done, 1);
assert.equal(d.quests.find((q) => q.key === 'results').done, 2);
assert.equal(d.xp, 285);
assert.equal(d.unread_count, 41);
assert.equal(d.activity.length, 1);
assert.equal(d.activity[0].action, 'note_add');
assert.equal((await home(foreignActor)).counts.campaigns, 0);
assert.equal((await home(foreignActor)).metrics.views, null);
await db.query("select set_config('request.jwt.claim.sub','',false)");
const zeroCampaign = uuid();
await db.query(
  "insert into campaigns(id,company_id,owner_id,name,objective,status) values($1,$2,$3,'Zero measured','Ephemeral QA','running')",
  [zeroCampaign, foreign, foreignActor],
);
await db.query(
  "insert into campaign_actual_results(company_id,campaign_id,views,engagements,source,measured_from,measured_to) values($1,$2,0,0,'Known zero',current_date-1,current_date-1)",
  [foreign, zeroCampaign],
);
const zero = await home(foreignActor);
assert.equal(zero.metrics.views, 0);
assert.equal(zero.metrics.er, null);
assert.equal(zero.metrics.roas, null);
assert.equal(zero.metrics.cpm, null);
await assert.rejects(() => home(manager), /workspace_forbidden/);
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query('update profiles set is_active=false where id=$1', [marketing]);
await assert.rejects(() => home(), /workspace_forbidden/);
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query('update profiles set is_active=true where id=$1', [marketing]);
await db.query("update companies set status='suspended' where id=$1", [
  company,
]);
await assert.rejects(() => home(), /workspace_forbidden/);
await db.exec('set role anon');
await assert.rejects(
  () => db.query('select marketing_home()'),
  /permission denied/,
);
await db.exec('reset role');
await db.close();
console.log(
  JSON.stringify({
    ok: true,
    message:
      'Marketing home, exact scope and sourced metrics verified in disposable PostgreSQL',
  }),
);
