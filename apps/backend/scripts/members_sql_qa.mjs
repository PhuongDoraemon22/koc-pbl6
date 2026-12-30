// Ephemeral PostgreSQL with Supabase auth/storage stand-ins. Never connects to a real project.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';

const db = new PGlite({ extensions: { pgcrypto } });
let checks = 0;
const check = (condition) => {
  assert.ok(condition);
  checks++;
};
const rpc = async (name, args) =>
  (
    await db.query(
      `select public.${name}(${args.map((_, i) => `$${i + 1}`).join(',')}) as value`,
      args,
    )
  ).rows[0].value;
const rejects = async (call, marker) => {
  await assert.rejects(call, new RegExp(marker));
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
    grant execute on function auth.uid() to authenticated, service_role;
    create table storage.buckets(id text primary key, name text, public boolean, file_size_limit bigint, allowed_mime_types text[]);
  `);
  for (const file of [
    '001_init_schema.sql',
    '003_auth_onboarding.sql',
    '004_member_invitations.sql',
    '004_member_invitations.sql',
  ]) {
    await db.exec(
      await readFile(new URL(`../../../database/supabase/${file}`, import.meta.url), 'utf8'),
    );
  }
  checks++;
  const company = randomUUID(),
    otherCompany = randomUUID();
  const owner = randomUUID(),
    otherOwner = randomUUID(),
    marketing = randomUUID(),
    recipient = randomUUID();
  await db.query(
    "insert into companies(id,name,status) values ($1,'Company A','active'),($2,'Company B','active')",
    [company, otherCompany],
  );
  for (const [id, email, tenant, role] of [
    [owner, 'owner@qa.org', company, 'business_admin'],
    [otherOwner, 'owner-b@qa.org', otherCompany, 'business_admin'],
    [marketing, 'marketing@qa.org', company, 'marketing'],
    [recipient, 'recipient@qa.org', null, 'marketing'],
  ]) {
    await db.query('insert into auth.users(id,email,email_confirmed_at) values ($1,$2,now())', [
      id,
      email,
    ]);
    await db.query('update profiles set company_id=$2,role=$3::app_role where id=$1', [
      id,
      tenant,
      role,
    ]);
  }
  const manage = (actor, action, id = null, email = null, role = null) =>
    rpc('manage_company_invitation', [actor, action, id, email, 'QA Recipient', role, 'manual']);
  const list = (actor, view = 'invitations', search = '', page = 1) =>
    rpc('list_company_people', [actor, view, page, 10, search, '', '']);
  await rejects(
    () => manage(marketing, 'create', null, 'recipient@qa.org', 'marketing'),
    'members_forbidden',
  );
  await rejects(
    () => manage(owner, 'create', null, 'admin@qa.org', 'system_admin'),
    'invitation_role_forbidden',
  );
  await rejects(
    () => manage(owner, 'create', null, 'owner@qa.org', 'marketing'),
    'invitation_existing_member',
  );
  await rejects(
    () => manage(owner, 'create', null, 'owner-b@qa.org', 'marketing'),
    'invitation_account_unavailable',
  );
  let created = (await manage(owner, 'create', null, 'recipient@qa.org', 'marketing_manager'))
    .invitation;
  check(created.invite_code.length === 36);
  check(new Date(created.expires_at) > new Date());
  await rejects(
    () => manage(owner, 'create', null, 'RECIPIENT@qa.org', 'marketing'),
    'invitation_duplicate',
  );
  await rejects(() => manage(otherOwner, 'revoke', created.id), 'invitation_not_found');
  check((await list(otherOwner)).total === 0);
  check((await list(owner, 'members')).items.length === 2);
  check((await list(owner, 'invitations', 'recipient')).total === 1);
  check((await list(owner, 'invitations', "%,id.eq.'")).total === 0);
  check((await list(owner, 'invitations', '', 999)).page === 1);
  const old = created.invite_code;
  created = (await manage(owner, 'resend', created.id)).invitation;
  check(created.invite_code !== old);
  check(!(await rpc('record_invitation_delivery', [owner, created.id, old, 'sent'])));
  check(await rpc('record_invitation_delivery', [owner, created.id, created.invite_code, 'sent']));
  await rejects(
    () => rpc('accept_company_invitation', [created.id, recipient, old]),
    'invitation_invalid',
  );
  await db.query("update invitations set expires_at=now()-interval '1 second' where id=$1", [
    created.id,
  ]);
  let row = (await list(owner)).items[0];
  check(row.status === 'expired' && row.invite_code === null);
  await rejects(
    () => rpc('accept_company_invitation', [created.id, recipient, created.invite_code]),
    'invitation_invalid',
  );
  created = (await manage(owner, 'resend', created.id)).invitation;
  await rejects(
    () => rpc('accept_company_invitation', [created.id, marketing, created.invite_code]),
    'invitation_email_mismatch',
  );
  await db.query('update profiles set is_active=false where id=$1', [recipient]);
  await rejects(
    () => rpc('accept_company_invitation', [created.id, recipient, created.invite_code]),
    'invitation_account_already_assigned',
  );
  await db.query('update profiles set is_active=true where id=$1', [recipient]);
  await db.query(
    "insert into company_registration_applications(company_name,email,applicant_id) values ('Pending Company','recipient@qa.org',$1)",
    [recipient],
  );
  await rejects(
    () => rpc('accept_company_invitation', [created.id, recipient, created.invite_code]),
    'invitation_account_unavailable',
  );
  await db.query('delete from company_registration_applications where applicant_id=$1', [
    recipient,
  ]);
  check(
    (await rpc('accept_company_invitation', [created.id, recipient, created.invite_code])) ===
      company,
  );
  row = (await db.query('select company_id,role from profiles where id=$1', [recipient])).rows[0];
  check(row.company_id === company && row.role === 'marketing_manager');
  check((await list(owner)).items[0].invite_code === null);
  await rejects(
    () => rpc('accept_company_invitation', [created.id, recipient, created.invite_code]),
    'invitation_invalid',
  );
  await rejects(() => manage(owner, 'resend', created.id), 'invitation_closed');
  const second = (await manage(owner, 'create', null, 'new@qa.org', 'marketing')).invitation;
  const revoked = (await manage(owner, 'revoke', second.id)).invitation;
  check(!revoked.invite_code && revoked.revoked_at);
  await rejects(() => manage(owner, 'resend', second.id), 'invitation_closed');
  check(!(await rpc('record_invitation_delivery', [owner, second.id, second.invite_code, 'sent'])));
  await db.query("update companies set status='suspended' where id=$1", [company]);
  await rejects(() => list(owner), 'members_forbidden');
  await db.query("update companies set status='active' where id=$1", [company]);
  const grants = (
    await db.query(`select
    has_function_privilege('authenticated','list_company_people(uuid,text,integer,integer,text,text,text)','execute') as client_rpc,
    has_function_privilege('service_role','accept_company_invitation(uuid,uuid)','execute') as old_rpc,
    has_function_privilege('service_role','accept_company_invitation(uuid,uuid,text)','execute') as new_rpc,
    has_table_privilege('authenticated','invitations','insert') as client_write`)
  ).rows[0];
  check(!grants.client_rpc && !grants.old_rpc && grants.new_rpc && !grants.client_write);
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [otherOwner]);
  await db.exec('set role authenticated');
  check((await db.query('select * from invitations')).rows.length === 0);
  await rejects(() => rpc('members_admin_company', [owner]), 'permission denied');
  await db.exec('reset role');
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [owner]);
  await db.exec('set role authenticated');
  check((await db.query('select * from invitations')).rows.length === 2);
  await db.exec('reset role');
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [marketing]);
  await db.exec('set role authenticated');
  check((await db.query('select * from invitations')).rows.length === 0);
  await db.exec('reset role');
  check(
    !(
      await db.query(
        "select before_data,after_data from audit_logs where entity_table='invitations'",
      )
    ).rows.some((r) => r.before_data || r.after_data),
  );
  console.log(
    `SQL QA passed: ${checks} checks on real migrations 001/003/004 in ephemeral PGlite, including RLS, roles, tenant boundaries, expiry, rotation, acceptance and replay. Supabase Auth/Storage services not tested.`,
  );
} finally {
  await db.close();
}
