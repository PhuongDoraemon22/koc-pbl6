-- Run after 001_init_schema.sql. No demo data is inserted.
begin;

alter table public.company_registration_applications
  add column if not exists applicant_id uuid references public.profiles(id) on delete cascade,
  add column if not exists website text,
  add column if not exists identity_last4 text,
  add column if not exists consents jsonb not null default '{}'::jsonb;

create unique index if not exists registration_applicant_unique
  on public.company_registration_applications(applicant_id) where applicant_id is not null;
create unique index if not exists registration_tax_code_unique
  on public.company_registration_applications(tax_code) where tax_code is not null;

-- Public signup metadata must never assign a role or tenant.
create or replace function public.handle_new_auth_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles(id, email, full_name, role, company_id)
  values (new.id, coalesce(new.email, ''),
          coalesce(new.raw_user_meta_data ->> 'full_name', split_part(coalesce(new.email, 'user'), '@', 1)),
          'marketing'::public.app_role, null)
  on conflict (id) do nothing;
  return new;
end;
$$;

drop policy if exists registration_insert_authenticated on public.company_registration_applications;
drop policy if exists registration_read_admin on public.company_registration_applications;
drop policy if exists registration_read_owner_or_admin on public.company_registration_applications;
create policy registration_read_owner_or_admin on public.company_registration_applications
for select to authenticated
using (applicant_id = auth.uid() or public.is_system_admin());

insert into storage.buckets(id, name, public, file_size_limit, allowed_mime_types)
values ('company-verification', 'company-verification', false, 5242880,
        array['application/pdf', 'image/jpeg', 'image/png'])
on conflict (id) do update set public = false, file_size_limit = excluded.file_size_limit,
                              allowed_mime_types = excluded.allowed_mime_types;

create or replace function public.submit_company_registration(
  p_applicant_id uuid, p_details jsonb, p_documents jsonb
) returns uuid language plpgsql security definer set search_path = public as $$
declare
  applicant_email text;
  application_id uuid;
  canonical_tax_code text;
begin
  select email into applicant_email from auth.users
  where id = p_applicant_id and email_confirmed_at is not null;
  if applicant_email is null or lower(applicant_email) <> lower(p_details ->> 'email') then
    raise exception 'registration_email_not_verified';
  end if;
  perform 1 from public.profiles where id = p_applicant_id
    and company_id is null and role = 'marketing' and is_active = true for update;
  if not found then raise exception 'registration_account_not_eligible'; end if;
  if not (p_documents ? 'dkkd' and p_documents ? 'cccd')
     or (p_details ->> 'representative_position' = 'Người được uỷ quyền' and not p_documents ? 'uq') then
    raise exception 'registration_missing_documents';
  end if;
  if not (coalesce((p_details ->> 'agree_truth')::boolean, false)
      and coalesce((p_details ->> 'agree_terms')::boolean, false)
      and coalesce((p_details ->> 'agree_verification')::boolean, false)) then
    raise exception 'registration_missing_consents';
  end if;
  canonical_tax_code := replace(p_details ->> 'tax_code', '-', '');
  if canonical_tax_code !~ '^\d{10}(\d{3})?$' then
    raise exception 'registration_invalid_tax_code';
  end if;
  insert into public.company_registration_applications(
    applicant_id, company_name, legal_name, tax_code, industry, email, phone, address,
    representative_name, representative_position, documents, website, identity_last4, consents
  ) values (
    p_applicant_id, p_details ->> 'company_name', p_details ->> 'company_name', canonical_tax_code,
    p_details ->> 'industry', p_details ->> 'company_email', p_details ->> 'phone', p_details ->> 'address',
    p_details ->> 'full_name', p_details ->> 'representative_position', p_documents,
    nullif(p_details ->> 'website', ''), p_details ->> 'identity_last4',
    jsonb_build_object('truth', true, 'terms', true, 'verification', true, 'accepted_at', now())
  ) returning id into application_id;
  insert into public.audit_logs(actor_id, entity_table, entity_id, action)
  values (p_applicant_id, 'company_registration_applications', application_id, 'registration_submitted');
  return application_id;
end;
$$;

create or replace function public.review_company_registration(
  p_application_id uuid, p_reviewer_id uuid, p_decision text,
  p_note text, p_documents_checked boolean, p_tax_checked boolean
) returns uuid language plpgsql security definer set search_path = public as $$
declare
  application public.company_registration_applications%rowtype;
  new_company_id uuid;
  document record;
begin
  if not exists(select 1 from public.profiles where id = p_reviewer_id
                and role = 'system_admin' and is_active = true) then
    raise exception 'registration_review_forbidden';
  end if;
  select * into application from public.company_registration_applications
    where id = p_application_id for update;
  if not found or application.status <> 'pending_review' then
    raise exception 'registration_not_pending';
  end if;
  if p_decision = 'approve' then
    if not coalesce(p_documents_checked, false) or not coalesce(p_tax_checked, false) then
      raise exception 'registration_checks_required';
    end if;
    if not exists(select 1 from auth.users where id = application.applicant_id and email_confirmed_at is not null) then
      raise exception 'registration_email_not_verified';
    end if;
    insert into public.companies(name, legal_name, tax_code, industry, email, phone, address, status, metadata)
    values (application.company_name, application.legal_name, application.tax_code, application.industry,
            application.email, application.phone, application.address, 'active',
            jsonb_build_object('website', application.website,
                               'representative_name', application.representative_name))
    returning id into new_company_id;
    update public.profiles set role = 'business_admin', company_id = new_company_id
    where id = application.applicant_id and company_id is null and role = 'marketing' and is_active = true;
    if not found then raise exception 'registration_account_already_assigned'; end if;
    for document in select key, value from jsonb_each(application.documents) loop
      insert into public.company_legal_documents(company_id, document_type, file_url, status, reviewed_by, reviewed_at)
      values (new_company_id, document.key, 'company-verification/' || (document.value ->> 'path'),
              'valid', p_reviewer_id, now());
    end loop;
    update public.company_registration_applications
      set status = 'active', created_company_id = new_company_id, reviewed_by = p_reviewer_id,
          reviewed_at = now(), review_note = nullif(p_note, '')
      where id = p_application_id;
  elsif p_decision = 'reject' then
    if trim(coalesce(p_note, '')) = '' then raise exception 'registration_rejection_reason_required'; end if;
    update public.company_registration_applications
      set status = 'rejected', reviewed_by = p_reviewer_id, reviewed_at = now(), review_note = p_note
      where id = p_application_id;
  else
    raise exception 'registration_invalid_decision';
  end if;
  insert into public.audit_logs(company_id, actor_id, entity_table, entity_id, action, reason)
  values (new_company_id, p_reviewer_id, 'company_registration_applications', p_application_id,
          'registration_' || p_decision, nullif(p_note, ''));
  return new_company_id;
end;
$$;

alter table public.invitations alter column invite_code
  set default upper(encode(gen_random_bytes(12), 'hex'));

drop policy if exists company_scope on public.invitations;
drop policy if exists invitations_admin_scope on public.invitations;
create policy invitations_admin_scope on public.invitations for all to authenticated
using (public.is_system_admin() or (company_id = public.current_company_id() and public.current_role() = 'business_admin'))
with check (
  (public.is_system_admin() or (company_id = public.current_company_id() and public.current_role() = 'business_admin'))
  and role in ('marketing', 'marketing_manager')
);

create or replace function public.accept_company_invitation(p_invitation_id uuid, p_user_id uuid)
returns uuid language plpgsql security definer set search_path = public as $$
declare
  invitation public.invitations%rowtype;
  member_email text;
begin
  select * into invitation from public.invitations where id = p_invitation_id for update;
  if not found or invitation.accepted_at is not null or invitation.revoked_at is not null
     or invitation.created_at < now() - interval '7 days'
     or invitation.role not in ('marketing', 'marketing_manager') then
    raise exception 'invitation_invalid';
  end if;
  if not exists(select 1 from public.companies where id = invitation.company_id and status = 'active') then
    raise exception 'invitation_company_inactive';
  end if;
  select email into member_email from auth.users where id = p_user_id and email_confirmed_at is not null;
  if member_email is null or lower(member_email) <> lower(invitation.email) then
    raise exception 'invitation_email_mismatch';
  end if;
  update public.profiles set role = invitation.role, company_id = invitation.company_id
    where id = p_user_id and company_id is null and role = 'marketing';
  if not found then raise exception 'invitation_account_already_assigned'; end if;
  update public.invitations set accepted_at = now(), accepted_by = p_user_id where id = p_invitation_id;
  insert into public.audit_logs(company_id, actor_id, entity_table, entity_id, action)
    values (invitation.company_id, p_user_id, 'invitations', p_invitation_id, 'invitation_accepted');
  return invitation.company_id;
end;
$$;

grant usage on schema public to service_role;
grant select, insert, update, delete on all tables in schema public to service_role;
revoke all on function public.submit_company_registration(uuid, jsonb, jsonb) from public, anon, authenticated;
revoke all on function public.review_company_registration(uuid, uuid, text, text, boolean, boolean) from public, anon, authenticated;
revoke all on function public.accept_company_invitation(uuid, uuid) from public, anon, authenticated;
grant execute on function public.submit_company_registration(uuid, jsonb, jsonb) to service_role;
grant execute on function public.review_company_registration(uuid, uuid, text, text, boolean, boolean) to service_role;
grant execute on function public.accept_company_invitation(uuid, uuid) to service_role;

commit;
