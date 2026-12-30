-- Admin-only candidate discovery. Run after 016. No provider calls, KOC seed or AI.
begin;
alter table public.koc_scans add column if not exists kind text not null default 'profile' check(kind in ('profile','discovery'));
alter table public.koc_scans add column if not exists expected_platform_user_id text check(expected_platform_user_id is null or expected_platform_user_id ~ '^[0-9]{5,40}$');
create table if not exists public.koc_discovery_candidates (
  id uuid primary key default gen_random_uuid(), discovery_id uuid not null references public.koc_scans(id),
  platform_user_id text not null, handle text not null, display_name text not null, bio text,
  profile_url text not null, follower_count bigint check(follower_count>=0), sources jsonb not null,
  status text not null default 'candidate' check(status in ('candidate','selected','dismissed')),
  exclude_from_ai_training boolean not null default true check(exclude_from_ai_training),
  last_scan_id uuid references public.koc_scans(id), created_at timestamptz not null default now(),
  unique(discovery_id,platform_user_id), unique(discovery_id,handle)
);
create table if not exists public.koc_discovery_commands (
  request_id uuid primary key, actor_id uuid not null references public.profiles(id), discovery_id uuid not null references public.koc_scans(id),
  action text not null check(action in ('review','launch')), payload jsonb not null, response jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.koc_discovery_candidates enable row level security;
alter table public.koc_discovery_commands enable row level security;
revoke all on public.koc_discovery_candidates,public.koc_discovery_commands from public,anon,authenticated,service_role;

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
    from (select * from koc_scans where created_by=p.id and kind='profile' order by created_at desc,id limit 20) x),'[]');
end $$;

create or replace function public.koc_discovery_list(p_scan uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; s koc_scans; begin
  p:=koc_import_actor();
  if p_scan is null then
    return coalesce((select jsonb_agg(to_jsonb(x)-'lease_id'-'lease_until' order by x.created_at desc,x.id)
      from (select * from koc_scans where created_by=p.id and kind='discovery' order by created_at desc,id limit 20) x),'[]');
  end if;
  select * into s from koc_scans where id=p_scan and created_by=p.id and kind='discovery';
  if not found then raise exception 'workspace_record'; end if;
  return jsonb_build_object('job',koc_scan_list(s.id),'candidates',coalesce((select jsonb_agg(to_jsonb(c)||jsonb_build_object(
    'scan_status',(select j.status from koc_scans j where j.id=c.last_scan_id and j.created_by=p.id)) order by lower(c.display_name),c.id)
    from koc_discovery_candidates c where c.discovery_id=s.id),'[]'));
end $$;

create or replace function public.koc_discovery_create(p_request uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; s koc_scans; begin
  p:=koc_import_actor();
  if p_request is null or jsonb_typeof(p_data) is distinct from 'object' or (select count(*) from jsonb_object_keys(p_data))<>5
    or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('queries','category','limit_per_query','max_charge_usd','acknowledge_cost'))
    or jsonb_typeof(p_data->'queries') is distinct from 'array' or jsonb_array_length(p_data->'queries') not between 1 and 5
    or exists(select 1 from jsonb_array_elements(p_data->'queries') x where jsonb_typeof(x)<>'string' or length(trim(x#>>'{}')) not between 2 and 100)
    or (select count(distinct lower(value)) from jsonb_array_elements_text(p_data->'queries'))<>jsonb_array_length(p_data->'queries')
    or jsonb_typeof(p_data->'category') is distinct from 'string' or length(trim(p_data->>'category')) not between 2 and 100
    or jsonb_typeof(p_data->'limit_per_query') is distinct from 'number' or (p_data->>'limit_per_query')::numeric<>trunc((p_data->>'limit_per_query')::numeric)
    or (p_data->>'limit_per_query')::numeric not between 1 and 20
    or jsonb_typeof(p_data->'max_charge_usd') is distinct from 'number' or (p_data->>'max_charge_usd')::numeric not between 0.05 and 5
    or p_data->'acknowledge_cost' is distinct from 'true'::jsonb then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(7642176016);
  select * into s from koc_scans where request_id=p_request;
  if found then
    if s.created_by<>p.id or s.kind<>'discovery' or s.input<>p_data then raise exception 'workspace_duplicate'; end if;
    return koc_scan_list(s.id);
  end if;
  if (select count(*) from koc_scans where created_by=p.id and created_at>now()-interval '1 day')>=10
    or (select count(*) from koc_scans where created_by=p.id and status in ('created','starting','running') and created_at>now()-interval '1 hour')>=2 then raise exception 'workspace_limit'; end if;
  insert into koc_scans(request_id,created_by,input,kind) values(p_request,p.id,p_data,'discovery') returning * into s;
  return koc_scan_list(s.id);
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;

create or replace function public.koc_discovery_finish(p_scan uuid,p_lease uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; s koc_scans; r jsonb; src jsonb; n numeric; observed timestamptz;
begin
  p:=koc_import_actor();
  select * into s from koc_scans where id=p_scan and created_by=p.id and kind='discovery' for update;
  if not found then raise exception 'workspace_record'; end if;
  if p_lease is null or s.lease_id is distinct from p_lease or s.status<>'running' then raise exception 'workspace_stale'; end if;
  if jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>2000000
    or (select count(*) from jsonb_object_keys(p_data))<>4
    or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('candidates','warnings','observed_at','rows_count'))
    or jsonb_typeof(p_data->'candidates') is distinct from 'array' or jsonb_array_length(p_data->'candidates')>100
    or jsonb_typeof(p_data->'warnings') is distinct from 'array' or jsonb_array_length(p_data->'warnings')>200
    or jsonb_typeof(p_data->'rows_count') is distinct from 'number'
    or (p_data->>'rows_count')::numeric<>trunc((p_data->>'rows_count')::numeric)
    or (p_data->>'rows_count')::int not between 0 and (s.input->>'limit_per_query')::int*jsonb_array_length(s.input->'queries')
    or jsonb_array_length(p_data->'candidates')>(p_data->>'rows_count')::int
    or coalesce(p_data->>'observed_at','')!~'(Z|[+-][0-9]{2}:[0-9]{2})$' then raise exception 'workspace_invalid'; end if;
  observed:=(p_data->>'observed_at')::timestamptz;
  if observed is null or not isfinite(observed) or observed>now() or observed<s.created_at-interval '1 minute' then raise exception 'workspace_invalid'; end if;
  if (select count(distinct x->>'platform_user_id') from jsonb_array_elements(p_data->'candidates') x)<>jsonb_array_length(p_data->'candidates')
    or (select count(distinct lower(x->>'handle')) from jsonb_array_elements(p_data->'candidates') x)<>jsonb_array_length(p_data->'candidates') then raise exception 'workspace_invalid'; end if;
  for r in select value from jsonb_array_elements(p_data->'candidates') loop
    if jsonb_typeof(r)<>'object' or (select count(*) from jsonb_object_keys(r))<>7
      or exists(select 1 from jsonb_object_keys(r) k where k not in ('platform_user_id','handle','display_name','bio','profile_url','follower_count','sources'))
      or coalesce(r->>'platform_user_id','')!~'^[0-9]{5,40}$' or coalesce(r->>'handle','')!~'^[A-Za-z0-9._]{1,100}$'
      or jsonb_typeof(r->'display_name') is distinct from 'string' or length(trim(r->>'display_name')) not between 1 and 200
      or jsonb_typeof(r->'bio') not in ('null','string') or length(r->>'bio')>3000
      or r->>'profile_url' is distinct from 'https://www.tiktok.com/@'||(r->>'handle')
      or jsonb_typeof(r->'sources') is distinct from 'array' or jsonb_array_length(r->'sources') not between 1 and 5 then raise exception 'workspace_invalid'; end if;
    n:=(r->>'follower_count')::numeric;
    if n is not null and (jsonb_typeof(r->'follower_count')<>'number' or n<0 or n>9223372036854775807 or n<>trunc(n)) then raise exception 'workspace_invalid'; end if;
    for src in select value from jsonb_array_elements(r->'sources') loop
      if jsonb_typeof(src)<>'object' or (select count(*) from jsonb_object_keys(src))<>2
        or exists(select 1 from jsonb_object_keys(src) k where k not in ('url','query'))
        or coalesce(src->>'url','')!~'^https://www[.]tiktok[.]com/@[A-Za-z0-9._]+/(video|photo)/[0-9]{5,40}$'
        or (src->>'query' is not null and not exists(select 1 from jsonb_array_elements_text(s.input->'queries') q where q=src->>'query')) then raise exception 'workspace_invalid'; end if;
    end loop;
    insert into koc_discovery_candidates(discovery_id,platform_user_id,handle,display_name,bio,profile_url,follower_count,sources)
      values(s.id,r->>'platform_user_id',r->>'handle',r->>'display_name',r->>'bio',r->>'profile_url',(r->>'follower_count')::bigint,r->'sources');
  end loop;
  update koc_scans set status='preview',lease_id=null,lease_until=null,report=jsonb_build_object(
    'candidate_count',jsonb_array_length(p_data->'candidates'),'rows_count',p_data->'rows_count','warnings',p_data->'warnings',
    'observed_at',observed,'exclude_from_ai_training',true),updated_at=clock_timestamp() where id=s.id;
  insert into audit_logs(actor_id,entity_table,entity_id,action,after_data)
    values(p.id,'koc_scans',s.id,'koc_discovery_finish',jsonb_build_object('candidate_count',jsonb_array_length(p_data->'candidates')));
  return koc_scan_list(s.id);
exception when invalid_text_representation or numeric_value_out_of_range or datetime_field_overflow then raise exception 'workspace_invalid';
end $$;

create or replace function public.koc_candidate_command(p_scan uuid,p_request uuid,p_version timestamptz,p_action text,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; s koc_scans; rec koc_discovery_commands; ids uuid[]; c koc_discovery_candidates;
  result jsonb; child jsonb; jobs jsonb:='[]'; amount numeric;
begin
  p:=koc_import_actor();
  if p_request is null or p_version is null or coalesce(p_action,'') not in ('review','launch') or jsonb_typeof(p_data) is distinct from 'object' then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(7642176016);
  select * into s from koc_scans where id=p_scan and created_by=p.id and kind='discovery' for update;
  if not found then raise exception 'workspace_record'; end if;
  select * into rec from koc_discovery_commands where request_id=p_request;
  if found then
    if rec.actor_id<>p.id or rec.discovery_id<>s.id or rec.action<>p_action or rec.payload<>p_data then raise exception 'workspace_duplicate'; end if;
    return rec.response;
  end if;
  if s.status<>'preview' or s.updated_at<>p_version then raise exception 'workspace_stale'; end if;
  if jsonb_typeof(p_data->'ids') is distinct from 'array' or jsonb_array_length(p_data->'ids') not between 1 and 100 then raise exception 'workspace_invalid'; end if;
  ids:=array(select jsonb_array_elements_text(p_data->'ids')::uuid);
  if cardinality(ids)<>(select count(distinct x) from unnest(ids) x)
    or (select count(*) from koc_discovery_candidates where discovery_id=s.id and id=any(ids))<>cardinality(ids) then raise exception 'workspace_record'; end if;
  if p_action='review' then
    if (select count(*) from jsonb_object_keys(p_data))<>2 or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('ids','status'))
      or coalesce(p_data->>'status','') not in ('candidate','selected','dismissed') then raise exception 'workspace_invalid'; end if;
    update koc_discovery_candidates set status=p_data->>'status' where discovery_id=s.id and id=any(ids);
    result:=jsonb_build_object('count',cardinality(ids));
  else
    if cardinality(ids)>2 or (select count(*) from jsonb_object_keys(p_data))<>4
      or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('ids','max_posts','total_max_charge_usd','acknowledge_cost'))
      or jsonb_typeof(p_data->'max_posts') is distinct from 'number' or (p_data->>'max_posts')::numeric<>trunc((p_data->>'max_posts')::numeric)
      or (p_data->>'max_posts')::numeric not between 20 and 500
      or jsonb_typeof(p_data->'total_max_charge_usd') is distinct from 'number'
      or (p_data->>'total_max_charge_usd')::numeric not between cardinality(ids)*0.05 and 5
      or p_data->'acknowledge_cost' is distinct from 'true'::jsonb then raise exception 'workspace_invalid'; end if;
    if exists(select 1 from koc_discovery_candidates where id=any(ids) and status<>'selected') then raise exception 'workspace_invalid'; end if;
    amount:=floor((p_data->>'total_max_charge_usd')::numeric/cardinality(ids)*100)/100;
    for c in select * from koc_discovery_candidates where discovery_id=s.id and id=any(ids) order by id for update loop
      child:=koc_scan_create(md5(p_request::text||':'||c.id::text)::uuid,jsonb_build_object(
        'username',lower(c.handle),'category',s.input->>'category','max_posts',p_data->'max_posts','max_charge_usd',amount,'acknowledge_cost',true));
      update koc_scans set expected_platform_user_id=c.platform_user_id where id=(child->>'id')::uuid;
      update koc_discovery_candidates set last_scan_id=(child->>'id')::uuid where id=c.id;
      jobs:=jobs||jsonb_build_array(child->'id');
    end loop;
    result:=jsonb_build_object('scan_ids',jobs,'per_scan_max_charge_usd',amount,'allocated_max_charge_usd',amount*cardinality(ids));
  end if;
  update koc_scans set updated_at=clock_timestamp() where id=s.id;
  insert into koc_discovery_commands(request_id,actor_id,discovery_id,action,payload,response) values(p_request,p.id,s.id,p_action,p_data,result);
  insert into audit_logs(actor_id,entity_table,entity_id,action,after_data) values(p.id,'koc_scans',s.id,'koc_candidates_'||p_action,result);
  return result;
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;

revoke all on function public.koc_scan_list(uuid),public.koc_discovery_list(uuid),public.koc_discovery_create(uuid,jsonb),public.koc_discovery_finish(uuid,uuid,jsonb),public.koc_candidate_command(uuid,uuid,timestamptz,text,jsonb) from public,anon;
grant execute on function public.koc_scan_list(uuid),public.koc_discovery_list(uuid),public.koc_discovery_create(uuid,jsonb),public.koc_discovery_finish(uuid,uuid,jsonb),public.koc_candidate_command(uuid,uuid,timestamptz,text,jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
