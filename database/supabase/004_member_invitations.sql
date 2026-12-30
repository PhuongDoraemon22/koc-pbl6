-- Run after 001 and 003. No demo users, invitations or emails are created.
begin;

alter table public.invitations add column if not exists expires_at timestamptz;
update public.invitations set expires_at = created_at + interval '7 days' where expires_at is null;
alter table public.invitations alter column expires_at set default now() + interval '7 days';
alter table public.invitations alter column expires_at set not null;
alter table public.invitations
  add column if not exists delivery_status text not null default 'manual'
    check (delivery_status in ('manual', 'pending', 'sent', 'failed')),
  add column if not exists last_sent_at timestamptz;
create index if not exists invitations_company_created on public.invitations(company_id, created_at desc);
create index if not exists invitations_company_email on public.invitations(company_id, lower(email));

-- All writes go through guarded transactions; tenant clients retain read access only.
drop policy if exists company_scope on public.invitations;
drop policy if exists invitations_admin_scope on public.invitations;
create policy invitations_admin_scope on public.invitations for select to authenticated
using (public.is_system_admin() or (company_id = public.current_company_id()
  and public.current_role() = 'business_admin'
  and exists(select 1 from public.companies c where c.id = company_id and c.status = 'active')));
revoke insert, update, delete on public.invitations from authenticated, anon;

create or replace function public.members_admin_company(p_actor_id uuid)
returns uuid language plpgsql security definer set search_path = public, pg_temp as $$
declare v_company uuid;
begin
  select p.company_id into v_company from public.profiles p join public.companies c on c.id = p.company_id
    where p.id = p_actor_id and p.role = 'business_admin' and p.is_active and c.status = 'active';
  if v_company is null then raise exception 'members_forbidden'; end if;
  return v_company;
end;
$$;

create or replace function public.list_company_people(
  p_actor_id uuid, p_view text, p_page integer, p_page_size integer,
  p_search text, p_role text, p_status text
) returns jsonb language plpgsql security definer set search_path = public, pg_temp as $$
declare v_company uuid; v_result jsonb; v_counts jsonb;
begin
  v_company := public.members_admin_company(p_actor_id);
  if p_view is null or p_page is null or p_page_size is null or p_role is null or p_status is null
     or p_view not in ('members', 'invitations') or p_page not between 1 and 10000 or p_page_size not between 1 and 50
     or length(coalesce(p_search, '')) > 100
     or p_role not in ('', 'marketing', 'marketing_manager', 'business_admin')
     or p_status not in ('', 'active', 'inactive', 'pending', 'accepted', 'revoked', 'expired') then
    raise exception 'members_invalid_filter';
  end if;
  select jsonb_build_object(
    'members', (select count(*) from public.profiles where company_id = v_company),
    'invitations', (select count(*) from public.invitations where company_id = v_company),
    'pending', (select count(*) from public.invitations where company_id = v_company
      and accepted_at is null and revoked_at is null and expires_at > now())
  ) into v_counts;
  if p_view = 'members' then
    with filtered as (
      select id, full_name, email, role, is_active, last_login_at, created_at,
        case when is_active then 'active' else 'inactive' end as status
      from public.profiles where company_id = v_company
        and (p_role = '' or role::text = p_role)
        and (p_status = '' or p_status = case when is_active then 'active' else 'inactive' end)
        and (coalesce(p_search, '') = '' or position(lower(p_search) in lower(full_name || ' ' || email)) > 0)
    ), paging as (
      select count(*) as total, greatest(1, least(p_page, ceil(count(*)::numeric / p_page_size)::integer)) as page from filtered
    ), page_rows as (
      select * from filtered order by created_at desc, id
      limit p_page_size offset (select (page - 1) * p_page_size from paging)
    )
    select jsonb_build_object('items', coalesce((select jsonb_agg(to_jsonb(r) order by r.created_at desc, r.id) from page_rows r), '[]'::jsonb),
      'total', total, 'page', page, 'page_size', p_page_size, 'counts', v_counts) into v_result from paging;
  else
    with records as (
      select i.id, i.email, i.full_name, i.role, i.created_at, i.expires_at, i.accepted_at,
        i.revoked_at, i.delivery_status, i.last_sent_at, creator.full_name as invited_by_name,
        case when i.accepted_at is not null then 'accepted' when i.revoked_at is not null then 'revoked'
             when i.expires_at <= now() then 'expired' else 'pending' end as status,
        case when i.accepted_at is null and i.revoked_at is null and i.expires_at > now()
             then i.invite_code else null end as invite_code
      from public.invitations i left join public.profiles creator on creator.id = i.invited_by
        and creator.company_id = v_company
      where i.company_id = v_company
    ), filtered as (
      select * from records where (p_role = '' or role::text = p_role) and (p_status = '' or status = p_status)
        and (coalesce(p_search, '') = '' or position(lower(p_search) in lower(coalesce(full_name, '') || ' ' || email)) > 0)
    ), paging as (
      select count(*) as total, greatest(1, least(p_page, ceil(count(*)::numeric / p_page_size)::integer)) as page from filtered
    ), page_rows as (
      select * from filtered order by created_at desc, id
      limit p_page_size offset (select (page - 1) * p_page_size from paging)
    )
    select jsonb_build_object('items', coalesce((select jsonb_agg(to_jsonb(r) order by r.created_at desc, r.id) from page_rows r), '[]'::jsonb),
      'total', total, 'page', page, 'page_size', p_page_size, 'counts', v_counts) into v_result from paging;
  end if;
  return v_result;
end;
$$;

create or replace function public.manage_company_invitation(
  p_actor_id uuid, p_action text, p_invitation_id uuid, p_email text,
  p_full_name text, p_role text, p_delivery text
) returns jsonb language plpgsql security definer set search_path = public, extensions, pg_temp as $$
declare v_company uuid; v_name text; v_invitation public.invitations%rowtype; v_email text; v_role text;
begin
  v_company := public.members_admin_company(p_actor_id);
  -- One company lock serializes issuing, reissuing, revoking and accepting invitations.
  select name into v_name from public.companies where id = v_company and status = 'active' for update;
  if not found then raise exception 'invitation_company_inactive'; end if;
  if p_action is null or p_delivery is null
     or p_action not in ('create', 'resend', 'revoke') or p_delivery not in ('manual', 'pending') then
    raise exception 'invitation_invalid_action';
  end if;
  if p_action = 'create' then
    v_email := lower(trim(p_email)); v_role := p_role;
    if v_email is null or length(v_email) > 254 or v_email !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
       or length(coalesce(p_full_name, '')) > 150 then raise exception 'invitation_invalid_email'; end if;
    if exists(select 1 from public.invitations where company_id = v_company and lower(email) = v_email
              and accepted_at is null and revoked_at is null) then raise exception 'invitation_duplicate'; end if;
  else
    select * into v_invitation from public.invitations where id = p_invitation_id and company_id = v_company for update;
    if not found then raise exception 'invitation_not_found'; end if;
    if v_invitation.accepted_at is not null then raise exception 'invitation_closed'; end if;
    if p_action = 'revoke' then
      if v_invitation.revoked_at is null then
        update public.invitations set revoked_at = now() where id = v_invitation.id returning * into v_invitation;
        insert into public.audit_logs(company_id, actor_id, entity_table, entity_id, action)
        values (v_company, p_actor_id, 'invitations', v_invitation.id, 'invitation_revoked');
      end if;
      return jsonb_build_object('invitation', to_jsonb(v_invitation) - 'invite_code', 'company_name', v_name);
    end if;
    if v_invitation.revoked_at is not null then raise exception 'invitation_closed'; end if;
    v_email := lower(v_invitation.email); v_role := v_invitation.role::text;
  end if;
  if v_role is null or v_role not in ('marketing', 'marketing_manager') then raise exception 'invitation_role_forbidden'; end if;
  if exists(select 1 from public.profiles where lower(email) = v_email and company_id = v_company) then
    raise exception 'invitation_existing_member';
  end if;
  if exists(select 1 from public.profiles p where lower(p.email) = v_email and
    (p.company_id is not null or not p.is_active or p.role <> 'marketing'
     or exists(select 1 from public.company_registration_applications a where a.applicant_id = p.id and a.status = 'pending_review'))) then
    raise exception 'invitation_account_unavailable';
  end if;
  if p_action = 'create' then
    insert into public.invitations(company_id, email, full_name, role, invite_code, invited_by, expires_at, delivery_status)
    values (v_company, v_email, nullif(trim(p_full_name), ''), v_role::public.app_role,
            upper(encode(gen_random_bytes(18), 'hex')), p_actor_id, now() + interval '7 days', p_delivery)
    returning * into v_invitation;
  else
    update public.invitations set invite_code = upper(encode(gen_random_bytes(18), 'hex')),
      expires_at = now() + interval '7 days', invited_by = p_actor_id, delivery_status = p_delivery, last_sent_at = null
    where id = v_invitation.id returning * into v_invitation;
  end if;
  insert into public.audit_logs(company_id, actor_id, entity_table, entity_id, action)
  values (v_company, p_actor_id, 'invitations', v_invitation.id, 'invitation_' || p_action);
  return jsonb_build_object('invitation', to_jsonb(v_invitation), 'company_name', v_name);
end;
$$;

create or replace function public.record_invitation_delivery(
  p_actor_id uuid, p_invitation_id uuid, p_invite_code text, p_status text
) returns boolean language plpgsql security definer set search_path = public, pg_temp as $$
declare v_company uuid;
begin
  v_company := public.members_admin_company(p_actor_id);
  if p_status is null or p_status not in ('sent', 'failed') then raise exception 'invitation_invalid_action'; end if;
  update public.invitations set delivery_status = p_status,
    last_sent_at = case when p_status = 'sent' then now() else null end
  where id = p_invitation_id and company_id = v_company and invite_code = p_invite_code
    and accepted_at is null and revoked_at is null and expires_at > now();
  return found;
end;
$$;

-- Retire the old two-argument RPC: it cannot detect a code rotated during activation.
revoke all on function public.accept_company_invitation(uuid, uuid) from service_role;
create or replace function public.accept_company_invitation(p_invitation_id uuid, p_user_id uuid, p_invite_code text)
returns uuid language plpgsql security definer set search_path = public, pg_temp as $$
declare invitation public.invitations%rowtype; v_company uuid; member_email text;
begin
  select company_id into v_company from public.invitations where id = p_invitation_id;
  if not found then raise exception 'invitation_invalid'; end if;
  perform 1 from public.companies where id = v_company and status = 'active' for update;
  if not found then raise exception 'invitation_company_inactive'; end if;
  select * into invitation from public.invitations where id = p_invitation_id for update;
  if invitation.accepted_at is not null or invitation.revoked_at is not null or invitation.expires_at <= now()
     or invitation.invite_code <> upper(trim(coalesce(p_invite_code, '')))
     or invitation.role not in ('marketing', 'marketing_manager') then raise exception 'invitation_invalid'; end if;
  select email into member_email from auth.users where id = p_user_id and email_confirmed_at is not null;
  if member_email is null or lower(member_email) <> lower(invitation.email) then raise exception 'invitation_email_mismatch'; end if;
  -- Registration submission also locks this profile, so eligibility cannot change between checks.
  perform 1 from public.profiles where id = p_user_id and company_id is null and role = 'marketing' and is_active for update;
  if not found then raise exception 'invitation_account_already_assigned'; end if;
  if exists(select 1 from public.company_registration_applications where applicant_id = p_user_id and status = 'pending_review') then
    raise exception 'invitation_account_unavailable';
  end if;
  update public.profiles set role = invitation.role, company_id = invitation.company_id
    where id = p_user_id and company_id is null and role = 'marketing' and is_active;
  if not found then raise exception 'invitation_account_already_assigned'; end if;
  update public.invitations set accepted_at = now(), accepted_by = p_user_id where id = p_invitation_id;
  insert into public.audit_logs(company_id, actor_id, entity_table, entity_id, action)
  values (invitation.company_id, p_user_id, 'invitations', p_invitation_id, 'invitation_accepted');
  return invitation.company_id;
end;
$$;

revoke all on function public.members_admin_company(uuid) from public, anon, authenticated;
revoke all on function public.list_company_people(uuid, text, integer, integer, text, text, text) from public, anon, authenticated;
revoke all on function public.manage_company_invitation(uuid, text, uuid, text, text, text, text) from public, anon, authenticated;
revoke all on function public.record_invitation_delivery(uuid, uuid, text, text) from public, anon, authenticated;
revoke all on function public.accept_company_invitation(uuid, uuid, text) from public, anon, authenticated;
grant execute on function public.members_admin_company(uuid) to service_role;
grant execute on function public.list_company_people(uuid, text, integer, integer, text, text, text) to service_role;
grant execute on function public.manage_company_invitation(uuid, text, uuid, text, text, text, text) to service_role;
grant execute on function public.record_invitation_delivery(uuid, uuid, text, text) to service_role;
grant execute on function public.accept_company_invitation(uuid, uuid, text) to service_role;
notify pgrst, 'reload schema';
commit;
