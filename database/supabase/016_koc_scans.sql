-- Durable, Admin-owned collection jobs. Run after 015. Does not start provider jobs.
begin;
-- Run IDs can grant access to provider storage; keep them in Admin-only records.
create or replace function public.koc_public_source_only()
returns trigger language plpgsql set search_path=public,pg_temp as $$
begin
  if new.metadata->>'ingestion_provider'='apify/clockworks-tiktok'
    and new.metadata->>'source_url' like 'https://console.apify.com/%' then
    new.metadata:=jsonb_set(new.metadata,'{source_url}',to_jsonb(coalesce(new.profile_url,'')));
  end if;
  return new;
end $$;
revoke all on function public.koc_public_source_only() from public,anon,authenticated;
drop trigger if exists koc_public_source_only on public.koc_profiles;
create trigger koc_public_source_only before insert or update of metadata,profile_url on public.koc_profiles
  for each row execute function public.koc_public_source_only();
update public.koc_profiles set metadata=jsonb_set(metadata,'{source_url}',to_jsonb(coalesce(profile_url,'')))
  where metadata->>'ingestion_provider'='apify/clockworks-tiktok' and metadata->>'source_url' like 'https://console.apify.com/%';

create table if not exists public.koc_scans (
  id uuid primary key default gen_random_uuid(), request_id uuid not null unique,
  created_by uuid not null references public.profiles(id), input jsonb not null,
  status text not null default 'created' check(status in ('created','starting','running','preview','failed','uncertain')),
  run_id text, batch_id uuid references public.koc_import_batches(id),
  lease_id uuid, lease_until timestamptz, start_attempted boolean not null default false,
  message text, report jsonb, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create unique index if not exists koc_scans_provider_run on public.koc_scans(run_id) where run_id is not null;
create index if not exists koc_scans_owner_time on public.koc_scans(created_by,created_at desc);
alter table public.koc_scans enable row level security;
revoke all on public.koc_scans from public,anon,authenticated,service_role;

create or replace function public.koc_scan_list(p_scan uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb; begin
  p:=koc_import_actor();
  if p_scan is not null then
    select to_jsonb(s)-'lease_id'-'lease_until' into result from koc_scans s where s.id=p_scan and s.created_by=p.id;
    if result is null then raise exception 'workspace_record'; end if;
    return result;
  end if;
  return coalesce((select jsonb_agg(to_jsonb(x)-'lease_id'-'lease_until' order by x.created_at desc,x.id)
    from (select * from koc_scans where created_by=p.id order by created_at desc,id limit 20) x),'[]');
end $$;

create or replace function public.koc_scan_create(p_request uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; s koc_scans; begin
  p:=koc_import_actor();
  if p_request is null or jsonb_typeof(p_data) is distinct from 'object' or (select count(*) from jsonb_object_keys(p_data))<>5
    or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('username','category','max_posts','max_charge_usd','acknowledge_cost'))
    or coalesce(p_data->>'username','')!~'^[A-Za-z0-9._]{1,100}$'
    or jsonb_typeof(p_data->'category') is distinct from 'string' or length(trim(p_data->>'category')) not between 2 and 100
    or jsonb_typeof(p_data->'max_posts') is distinct from 'number' or (p_data->>'max_posts')::numeric<>trunc((p_data->>'max_posts')::numeric)
    or (p_data->>'max_posts')::numeric not between 20 and 500
    or jsonb_typeof(p_data->'max_charge_usd') is distinct from 'number' or (p_data->>'max_charge_usd')::numeric not between 0.05 and 5
    or p_data->'acknowledge_cost' is distinct from 'true'::jsonb then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(7642176016);
  select * into s from koc_scans where request_id=p_request;
  if found then
    if s.created_by<>p.id or s.input<>p_data then raise exception 'workspace_duplicate'; end if;
    return koc_scan_list(s.id);
  end if;
  if (select count(*) from koc_scans where created_by=p.id and created_at>now()-interval '1 day')>=10
    or (select count(*) from koc_scans where created_by=p.id and status in ('created','starting','running') and created_at>now()-interval '1 hour')>=2
    or exists(select 1 from koc_scans where lower(input->>'username')=lower(p_data->>'username')
      and status in ('created','starting','running') and created_at>now()-interval '1 hour') then raise exception 'workspace_limit'; end if;
  insert into koc_scans(request_id,created_by,input) values(p_request,p.id,p_data) returning * into s;
  return koc_scan_list(s.id);
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;

-- A dispatch is claimed once, never retried after an ambiguous paid POST.
create or replace function public.koc_scan_claim(p_scan uuid,p_lease uuid,p_kind text)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; s koc_scans; begin
  p:=koc_import_actor();
  if p_lease is null or coalesce(p_kind,'') not in ('start','refresh') then raise exception 'workspace_invalid'; end if;
  select * into s from koc_scans where id=p_scan and created_by=p.id for update;
  if not found then raise exception 'workspace_record'; end if;
  if p_kind='start' and s.status='starting' and s.lease_until<=now() then
    update koc_scans set status='uncertain',message='Chưa rõ kết quả tạo run. Kiểm tra Apify Console; không tự chạy lại để tránh tính phí hai lần.',updated_at=clock_timestamp() where id=s.id;
    return jsonb_build_object('acquired',false,'job',koc_scan_list(s.id));
  end if;
  if (p_kind='start' and (s.status<>'created' or s.start_attempted))
    or (p_kind='refresh' and s.status<>'running') or s.lease_until>now() then
    return jsonb_build_object('acquired',false,'job',koc_scan_list(s.id));
  end if;
  update koc_scans set lease_id=p_lease,lease_until=now()+interval '90 seconds',
    start_attempted=start_attempted or p_kind='start',status=case when p_kind='start' then 'starting' else status end,
    updated_at=clock_timestamp() where id=s.id;
  return jsonb_build_object('acquired',true,'job',koc_scan_list(s.id));
end $$;

create or replace function public.koc_scan_update(p_scan uuid,p_lease uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; s koc_scans; begin
  p:=koc_import_actor();
  select * into s from koc_scans where id=p_scan and created_by=p.id for update;
  if not found then raise exception 'workspace_record'; end if;
  if p_lease is null or s.lease_id is distinct from p_lease then raise exception 'workspace_stale'; end if;
  if jsonb_typeof(p_data) is distinct from 'object' or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('status','run_id','batch_id','message','report'))
    or coalesce(p_data->>'status','') not in ('running','preview','failed','uncertain') or length(p_data::text)>100000
    or length(coalesce(p_data->>'message',''))>2000 then raise exception 'workspace_invalid'; end if;
  if s.status not in ('starting','running') or (s.status='running' and p_data->>'status'='uncertain')
    or (s.status='starting' and p_data->>'status'='preview') then raise exception 'workspace_invalid'; end if;
  if p_data?'run_id' and (coalesce(p_data->>'run_id','')!~'^[A-Za-z0-9]{5,40}$' or (s.run_id is not null and s.run_id<>p_data->>'run_id')) then raise exception 'workspace_invalid'; end if;
  if p_data->>'status'='running' and coalesce(p_data->>'run_id',s.run_id) is null then raise exception 'workspace_invalid'; end if;
  if p_data->>'status'='preview' and not exists(select 1 from koc_import_batches where id=(p_data->>'batch_id')::uuid and created_by=p.id) then raise exception 'workspace_record'; end if;
  update koc_scans set status=p_data->>'status',run_id=coalesce(p_data->>'run_id',run_id),
    batch_id=coalesce((p_data->>'batch_id')::uuid,batch_id),message=p_data->>'message',report=coalesce(p_data->'report',report),
    lease_id=null,lease_until=null,updated_at=clock_timestamp() where id=s.id;
  insert into audit_logs(actor_id,entity_table,entity_id,action,after_data)
    values(p.id,'koc_scans',s.id,'koc_scan_'||(p_data->>'status'),jsonb_build_object('status',p_data->>'status','run_id',coalesce(p_data->>'run_id',s.run_id)));
  return koc_scan_list(s.id);
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;

revoke all on function public.koc_scan_list(uuid),public.koc_scan_create(uuid,jsonb),public.koc_scan_claim(uuid,uuid,text),public.koc_scan_update(uuid,uuid,jsonb) from public,anon;
grant execute on function public.koc_scan_list(uuid),public.koc_scan_create(uuid,jsonb),public.koc_scan_claim(uuid,uuid,text),public.koc_scan_update(uuid,uuid,jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
