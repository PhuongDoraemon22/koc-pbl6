-- Admin-reviewed Apify JSON imports. Run after 014. No collection, seed or training.
begin;
alter table public.koc_profiles add column if not exists platform_user_id text;
alter table public.koc_profiles alter column follower_count type bigint;
alter table public.koc_profiles alter column follower_count drop not null;
alter table public.koc_profiles alter column follower_count drop default;
create unique index if not exists koc_platform_identity on public.koc_profiles(platform,platform_user_id) where platform_user_id is not null;
create unique index if not exists koc_import_handle on public.koc_profiles(platform,lower(handle)) where platform_user_id is not null;

create table if not exists public.koc_import_batches (
  id uuid primary key default gen_random_uuid(), request_id uuid not null unique,
  created_by uuid not null references public.profiles(id), payload jsonb not null,
  expected_profiles jsonb not null, status text not null default 'pending' check(status in ('pending','committed','cancelled')),
  decision_request uuid, decision_action text, decision_ack boolean, response jsonb,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  expires_at timestamptz not null default now()+interval '24 hours'
);
create index if not exists koc_import_owner_time on public.koc_import_batches(created_by,created_at desc,id);
create table if not exists public.koc_profile_observations (
  id uuid primary key default gen_random_uuid(), koc_id uuid not null references public.koc_profiles(id),
  observed_at timestamptz not null, provider text not null, profile_data jsonb not null,
  import_batch_id uuid not null references public.koc_import_batches(id),
  exclude_from_ai_training boolean not null default true check(exclude_from_ai_training),
  created_at timestamptz not null default now(), unique(koc_id,observed_at,provider)
);
create table if not exists public.koc_posts (
  id uuid primary key default gen_random_uuid(), koc_id uuid not null references public.koc_profiles(id),
  post_key text not null, published_at timestamptz not null, caption text, source_url text not null,
  observed_at timestamptz not null, import_batch_id uuid not null references public.koc_import_batches(id),
  exclude_from_ai_training boolean not null default true check(exclude_from_ai_training),
  unique(koc_id,post_key)
);
create index if not exists koc_posts_recent on public.koc_posts(koc_id,published_at desc,post_key);
alter table public.koc_post_observations add column if not exists import_batch_id uuid references public.koc_import_batches(id);
alter table public.koc_post_observations add column if not exists exclude_from_ai_training boolean not null default true;
alter table public.koc_import_batches enable row level security;
alter table public.koc_profile_observations enable row level security;
alter table public.koc_posts enable row level security;
revoke all on public.koc_import_batches,public.koc_profile_observations,public.koc_posts from public,anon,authenticated,service_role;

create or replace function public.koc_import_actor()
returns public.profiles language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; begin
  p:=workspace_actor(); if p.role<>'system_admin' then raise exception 'workspace_forbidden'; end if;
  return p;
end $$;
revoke all on function public.koc_import_actor() from public,anon,authenticated;

create or replace function public.validate_koc_import(p_data jsonb)
returns void language plpgsql set search_path=public,pg_temp as $$
declare r jsonb; field text; n numeric; observed timestamptz;
begin
  if jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>4000000
    or (select count(*) from jsonb_object_keys(p_data))<>11
    or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('schema_version','provider','file_name','file_sha256','observed_at','category','source_url','profiles','posts','warnings','input_rows')) then raise exception 'workspace_invalid'; end if;
  if p_data->>'schema_version' is distinct from '1' or p_data->>'provider' is distinct from 'apify/clockworks-tiktok'
    or jsonb_typeof(p_data->'file_name') is distinct from 'string' or length(p_data->>'file_name') not between 1 and 200
    or coalesce(p_data->>'file_sha256','')!~'^[a-f0-9]{64}$'
    or jsonb_typeof(p_data->'category') is distinct from 'string' or length(trim(p_data->>'category')) not between 2 and 100
    or length(p_data->>'source_url')>500 or coalesce(p_data->>'source_url','')!~'^(https://console[.]apify[.]com/[^?#[:space:]]*)?$'
    or coalesce(p_data->>'observed_at','')!~'(Z|[+-][0-9]{2}:[0-9]{2})$'
    or jsonb_typeof(p_data->'profiles') is distinct from 'array' or jsonb_array_length(p_data->'profiles') not between 1 and 100
    or jsonb_typeof(p_data->'posts') is distinct from 'array' or jsonb_array_length(p_data->'posts') not between 1 and 500
    or jsonb_typeof(p_data->'warnings') is distinct from 'array' or jsonb_array_length(p_data->'warnings')>1000
    or (p_data->>'input_rows')::int not between 1 and 500 then raise exception 'workspace_invalid'; end if;
  observed:=(p_data->>'observed_at')::timestamptz;
  if observed is null or not isfinite(observed) or observed>now() or observed<'2006-01-01'::timestamptz then raise exception 'workspace_invalid'; end if;
  if (select count(distinct x->>'platform_user_id') from jsonb_array_elements(p_data->'profiles') x)<>jsonb_array_length(p_data->'profiles')
    or (select count(distinct x->>'post_key') from jsonb_array_elements(p_data->'posts') x)<>jsonb_array_length(p_data->'posts') then raise exception 'workspace_invalid'; end if;
  if exists(select 1 from jsonb_array_elements(p_data->'profiles') x group by lower(x->>'handle') having count(*)>1) then raise exception 'workspace_import_collision'; end if;
  for r in select value from jsonb_array_elements(p_data->'profiles') loop
    if jsonb_typeof(r)<>'object' or (select count(*) from jsonb_object_keys(r))<>6 or exists(select 1 from jsonb_object_keys(r) k where k not in ('platform_user_id','handle','display_name','bio','profile_url','follower_count'))
      or coalesce(r->>'platform_user_id','')!~'^[0-9]{5,40}$' or coalesce(r->>'handle','')!~'^[A-Za-z0-9._]{1,100}$'
      or jsonb_typeof(r->'display_name') is distinct from 'string' or length(trim(r->>'display_name')) not between 1 and 200
      or jsonb_typeof(r->'bio') not in ('string','null') or length(r->>'bio')>3000
      or r->>'profile_url' is distinct from 'https://www.tiktok.com/@'||(r->>'handle') then raise exception 'workspace_invalid'; end if;
    n:=(r->>'follower_count')::numeric;
    if n is not null and (jsonb_typeof(r->'follower_count')<>'number' or n<0 or n>9223372036854775807 or n<>trunc(n)) then raise exception 'workspace_invalid'; end if;
  end loop;
  for r in select value from jsonb_array_elements(p_data->'posts') loop
    if jsonb_typeof(r)<>'object' or (select count(*) from jsonb_object_keys(r))<>10 or exists(select 1 from jsonb_object_keys(r) k where k not in ('platform_user_id','post_key','published_at','source_url','caption','views','likes','comments','shares','saves'))
      or not exists(select 1 from jsonb_array_elements(p_data->'profiles') x where x->>'platform_user_id'=r->>'platform_user_id')
      or coalesce(r->>'post_key','')!~'^[0-9]{5,40}$' or coalesce(r->>'source_url','')!~('^https://www[.]tiktok[.]com/@[A-Za-z0-9._]+/(video|photo)/'||(r->>'post_key')||'$')
      or coalesce(r->>'published_at','')!~'(Z|[+-][0-9]{2}:[0-9]{2})$'
      or (r->>'published_at')::timestamptz is null or not isfinite((r->>'published_at')::timestamptz)
      or (r->>'published_at')::timestamptz not between observed-interval '90 days' and observed
      or jsonb_typeof(r->'caption') not in ('string','null') or length(r->>'caption')>10000 then raise exception 'workspace_invalid'; end if;
    foreach field in array array['views','likes','comments','shares','saves'] loop
      n:=(r->>field)::numeric;
      if n is not null and (jsonb_typeof(r->field)<>'number' or n<0 or n>9223372036854775807 or n<>trunc(n)) then raise exception 'workspace_invalid'; end if;
    end loop;
  end loop;
end $$;
revoke all on function public.validate_koc_import(jsonb) from public,anon,authenticated;

create or replace function public.koc_import_detail(p_batch uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; b koc_import_batches; begin
  p:=koc_import_actor(); select * into b from koc_import_batches where id=p_batch and created_by=p.id;
  if not found then raise exception 'workspace_record'; end if;
  return (to_jsonb(b)-'payload'-'expected_profiles')||jsonb_build_object(
    'file_name',b.payload->'file_name','file_sha256',b.payload->'file_sha256','observed_at',b.payload->'observed_at',
    'category',b.payload->'category','source_url',b.payload->'source_url','profiles',b.payload->'profiles','posts',b.payload->'posts',
    'warnings',b.payload->'warnings','profile_count',jsonb_array_length(b.payload->'profiles'),'post_count',jsonb_array_length(b.payload->'posts'),
    'new_profiles',(select count(*) from jsonb_array_elements(b.expected_profiles) x where x->>'id' is null),
    'can_commit',b.status='pending' and b.expires_at>now(),'exclude_from_ai_training',true);
end $$;

create or replace function public.koc_import_prepare(p_request uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; b koc_import_batches; r jsonb; expected jsonb;
begin
  p:=koc_import_actor(); if p_request is null then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(7642176015);
  select * into b from koc_import_batches where request_id=p_request;
  if found then
    if b.created_by<>p.id or b.payload<>p_data then raise exception 'workspace_duplicate'; end if;
    return koc_import_detail(b.id);
  end if;
  perform validate_koc_import(p_data);
  if (select count(*) from koc_import_batches where created_by=p.id and status='pending' and expires_at>now())>=20 then raise exception 'workspace_limit'; end if;
  for r in select value from jsonb_array_elements(p_data->'profiles') loop
    if exists(select 1 from koc_profiles k where k.platform='TikTok' and lower(ltrim(k.handle,'@'))=lower(r->>'handle') and k.platform_user_id is distinct from r->>'platform_user_id')
      or exists(select 1 from koc_profiles k where k.platform='TikTok' and k.platform_user_id=r->>'platform_user_id'
        and (k.metadata->>'ingestion_provider' is distinct from 'apify/clockworks-tiktok' or k.metadata->>'is_demo'='true')) then raise exception 'workspace_import_collision'; end if;
  end loop;
  select jsonb_agg(jsonb_build_object('platform_user_id',candidate.value->>'platform_user_id','id',k.id,'updated_at',k.updated_at)) into expected
    from jsonb_array_elements(p_data->'profiles') candidate(value) left join koc_profiles k on k.platform='TikTok' and k.platform_user_id=candidate.value->>'platform_user_id';
  insert into koc_import_batches(request_id,created_by,payload,expected_profiles) values(p_request,p.id,p_data,expected) returning * into b;
  return koc_import_detail(b.id);
exception when invalid_text_representation or numeric_value_out_of_range or datetime_field_overflow or check_violation or not_null_violation then raise exception 'workspace_invalid';
end $$;

create or replace function public.koc_import_decide(p_batch uuid,p_request uuid,p_version timestamptz,p_action text,p_acknowledge boolean)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; b koc_import_batches; r jsonb; expected jsonb; k koc_profiles; previous jsonb;
  oid uuid; observed timestamptz; last_seen timestamptz; imported integer:=0; skipped integer:=0; new_profiles integer:=0; result jsonb;
begin
  p:=koc_import_actor();
  if p_request is null or p_version is null or p_action not in ('commit','cancel') or p_acknowledge is null then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(7642176015);
  select * into b from koc_import_batches where id=p_batch and created_by=p.id for update;
  if not found then raise exception 'workspace_record'; end if;
  if b.decision_request is not null then
    if b.decision_request=p_request and b.decision_action=p_action and b.decision_ack=p_acknowledge then return b.response; end if;
    raise exception 'workspace_import_state';
  end if;
  if b.updated_at<>p_version then raise exception 'workspace_import_stale'; end if;
  if b.status<>'pending' or b.expires_at<=now() then raise exception 'workspace_import_state'; end if;
  if p_action='commit' then
    if not p_acknowledge then raise exception 'workspace_invalid'; end if;
    observed:=(b.payload->>'observed_at')::timestamptz;
    for r in select value from jsonb_array_elements(b.payload->'profiles') order by value->>'platform_user_id' loop
      select * into k from koc_profiles where platform='TikTok' and platform_user_id=r->>'platform_user_id' for update;
      select value into expected from jsonb_array_elements(b.expected_profiles) where value->>'platform_user_id'=r->>'platform_user_id';
      if k.id is distinct from (expected->>'id')::uuid or k.updated_at is distinct from (expected->>'updated_at')::timestamptz then raise exception 'workspace_import_stale'; end if;
      if exists(select 1 from koc_profiles x where x.platform='TikTok' and x.id is distinct from k.id and lower(ltrim(x.handle,'@'))=lower(r->>'handle')) then raise exception 'workspace_import_collision'; end if;
      if k.id is null then
        insert into koc_profiles(platform,platform_user_id,display_name,handle,profile_url,follower_count,categories,metadata)
          values('TikTok',r->>'platform_user_id',r->>'display_name',r->>'handle',r->>'profile_url',(r->>'follower_count')::bigint,array[b.payload->>'category'],
            jsonb_build_object('ingestion_provider','apify/clockworks-tiktok','source','Apify / Clockworks','exclude_from_ai_training',true,'bio',r->'bio','observed_at',observed,'followers_observed_at',case when r->>'follower_count' is not null then observed end,'source_url',coalesce(nullif(b.payload->>'source_url',''),r->>'profile_url'),'source_verification','unverified_third_party')) returning * into k;
        new_profiles:=new_profiles+1;
      end if;
      select profile_data into previous from koc_profile_observations where koc_id=k.id and observed_at=observed and provider='apify/clockworks-tiktok';
      if found and previous<>r then raise exception 'workspace_import_conflict'; end if;
      insert into koc_profile_observations(koc_id,observed_at,provider,profile_data,import_batch_id)
        values(k.id,observed,'apify/clockworks-tiktok',r,b.id) on conflict(koc_id,observed_at,provider) do nothing;
      last_seen:=(k.metadata->>'observed_at')::timestamptz;
      if last_seen is null or observed>last_seen then
        update koc_profiles set display_name=r->>'display_name',handle=r->>'handle',profile_url=r->>'profile_url',
          follower_count=coalesce((r->>'follower_count')::bigint,follower_count),
          metadata=metadata||jsonb_build_object('bio',coalesce(nullif(r->'bio','null'::jsonb),metadata->'bio'),'observed_at',observed,'exclude_from_ai_training',true,
            'followers_observed_at',case when r->>'follower_count' is not null then to_jsonb(observed) else metadata->'followers_observed_at' end,
            'source_url',coalesce(nullif(b.payload->>'source_url',''),r->>'profile_url')) where id=k.id;
      end if;
      update koc_profiles set categories=array(select distinct unnest(categories||array[b.payload->>'category']) order by 1) where id=k.id and not (b.payload->>'category'=any(categories));
    end loop;
    for r in select value from jsonb_array_elements(b.payload->'posts') loop
      select * into k from koc_profiles where platform='TikTok' and platform_user_id=r->>'platform_user_id';
      if exists(select 1 from koc_post_observations o where o.koc_id=k.id and o.post_key=r->>'post_key' and o.observed_at=observed
        and (o.published_at,o.views,o.likes,o.comments,o.shares,o.saves,o.source_url) is distinct from
          ((r->>'published_at')::timestamptz,(r->>'views')::bigint,(r->>'likes')::bigint,(r->>'comments')::bigint,(r->>'shares')::bigint,(r->>'saves')::bigint,r->>'source_url')) then raise exception 'workspace_import_conflict'; end if;
      if exists(select 1 from koc_posts t where t.koc_id=k.id and t.post_key=r->>'post_key' and t.observed_at=observed and (t.caption,t.published_at) is distinct from (r->>'caption',(r->>'published_at')::timestamptz)) then raise exception 'workspace_import_conflict'; end if;
      oid:=null;
      insert into koc_post_observations(koc_id,post_key,published_at,observed_at,views,likes,comments,shares,saves,source,source_url,import_batch_id)
        values(k.id,r->>'post_key',(r->>'published_at')::timestamptz,observed,(r->>'views')::bigint,(r->>'likes')::bigint,(r->>'comments')::bigint,(r->>'shares')::bigint,(r->>'saves')::bigint,'Apify / Clockworks; declared observation time',r->>'source_url',b.id)
        on conflict(koc_id,post_key,observed_at) do nothing returning id into oid;
      if oid is null then skipped:=skipped+1; else imported:=imported+1; end if;
      insert into koc_posts(koc_id,post_key,published_at,caption,source_url,observed_at,import_batch_id)
        values(k.id,r->>'post_key',(r->>'published_at')::timestamptz,r->>'caption',r->>'source_url',observed,b.id)
        on conflict(koc_id,post_key) do update set published_at=excluded.published_at,caption=excluded.caption,source_url=excluded.source_url,observed_at=excluded.observed_at,import_batch_id=excluded.import_batch_id where koc_posts.observed_at<excluded.observed_at;
    end loop;
  end if;
  result:=jsonb_build_object('id',b.id,'status',case p_action when 'commit' then 'committed' else 'cancelled' end,
    'profiles_created',new_profiles,'observations_inserted',imported,'observations_skipped',skipped,'exclude_from_ai_training',true);
  update koc_import_batches set status=result->>'status',decision_request=p_request,decision_action=p_action,decision_ack=p_acknowledge,response=result,updated_at=clock_timestamp() where id=b.id;
  insert into audit_logs(actor_id,entity_table,entity_id,action,after_data) values(p.id,'koc_import_batches',b.id,'koc_import_'||p_action,result);
  return result;
exception when invalid_text_representation or numeric_value_out_of_range or datetime_field_overflow or check_violation or not_null_violation then raise exception 'workspace_invalid';
end $$;

create or replace function public.koc_import_catalog(p_query jsonb)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb; page_no integer; begin
  p:=koc_import_actor();
  if jsonb_typeof(p_query) is distinct from 'object' or exists(select 1 from jsonb_object_keys(p_query) k where k not in ('page','search')) or length(coalesce(p_query->>'search',''))>100 then raise exception 'workspace_invalid'; end if;
  page_no:=coalesce((p_query->>'page')::int,1); if page_no not between 1 and 10000 then raise exception 'workspace_invalid'; end if;
  with matches as materialized (select * from koc_profiles k where k.metadata->>'ingestion_provider'='apify/clockworks-tiktok'
    and (coalesce(p_query->>'search','')='' or strpos(lower(concat_ws(' ',k.display_name,k.handle,array_to_string(k.categories,' '))),lower(p_query->>'search'))>0)),
    totals as (select count(*) as total,greatest(1,least(page_no,ceil(count(*)/20.0)::int)) as page from matches)
  select jsonb_build_object('schema_version',1,'total',t.total,'page',t.page,'page_size',20,
    'items',coalesce((select jsonb_agg(to_jsonb(x) order by x.updated_at desc,x.id) from (select k.id,k.platform_user_id,k.display_name,k.handle,k.follower_count,k.categories,k.updated_at,k.metadata->'observed_at' as observed_at,
      (select count(*) from koc_post_observations o where o.koc_id=k.id) as observations from matches k order by updated_at desc,id offset (t.page-1)*20 limit 20) x),'[]'),
    'batches',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from (select b.id,b.status,b.created_at,b.expires_at,b.payload->'file_name' as file_name,jsonb_array_length(b.payload->'profiles') as profile_count,jsonb_array_length(b.payload->'posts') as post_count from koc_import_batches b where b.created_by=p.id order by b.created_at desc,b.id limit 20) x),'[]')) into result from totals t;
  return result;
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;
revoke all on function public.koc_import_prepare(uuid,jsonb),public.koc_import_detail(uuid),public.koc_import_decide(uuid,uuid,timestamptz,text,boolean),public.koc_import_catalog(jsonb) from public,anon;
grant execute on function public.koc_import_prepare(uuid,jsonb),public.koc_import_detail(uuid),public.koc_import_decide(uuid,uuid,timestamptz,text,boolean),public.koc_import_catalog(jsonb) to authenticated;

-- Expose only curated public fields to tenant workspaces; import batches remain private.
do $$ begin
  if to_regprocedure('public.koc_profile_workspace_pre015(uuid,uuid)') is null then alter function public.koc_profile_workspace(uuid,uuid) rename to koc_profile_workspace_pre015; end if;
end $$;
revoke all on function public.koc_profile_workspace_pre015(uuid,uuid) from public,anon,authenticated;
create or replace function public.koc_profile_workspace(p_koc uuid,p_campaign uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare result jsonb; posts jsonb; begin
  result:=koc_profile_workspace_pre015(p_koc,p_campaign);
  select jsonb_agg(to_jsonb(x) order by x.published_at desc,x.post_key) into posts from (
    select t.post_key,left(t.caption,160) as title,t.source_url as url,t.published_at,o.views,
      o.likes+o.comments+o.shares+o.saves as engagements from koc_posts t
      left join lateral (select * from koc_post_observations v where v.koc_id=t.koc_id and v.post_key=t.post_key and v.observed_at<=now() order by v.observed_at desc,v.id desc limit 1) o on true
      where t.koc_id=p_koc order by t.published_at desc,t.post_key limit 20) x;
  if posts is not null then result:=jsonb_set(result,'{profile,content_stats}',coalesce(result->'profile'->'content_stats','{}')||jsonb_build_object('posts',posts)); end if;
  return result;
end $$;
revoke all on function public.koc_profile_workspace(uuid,uuid) from public,anon;
grant execute on function public.koc_profile_workspace(uuid,uuid) to authenticated;

do $$ begin
  if to_regprocedure('public.koc_metric_inputs_pre015(uuid,uuid)') is null then alter function public.koc_metric_inputs(uuid,uuid) rename to koc_metric_inputs_pre015; end if;
end $$;
revoke all on function public.koc_metric_inputs_pre015(uuid,uuid) from public,anon,authenticated;
create or replace function public.koc_metric_inputs(p_koc uuid,p_campaign uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare result jsonb; begin
  result:=koc_metric_inputs_pre015(p_koc,p_campaign);
  if (select follower_count is null from koc_profiles where id=p_koc) then
    result:=jsonb_set(result,'{cohort}',(result->'cohort')||jsonb_build_object('tier',null,'eligible',false));
    result:=jsonb_set(result,'{members}',coalesce((select jsonb_agg(x) from jsonb_array_elements(result->'members') x where x->>'id'=p_koc::text),'[]'));
  end if;
  return result;
end $$;
revoke all on function public.koc_metric_inputs(uuid,uuid) from public,anon;
grant execute on function public.koc_metric_inputs(uuid,uuid) to authenticated;

-- Preserve directory filters; unknown followers must not enter the micro tier.
create or replace function public.manual_koc_directory(p_query jsonb)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb; field text;
begin
  p:=workspace_actor(); if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  if jsonb_typeof(p_query) is distinct from 'object' or length(p_query::text)>12000 then raise exception 'workspace_invalid'; end if;
  if exists(select 1 from jsonb_object_keys(p_query) x where x not in ('search','platform','category','platforms','categories','tiers','region','tone','max_fee','min_er','sort','cooperated','no_open_risks','audience_gender','audience_age','page','mode')) then raise exception 'workspace_invalid'; end if;
  if coalesce(p_query->>'sort','followers') not in ('followers','engagement','fee','name') or coalesce(p_query->>'mode','discover') not in ('discover','hidden','followed')
    or coalesce((p_query->>'page')::int,1) not between 1 and 10000 then raise exception 'workspace_invalid'; end if;
  foreach field in array array['platforms','categories','tiers'] loop
    if p_query?field and (jsonb_typeof(p_query->field) is distinct from 'array') then raise exception 'workspace_invalid'; end if;
    if jsonb_array_length(coalesce(p_query->field,'[]'))>20 or exists(select 1 from jsonb_array_elements(coalesce(p_query->field,'[]')) x where jsonb_typeof(x)<>'string' or length(x#>>'{}')>100) then raise exception 'workspace_invalid'; end if;
  end loop;
  if nullif(p_query->>'max_fee','') is not null and (p_query->>'max_fee')::numeric not between 0 and 100000000 then raise exception 'workspace_invalid'; end if;
  if coalesce((p_query->>'min_er')::numeric,0) not between 0 and 100 then raise exception 'workspace_invalid'; end if;
  if coalesce(p_query->>'audience_gender','') not in ('','female','male') or coalesce(p_query->>'audience_age','') not in ('','13-17','18-24','25-34','35+') then raise exception 'workspace_invalid'; end if;
  with facts as materialized (
    select k.*,case when k.follower_count is null then null when k.follower_count>=300000 then 'large' when k.follower_count>=100000 then 'medium' else 'micro' end as tier,
      coalesce(pref.watching,false) as watching,coalesce(pref.hidden,false) as hidden,coalesce(pref.notes,'') as personal_notes,
      exists(select 1 from campaign_kocs ck join campaigns c on c.id=ck.campaign_id where ck.company_id=p.company_id and c.company_id=p.company_id and ck.koc_id=k.id and (ck.contract_status='signed' or c.status in ('completed','analyzed','closed'))) as cooperated,
      (select count(*) from brand_safety_flags b where b.company_id=p.company_id and b.status not in ('closed','overridden') and (b.koc_id=k.id or exists(select 1 from content_items i join campaign_kocs ck on ck.id=i.campaign_koc_id where i.id=b.content_item_id and ck.koc_id=k.id and ck.company_id=p.company_id))) as open_risks
    from koc_profiles k left join koc_preferences pref on pref.user_id=p.id and pref.koc_id=k.id
  ), candidates as materialized (
    select * from facts k where
      (coalesce(p_query->>'search','')='' or strpos(lower(concat_ws(' ',k.display_name,k.handle,array_to_string(k.categories,' '),k.metadata->>'tags',k.metadata->>'bio')),lower(p_query->>'search'))>0)
      and (coalesce(p_query->>'platform','')='' or k.platform=p_query->>'platform')
      and (coalesce(p_query->>'category','')='' or p_query->>'category'=any(k.categories))
      and (jsonb_array_length(coalesce(p_query->'platforms','[]'))=0 or k.platform in (select jsonb_array_elements_text(p_query->'platforms')))
      and (jsonb_array_length(coalesce(p_query->'categories','[]'))=0 or k.categories && array(select jsonb_array_elements_text(p_query->'categories')))
      and (jsonb_array_length(coalesce(p_query->'tiers','[]'))=0 or k.tier in (select jsonb_array_elements_text(p_query->'tiers')))
      and (coalesce(p_query->>'region','')='' or strpos(lower(k.region),lower(p_query->>'region'))>0)
      and (coalesce(p_query->>'tone','')='' or k.metadata->>'tone'=p_query->>'tone')
      and (nullif(p_query->>'max_fee','') is null or k.avg_fee_million<=(p_query->>'max_fee')::numeric)
      and (coalesce((p_query->>'min_er')::numeric,0)=0 or k.engagement_rate>=(p_query->>'min_er')::numeric)
      and (not coalesce((p_query->>'cooperated')::boolean,false) or k.cooperated)
      and (not coalesce((p_query->>'no_open_risks')::boolean,false) or k.open_risks=0)
      and (coalesce(p_query->>'audience_gender','')='' or public.koc_percentage(k.audience->'gender'->(p_query->>'audience_gender'))>=case when p_query->>'audience_gender'='female' then 70 else 60 end)
      and (coalesce(p_query->>'audience_age','')='' or public.koc_percentage(k.audience->'age'->(p_query->>'audience_age'))>=35)
      and (case coalesce(p_query->>'mode','discover') when 'hidden' then hidden when 'followed' then watching and not hidden else not hidden end)
  ), ranked as (
    select *,row_number() over(order by case when p_query->>'sort'='fee' then avg_fee_million end asc nulls last,
      case when p_query->>'sort'='engagement' then engagement_rate end desc nulls last,
      case when p_query->>'sort'='name' then display_name end,
      case when coalesce(p_query->>'sort','followers')='followers' then follower_count end desc nulls last,id) as rn from candidates
  ), totals as (select count(*) as total,greatest(1,least(coalesce((p_query->>'page')::int,1),ceil(count(*)/12.0)::int)) as page from candidates)
  select jsonb_build_object('schema_version',2,'total',t.total,'page',t.page,'page_size',12,
    'summary',jsonb_build_object('avg_fee',(select round(avg(avg_fee_million),2) from candidates),'fee_count',(select count(avg_fee_million) from candidates),
      'avg_er',(select round(avg(engagement_rate),2) from candidates),'er_count',(select count(engagement_rate) from candidates),'with_risks',(select count(*) from candidates where open_risks>0)),
    'facets',jsonb_build_object('categories',(select coalesce(jsonb_agg(v order by v),'[]') from (select distinct unnest(categories) v from facts) x),'tones',(select coalesce(jsonb_agg(v order by v),'[]') from (select distinct metadata->>'tone' v from facts where nullif(metadata->>'tone','') is not null) x)),
    'items',coalesce((select jsonb_agg(to_jsonb(x)-'rn' order by rn) from ranked x where rn between (t.page-1)*12+1 and t.page*12),'[]')) into result from totals t;
  return result;
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;
revoke all on function public.manual_koc_directory(jsonb) from public,anon;
grant execute on function public.manual_koc_directory(jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
