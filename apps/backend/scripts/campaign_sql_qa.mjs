// Disposable PostgreSQL only. Never connects to Supabase or training data.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
const db = new PGlite({ extensions: { pgcrypto } });
let checks = 0;
const ok = (value) => {
  assert.ok(value);
  checks++;
};
const reject = async (fn, marker) => {
  await assert.rejects(fn, new RegExp(marker));
  checks++;
};
const query = async (sql, args = []) => (await db.query(sql, args)).rows;
try {
  await db.exec(`create role anon; create role authenticated; create role service_role bypassrls;
    create schema auth; create schema storage; create schema extensions;
    create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
    create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
    grant usage on schema auth to authenticated;
    create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
  for (const name of [
    '001_init_schema.sql',
    '003_auth_onboarding.sql',
    '004_member_invitations.sql',
    '006_campaign_workflows.sql',
    '006_campaign_workflows.sql',
  ])
    await db.exec(
      await readFile(new URL(`../../../database/supabase/${name}`, import.meta.url), 'utf8'),
    );
  const company = randomUUID(),
    other = randomUUID(),
    owner = randomUUID(),
    peer = randomUUID(),
    manager = randomUUID(),
    admin = randomUUID(),
    foreign = randomUUID(),
    campaign = randomUUID();
  await query(
    "insert into companies(id,name,status) values($1,'QA','active'),($2,'Other','active')",
    [company, other],
  );
  for (const [id, role, tenant] of [
    [owner, 'marketing', company],
    [peer, 'marketing', company],
    [manager, 'marketing_manager', company],
    [admin, 'business_admin', company],
    [foreign, 'marketing', other],
  ]) {
    await query('insert into auth.users(id,email,email_confirmed_at) values($1,$2,now())', [
      id,
      `${id}@qa.test`,
    ]);
    await query('update profiles set company_id=$2,role=$3::app_role where id=$1', [
      id,
      tenant,
      role,
    ]);
  }
  await query(
    'insert into campaigns(id,company_id,owner_id,name,objective,total_budget_million,reserve_budget_million,kpi,metadata) values($1,$2,$3,\'QA campaign\',\'QA goal\',50,10,\'{"target_views":100,"custom":true}\',\'{"is_demo":true,"exclude_from_ai_training":true}\')',
    [campaign, company, owner],
  );
  await query('update campaigns set metadata=metadata || $2::jsonb where id=$1', [
    campaign,
    { planning: { koc_percent: 70, content_percent: 15 } },
  ]);
  const as = async (id) => {
    await query("select set_config('request.jwt.claim.sub',$1,false)", [id]);
  };
  const workspace = async () =>
    (await query('select campaign_workspace($1) as data', [campaign]))[0].data;
  const command = async (action, payload = {}, id = randomUUID(), version = null) => {
    version ||= (await workspace()).campaign.updated_at;
    return (
      await query('select campaign_command($1,$2,$3,$4,$5) as data', [
        campaign,
        action,
        id,
        version,
        payload,
      ])
    )[0].data;
  };
  await as(owner);
  const originalVersion = (await workspace()).campaign.updated_at,
    request = randomUUID();
  const first = await command('note_add', { text: 'A real user note' }, request);
  assert.deepEqual(
    await command('note_add', { text: 'A real user note' }, request, originalVersion),
    first,
  );
  checks++;
  await reject(() => command('note_add', { text: 'Changed' }, request), 'campaign_duplicate');
  await reject(
    () => command('note_add', { text: 'Stale' }, randomUUID(), originalVersion),
    'campaign_stale',
  );
  await command('task_save', {
    title: 'Prepare launch',
    due_date: '2026-11-01',
    assigned_to: owner,
  });
  let state = await workspace();
  await command('task_toggle', { id: state.tasks[0].id, done: true });
  await command('milestone_save', { title: 'Brief locked', due_date: '2026-11-02' });
  state = await workspace();
  await command('milestone_toggle', { id: state.milestones[0].id, done: true });
  await command('expense_add', {
    title: 'Production',
    amount_million: 2.35,
    spent_on: '2026-10-17',
  });
  await reject(
    () => command('expense_add', { title: 'Too much', amount_million: 50, spent_on: '2026-10-17' }),
    'campaign_over_budget',
  );
  await reject(
    () =>
      command('expense_add', { title: 'Precision', amount_million: 0.001, spent_on: '2026-10-17' }),
    'campaign_invalid',
  );
  await command('schedule', { start_date: '2026-11-01', end_date: '2026-11-30' });
  await reject(
    () => command('schedule', { start_date: '2026-11-30', end_date: '2026-11-01' }),
    'campaign_invalid',
  );
  await command('targets', {
    target_views: 200000,
    target_engagements: 5000,
    target_content_count: 4,
    target_er: 3.2,
    target_orders: 100,
    target_revenue_million: 150,
  });
  for (const key of ['utm', 'promotion', 'support', 'stock'])
    await command('check', { key, done: true });
  const scenario = {
    name: 'Manual plan',
    description: 'No AI prediction',
    estimated_cost_million: 40,
    koc_percent: 70,
    ads_percent: 20,
    large_count: 0,
    medium_count: 1,
    micro_count: 2,
    platform: 'TikTok',
    format: 'Video',
  };
  await command('scenario_save', scenario);
  state = await workspace();
  await command('scenario_select', { id: state.scenarios[0].id });
  await command('scenario_save', { ...scenario, id: state.scenarios[0].id, name: 'Updated plan' });
  ok((await workspace()).scenarios[0].predicted_views_min === null);
  await command('transition', { status: 'planning' });
  await command('transition', { status: 'koc_search' });
  await reject(() => command('transition', { status: 'shortlisted' }), 'campaign_koc_required');
  await reject(() => command('packet_submit'), 'campaign_koc_required');
  await reject(() => command('transition', { status: 'approved' }), 'campaign_state');
  await command('budget_request', {
    request_type: 'move_from_reserve',
    amount_million: 4,
    reason: 'More production',
  });
  state = await workspace();
  const budget = state.budgets[0].id;
  await as(peer);
  await reject(() => command('note_add', { text: 'Not mine' }), 'campaign_forbidden');
  await as(foreign);
  await reject(() => workspace(), 'campaign_not_found');
  await as(manager);
  await reject(() => command('transition', { status: 'planning' }), 'campaign_forbidden');
  await command('budget_decide', { id: budget, decision: 'approve', reason: 'OK' });
  state = await workspace();
  ok(state.campaign.total_budget_million === 50 && state.campaign.reserve_budget_million === 6);
  ok(state.campaign.metadata.planning.koc_percent === 70 && state.finance.koc_cap_million === 39);
  await reject(
    () => command('budget_decide', { id: budget, decision: 'approve', reason: 'Again' }),
    'campaign_state',
  );
  await command('condition_add', {
    content: 'Provide receipt',
    assigned_to: owner,
    due_date: '2026-11-05',
  });
  state = await workspace();
  await command('condition_update', {
    id: state.conditions[0].id,
    content: 'Receipt and reconciliation',
    assigned_to: owner,
    due_date: '2026-11-06',
  });
  await as(owner);
  await command('budget_seen', { id: budget });
  await command('condition_report', { id: state.conditions[0].id, text: 'Receipt sent' });
  await as(manager);
  await command('condition_confirm', { id: state.conditions[0].id, done: true });
  state = await workspace();
  ok(state.conditions[0].status === 'confirmed');
  ok(state.campaign.kpi.custom && state.campaign.metadata.exclude_from_ai_training);
  await as(owner);
  await command('budget_request', {
    request_type: 'add_budget',
    amount_million: 5,
    reason: 'Extension',
  });
  state = await workspace();
  await command('budget_cancel', { id: state.budgets[0].id });
  // API-independent RLS/trigger checks as a real authenticated database role.
  await db.exec('set role authenticated');
  await reject(
    () => query("update campaigns set status='approved' where id=$1", [campaign]),
    'campaign_forbidden',
  );
  await reject(
    () =>
      query(
        "insert into campaign_expenses(company_id,campaign_id,title,amount_million,spent_on) values($1,$2,'Bypass',1,current_date)",
        [company, campaign],
      ),
    'permission denied',
  );
  await reject(() => query('select campaign_snapshot($1)', [campaign]), 'permission denied');
  await command('note_add', { text: 'JWT guarded RPC works' });
  await db.exec('reset role');
  await as(owner);
  ok((await query('select campaign_portfolio() as data'))[0].data.total === 1);
  // Synthetic KOC fixture lives ONLY in this ephemeral database, never Supabase.
  for (let i = 0; i < 3; i++) {
    const id = randomUUID();
    await query(
      "insert into koc_profiles(id,display_name,platform,handle) values($1,'SQL QA KOC','TikTok',$2)",
      [id, `qa${i}`],
    );
    await query(
      "insert into campaign_kocs(company_id,campaign_id,koc_id,final_fee_million,negotiation_status) values($1,$2,$3,3,'finalized')",
      [company, campaign, id],
    );
  }
  await command('packet_submit');
  state = await workspace();
  const packet = state.approvals[0];
  ok(state.sla.length === 1 && packet.snapshot.kocs.length === 3);
  await reject(() => command('packet_submit'), 'campaign_pending');
  await reject(() => command('brief', { text: 'Modify submitted brief' }), 'campaign_state');
  await as(manager);
  await command('question_add', { id: packet.id, text: 'Clarify production' });
  state = await workspace();
  await as(owner);
  await command('answer', { id: state.questions[0].id, text: 'Production is itemized' });
  await as(manager);
  await command('packet_decide', { id: packet.id, decision: 'approve', reason: 'Escalate' });
  ok((await workspace()).campaign.status === 'waiting_high_approval');
  await reject(
    () => command('packet_decide', { id: packet.id, decision: 'approve', reason: 'Wrong level' }),
    'campaign_forbidden',
  );
  await as(admin);
  await command('packet_decide', { id: packet.id, decision: 'approve', reason: 'Approved' });
  state = await workspace();
  ok(state.campaign.status === 'approved' && !state.drift && state.decisions.length === 2);
  await as(owner);
  await reject(() => command('transition', { status: 'running' }), 'campaign_not_ready');
  await command('note_add', { text: 'A note does not invalidate approval' });
  ok(!(await workspace()).drift);
  await command('expense_add', { title: 'Extra', amount_million: 1, spent_on: '2026-10-17' });
  ok((await workspace()).drift);
  await command('packet_submit');
  state = await workspace();
  ok(state.approvals.length === 2);
  await command('packet_withdraw', { id: state.approvals[0].id });
  ok((await workspace()).campaign.status === 'planning');
  // Assigned members can report their own conditions without owning the campaign.
  await as(manager);
  await command('condition_add', {
    content: 'Peer task',
    assigned_to: peer,
    due_date: '2026-11-10',
  });
  state = await workspace();
  const peerCondition = state.conditions.find((c) => c.assigned_to === peer);
  await as(peer);
  await command('condition_report', { id: peerCondition.id, text: 'Completed by assignee' });
  await as(manager);
  await command('condition_confirm', { id: peerCondition.id, done: true });
  // Supply workflow dependencies only inside this throwaway database.
  const links = await query('select id from campaign_kocs where campaign_id=$1', [campaign]);
  for (const k of links) {
    await query(
      "insert into koc_contracts(company_id,campaign_koc_id,status,deliverables) values($1,$2,'signed','SQL QA fixture only')",
      [company, k.id],
    );
    await query(
      "insert into payments(company_id,campaign_koc_id,label,amount_million,status) values($1,$2,'QA deposit',1,'paid')",
      [company, k.id],
    );
    const item = (
      await query(
        "insert into content_items(company_id,campaign_id,campaign_koc_id,title,platform,brief,status) values($1,$2,$3,'QA content','TikTok','QA brief','published') returning id",
        [company, campaign, k.id],
      )
    )[0];
    await query(
      "insert into content_compliance_checks(company_id,content_item_id,status) values($1,$2,'passed')",
      [company, item.id],
    );
  }
  await as(owner);
  await command('packet_submit');
  state = await workspace();
  let currentPacket = state.approvals[0];
  await query("update sla_records set due_at=now()-interval '1 day' where packet_id=$1", [
    currentPacket.id,
  ]);
  await command('packet_remind', { id: currentPacket.id });
  await reject(() => command('packet_remind', { id: currentPacket.id }), 'campaign_cooldown');
  await as(manager);
  await command('packet_decide', {
    id: currentPacket.id,
    decision: 'request_revision',
    reason: 'Clarify brief',
  });
  ok((await workspace()).campaign.status === 'revision_required');
  await as(owner);
  await command('brief', { text: 'Revised brief' });
  await command('packet_submit');
  currentPacket = (await workspace()).approvals[0];
  // A valid existing delegation can sign level 1, but is recorded in the decision.
  await query(
    "insert into delegations(company_id,level,delegator_id,delegate_id,active_until) values($1,'level_1',$2,$3,current_date+1)",
    [company, manager, admin],
  );
  await as(admin);
  await command('packet_decide', {
    id: currentPacket.id,
    decision: 'approve',
    reason: 'Delegated review',
  });
  ok((await workspace()).decisions.some((d) => d.delegated_from === manager));
  await command('packet_decide', {
    id: currentPacket.id,
    decision: 'approve',
    reason: 'High-level review',
  });
  await as(owner);
  state = await workspace();
  ok(state.finance.checks.every((c) => c.ok) && state.checks.every((c) => c.done));
  await command('transition', { status: 'running' });
  await command('transition', { status: 'completed' });
  await reject(() => command('transition', { status: 'analyzed' }), 'campaign_not_ready');
  await query(
    "insert into campaign_actual_results(company_id,campaign_id,views,engagements,source) values($1,$2,100,5,'Ephemeral SQL test only, never training data')",
    [company, campaign],
  );
  await command('transition', { status: 'analyzed' });
  await command('transition', { status: 'closed' });
  ok((await workspace()).campaign.status === 'closed');
  await reject(
    () => command('expense_add', { title: 'Closed', amount_million: 1, spent_on: '2026-10-17' }),
    'campaign_state',
  );
  console.log(
    `Campaign SQL QA: ${checks} assertions passed; migration rerunnable, no live writes.`,
  );
} finally {
  await db.close();
}
