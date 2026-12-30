-- Deep collection queue, privileged worker and reviewed sources. Run after 017.
-- No provider calls, seed rows, model inference or training authorization.
begin;
create table if not exists public.koc_collections (
  id uuid primary key default gen_random_uuid(), request_id uuid not null unique,
  created_by uuid not null references public.profiles(id), input jsonb not null,
  status text not null default 'queued' check(status in ('queued','running','preview','committed','cancelled','failed','uncertain')),
  stage text not null default 'history_new' check(stage in ('history_new','history_starting','history_poll','comments_new','comments_starting','comments_poll','prepare','done')),
  history_run_id text, comments_run_id text, evidence jsonb, report jsonb, message text,
  cancel_requested boolean not null default false, lease_id uuid, lease_until timestamptz,
  next_poll_at timestamptz not null default now(), read_failures integer not null default 0,
  koc_id uuid references public.koc_profiles(id), pinned_platform_user_id text,
  decision_request uuid, decision_action text, decision_ack boolean, cancel_request uuid, response jsonb,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index if not exists koc_collections_queue on public.koc_collections(next_poll_at,created_at) where status in ('queued','running');
create index if not exists koc_collections_owner on public.koc_collections(created_by,created_at desc);
create table if not exists public.koc_content_history (
  id uuid primary key default gen_random_uuid(), koc_id uuid not null references public.koc_profiles(id),
  post_key text not null, published_at timestamptz not null, observed_at timestamptz not null,
  data jsonb not null, collection_id uuid not null references public.koc_collections(id),
  exclude_from_ai_training boolean not null default true check(exclude_from_ai_training),
  unique(koc_id,post_key,observed_at), check(observed_at>=published_at)
);
create table if not exists public.koc_comment_observations (
  id uuid primary key default gen_random_uuid(), koc_id uuid not null references public.koc_profiles(id),
  comment_key text not null, post_key text not null, published_at timestamptz not null, observed_at timestamptz not null,
  data jsonb not null, collection_id uuid not null references public.koc_collections(id),
  exclude_from_ai_training boolean not null default true check(exclude_from_ai_training),
  unique(koc_id,comment_key,observed_at), check(observed_at>=published_at)
);
create index if not exists koc_history_recent on public.koc_content_history(koc_id,published_at desc);
create index if not exists koc_comments_post on public.koc_comment_observations(koc_id,post_key,observed_at desc);
alter table public.koc_collections enable row level security;
alter table public.koc_content_history enable row level security;
alter table public.koc_comment_observations enable row level security;
revoke all on public.koc_collections,public.koc_content_history,public.koc_comment_observations from public,anon,authenticated,service_role;

create or replace function public.koc_collection_list(p_job uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb;
begin
  p:=koc_import_actor();
  if p_job is not null then
    select to_jsonb(j)-'lease_id'-'lease_until' into result from koc_collections j where id=p_job and created_by=p.id;
    if result is null then raise exception 'workspace_record'; end if;
    return result;
  end if;
  return coalesce((select jsonb_agg(to_jsonb(j)-'lease_id'-'lease_until'-'evidence' order by created_at desc,id)
    from (select * from koc_collections where created_by=p.id order by created_at desc,id limit 20) j),'[]');
end $$;

create or replace function public.koc_collection_create(p_request uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; j koc_collections; field text; amount numeric; expected text;
begin
  p:=koc_import_actor();
  if p_request is null or jsonb_typeof(p_data) is distinct from 'object' or (select count(*) from jsonb_object_keys(p_data))<>9
    or exists(select 1 from jsonb_object_keys(p_data) x where x not in ('username','category','max_history_posts','comment_posts','comments_per_post','history_max_charge_usd','comments_max_charge_usd','acknowledge_cost','expected_platform_user_id'))
    or coalesce(p_data->>'username','')!~'^[a-z0-9._]{1,100}$'
    or jsonb_typeof(p_data->'category') is distinct from 'string' or length(trim(p_data->>'category')) not between 2 and 100
    or p_data->'acknowledge_cost' is distinct from 'true'::jsonb
    or (p_data->>'expected_platform_user_id' is not null and p_data->>'expected_platform_user_id'!~'^[0-9]{5,40}$') then raise exception 'workspace_invalid'; end if;
  foreach field in array array['max_history_posts','comment_posts','comments_per_post','history_max_charge_usd','comments_max_charge_usd'] loop
    if jsonb_typeof(p_data->field) is distinct from 'number' then raise exception 'workspace_invalid'; end if;
    amount:=(p_data->>field)::numeric;
    if field in ('history_max_charge_usd','comments_max_charge_usd') then
      if amount not between 0.5 and 5 or amount<>round(amount,2) then raise exception 'workspace_invalid'; end if;
    elsif amount<>trunc(amount) or (field='max_history_posts' and amount not between 20 and 500)
      or (field='comment_posts' and amount not between 1 and 10) or (field='comments_per_post' and amount not between 1 and 50) then raise exception 'workspace_invalid'; end if;
  end loop;
  if (p_data->>'history_max_charge_usd')::numeric+(p_data->>'comments_max_charge_usd')::numeric>5 then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(7642176018);
  select * into j from koc_collections where request_id=p_request;
  if found then
    if j.created_by<>p.id or j.input<>p_data then raise exception 'workspace_duplicate'; end if;
    return koc_collection_list(j.id);
  end if;
  if (select count(*) from koc_collections where created_by=p.id and created_at>now()-interval '1 day')>=5
    or (select count(*) from koc_collections where created_by=p.id and status in ('queued','running'))>=2
    or exists(select 1 from koc_collections where input->>'username'=p_data->>'username' and status in ('queued','running')) then raise exception 'workspace_collection_limit'; end if;
  select platform_user_id into expected from koc_profiles where platform='TikTok' and lower(ltrim(handle,'@'))=p_data->>'username' and platform_user_id is not null;
  if expected is not null and p_data->>'expected_platform_user_id' is not null and expected<>p_data->>'expected_platform_user_id' then raise exception 'workspace_import_collision'; end if;
  -- Pin the identity separately so the exact request remains available for idempotency.
  insert into koc_collections(request_id,created_by,input,pinned_platform_user_id)
    values(p_request,p.id,p_data,coalesce(p_data->>'expected_platform_user_id',expected)) returning * into j;
  insert into audit_logs(actor_id,entity_table,entity_id,action,after_data)
    values(p.id,'koc_collections',j.id,'collection_create',jsonb_build_object('status',j.status,'total_max_charge_usd',
      (p_data->>'history_max_charge_usd')::numeric+(p_data->>'comments_max_charge_usd')::numeric));
  return koc_collection_list(j.id);
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;

-- These two RPCs are executable only by service_role. No user JWT is stored in a job.
create or replace function public.koc_collection_claim(p_lease uuid)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare j koc_collections;
begin
  if p_lease is null then raise exception 'workspace_invalid'; end if;
  select q.* into j from koc_collections q where q.status in ('queued','running') and q.next_poll_at<=now()
    and (q.lease_until is null or q.lease_until<=now()) order by q.created_at,q.id for update skip locked limit 1;
  if not found then return null; end if;
  if not exists(select 1 from profiles where id=j.created_by and role='system_admin' and is_active) then
    update koc_collections set status='cancelled',stage='done',message='Admin tạo tác vụ không còn hoạt động.',lease_id=null,lease_until=null,updated_at=clock_timestamp() where id=j.id;
    return null;
  end if;
  if j.stage in ('history_starting','comments_starting') then
    update koc_collections set status='uncertain',message='Mất phản hồi lúc khởi chạy. Kiểm tra Apify Console; không tự mua lượt khác.',lease_id=null,lease_until=null,updated_at=clock_timestamp() where id=j.id;
    return null;
  end if;
  if j.cancel_requested and coalesce(j.comments_run_id,j.history_run_id) is null then
    update koc_collections set status='cancelled',stage='done',lease_id=null,lease_until=null,updated_at=clock_timestamp() where id=j.id;
    return null;
  end if;
  update koc_collections set status='running',lease_id=p_lease,lease_until=now()+interval '120 seconds',
    stage=case when cancel_requested then stage when stage='history_new' then 'history_starting' when stage='comments_new' then 'comments_starting' else stage end,
    updated_at=clock_timestamp() where id=j.id returning * into j;
  return to_jsonb(j)-'lease_id'-'lease_until';
end $$;

create or replace function public.koc_collection_step(p_job uuid,p_lease uuid,p_action text,p_data jsonb)
returns void language plpgsql security definer set search_path=public,pg_temp as $$
declare j koc_collections; run_id text;
begin
  select * into j from koc_collections where id=p_job for update;
  if not found then raise exception 'workspace_record'; end if;
  if p_lease is null or j.lease_id is distinct from p_lease or j.status<>'running' then raise exception 'workspace_stale'; end if;
  if jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>4000000 then raise exception 'workspace_invalid'; end if;
  if p_action='started' then
    run_id:=p_data->>'run_id';
    if coalesce(run_id,'')!~'^[A-Za-z0-9]{5,40}$' or j.stage not in ('history_starting','comments_starting') then raise exception 'workspace_invalid'; end if;
    update koc_collections set history_run_id=case when j.stage='history_starting' then run_id else history_run_id end,
      comments_run_id=case when j.stage='comments_starting' then run_id else comments_run_id end,
      stage=case when j.stage='history_starting' then 'history_poll' else 'comments_poll' end,message=null,read_failures=0 where id=j.id;
  elsif p_action='history' then
    if j.stage<>'history_poll' or jsonb_typeof(p_data->'history') is distinct from 'array'
      or jsonb_array_length(p_data->'history') not between 1 and (j.input->>'max_history_posts')::int
      or jsonb_typeof(p_data->'comment_urls') is distinct from 'array' or jsonb_array_length(p_data->'comment_urls')>(j.input->>'comment_posts')::int then raise exception 'workspace_invalid'; end if;
    update koc_collections set evidence=p_data,stage=case when jsonb_array_length(p_data->'comment_urls')>0 then 'comments_new' else 'prepare' end,message=null,read_failures=0 where id=j.id;
  elsif p_action='comments' then
    if j.stage<>'comments_poll' or jsonb_typeof(p_data->'comments') is distinct from 'array'
      or jsonb_array_length(p_data->'comments')>(j.input->>'comment_posts')::int*(j.input->>'comments_per_post')::int then raise exception 'workspace_invalid'; end if;
    update koc_collections set evidence=evidence||p_data,stage='prepare',message=null,read_failures=0 where id=j.id;
  elsif p_action='preview' then
    if j.stage<>'prepare' or p_data->'exclude_from_ai_training' is distinct from 'true'::jsonb then raise exception 'workspace_invalid'; end if;
    update koc_collections set report=p_data,status=case when cancel_requested then 'cancelled' else 'preview' end,stage='done',message=null where id=j.id;
  elsif p_action='cancelled' then
    if not j.cancel_requested then raise exception 'workspace_invalid'; end if;
    update koc_collections set status='cancelled',stage='done',message='Đã dừng tác vụ; chi phí đã phát sinh không được hoàn tác.' where id=j.id;
  elsif p_action='partial' then
    if j.stage not in ('comments_starting','comments_poll') or length(coalesce(p_data->>'message','')) not between 1 and 2000 then raise exception 'workspace_invalid'; end if;
    update koc_collections set evidence=evidence||jsonb_build_object('comments_error',p_data->>'message'),stage='prepare',message=p_data->>'message' where id=j.id;
  elsif p_action='error' then
    if coalesce(p_data->>'status','') not in ('failed','uncertain','running') or length(coalesce(p_data->>'message','')) not between 1 and 2000 then raise exception 'workspace_invalid'; end if;
    update koc_collections set status=case when p_data->>'status'='running' and read_failures>=4 then 'uncertain' else p_data->>'status' end,
      read_failures=read_failures+1,message=p_data->>'message' where id=j.id;
  elsif p_action='poll' then
    if j.stage not in ('history_poll','comments_poll') then raise exception 'workspace_invalid'; end if;
    update koc_collections set message=null,read_failures=0 where id=j.id;
  else raise exception 'workspace_invalid'; end if;
  update koc_collections set lease_id=null,lease_until=null,next_poll_at=now()+interval '5 seconds',updated_at=clock_timestamp() where id=j.id;
  if p_action<>'poll' then
    insert into audit_logs(entity_table,entity_id,action,after_data)
      values('koc_collections',j.id,'collection_worker_'||p_action,jsonb_build_object('source','worker','created_by',j.created_by));
  end if;
end $$;

create or replace function public.koc_collection_decide(p_job uuid,p_request uuid,p_version timestamptz,p_action text,p_acknowledge boolean)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; j koc_collections; b jsonb; result jsonb; r jsonb; old_data jsonb; kid uuid; observed timestamptz;
begin
  p:=koc_import_actor();
  if p_request is null or p_version is null or p_acknowledge is null or coalesce(p_action,'') not in ('commit','cancel') then raise exception 'workspace_invalid'; end if;
  select * into j from koc_collections where id=p_job and created_by=p.id for update;
  if not found then raise exception 'workspace_record'; end if;
  if p_action='cancel' and j.cancel_request=p_request then return koc_collection_list(j.id); end if;
  if j.decision_request is not null then
    if j.decision_request=p_request and j.decision_action=p_action and j.decision_ack=p_acknowledge then return j.response; end if;
    raise exception 'workspace_duplicate';
  end if;
  if j.updated_at<>p_version then raise exception 'workspace_stale'; end if;
  if p_action='cancel' then
    if j.status in ('committed','cancelled') then raise exception 'workspace_invalid'; end if;
    update koc_collections set cancel_requested=true,cancel_request=p_request,status=case when status in ('queued','preview','failed','uncertain') then 'cancelled' else status end,updated_at=clock_timestamp() where id=j.id;
    insert into audit_logs(actor_id,entity_table,entity_id,action,after_data)
      values(p.id,'koc_collections',j.id,'collection_cancel',jsonb_build_object('requested',true));
    return koc_collection_list(j.id);
  end if;
  if j.status<>'preview' or j.cancel_requested or not p_acknowledge or j.report->'can_commit' is distinct from 'true'::jsonb then raise exception 'workspace_invalid'; end if;
  -- Reuse existing provenance/collision/staleness checks. Publishing all sources is atomic.
  b:=koc_import_prepare(md5(j.id::text||':deep-import')::uuid,j.evidence->'recent_payload');
  result:=koc_import_decide((b->>'id')::uuid,md5(p_request::text||':deep-import')::uuid,(b->>'updated_at')::timestamptz,'commit',true);
  select id into kid from koc_profiles where platform='TikTok' and platform_user_id=j.evidence->'profile'->>'platform_user_id';
  if kid is null then raise exception 'workspace_record'; end if;
  observed:=(j.evidence->>'history_observed_at')::timestamptz;
  for r in select value from jsonb_array_elements(j.evidence->'history') loop
    if r->>'platform_user_id' is distinct from j.evidence->'profile'->>'platform_user_id'
      or (r->>'published_at')::timestamptz not between observed-interval '365 days' and observed then raise exception 'workspace_invalid'; end if;
    select data into old_data from koc_content_history where koc_id=kid and post_key=r->>'post_key' and observed_at=observed;
    if found and old_data<>r then raise exception 'workspace_import_conflict'; end if;
    insert into koc_content_history(koc_id,post_key,published_at,observed_at,data,collection_id)
      values(kid,r->>'post_key',(r->>'published_at')::timestamptz,observed,r,j.id) on conflict(koc_id,post_key,observed_at) do nothing;
  end loop;
  for r in select value from jsonb_array_elements(j.evidence->'comments') loop
    if not exists(select 1 from jsonb_array_elements(j.evidence->'recent_payload'->'posts') x where x->>'post_key'=r->>'post_key')
      or length(trim(r->>'text')) not between 1 and 4000 then raise exception 'workspace_invalid'; end if;
    select data into old_data from koc_comment_observations where koc_id=kid and comment_key=r->>'comment_key' and observed_at=(r->>'observed_at')::timestamptz;
    if found and old_data<>r then raise exception 'workspace_import_conflict'; end if;
    insert into koc_comment_observations(koc_id,comment_key,post_key,published_at,observed_at,data,collection_id)
      values(kid,r->>'comment_key',r->>'post_key',(r->>'published_at')::timestamptz,(r->>'observed_at')::timestamptz,r,j.id)
      on conflict(koc_id,comment_key,observed_at) do nothing;
  end loop;
  result:=result||jsonb_build_object('koc_id',kid,'history_posts',jsonb_array_length(j.evidence->'history'),'comments',jsonb_array_length(j.evidence->'comments'));
  update koc_collections set status='committed',koc_id=kid,decision_request=p_request,decision_action=p_action,decision_ack=p_acknowledge,response=result,updated_at=clock_timestamp() where id=j.id;
  insert into audit_logs(actor_id,entity_table,entity_id,action,after_data) values(p.id,'koc_collections',j.id,'collection_commit',result);
  return result;
end $$;

create or replace function public.koc_collection_summary(p_koc uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb;
begin
  p:=workspace_actor(); if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  if not exists(select 1 from koc_profiles where id=p_koc) then raise exception 'workspace_record'; end if;
  select jsonb_build_object('report',j.report,'history',j.evidence->'history','comments_sample',
    (select coalesce(jsonb_agg(x),'[]') from (select value as data from jsonb_array_elements(j.evidence->'comments') limit 20) x))
    into result from koc_collections j where j.koc_id=p_koc and j.status='committed' order by j.updated_at desc,j.id limit 1;
  return result;
end $$;

revoke all on function public.koc_collection_list(uuid),public.koc_collection_create(uuid,jsonb),public.koc_collection_decide(uuid,uuid,timestamptz,text,boolean),public.koc_collection_summary(uuid) from public,anon;
grant execute on function public.koc_collection_list(uuid),public.koc_collection_create(uuid,jsonb),public.koc_collection_decide(uuid,uuid,timestamptz,text,boolean),public.koc_collection_summary(uuid) to authenticated;
revoke all on function public.koc_collection_claim(uuid),public.koc_collection_step(uuid,uuid,text,jsonb) from public,anon,authenticated;
grant execute on function public.koc_collection_claim(uuid),public.koc_collection_step(uuid,uuid,text,jsonb) to service_role;
notify pgrst,'reload schema';
commit;
