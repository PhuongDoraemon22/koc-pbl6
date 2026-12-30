-- Human-controlled retraining requests. Does not run jobs, spend money,
-- grant dataset permission, activate models or change campaign workflows.
begin;
create table if not exists public.ai_retraining_requests (
 id uuid primary key default gen_random_uuid(),
 company_id uuid not null references public.companies(id) on delete cascade,
 campaign_id uuid references public.campaigns(id) on delete set null,
 actual_id uuid references public.campaign_actual_results(id) on delete set null,
 requested_by uuid references public.profiles(id) on delete set null,
 task text not null check(task in ('content_category','sentiment','er_forecast')),
 reason text not null check(length(trim(reason)) between 10 and 2000),
 source text not null default 'manual' check(source='manual'),
 threshold_verified boolean not null default false check(not threshold_verified),
 base_model_id uuid references public.ai_model_versions(id) on delete set null,
 dataset_id uuid references public.ai_dataset_snapshots(id) on delete set null,
 new_model_id uuid references public.ai_model_versions(id) on delete set null,
 status text not null default 'requested' check(status in ('requested','in_review','training','completed','rejected','cancelled')),
 reviewer_id uuid references public.profiles(id) on delete set null,
 review_note text not null default '',
 created_at timestamptz not null default clock_timestamp(),
 updated_at timestamptz not null default clock_timestamp()
);
create table if not exists public.ai_retraining_receipts (
 command_id uuid primary key,
 record_id uuid not null references public.ai_retraining_requests(id) on delete cascade,
 actor_id uuid not null references public.profiles(id),
 action text not null,
 payload jsonb not null,
 response jsonb not null,
 created_at timestamptz not null default clock_timestamp()
);
alter table public.ai_retraining_requests enable row level security;
alter table public.ai_retraining_receipts enable row level security;
revoke all on public.ai_retraining_requests,public.ai_retraining_receipts from public,anon,authenticated,service_role;
create index if not exists ai_retraining_company on public.ai_retraining_requests(company_id,created_at desc,id);
create index if not exists ai_retraining_status on public.ai_retraining_requests(status,created_at,id);
create index if not exists ai_retraining_history on public.ai_retraining_receipts(record_id,created_at,command_id);

create or replace function public.ai_retraining_list(p_query jsonb default '{}'::jsonb)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles; page integer; state text; total integer; items jsonb;
begin
 actor:=workspace_actor();
 if actor.role not in ('system_admin','marketing','marketing_manager','business_admin') then raise exception 'workspace_forbidden'; end if;
 if jsonb_typeof(p_query) is distinct from 'object' or p_query-array['page','status']<>'{}'::jsonb then raise exception 'workspace_invalid'; end if;
 page:=coalesce((p_query->>'page')::integer,1);state:=coalesce(p_query->>'status','');
 if page not between 1 and 10000 or state not in ('','requested','in_review','training','completed','rejected','cancelled') then raise exception 'workspace_invalid'; end if;
 select count(*) into total from ai_retraining_requests r where (actor.role='system_admin' or (r.company_id=actor.company_id and (actor.role<>'marketing' or r.requested_by=actor.id or exists(select 1 from campaigns c where c.id=r.campaign_id and c.owner_id=actor.id)))) and (state='' or r.status=state);
 select coalesce(jsonb_agg(item order by created_at desc,id),'[]') into items from (
  select r.id,r.created_at,to_jsonb(r)||jsonb_build_object('campaign_name',c.name,'company_name',co.name,
    'base_model_version',base.version,'new_model_version',trained.version,'requested_by_name',requester.full_name,
    'can_cancel',r.requested_by=actor.id and r.status='requested',
    'history',coalesce((select jsonb_agg(jsonb_build_object('action',h.action,'status',h.response->>'status','actor_id',h.actor_id,'note',h.payload->>'note','created_at',h.created_at) order by h.created_at,h.command_id)
      from ai_retraining_receipts h where h.record_id=r.id),'[]')) item
  from ai_retraining_requests r join companies co on co.id=r.company_id left join campaigns c on c.id=r.campaign_id
  left join ai_model_versions base on base.id=r.base_model_id left join ai_model_versions trained on trained.id=r.new_model_id
  left join profiles requester on requester.id=r.requested_by
  where (actor.role='system_admin' or (r.company_id=actor.company_id and (actor.role<>'marketing' or r.requested_by=actor.id or c.owner_id=actor.id))) and (state='' or r.status=state)
  order by r.created_at desc,r.id limit 20 offset (page-1)*20
 ) selected;
 return jsonb_build_object('items',items,'total',total,'page',page,'page_size',20,'automatic_requests_enabled',false);
end $$;

create or replace function public.ai_retraining_create(p_request uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare actor profiles; existing ai_retraining_receipts; record ai_retraining_requests; c campaigns; actual campaign_actual_results;
 v_campaign uuid; v_actual uuid; task_name text; reason_text text;
begin
 actor:=workspace_actor();
 if actor.role not in ('marketing','marketing_manager') then raise exception 'workspace_forbidden'; end if;
 if p_request is null or jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>5000
   or p_data-array['task','reason','campaign_id','actual_id']<>'{}'::jsonb then raise exception 'workspace_invalid'; end if;
 perform pg_advisory_xact_lock(hashtext('ai-retrain-command:'||p_request::text));
 select * into existing from ai_retraining_receipts where command_id=p_request;
 if found then
  if existing.actor_id<>actor.id or existing.action<>'create' or existing.payload is distinct from p_data then raise exception 'workspace_duplicate'; end if;
  return existing.response;
 end if;
 task_name:=p_data->>'task';reason_text:=trim(coalesce(p_data->>'reason',''));
 v_campaign:=nullif(p_data->>'campaign_id','')::uuid;v_actual:=nullif(p_data->>'actual_id','')::uuid;
 if task_name is null or task_name not in ('content_category','sentiment','er_forecast') or length(reason_text) not between 10 and 2000 then raise exception 'workspace_invalid'; end if;
 if v_campaign is not null then
  select * into c from campaigns where id=v_campaign and company_id=actor.company_id;
  if not found or (actor.role='marketing' and c.owner_id<>actor.id) then raise exception 'workspace_record'; end if;
 end if;
 if v_actual is not null then
  select * into actual from campaign_actual_results a where a.id=v_actual and a.campaign_id=v_campaign and a.company_id=actor.company_id;
  if not found or v_campaign is null or length(trim(coalesce(actual.source,'')))<3 or actual.measured_from is null
    or actual.measured_to is null or actual.measured_from>actual.measured_to or actual.measured_to>current_date then raise exception 'workspace_invalid'; end if;
 end if;
 perform pg_advisory_xact_lock(hashtext('ai-retrain-company:'||actor.company_id::text||':'||task_name));
 if exists(select 1 from ai_retraining_requests r where r.company_id=actor.company_id and r.task=task_name
   and r.campaign_id is not distinct from v_campaign and r.status in ('requested','in_review','training')) then raise exception 'ai_retrain_pending'; end if;
 insert into ai_retraining_requests(company_id,campaign_id,actual_id,requested_by,task,reason,base_model_id)
 values(actor.company_id,v_campaign,v_actual,actor.id,task_name,reason_text,
   (select id from ai_model_versions where task=task_name and status='active' and manifest->>'runtime'='koc-ai-v1' limit 1)) returning * into record;
 insert into ai_retraining_receipts(command_id,record_id,actor_id,action,payload,response) values(p_request,record.id,actor.id,'create',p_data,to_jsonb(record));
 insert into audit_logs(company_id,actor_id,entity_table,entity_id,action) values(actor.company_id,actor.id,'ai_retraining_requests',record.id,'ai_retrain_requested');
 return to_jsonb(record);
end $$;

create or replace function public.ai_retraining_command(p_record uuid,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare actor profiles; existing ai_retraining_receipts; record ai_retraining_requests; model ai_model_versions; target text; note_text text; ds uuid; mid uuid;
begin
 actor:=workspace_actor();
 if p_request is null or p_record is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>5000
  or p_data-array['status','note','dataset_id','new_model_id']<>'{}'::jsonb then raise exception 'workspace_invalid'; end if;
 perform pg_advisory_xact_lock(hashtext('ai-retrain-command:'||p_request::text));
 select * into record from ai_retraining_requests r where r.id=p_record and (actor.role='system_admin' or (r.company_id=actor.company_id and (actor.role<>'marketing' or r.requested_by=actor.id or exists(select 1 from campaigns c where c.id=r.campaign_id and c.owner_id=actor.id)))) for update;
 if not found then raise exception 'workspace_record'; end if;
 select * into existing from ai_retraining_receipts where command_id=p_request;
 if found then
  if existing.actor_id<>actor.id or existing.record_id<>p_record or existing.action<>'update'
    or existing.payload is distinct from (p_data||jsonb_build_object('expected_version',p_version)) then raise exception 'workspace_duplicate'; end if;
  return existing.response;
 end if;
 if record.updated_at is distinct from p_version then raise exception 'workspace_stale'; end if;
 target:=p_data->>'status';note_text:=trim(coalesce(p_data->>'note',''));
 ds:=nullif(p_data->>'dataset_id','')::uuid;mid:=nullif(p_data->>'new_model_id','')::uuid;
 if length(note_text)>2000 or target is null then raise exception 'workspace_invalid'; end if;
 if target='cancelled' then
  if actor.id<>record.requested_by or record.status<>'requested' or ds is not null or mid is not null then raise exception 'workspace_forbidden'; end if;
 else
  if actor.role<>'system_admin' then raise exception 'workspace_forbidden'; end if;
  if not ((record.status='requested' and target in ('in_review','rejected'))
    or (record.status='in_review' and target in ('training','rejected'))
    or (record.status='training' and target in ('completed','rejected'))) then raise exception 'ai_retrain_state'; end if;
  if target in ('rejected','completed') and length(note_text)<10 then raise exception 'workspace_invalid'; end if;
  if target='training' and record.task='content_category' then
   if ds is null or not exists(select 1 from ai_dataset_snapshots s where s.id=ds and s.created_by=actor.id and s.status='ready') then raise exception 'ai_dataset_not_ready'; end if;
  elsif ds is not null then raise exception 'workspace_invalid'; end if;
  if target='completed' then
   select * into model from ai_model_versions m where m.id=mid and m.task=record.task and m.manifest->>'runtime'='koc-ai-v1'
     and m.manifest->>'training_environment'='google_colab' and m.trained_at>=record.created_at and m.trained_at<=now();
   if not found or model.id=record.base_model_id then raise exception 'ai_retrain_model'; end if;
   if record.dataset_id is not null and not exists(select 1 from jsonb_array_elements(model.manifest->'datasets') d where d->>'kind'='approved_snapshot' and d->>'id'=record.dataset_id::text) then raise exception 'ai_retrain_model'; end if;
   if exists(select 1 from jsonb_array_elements(model.manifest->'datasets') d where d->>'kind'='approved_snapshot'
     and not exists(select 1 from ai_dataset_snapshots s where s.id::text=d->>'id' and s.status='ready' and s.snapshot_digest=d->>'snapshot_digest')) then raise exception 'ai_dataset_not_ready'; end if;
  elsif mid is not null then raise exception 'workspace_invalid'; end if;
 end if;
 update ai_retraining_requests set status=target,review_note=note_text,reviewer_id=case when actor.role='system_admin' then actor.id else reviewer_id end,
  dataset_id=coalesce(ds,dataset_id),new_model_id=coalesce(mid,new_model_id),updated_at=clock_timestamp() where id=record.id returning * into record;
 insert into ai_retraining_receipts(command_id,record_id,actor_id,action,payload,response)
 values(p_request,record.id,actor.id,'update',p_data||jsonb_build_object('expected_version',p_version),to_jsonb(record));
 insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,reason) values(record.company_id,actor.id,'ai_retraining_requests',record.id,'ai_retrain_'||target,note_text);
 return to_jsonb(record);
end $$;
revoke all on function public.ai_retraining_list(jsonb),public.ai_retraining_create(uuid,jsonb),public.ai_retraining_command(uuid,uuid,timestamptz,jsonb) from public,anon,authenticated,service_role;
grant execute on function public.ai_retraining_list(jsonb),public.ai_retraining_create(uuid,jsonb),public.ai_retraining_command(uuid,uuid,timestamptz,jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
