// Disposable PostgreSQL only. Synthetic KOCs here never leave this in-memory DB.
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
  '010_campaign_parity.sql',
  '011_scenario_workbench.sql',
  '012_koc_workspace.sql',
  '013_koc_metrics.sql',
  '014_business_completion.sql',
];
for (const file of files)
  await db.exec(
    await readFile(
      new URL(`../../../database/supabase/${file}`, import.meta.url),
      'utf8',
    ),
  );
// New migrations are replayable without changing existing rows or ACLs.
for (const file of files.slice(4))
  await db.exec(
    await readFile(
      new URL(`../../../database/supabase/${file}`, import.meta.url),
      'utf8',
    ),
  );
const company = uuid(),
  other = uuid(),
  campaign = uuid(),
  foreignCampaign = uuid(),
  koc = uuid();
await db.query(
  "insert into companies(id,name,status) values($1,'Ephemeral A','active'),($2,'Ephemeral B','active')",
  [company, other],
);
const actors = {};
for (const role of [
  'marketing',
  'marketing_manager',
  'business_admin',
  'system_admin',
  'foreign',
]) {
  const id = uuid();
  actors[role] = id;
  await db.query('insert into auth.users(id,email) values($1,$2)', [
    id,
    `${role}@fixture.test`,
  ]);
  await db.query(
    'update profiles set role=$2::app_role,company_id=$3,full_name=$4 where id=$1',
    [
      id,
      role === 'foreign' ? 'marketing' : role,
      role === 'system_admin' ? null : role === 'foreign' ? other : company,
      role,
    ],
  );
}
await db.query(
  "insert into campaigns(id,company_id,owner_id,name,objective,total_budget_million,reserve_budget_million,status) values($1,$2,$3,'Manual fixture','Testing only',50,5,'planning'),($4,$5,$6,'Foreign fixture','Isolation',20,2,'planning')",
  [campaign, company, actors.marketing, foreignCampaign, other, actors.foreign],
);
await db.query(
  'insert into koc_profiles(id,display_name,metadata) values($1,\'Ephemeral KOC\', \'{"test_only":true,"exclude_from_ai_training":true}\')',
  [koc],
);
let checks = 0;
async function rpc(actor, name, args = {}) {
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [
    actors[actor],
  ]);
  await db.exec('set role authenticated');
  try {
    return (
      await db.query(
        `select ${name}(${Object.keys(args)
          .map((key, i) => `${key}=>$${i + 1}`)
          .join(',')}) as data`,
        Object.values(args),
      )
    ).rows[0].data;
  } finally {
    await db.exec('reset role');
  }
}
const workspace = (actor) => rpc(actor, 'role_workspace');
const flow = (actor = 'marketing', cid = campaign) =>
  rpc(actor, 'manual_workspace', { p_campaign: cid });
async function op(actor, action, payload, overrides = {}) {
  const d = await workspace(actor);
  return rpc(actor, 'workspace_command', {
    p_action: action,
    p_request: uuid(),
    p_version: d.version,
    p_data: payload,
    ...overrides,
  });
}
async function cmd(actor, action, payload, overrides = {}) {
  const d = await flow(actor);
  return rpc(actor, 'campaign_command', {
    p_campaign: campaign,
    p_action: action,
    p_request: uuid(),
    p_version: d.campaign.updated_at,
    p_data: payload,
    ...overrides,
  });
}
async function rejects(fn, marker) {
  await assert.rejects(fn, (error) => {
    assert.match(error.message, new RegExp(marker));
    return true;
  });
  checks++;
}
await rejects(
  () => op('marketing', 'company_save', { name: 'No' }),
  'workspace_forbidden',
);
await op('business_admin', 'company_save', {
  name: 'Updated company',
  industry: 'Creative',
  email: 'contact@fixture.test',
  phone: '0123456789',
  address: 'Office',
});
assert.equal(
  (await workspace('business_admin')).company.name,
  'Updated company',
);
checks++;
await op('business_admin', 'brand_save', {
  id: null,
  name: 'Vietnamese brand',
  industry: 'Creative',
  tone: 'Friendly',
  primary_color: '#C9C3F2',
  secondary_color: '#B5D8C5',
  avoid_keywords: ['bad claim'],
  disclosure: '#QuangCao',
});
const brand = (await workspace('business_admin')).brands[0];
await db.query('update campaigns set brand_id=$1 where id=$2', [
  brand.id,
  campaign,
]);
await rejects(
  () => op('business_admin', 'brand_delete', { id: brand.id }),
  'workspace_in_use',
);
await rejects(
  () =>
    op('business_admin', 'member_update', {
      id: actors.system_admin,
      role: 'marketing',
      is_active: false,
    }),
  'workspace_record',
);
await rejects(
  () =>
    op('business_admin', 'member_update', {
      id: actors.business_admin,
      role: 'marketing',
      is_active: false,
    }),
  'workspace_forbidden',
);
await op('business_admin', 'member_update', {
  id: actors.marketing,
  role: 'marketing',
  is_active: false,
});
await rejects(() => workspace('marketing'), 'workspace_forbidden');
await op('business_admin', 'member_update', {
  id: actors.marketing,
  role: 'marketing',
  is_active: true,
});
const old = await workspace('business_admin'),
  request = uuid(),
  data = {
    id: null,
    name: 'Retry brand',
    industry: '',
    tone: '',
    primary_color: '#C9C3F2',
    secondary_color: '#B5D8C5',
    avoid_keywords: [],
    disclosure: '#QuangCao',
  };
const first = await op('business_admin', 'brand_save', data, {
  p_request: request,
  p_version: old.version,
});
assert.deepEqual(
  await op('business_admin', 'brand_save', data, {
    p_request: request,
    p_version: old.version,
  }),
  first,
);
checks++;
await rejects(
  () =>
    op(
      'business_admin',
      'brand_save',
      { ...data, name: 'Other' },
      { p_version: old.version },
    ),
  'workspace_stale',
);
await rejects(
  () =>
    op(
      'business_admin',
      'brand_save',
      { ...data, name: 'Other' },
      { p_request: request },
    ),
  'workspace_duplicate',
);
await op('system_admin', 'broadcast_save', {
  title: 'Maintenance notice',
  body: 'Test-only notice',
  active_from: '2020-01-01T00:00:00Z',
  active_until: null,
});
const broadcast = (await workspace('marketing')).announcements[0];
await op('marketing', 'notification_read', {
  id: broadcast.id,
  kind: 'announcement',
});
assert.equal((await workspace('marketing')).announcements[0].is_read, true);
assert.equal(
  (await workspace('marketing_manager')).announcements[0].is_read,
  false,
);
checks++;
await op('marketing', 'search_save', {
  name: 'My filters',
  filters: { platform: 'TikTok' },
});
assert.equal((await workspace('foreign')).searches.length, 0);
checks++;
await op('marketing', 'preference_save', {
  koc_id: koc,
  watching: true,
  hidden: false,
  notes: 'Private fixture note',
});
assert.equal((await workspace('marketing')).preferences.length, 1);
checks++;
await rejects(() => flow('foreign'), 'campaign_not_found');
await rejects(() => flow('system_admin'), 'campaign_forbidden');
await rejects(
  () =>
    cmd('marketing_manager', 'shortlist_save', {
      koc_id: koc,
      group_type: 'main',
      notes: '',
    }),
  'campaign_forbidden',
);
await cmd('marketing', 'shortlist_save', {
  koc_id: koc,
  group_type: 'main',
  notes: '',
});
const link = (await flow()).kocs[0].id;
await cmd('marketing', 'relationship_save', {
  koc_id: koc,
  stage: 'contacted',
  notes: 'Manual contact',
  last_contact_at: null,
  next_contact_at: null,
});
await cmd('marketing', 'offer_add', {
  campaign_koc_id: link,
  from_party: 'koc',
  amount_million: 20,
  deliverables: 'One video',
  deadline: null,
  note: 'Quoted manually',
});
await cmd('marketing', 'fee_finalize', {
  campaign_koc_id: link,
  amount_million: 20,
});
await cmd('marketing', 'contract_save', {
  campaign_koc_id: link,
  deliverables: 'One video',
  usage_channels: ['social'],
  usage_months: 3,
  exclusive_industry: false,
  file_url: 'https://files.fixture.test/signed.pdf',
});
let contract = (await flow()).contracts[0].id;
await rejects(
  () => cmd('marketing', 'contract_stage', { id: contract, status: 'signed' }),
  'campaign_state',
);
await cmd('marketing', 'contract_stage', { id: contract, status: 'sent' });
await cmd('marketing', 'contract_stage', { id: contract, status: 'signed' });
await cmd('marketing', 'payment_save', {
  campaign_koc_id: link,
  label: 'Advance',
  amount_million: 10,
  due_date: '2026-10-19',
  is_final: false,
});
const payment = (await flow()).payments[0].id;
await rejects(
  () =>
    cmd('marketing', 'shortlist_save', {
      koc_id: koc,
      group_type: 'backup',
      notes: 'Cannot hide an existing signed commitment',
    }),
  'campaign_state',
);
await rejects(
  () =>
    cmd('marketing', 'fee_finalize', {
      campaign_koc_id: link,
      amount_million: 1,
    }),
  'campaign_state',
);
await op('business_admin', 'member_update', {
  id: actors.marketing,
  role: 'marketing_manager',
  is_active: true,
});
await rejects(
  () =>
    cmd('marketing', 'payment_decide', {
      id: payment,
      decision: 'approve',
      reason: 'Same campaign owner after promotion',
    }),
  'campaign_forbidden',
);
await op('business_admin', 'member_update', {
  id: actors.marketing,
  role: 'marketing',
  is_active: true,
});
await rejects(
  () =>
    cmd('marketing', 'payment_decide', {
      id: payment,
      decision: 'approve',
      reason: '',
    }),
  'campaign_forbidden',
);
await rejects(
  () => cmd('marketing', 'payment_paid', { id: payment }),
  'campaign_state',
);
await cmd('marketing', 'payment_submit', { id: payment });
await cmd('marketing_manager', 'payment_decide', {
  id: payment,
  decision: 'approve',
  reason: 'Verified',
});
await cmd('marketing', 'payment_paid', { id: payment });
await rejects(
  () => cmd('marketing', 'payment_paid', { id: payment }),
  'campaign_state',
);
await rejects(
  () =>
    cmd('marketing', 'payment_save', {
      campaign_koc_id: link,
      label: 'Too much',
      amount_million: 11,
      due_date: '2026-10-19',
      is_final: false,
    }),
  'campaign_over_budget',
);
await cmd('marketing', 'content_save', {
  id: null,
  campaign_koc_id: link,
  title: 'Manual video',
  platform: 'TikTok',
  brief: 'Approved brief',
  caption: '#QuangCao A real caption',
  file_url: '',
  publish_date: '2026-10-19',
  publish_time: '19:00',
});
const content = (await flow()).content[0].id;
await cmd('marketing', 'brief_sent', { id: content });
await rejects(
  () =>
    cmd('marketing', 'compliance_review', {
      id: content,
      decision: 'passed',
      reason: '',
    }),
  'campaign_forbidden',
);
await cmd('marketing', 'content_stage', {
  id: content,
  status: 'submitted',
  published_url: '',
  reason: '',
});
await cmd('marketing', 'compliance_check', {
  id: content,
  disclosure: true,
  rights: false,
  claims: true,
});
await rejects(
  () =>
    cmd('marketing_manager', 'compliance_review', {
      id: content,
      decision: 'passed',
      reason: '',
    }),
  'campaign_not_ready',
);
await cmd('marketing', 'compliance_check', {
  id: content,
  disclosure: true,
  rights: true,
  claims: true,
});
await cmd('marketing_manager', 'compliance_review', {
  id: content,
  decision: 'passed',
  reason: '',
});
assert.equal((await flow()).content[0].status, 'approved');
checks++;
await rejects(
  () =>
    cmd('marketing', 'content_stage', {
      id: content,
      status: 'published',
      published_url: 'https://fixture.test/post',
      reason: '',
    }),
  'campaign_state',
);
// Isolate the manual publication rule; 006 readiness transitions have their own suite.
await db.query("update campaigns set status='running' where id=$1", [campaign]);
await cmd('marketing', 'content_stage', {
  id: content,
  status: 'published',
  published_url: 'https://fixture.test/post',
  reason: '',
});
await cmd('marketing', 'actual_save', {
  views: 10,
  engagements: 3,
  clicks: 1,
  revenue_million: 1,
  cost_million: 0.5,
  source: 'Ephemeral measurement fixture',
  measured_from: '2020-01-01',
  measured_to: '2020-01-02',
});
await cmd('marketing', 'performance_add', {
  campaign_koc_id: link,
  views: 10,
  engagements: 3,
  clicks: 1,
  revenue_million: 1,
  source: 'Ephemeral measurement fixture',
  measured_from: '2020-01-01',
  measured_to: '2020-01-02',
  note: '',
});
await cmd('marketing', 'review_add', {
  campaign_koc_id: link,
  content_score: 4,
  timeliness_score: 5,
  communication_score: 4,
  decision: 'repeat',
  note: 'Manual review fixture',
});
assert.equal((await flow()).reviews.length, 1);
checks++;
await rejects(
  () =>
    cmd('marketing', 'actual_save', {
      views: 10,
      engagements: 3,
      clicks: 1,
      revenue_million: 1,
      cost_million: 0.5,
      source: '',
      measured_from: '2020-01-01',
      measured_to: '2020-01-02',
    }),
  'campaign_invalid',
);
await rejects(
  () =>
    cmd('marketing', 'actual_save', {
      views: 10,
      engagements: 3,
      clicks: 1,
      revenue_million: 1,
      cost_million: 0.5,
      source: 'Future',
      measured_from: '2099-01-01',
      measured_to: '2099-01-02',
    }),
  'campaign_invalid',
);
await op('business_admin', 'budget_limit_save', {
  id: null,
  name: 'Creative team',
  limit_million: 30,
});
assert.equal(
  (await workspace('business_admin')).budget_limits[0].limit_million,
  30,
);
checks++;
await rejects(
  () =>
    op('marketing', 'budget_limit_save', {
      id: null,
      name: 'Invalid',
      limit_million: 10,
    }),
  'workspace_forbidden',
);
let directory = await rpc('marketing', 'manual_koc_directory', {
  p_query: { page: 1, mode: 'followed' },
});
assert.equal(directory.total, 1);
checks++;
await op('marketing', 'preference_save', {
  koc_id: koc,
  watching: true,
  hidden: true,
  notes: 'Hidden fixture',
});
directory = await rpc('marketing', 'manual_koc_directory', {
  p_query: { page: 99, mode: 'discover' },
});
assert.equal(directory.total, 0);
assert.equal(directory.page, 1);
checks++;
assert.equal(
  (
    await rpc('marketing', 'manual_koc_directory', {
      p_query: { page: 1, mode: 'hidden' },
    })
  ).total,
  1,
);
checks++;
const week = await rpc('marketing_manager', 'weekly_report', {
  p_from: '2020-01-01',
});
assert.equal(week.actuals.length, 0); // The two-day snapshot must not be reported as an entire week.
checks++;
const rid = uuid();
await db.query(
  "insert into brand_safety_flags(id,company_id,campaign_id,level,title,description,evidence) values($1,$2,$3,'high','Manual fixture risk','Process-only fixture','{\"source\":\"test_only\"}')",
  [rid, company, campaign],
);
await cmd('marketing_manager', 'risk_assign', {
  id: rid,
  assigned_to: actors.marketing,
  due_date: '2026-10-22',
});
await cmd('marketing', 'risk_report', {
  id: rid,
  text: 'Resolved with documentation',
});
await cmd('marketing_manager', 'risk_resolve', {
  id: rid,
  decision: 'closed',
  reason: 'Verified evidence',
});
assert.equal((await flow()).risks[0].status, 'closed');
checks++;
await cmd('marketing_manager', 'risk_reopen', {
  id: rid,
  reason: 'Review again with new evidence',
});
assert.equal((await flow()).risks[0].status, 'open');
checks++;
await db.query("update campaigns set status='planning' where id=$1", [
  campaign,
]);
await cmd('marketing', 'packet_submit', {});
const packet = (await flow()).approvals[0].id;
await cmd('marketing_manager', 'koc_decide', {
  id: packet,
  campaign_koc_id: link,
  decision: 'replace',
  reason: 'Needs a different brief fit',
});
await rejects(
  () =>
    cmd('marketing_manager', 'packet_decide', {
      id: packet,
      decision: 'approve',
      reason: 'Cannot ignore replacement',
    }),
  'campaign_not_ready',
);
await cmd('marketing_manager', 'packet_partial', {
  id: packet,
  reason: 'Keep the recorded decisions and replace this KOC',
});
assert.equal((await flow()).campaign.status, 'revision_required');
checks++;
await rejects(
  () =>
    rpc('marketing', 'record_company_document', {
      p_actor: actors.business_admin,
      p_path: company + '/legal/fixture.pdf',
      p_type: 'dkkd',
      p_name: 'fixture.pdf',
    }),
  'permission denied',
);
await db.query("select set_config('request.jwt.claim.sub','',false)");
const legal = (
  await db.query('select record_company_document($1,$2,$3,$4) as id', [
    actors.business_admin,
    company + '/legal/fixture.pdf',
    'dkkd',
    'fixture.pdf',
  ])
).rows[0].id;
await op('system_admin', 'legal_review', {
  id: legal,
  status: 'valid',
  reason: 'Verified fixture document',
});
assert.equal((await workspace('business_admin')).legal[0].status, 'valid');
checks++;
assert.equal((await workspace('foreign')).legal.length, 0);
checks++;
await rejects(
  () =>
    rpc('marketing', 'campaign_command_base', {
      p_campaign: campaign,
      p_action: 'note_add',
      p_request: uuid(),
      p_version: new Date().toISOString(),
      p_data: { text: 'Bypass attempt' },
    }),
  'permission denied',
);
await db.exec(
  'grant select,update,delete on brands,campaign_kocs to authenticated',
);
await db.query("select set_config('request.jwt.claim.sub',$1,false)", [
  actors.marketing,
]);
await db.exec('set role authenticated');
try {
  await rejects(
    () =>
      db.query('update brands set name=$1 where id=$2', ['Forged', brand.id]),
    'workspace_forbidden',
  );
  await rejects(
    () => db.query('delete from campaign_kocs where id=$1', [link]),
    'campaign_forbidden',
  );
} finally {
  await db.exec('reset role');
}
await op('system_admin', 'policies_save', {
  require_rejection_reason: false,
  require_disclosure: true,
  allow_exports: true,
});
await cmd('marketing', 'budget_request', {
  request_type: 'add_budget',
  amount_million: 1,
  reason: 'Manual testing request',
});
const budget = (await flow()).budgets[0].id,
  rejectionRequest = uuid(),
  rejection = { id: budget, decision: 'reject', reason: '' };
const rejected = await cmd('marketing_manager', 'budget_decide', rejection, {
  p_request: rejectionRequest,
});
assert.equal((await flow()).budgets[0].status, 'rejected');
checks++;
await op('system_admin', 'policies_save', {
  require_rejection_reason: true,
  require_disclosure: true,
  allow_exports: true,
});
assert.deepEqual(
  await cmd('marketing_manager', 'budget_decide', rejection, {
    p_request: rejectionRequest,
  }),
  rejected,
);
checks++;
await db.query(
  "insert into campaign_milestones(company_id,campaign_id,title,due_date) values($1,$2,'Overdue fixture milestone','2000-01-01')",
  [company, campaign],
);
const alert = (await workspace('marketing')).alerts.find((x) =>
  x.key.startsWith('milestone:'),
);
await op('marketing', 'alerts_hide', { key: alert.key });
assert.equal(
  (await workspace('marketing')).alerts.some((x) => x.key === alert.key),
  false,
);
checks++;
await op('marketing', 'alerts_restore', {});
await op('marketing', 'crm_save', {
  koc_id: koc,
  stage: 'partner',
  notes: 'CRM without campaign parameter',
  last_contact_at: null,
  next_contact_at: null,
});
assert.equal((await workspace('marketing')).relationships[0].stage, 'partner');
checks++;
assert.equal(
  (await workspace('marketing')).alerts.some((x) => x.key === alert.key),
  true,
);
checks++;
await op('system_admin', 'policies_save', {
  require_rejection_reason: true,
  require_disclosure: true,
  allow_exports: false,
});
assert.equal((await flow()).export_allowed, false);
checks++;
await op('system_admin', 'company_status', {
  id: company,
  status: 'suspended',
  reason: 'Test suspension',
});
await rejects(() => workspace('marketing'), 'workspace_forbidden');
await op('system_admin', 'company_status', {
  id: company,
  status: 'active',
  reason: 'Test reactivation',
});
// Campaign parity: strict current readiness, editable strategy and exact catalogue.
await db.query("select set_config('request.jwt.claim.sub','',false)");
const planningCampaign = uuid();
await db.query(
  "insert into campaigns(id,company_id,owner_id,name,objective,status,total_budget_million,reserve_budget_million,metadata) values($1,$2,$3,'Campaign parity','Manual planning','planning',50,5,'{\"planning\":{\"custom_setting\":\"keep\"}}')",
  [planningCampaign, company, actors.marketing],
);
const childIds = [];
for (let i = 0; i < 3; i++) {
  const creator = uuid(),
    link = uuid(),
    post = uuid();
  childIds.push({ link, post });
  await db.query(
    'insert into koc_profiles(id,display_name,metadata) values($1,\'Isolated readiness KOC\',\'{"test_only":true,"exclude_from_ai_training":true}\')',
    [creator],
  );
  await db.query(
    "insert into campaign_kocs(id,company_id,campaign_id,koc_id,final_fee_million,negotiation_status,contract_status) values($1,$2,$3,$4,2,'finalized','signed')",
    [link, company, planningCampaign, creator],
  );
  await db.query(
    "insert into koc_contracts(company_id,campaign_koc_id,status,created_at) values($1,$2,'signed',now()-interval '1 day')",
    [company, link],
  );
  await db.query(
    "insert into content_items(id,company_id,campaign_id,campaign_koc_id,title,platform,brief,status) values($1,$2,$3,$4,'Readiness fixture','TikTok','Brief exists but not sent','submitted')",
    [post, company, planningCampaign, link],
  );
  await db.query(
    "insert into content_compliance_checks(company_id,content_item_id,status,created_at) values($1,$2,'passed',now()-interval '1 day'),($1,$2,'failed',now())",
    [company, post],
  );
}
let parity = await flow('marketing', planningCampaign);
const check = (d, key) => d.finance.checks.find((x) => x.key === key).ok;
assert.equal(check(parity, 'briefs'), false);
assert.equal(check(parity, 'compliance'), false);
assert.equal(check(parity, 'contracts'), true);
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query(
  'update content_items set brief_sent_at=now() where campaign_id=$1',
  [planningCampaign],
);
await db.query(
  "insert into koc_contracts(company_id,campaign_koc_id,status,created_at) values($1,$2,'cancelled',now()+interval '1 second')",
  [company, childIds[0].link],
);
await db.query(
  "insert into content_compliance_checks(company_id,content_item_id,status,created_at) values($1,$2,'passed',now()+interval '1 second')",
  [company, childIds[0].post],
);
await db.query(
  "insert into campaign_manual_checks(company_id,campaign_id,key,done) select $1,$2,k,true from unnest(array['utm','promotion','support','stock']) k",
  [company, planningCampaign],
);
parity = await flow('marketing', planningCampaign);
assert.equal(check(parity, 'briefs'), true);
assert.equal(check(parity, 'contracts'), false);
assert.equal(check(parity, 'compliance'), false); // Other posts are still failed.
assert.equal(parity.finance.readiness_percent, 75);
const strategy = {
  objective: 'Tell a real brand story',
  goal_type: 'Awareness',
  product: 'Product',
  platform: 'Instagram',
  audience_age: '26-35',
  audience_gender: 'Tất cả',
  region: 'Đà Nẵng',
  desired_koc_count: 4,
  styles: ['Kể chuyện'],
};
const strategyArgs = {
  p_campaign: planningCampaign,
  p_request: uuid(),
  p_version: parity.campaign.updated_at,
  p_data: strategy,
};
const saved = await rpc('marketing', 'campaign_strategy_command', strategyArgs);
assert.equal(saved.campaign.metadata.planning.custom_setting, 'keep');
assert.equal(saved.campaign.metadata.planning.platform, 'Instagram');
assert.equal(saved.campaign.total_budget_million, 50);
assert.equal(saved.campaign.reserve_budget_million, 5);
assert.deepEqual(
  await rpc('marketing', 'campaign_strategy_command', strategyArgs),
  saved,
);
await rejects(
  () =>
    rpc('marketing', 'campaign_strategy_command', {
      ...strategyArgs,
      p_request: uuid(),
    }),
  'campaign_stale',
);
await rejects(
  () =>
    rpc('marketing', 'campaign_strategy_command', {
      ...strategyArgs,
      p_data: { ...strategy, region: 'Other' },
    }),
  'campaign_duplicate',
);
await rejects(
  () => rpc('marketing_manager', 'campaign_strategy_command', strategyArgs),
  'campaign_forbidden',
);
await rejects(
  () => rpc('foreign', 'campaign_strategy_command', strategyArgs),
  'campaign_not_found',
);
await rejects(
  () =>
    rpc('marketing', 'campaign_strategy_command', {
      ...strategyArgs,
      p_request: uuid(),
      p_version: saved.campaign.updated_at,
      p_data: { ...strategy, company_id: other },
    }),
  'campaign_invalid',
);
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query("update campaigns set status='waiting_approval' where id=$1", [
  planningCampaign,
]);
parity = await flow('marketing', planningCampaign);
await rejects(
  () =>
    rpc('marketing', 'campaign_strategy_command', {
      ...strategyArgs,
      p_request: uuid(),
      p_version: parity.campaign.updated_at,
    }),
  'campaign_state',
);
const catalogue = await rpc('marketing', 'campaign_portfolio');
const listed = catalogue.items.find((x) => x.id === planningCampaign);
assert.equal(listed.objective, strategy.objective);
assert.equal(listed.finance.manual_done, 4);
assert.equal(listed.finance.readiness_percent, 75);
assert.equal(
  catalogue.items.some((x) => x.id === foreignCampaign),
  false,
);
checks += 24;
// Scenario parity: manual assumptions, separate saved choice, retries and budgets.
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query("update campaigns set status='planning' where id=$1", [
  planningCampaign,
]);
const scenarioPlan = {
  id: null,
  name: 'Manual option A',
  description: 'Planning input, not an AI output',
  estimated_cost_million: '40.00',
  koc_percent: 70,
  ads_percent: 15,
  large_count: 0,
  medium_count: 0,
  micro_count: 3,
  platform: 'Instagram',
  format: 'Video ngắn',
  large_fee_million: null,
  medium_fee_million: null,
  micro_fee_million: '2.25',
  production_cost_million: '0',
  cost_source: 'Internal quote reference',
};
const scenarioCmd = async (action, payload, extra = {}) =>
  rpc('marketing', 'campaign_command', {
    p_campaign: planningCampaign,
    p_action: action,
    p_request: uuid(),
    p_version: (await flow('marketing', planningCampaign)).campaign.updated_at,
    p_data: payload,
    ...extra,
  });
const args = {
  p_campaign: planningCampaign,
  p_action: 'scenario_save',
  p_request: uuid(),
  p_version: (await flow('marketing', planningCampaign)).campaign.updated_at,
  p_data: scenarioPlan,
};
const optionA = await rpc('marketing', 'campaign_scenario_command', args);
assert.ok(optionA.scenario_id);
assert.equal(optionA.scenarios.length, 1);
assert.equal(optionA.scenarios[0].explanation.production_cost_million, '0');
assert.equal(optionA.scenarios[0].confidence_score, null);
assert.equal(optionA.campaign.metadata.selected_scenario_id, undefined);
assert.deepEqual(
  await rpc('marketing', 'campaign_scenario_command', args),
  optionA,
);
await rejects(
  () =>
    rpc('marketing', 'campaign_scenario_command', {
      ...args,
      p_request: uuid(),
    }),
  'campaign_stale',
);
await rejects(
  () =>
    rpc('marketing', 'campaign_scenario_command', {
      ...args,
      p_data: { ...scenarioPlan, name: 'Different' },
    }),
  'campaign_duplicate',
);
await rejects(
  () => rpc('marketing_manager', 'campaign_scenario_command', args),
  'campaign_forbidden',
);
await rejects(
  () => rpc('foreign', 'campaign_scenario_command', args),
  'campaign_not_found',
);
await rejects(
  () => rpc('business_admin', 'campaign_scenario_command', args),
  'campaign_forbidden',
);
for (const change of [
  { micro_fee_million: '-1' },
  { micro_fee_million: '0.001' },
  { cost_source: '' },
  { ads_percent: 40 },
  { micro_count: 1.2 },
  { micro_count: null },
  { name: 12 },
  { predicted_views_min: 999 },
  { company_id: other },
])
  await rejects(
    () => scenarioCmd('scenario_save', { ...scenarioPlan, ...change }),
    'campaign_invalid',
  );
let selected = await scenarioCmd('scenario_select', {
  id: optionA.scenario_id,
});
assert.equal(
  selected.campaign.metadata.selected_scenario_id,
  optionA.scenario_id,
);
assert.equal(selected.preview.scenario.explanation.micro_fee_million, '2.25');
const optionB = await scenarioCmd('scenario_save', {
  ...scenarioPlan,
  name: 'Unknown fees',
  micro_fee_million: null,
  production_cost_million: null,
  cost_source: '',
});
assert.equal(optionB.scenarios.length, 2);
const scenarioAudit = (
  await db.query(
    "select before_data,after_data from audit_logs where entity_id=$1 and action='scenario_save' order by created_at desc,id desc limit 1",
    [planningCampaign],
  )
).rows[0];
assert.equal(scenarioAudit.before_data.scenario, null);
assert.equal(scenarioAudit.after_data.scenario.id, optionB.scenario_id);
assert.equal(
  optionB.campaign.metadata.selected_scenario_id,
  optionA.scenario_id,
);
const optionC = await scenarioCmd('scenario_save', {
  ...scenarioPlan,
  name: 'Option C',
});
await rejects(
  () => scenarioCmd('scenario_save', { ...scenarioPlan, name: 'Fourth' }),
  'campaign_scenario_limit',
);
// Editing is allowed for exploration. Selection and submission enforce known costs.
const tooExpensive = {
  ...scenarioPlan,
  id: optionA.scenario_id,
  micro_fee_million: '20',
};
await scenarioCmd('scenario_save', tooExpensive);
await rejects(
  () => scenarioCmd('scenario_select', { id: optionA.scenario_id }),
  'campaign_over_budget',
);
await rejects(() => scenarioCmd('packet_submit', {}), 'campaign_over_budget');
await scenarioCmd('scenario_save', {
  ...scenarioPlan,
  id: optionA.scenario_id,
  micro_fee_million: '10',
});
await rejects(
  () => scenarioCmd('scenario_select', { id: optionA.scenario_id }),
  'campaign_over_budget',
); // 30 > 28 KOC allocation.
await scenarioCmd('scenario_save', {
  ...scenarioPlan,
  id: optionA.scenario_id,
});
const packetArgs = {
  p_campaign: planningCampaign,
  p_action: 'packet_submit',
  p_request: uuid(),
  p_version: (await flow('marketing', planningCampaign)).campaign.updated_at,
  p_data: {},
};
const packetResponse = await rpc('marketing', 'campaign_command', packetArgs);
const submitted = (await flow('marketing', planningCampaign)).approvals[0];
assert.equal(submitted.snapshot.scenario.id, optionA.scenario_id);
assert.equal(submitted.snapshot.scenario.explanation.micro_fee_million, '2.25');
await scenarioCmd('packet_withdraw', { id: submitted.id });
await scenarioCmd('scenario_save', {
  ...scenarioPlan,
  id: optionA.scenario_id,
  micro_fee_million: '20',
});
// Retrying an already-committed submission returns its receipt even after editing.
assert.deepEqual(
  await rpc('marketing', 'campaign_command', packetArgs),
  packetResponse,
);
assert.deepEqual(
  (await flow('marketing', planningCampaign)).approvals[0].snapshot,
  submitted.snapshot,
);
await scenarioCmd('scenario_save', {
  ...scenarioPlan,
  id: optionA.scenario_id,
});
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query('update campaigns set owner_id=$1 where id=$2', [
  actors.marketing_manager,
  planningCampaign,
]);
await rejects(
  () => scenarioCmd('scenario_save', scenarioPlan),
  'campaign_forbidden',
);
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query('update campaigns set owner_id=$1 where id=$2', [
  actors.marketing,
  planningCampaign,
]);
const deleted = await scenarioCmd('scenario_delete', {
  id: optionA.scenario_id,
});
assert.equal(deleted.campaign.metadata.selected_scenario_id, undefined);
assert.equal(deleted.scenarios.length, 2);
await rejects(
  () => scenarioCmd('scenario_select', { id: uuid() }),
  'campaign_record',
);
await rejects(
  () => scenarioCmd('scenario_delete', { id: optionA.scenario_id }),
  'campaign_record',
);
await scenarioCmd('scenario_save', { ...scenarioPlan, name: 'Replacement' });
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query(
  'update campaign_scenarios set predicted_views_min=42,confidence_score=0.9 where id=$1',
  [optionC.scenario_id],
);
const cleared = await scenarioCmd('scenario_save', {
  ...scenarioPlan,
  id: optionC.scenario_id,
});
assert.equal(
  cleared.scenarios.find((s) => s.id === optionC.scenario_id)
    .predicted_views_min,
  null,
);
assert.equal(
  cleared.scenarios.find((s) => s.id === optionC.scenario_id).confidence_score,
  null,
);
await db.query("select set_config('request.jwt.claim.sub','',false)");
const costs = (
  await db.query('select scenario_costs($1,$2) as c', [40, scenarioPlan])
).rows[0].c;
assert.deepEqual(costs, {
  fees: 6.75,
  production: 0,
  ads: 6,
  total: 12.75,
  koc_cap: 28,
});
assert.equal(
  (
    await db.query('select scenario_costs($1,$2) as c', [
      40,
      { ...scenarioPlan, micro_fee_million: null },
    ])
  ).rows[0].c.total,
  null,
);
for (const helper of [
  'scenario_costs(numeric,jsonb)',
  'campaign_command_manual_v1(uuid,text,uuid,timestamptz,jsonb)',
]) {
  assert.equal(
    (
      await db.query(
        "select has_function_privilege('authenticated',$1,'execute') as allowed",
        [helper],
      )
    ).rows[0].allowed,
    false,
  );
}
await db.query("update campaigns set status='waiting_approval' where id=$1", [
  planningCampaign,
]);
await rejects(
  () =>
    scenarioCmd('scenario_save', { ...scenarioPlan, id: optionC.scenario_id }),
  'campaign_state',
);
// Previously saved >3 options are retained by migration replay, not silently deleted.
await db.exec(
  'alter table campaign_scenarios disable trigger scenario_count_guard',
);
await db.query(
  "insert into campaign_scenarios(company_id,campaign_id,name,estimated_cost_million,explanation) values($1,$2,'Legacy fourth',40,$3)",
  [company, planningCampaign, scenarioPlan],
);
await db.exec(
  'alter table campaign_scenarios enable trigger scenario_count_guard',
);
await db.exec(
  await readFile(
    new URL(
      '../../../database/supabase/011_scenario_workbench.sql',
      import.meta.url,
    ),
    'utf8',
  ),
);
assert.equal((await flow('marketing', planningCampaign)).scenarios.length, 4);
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query("update campaigns set status='planning' where id=$1", [
  planningCampaign,
]);
assert.equal(
  (
    await scenarioCmd('scenario_save', {
      ...scenarioPlan,
      id: optionC.scenario_id,
    })
  ).scenarios.length,
  4,
);
await rejects(
  () => scenarioCmd('scenario_save', scenarioPlan),
  'campaign_scenario_limit',
);
checks += 27;
// KOC workspace: complete-catalogue filters, atomic shortlist commands and real CRM events.
{
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  const catalogueCampaign = uuid(),
    creators = [];
  await db.query(
    "insert into campaigns(id,company_id,owner_id,name,objective,status,total_budget_million,reserve_budget_million) values($1,$2,$3,'KOC QA','Manual workflow only','planning',100,10)",
    [catalogueCampaign, company, actors.marketing],
  );
  for (let i = 1; i <= 14; i++) {
    const id = uuid();
    creators.push(id);
    await db.query(
      'insert into koc_profiles(id,display_name,platform,categories,region,follower_count,engagement_rate,avg_fee_million,audience,metadata) values($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)',
      [
        id,
        `Creator parity ${i}`,
        i % 2 ? 'TikTok' : 'Instagram',
        ['KOC parity'],
        'Đà Nẵng',
        i * 60000,
        i,
        i === 1 ? null : i,
        i === 1
          ? {}
          : {
              gender: { female: 80, male: 20 },
              age: { '18-24': 50, '25-34': 30 },
            },
        {
          test_only: true,
          exclude_from_ai_training: true,
          tone: 'Tự nhiên',
          source: 'In-memory fixture',
        },
      ],
    );
  }
  const directory = (q) =>
    rpc('marketing', 'manual_koc_directory', {
      p_query: { categories: ['KOC parity'], ...q },
    });
  let found = await directory({});
  assert.equal(found.total, 14);
  assert.equal(found.items.length, 12);
  assert.equal(found.summary.avg_fee, 8);
  assert.equal(found.summary.fee_count, 13);
  assert.equal((await directory({ page: 99 })).page, 2);
  assert.equal((await directory({ page: 2 })).items.length, 2);
  assert.equal((await directory({ platforms: ['TikTok'] })).total, 7);
  assert.equal((await directory({ tiers: ['large'] })).total, 10);
  assert.equal((await directory({ audience_gender: 'female' })).total, 13);
  assert.equal((await directory({ audience_gender: 'male' })).total, 0);
  assert.equal((await directory({ audience_age: '18-24' })).total, 13);
  assert.equal((await directory({ max_fee: 0 })).total, 0); // Unknown fee is not free.
  assert.equal((await directory({ search: '%' })).total, 0);
  await rejects(() => directory({ fit_score: 50 }), 'workspace_invalid');
  await rejects(() => directory({ tiers: 'large' }), 'workspace_invalid');
  const hub = () => rpc('marketing', 'koc_hub');
  async function kc(action, payload, extra = {}) {
    const inCampaign = action.startsWith('shortlist_');
    return rpc('marketing', 'koc_command', {
      p_action: action,
      p_request: uuid(),
      p_data: payload,
      p_campaign: inCampaign ? catalogueCampaign : null,
      p_version: inCampaign
        ? (await flow('marketing', catalogueCampaign)).campaign.updated_at
        : (await hub()).version,
      ...extra,
    });
  }
  await kc('preferences_bulk', {
    ids: creators.slice(0, 3),
    operation: 'watch',
  });
  assert.equal((await directory({ mode: 'followed' })).total, 3);
  await kc('preferences_bulk', {
    ids: creators.slice(0, 2),
    operation: 'hide',
  });
  assert.equal((await directory({})).total, 12);
  assert.equal((await directory({ mode: 'hidden' })).total, 2);
  await kc('preferences_bulk', { ids: [creators[0]], operation: 'restore' });
  assert.equal(
    (await hub()).preferences.find((r) => r.koc_id === creators[0]).watching,
    true,
  );
  await rejects(
    () =>
      kc('preferences_bulk', {
        ids: [creators[0], creators[0]],
        operation: 'hide',
      }),
    'workspace_record',
  );
  await rejects(
    () => kc('preferences_bulk', { ids: [uuid()], operation: 'watch' }),
    'workspace_record',
  );
  await rejects(
    () =>
      rpc('marketing_manager', 'koc_command', {
        p_action: 'preferences_bulk',
        p_request: uuid(),
        p_version: new Date().toISOString(),
        p_data: { ids: [creators[0]], operation: 'watch' },
        p_campaign: null,
      }),
    'workspace_forbidden',
  );
  await rejects(() => rpc('system_admin', 'koc_hub'), 'workspace_forbidden');
  await kc('crm_save', {
    koc_id: creators[0],
    owner_id: actors.marketing,
    stage: 'new',
    health: 4,
    notes: 'Private tenant note',
    next_contact_at: '2026-01-01T09:00:00+07:00',
    record_version: null,
  });
  let relation = (await hub()).relationships.find(
    (r) => r.koc_id === creators[0],
  );
  assert.equal(relation.health, 4);
  const profile = () =>
    rpc('marketing', 'koc_profile_workspace', {
      p_koc: creators[0],
      p_campaign: catalogueCampaign,
    });
  assert.equal((await profile()).events[0].kind, 'created');
  const contactArgs = {
    p_action: 'crm_contact',
    p_request: uuid(),
    p_version: (await hub()).version,
    p_campaign: null,
    p_data: {
      koc_id: creators[0],
      note: 'Actual contact entry in temporary DB',
      next_contact_at: null,
      record_version: relation.updated_at,
    },
  };
  const contactResponse = await rpc('marketing', 'koc_command', contactArgs);
  assert.deepEqual(
    await rpc('marketing', 'koc_command', contactArgs),
    contactResponse,
  );
  assert.equal(
    (await profile()).events.filter((e) => e.kind === 'contact').length,
    1,
  );
  await rejects(() => kc('crm_contact', contactArgs.p_data), 'workspace_stale');
  relation = (await hub()).relationships.find((r) => r.koc_id === creators[0]);
  await kc('crm_save', {
    koc_id: creators[0],
    owner_id: actors.marketing,
    stage: 'interested',
    health: 5,
    notes: 'Updated relationship',
    next_contact_at: null,
    record_version: relation.updated_at,
  });
  assert.equal((await profile()).events[0].kind, 'stage');
  const foreignProfile = await rpc('foreign', 'koc_profile_workspace', {
    p_koc: creators[0],
  });
  assert.equal(foreignProfile.relationship, null);
  assert.equal(foreignProfile.preference, null);
  assert.deepEqual(foreignProfile.events, []);
  await rejects(
    () =>
      rpc('foreign', 'koc_profile_workspace', {
        p_koc: creators[0],
        p_campaign: catalogueCampaign,
      }),
    'workspace_record',
  );
  await rejects(
    () =>
      kc('crm_save', {
        koc_id: creators[1],
        owner_id: actors.foreign,
        stage: 'new',
        health: null,
        notes: '',
        next_contact_at: null,
      }),
    'workspace_forbidden',
  );
  await kc('shortlist_bulk', {
    ids: creators.slice(0, 3),
    group_type: 'backup',
    notes: '',
  });
  let linked = (await flow('marketing', catalogueCampaign)).kocs;
  assert.equal(linked.length, 3);
  assert.ok(linked.every((k) => k.group_type === 'backup'));
  await kc('shortlist_bulk', {
    ids: [creators[0]],
    group_type: 'main',
    notes: 'Manual candidate',
  });
  linked = (await flow('marketing', catalogueCampaign)).kocs;
  const mainLink = linked.find((k) => k.koc_id === creators[0]),
    backupLink = linked.find((k) => k.koc_id === creators[1]);
  await kc('shortlist_swap', {
    main_id: mainLink.id,
    backup_id: backupLink.id,
  });
  linked = (await flow('marketing', catalogueCampaign)).kocs;
  assert.equal(linked.find((k) => k.id === backupLink.id).group_type, 'main');
  assert.equal(linked.find((k) => k.id === mainLink.id).group_type, 'backup');
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  await db.query(
    "update campaign_kocs set contract_status='signed' where id=$1",
    [backupLink.id],
  );
  await rejects(
    () =>
      kc('shortlist_bulk', {
        ids: [creators[0], creators[1]],
        group_type: 'risky',
        notes: 'Test atomic rollback',
      }),
    'campaign_state',
  );
  assert.equal(
    (await flow('marketing', catalogueCampaign)).kocs.find(
      (k) => k.id === mainLink.id,
    ).group_type,
    'backup',
  );
  await kc('shortlist_contact', {});
  assert.equal(
    (await hub()).relationships.find((r) => r.koc_id === creators[1]).stage,
    'contacted',
  );
  await kc('shortlist_contact', {});
  assert.equal(
    (await hub()).relationships.find((r) => r.koc_id === creators[0]).stage,
    'interested',
  );
  assert.equal((await profile()).history.length, 1);
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  await db.query(
    "insert into brand_safety_flags(company_id,koc_id,level,title,description) values($1,$2,'medium','Manual source flag','Temporary QA evidence')",
    [company, creators[0]],
  );
  assert.equal(
    (await directory({ no_open_risks: true, mode: 'followed' })).items.some(
      (k) => k.id === creators[0],
    ),
    false,
  );
  assert.equal(
    (await directory({ cooperated: true, mode: 'hidden' })).total,
    1,
  );
  assert.equal(
    (await rpc('foreign', 'koc_profile_workspace', { p_koc: creators[0] }))
      .risks.length,
    0,
  );
  checks += 35;
}
// Remaining manual workflows: input/import transactions, group caps and source evidence.
{
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  const cid = uuid(),
    second = uuid(),
    group = uuid(),
    linked = uuid();
  await db.query(
    "insert into campaigns(id,company_id,owner_id,name,objective,status,total_budget_million,reserve_budget_million) values($1,$2,$3,'Completion QA','Only RAM','planning',40,5),($4,$2,$3,'Second QA','Only RAM','planning',30,5)",
    [cid, company, actors.marketing, second],
  );
  await db.query(
    'insert into campaign_kocs(id,company_id,campaign_id,koc_id) values($1,$2,$3,$4)',
    [linked, company, cid, koc],
  );
  const obs = {
    views: 10000,
    likes: 600,
    comments: 120,
    shares: 40,
    saves: 20,
    engagements: 780,
    clicks: 200,
    orders: 10,
    revenue_million: 3.4,
    cost_million: 1,
    attribution_method: 'utm',
    source: 'Temporary QA source',
    measured_from: '2026-01-01',
    measured_to: '2026-01-07',
  };
  async function extra(action, data, actor = 'marketing', overrides = {}) {
    return rpc(actor, 'campaign_extra_command', {
      p_campaign: cid,
      p_action: action,
      p_request: uuid(),
      p_version: (await flow(actor, cid)).campaign.updated_at,
      p_data: data,
      ...overrides,
    });
  }
  const strategy = {
    objective: 'Manual strategy QA',
    goal_type: 'Chuyển đổi',
    product: 'Test only',
    platform: 'TikTok',
    audience_age: '18-24',
    audience_gender: 'Tất cả',
    region: 'Việt Nam',
    styles: ['Chân thật'],
    desired_koc_count: 3,
    content_control: 73,
  };
  const strategyArgs = {
    p_campaign: cid,
    p_request: uuid(),
    p_version: (await flow('marketing', cid)).campaign.updated_at,
    p_data: strategy,
  };
  const updatedStrategy = await rpc(
    'marketing',
    'campaign_strategy_v2',
    strategyArgs,
  );
  assert.equal(updatedStrategy.campaign.metadata.planning.content_control, 73);
  assert.deepEqual(
    await rpc('marketing', 'campaign_strategy_v2', strategyArgs),
    updatedStrategy,
  );
  await rejects(
    () =>
      rpc('marketing', 'campaign_strategy_v2', {
        ...strategyArgs,
        p_request: uuid(),
        p_data: { ...strategy, content_control: 101 },
      }),
    'campaign_invalid',
  );
  const post = uuid(),
    otherPost = uuid();
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  await db.query(
    "insert into content_items(id,company_id,campaign_id,campaign_koc_id,title,platform,brief,caption,status) values($1,$2,$3,$4,'Calendar QA','TikTok','Manual brief QA','#QuangCao','assigned'),($5,$2,$3,$4,'Bulk QA','TikTok','Other brief QA','#QuangCao','assigned')",
    [post, company, cid, linked, otherPost],
  );
  const schedule = {
    id: post,
    publish_date: '2026-10-27',
    draft_due_date: '2026-10-22',
    review_due_date: '2026-10-24',
    publish_time: '19:00',
  };
  await extra('content_schedule', schedule);
  assert.equal(
    (await flow('marketing', cid)).content.find((r) => r.id === post)
      .draft_due_date,
    '2026-10-22',
  );
  await rejects(
    () =>
      extra('content_schedule', { ...schedule, draft_due_date: '2026-10-29' }),
    'campaign_invalid',
  );
  await rejects(
    () => extra('content_schedule', schedule, 'marketing_manager'),
    'campaign_forbidden',
  );
  await rejects(
    () => extra('brief_bulk_sent', { ids: [post, uuid()] }),
    'campaign_record',
  );
  assert.equal(
    (await flow('marketing', cid)).content.find((r) => r.id === post)
      .brief_sent_at,
    null,
  );
  await extra('brief_bulk_sent', { ids: [post, otherPost] });
  await extra('content_bulk_submit', { ids: [post, otherPost] });
  assert.ok(
    (await flow('marketing', cid)).content.every(
      (r) => r.brief_sent_at && r.status === 'submitted',
    ),
  );
  const args = {
    p_campaign: cid,
    p_action: 'actual_save',
    p_request: uuid(),
    p_version: (await flow('marketing', cid)).campaign.updated_at,
    p_data: obs,
  };
  const saved = await rpc('marketing', 'campaign_extra_command', args);
  assert.equal((await flow('marketing', cid)).actuals[0].orders, 10);
  assert.deepEqual(
    await rpc('marketing', 'campaign_extra_command', args),
    saved,
  );
  assert.equal((await flow('marketing', cid)).actuals.length, 1);
  await rejects(
    () =>
      rpc('marketing', 'campaign_extra_command', {
        ...args,
        p_data: { ...obs, orders: 11 },
      }),
    'campaign_duplicate',
  );
  await rejects(
    () => extra('actual_save', obs, 'marketing_manager'),
    'campaign_forbidden',
  );
  await rejects(
    () => extra('actual_save', obs, 'foreign'),
    'campaign_not_found',
  );
  await rejects(
    () => extra('actual_save', { ...obs, engagements: 1 }),
    'campaign_invalid',
  );
  await rejects(
    () => extra('actual_save', { ...obs, views: -1 }),
    'campaign_invalid',
  );
  await rejects(
    () => extra('actual_save', { ...obs, measured_to: '2099-01-01' }),
    'campaign_invalid',
  );
  await rejects(
    () => extra('results_import', { kind: 'actuals', rows: [obs, obs] }),
    'campaign_invalid',
  );
  await rejects(
    () =>
      extra('results_import', {
        kind: 'performance',
        rows: [
          { ...obs, campaign_koc_id: linked },
          { ...obs, campaign_koc_id: uuid() },
        ],
      }),
    'campaign_record',
  );
  assert.equal((await flow('marketing', cid)).performance.length, 0);
  await extra('results_import', {
    kind: 'actuals',
    rows: [{ ...obs, measured_from: '2026-01-08', measured_to: '2026-01-14' }],
  });
  assert.equal((await flow('marketing', cid)).actuals.length, 2);
  assert.equal((await rpc('marketing', 'marketing_home')).metrics.roas, 3.4);
  await extra('actual_save', {
    source: 'Unknown fields QA',
    measured_from: '2026-01-15',
    measured_to: '2026-01-21',
    cost_million: 5,
    revenue_million: 20,
  });
  assert.equal((await rpc('marketing', 'marketing_home')).metrics.roas, null);
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  await db.query(
    "insert into company_budget_limits(id,company_id,name,limit_million) values($1,$2,'QA group',60)",
    [group, company],
  );
  await extra('budget_group_set', { budget_group_id: group });
  await db.query('update campaigns set budget_group_id=$1 where id=$2', [
    group,
    second,
  ]);
  await db.query("update campaigns set status='approved' where id=$1", [cid]);
  await rejects(
    () =>
      db.query("update campaigns set status='waiting_approval' where id=$1", [
        second,
      ]),
    'campaign_group_budget',
  );
  await rejects(
    () =>
      op('business_admin', 'budget_limit_save', {
        id: group,
        name: 'QA group',
        limit_million: 30,
      }),
    'workspace_budget_used',
  );
  assert.equal(
    (await workspace('business_admin')).budget_limits.find(
      (r) => r.id === group,
    ).reserved_million,
    40,
  );
  const risk = await extra(
    'risk_create',
    {
      title: 'Manual risk QA',
      description: 'Original evidence remains',
      level: 'medium',
      source: 'Human report in RAM',
      source_url: '',
      koc_id: null,
    },
    'marketing_manager',
  );
  await rejects(
    () =>
      db.query(
        "update brand_safety_flags set description='Changed' where id=$1",
        [risk.id],
      ),
    'workspace_risk_immutable',
  );
  await rejects(
    () => db.query('delete from brand_safety_flags where id=$1', [risk.id]),
    'workspace_risk_immutable',
  );
  const audit = await rpc('business_admin', 'audit_search', {
    p_query: { search: 'risk_create', page: 1 },
  });
  assert.ok(audit.items.some((r) => r.entity_id === risk.id));
  const detail = await rpc('system_admin', 'audit_record', {
    p_id: audit.items[0].id,
  });
  assert.equal(detail.tenant_payload_redacted, true);
  assert.equal('after_data' in detail, false);
  assert.equal('reason' in detail, false);
  await db.query(
    "insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,reason) values($1,$2,'campaigns',$3,'private_reason_test','PRIVATE-TENANT-TEXT-QA')",
    [company, actors.marketing, cid],
  );
  assert.equal(
    (
      await rpc('system_admin', 'audit_search', {
        p_query: { search: 'PRIVATE-TENANT-TEXT-QA' },
      })
    ).total,
    0,
  );
  assert.equal(
    (
      await rpc('business_admin', 'audit_search', {
        p_query: { search: 'PRIVATE-TENANT-TEXT-QA' },
      })
    ).total,
    1,
  );
  await db.exec('set role authenticated');
  await rejects(
    () => db.query('select * from audit_logs'),
    'permission denied',
  );
  await db.exec('reset role');
  await rejects(
    () => rpc('foreign', 'audit_record', { p_id: audit.items[0].id }),
    'workspace_forbidden',
  );
  await rejects(
    () => rpc('marketing', 'audit_search', { p_query: { page: 1 } }),
    'workspace_forbidden',
  );
  const brandArgs = {
    p_request: uuid(),
    p_version: (await workspace('business_admin')).version,
    p_data: {
      id: null,
      name: 'Completion brand',
      industry: 'Creative',
      tone: 'Friendly',
      primary_color: '#C9C3F2',
      secondary_color: '#B5D8C5',
      avoid_keywords: [],
      competitors: ['Other brand'],
      disclosure: '#QuangCao',
    },
  };
  const brandResult = await rpc('business_admin', 'brand_command', brandArgs);
  assert.deepEqual(
    brandResult.brands.find((b) => b.name === 'Completion brand').competitors,
    ['Other brand'],
  );
  assert.deepEqual(
    await rpc('business_admin', 'brand_command', brandArgs),
    brandResult,
  );
  await db.query(
    "insert into campaign_tasks(company_id,campaign_id,title,assigned_to,due_date) values($1,$2,'Due task QA 1',$3,current_date),($1,$2,'Due task QA 2',$3,current_date)",
    [company, cid, actors.marketing],
  );
  const remindersBefore = (
    await db.query('select count(*)::int as n from notifications')
  ).rows[0].n;
  await db.exec('set role authenticated');
  await rejects(
    () => db.query('select send_business_reminders(true,500)'),
    'permission denied',
  );
  await db.exec('reset role');
  await db.exec('set role service_role');
  const preview = (
    await db.query('select send_business_reminders(false,500) as r')
  ).rows[0].r;
  assert.ok(preview.due_count > 1);
  assert.equal(preview.sent_count, 0);
  await db.exec('reset role');
  assert.equal(
    (await db.query('select count(*)::int as n from notifications')).rows[0].n,
    remindersBefore,
  );
  await db.exec('set role service_role');
  assert.equal(
    (await db.query('select send_business_reminders(true,1) as r')).rows[0].r
      .sent_count,
    1,
  );
  const sent = (await db.query('select send_business_reminders(true,500) as r'))
    .rows[0].r;
  assert.equal(sent.sent_count, preview.due_count - 1);
  assert.equal(
    (await db.query('select send_business_reminders(true,500) as r')).rows[0].r
      .sent_count,
    0,
  );
  await db.exec('reset role');
  assert.equal(
    (await db.query('select count(*)::int as n from notifications')).rows[0].n,
    remindersBefore + preview.due_count,
  );
  checks += 37;
}
// Metric observations are shared KOC sources, never private campaign results.
{
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  const target = uuid(),
    peer = uuid(),
    wrongTier = uuid(),
    wrongPlatform = uuid(),
    demo = uuid();
  for (const [id, followers, platform, metadata] of [
    [target, 182000, 'TikTok', {}],
    [peer, 200000, 'TikTok', {}],
    [wrongTier, 80000, 'TikTok', {}],
    [wrongPlatform, 200000, 'Instagram', {}],
    [demo, 200000, 'TikTok', { is_demo: true }],
  ]) {
    await db.query(
      "insert into koc_profiles(id,display_name,follower_count,platform,categories,metadata) values($1,'Metric QA',$2,$3,ARRAY['Metric QA'],$4)",
      [id, followers, platform, metadata],
    );
    await db.query(
      "insert into koc_post_observations(koc_id,post_key,published_at,observed_at,views,likes,comments,shares,saves,source) values($1,'same-post',now()-interval '7 days',now()-interval '1 day',1000,100,10,5,null,'Disposable SQL QA'),($1,'same-post',now()-interval '7 days',now(),10000,600,120,40,20,'Disposable SQL QA'),($1,'same-post',now()-interval '7 days',now()+interval '1 day',999999,999,999,999,999,'Disposable SQL QA')",
      [id],
    );
  }
  const metricInputs = await rpc('marketing', 'koc_metric_inputs', {
    p_koc: target,
  });
  assert.equal(metricInputs.schema_version, 1);
  assert.deepEqual(
    new Set(metricInputs.members.map((m) => m.id)),
    new Set([target, peer]),
  );
  const posts = metricInputs.members.find((m) => m.id === target).posts;
  assert.equal(posts.length, 1);
  assert.equal(posts[0].views, 10000);
  assert.equal(posts[0].saves, 20);
  assert.equal(metricInputs.cohort.tier, '100k_500k');
  for (const role of ['marketing_manager', 'business_admin'])
    assert.equal(
      (await rpc(role, 'koc_metric_inputs', { p_koc: target })).members.length,
      2,
    );
  await rejects(
    () => rpc('system_admin', 'koc_metric_inputs', { p_koc: target }),
    'workspace_forbidden',
  );
  await rejects(
    () =>
      rpc('marketing', 'koc_metric_inputs', {
        p_koc: target,
        p_campaign: foreignCampaign,
      }),
    'workspace_record',
  );
  await rejects(
    () => rpc('marketing', 'koc_metric_inputs', { p_koc: uuid() }),
    'workspace_record',
  );
  await db.exec('set role authenticated');
  try {
    for (const sql of [
      'select * from koc_post_observations',
      'update koc_post_observations set likes=100',
      'delete from koc_post_observations',
      "insert into koc_post_observations(koc_id,post_key,published_at,observed_at,source) values(gen_random_uuid(),'fake',now(),now(),'Browser fake')",
    ])
      await rejects(() => db.exec(sql), 'permission denied');
  } finally {
    await db.exec('reset role');
  }
  await db.exec('set role service_role');
  try {
    await rejects(
      () => db.exec('update koc_post_observations set likes=100'),
      'permission denied',
    );
    await rejects(
      () => db.exec('delete from koc_post_observations'),
      'permission denied',
    );
  } finally {
    await db.exec('reset role');
  }
  const definitions = async () =>
    (
      await db.query(
        "select oid::regprocedure::text as signature,pg_get_functiondef(oid) as definition from pg_proc where pronamespace='public'::regnamespace and proname<>'koc_metric_inputs' order by oid::regprocedure::text",
      )
    ).rows;
  const before = await definitions();
  await db.exec(
    await readFile(
      new URL(
        '../../../database/supabase/013_koc_metrics.sql',
        import.meta.url,
      ),
      'utf8',
    ),
  );
  assert.deepEqual(await definitions(), before);
  assert.equal(
    (await rpc('marketing', 'koc_metric_inputs', { p_koc: target })).members
      .length,
    2,
  );
  checks += 19;
}
for (const table of ['ai_predictions', 'ai_training_runs', 'ai_datasets'])
  assert.equal(
    (await db.query(`select count(*)::int as n from ${table}`)).rows[0].n,
    0,
  );
checks += 3;
await db.close();
console.log(
  JSON.stringify({
    ok: true,
    checks,
    message:
      'Non-AI workflows tested in disposable PostgreSQL; no Supabase writes',
  }),
);
