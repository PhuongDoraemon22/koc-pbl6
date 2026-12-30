-- Authenticated AI inference, model registry and evidence. Run after 020.
-- Does not grant training permission to raw sources or modify approved datasets.
begin;
alter table public.ai_model_versions add column if not exists manifest jsonb not null default '{}'::jsonb;
alter table public.ai_model_versions add column if not exists artifact_sha256 text;
create unique index if not exists ai_one_active_runtime_task on public.ai_model_versions(task)
  where status='active' and manifest->>'runtime'='koc-ai-v1';

create table if not exists public.ai_assistance_events (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id),
  actor_id uuid not null references public.profiles(id),
  campaign_id uuid references public.campaigns(id) on delete set null,
  task text not null check(task in ('recommend','analyze_koc','optimize','content_check','memory','forecast')),
  model_versions jsonb not null default '{}'::jsonb,
  result_summary jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
alter table public.ai_assistance_events enable row level security;
revoke all on public.ai_assistance_events from public,anon,authenticated,service_role;
create index if not exists ai_assistance_events_company on public.ai_assistance_events(company_id,created_at desc);

create or replace function public.ai_runtime_models(p_admin boolean default false)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles;
begin
  actor:=workspace_actor();
  if p_admin and actor.role<>'system_admin' then raise exception 'workspace_forbidden'; end if;
  return coalesce((select jsonb_agg(to_jsonb(m)||jsonb_build_object('sources_ready',not exists (
        select 1 from jsonb_array_elements(coalesce(m.manifest->'datasets','[]')) d
        where d->>'kind'='approved_snapshot' and not exists (
          select 1 from ai_dataset_snapshots s where s.id::text=d->>'id' and s.status='ready'
            and s.snapshot_digest=d->>'snapshot_digest'))) order by m.created_at desc,m.id) from ai_model_versions m
    where m.manifest->>'runtime'='koc-ai-v1' and (p_admin or m.status='active')
      and (p_admin or not exists (
        select 1 from jsonb_array_elements(coalesce(m.manifest->'datasets','[]')) d
        where d->>'kind'='approved_snapshot' and not exists (
          select 1 from ai_dataset_snapshots s where s.id::text=d->>'id' and s.status='ready'
            and s.snapshot_digest=d->>'snapshot_digest')))), '[]');
end $$;

create or replace function public.ai_runtime_register(p_manifest jsonb,p_sha256 text)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare actor profiles; item jsonb; result ai_model_versions;
begin
  actor:=koc_import_actor();
  if jsonb_typeof(p_manifest) is distinct from 'object' or length(p_manifest::text)>100000
    or p_sha256!~'^[0-9a-f]{64}$' or p_manifest->>'runtime'<>'koc-ai-v1'
    or p_manifest->>'task' not in ('content_category','sentiment','er_forecast')
    or p_manifest->>'run_id'!~'^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$'
    or p_manifest->>'data_kind' in ('synthetic_smoke_test','synthetic','demo')
    or coalesce(jsonb_array_length(p_manifest->'datasets'),0)=0 then raise exception 'workspace_invalid'; end if;
  for item in select * from jsonb_array_elements(p_manifest->'datasets') loop
    if item->>'kind'='approved_snapshot' then
      if not exists(select 1 from ai_dataset_snapshots s where s.id::text=item->>'id' and s.created_by=actor.id
        and s.status='ready' and s.snapshot_digest=item->>'snapshot_digest') then raise exception 'ai_dataset_not_ready'; end if;
    elsif item->>'kind'='public_research_dataset' then
      if length(coalesce(item->>'source_url',''))<12 or length(coalesce(item->>'license_note',''))<5 then raise exception 'workspace_invalid'; end if;
    else raise exception 'workspace_invalid'; end if;
  end loop;
  select * into result from ai_model_versions where name='KOC.AI '||(p_manifest->>'task') and version=p_manifest->>'run_id' for update;
  if found then
    if result.artifact_sha256 is distinct from p_sha256 then raise exception 'workspace_duplicate'; end if;
    return to_jsonb(result);
  end if;
  insert into ai_model_versions(name,task,algorithm,version,status,artifact_uri,metrics,trained_at,created_by,manifest,artifact_sha256)
    values('KOC.AI '||(p_manifest->>'task'),p_manifest->>'task',p_manifest->>'algorithm',p_manifest->>'run_id','evaluating',
      'local://deployed/'||(p_manifest->>'task')||'/'||(p_manifest->>'run_id')||'.json',
      coalesce(p_manifest->'evaluation','{}'),(p_manifest->>'trained_at')::timestamptz,actor.id,p_manifest,p_sha256) returning * into result;
  insert into ai_training_runs(dataset_id,model_version_id,status,parameters,metrics,started_at,finished_at,requested_by)
    values((select s.id from ai_dataset_snapshots s where s.id::text=p_manifest->'datasets'->0->>'id'),result.id,'succeeded',
      jsonb_build_object('runtime',p_manifest->>'training_environment','artifact_schema',p_manifest->>'artifact_schema'),
      coalesce(p_manifest->'evaluation','{}'),result.trained_at,now(),actor.id);
  return to_jsonb(result);
end $$;

create or replace function public.ai_runtime_activate(p_model uuid,p_active boolean,p_allow_pilot boolean default false)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare actor profiles; model ai_model_versions; item jsonb;
begin
  actor:=koc_import_actor();
  -- Serialize switches per task, including the no-active-model case.
  perform pg_advisory_xact_lock(hashtext('koc-ai-runtime-activation'));
  select * into model from ai_model_versions where id=p_model and manifest->>'runtime'='koc-ai-v1' for update;
  if not found then raise exception 'workspace_record'; end if;
  if p_active then
    if model.task='er_forecast' and model.manifest->>'beats_validation_baseline' is distinct from 'true' then raise exception 'workspace_invalid'; end if;
    if coalesce(model.manifest->>'quality_tier','pilot')<>'validated' and not p_allow_pilot then raise exception 'workspace_invalid'; end if;
    for item in select * from jsonb_array_elements(coalesce(model.manifest->'datasets','[]')) loop
      if item->>'kind'='approved_snapshot' and not exists(select 1 from ai_dataset_snapshots s where s.id::text=item->>'id'
        and s.status='ready' and s.snapshot_digest=item->>'snapshot_digest') then raise exception 'ai_dataset_not_ready'; end if;
    end loop;
    update ai_model_versions set status='archived' where task=model.task and status='active' and manifest->>'runtime'='koc-ai-v1';
    update ai_model_versions set status='active',activated_at=now() where id=model.id;
  else update ai_model_versions set status='archived' where id=model.id;
  end if;
  insert into audit_logs(actor_id,action,entity_table,entity_id,after_data)
    values(actor.id,case when p_active then 'ai_model_activate' else 'ai_model_deactivate' end,'ai_model_versions',model.id,
      jsonb_build_object('version',model.version,'allow_pilot',p_allow_pilot));
  return (select to_jsonb(m) from ai_model_versions m where id=model.id);
end $$;

create or replace function public.ai_koc_corpus(p_campaign uuid default null,p_ids uuid[] default null,p_limit integer default 100)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles; campaign campaigns; result jsonb;
begin
  actor:=workspace_actor();
  if actor.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  if p_limit not between 1 and 200 or coalesce(cardinality(p_ids),0)>100 then raise exception 'workspace_invalid'; end if;
  if p_campaign is not null then
    select * into campaign from campaigns where id=p_campaign and company_id=actor.company_id;
    if not found then raise exception 'workspace_record'; end if;
  end if;
  with selected as materialized (
    select k.* from koc_profiles k where k.metadata->>'is_demo' is distinct from 'true'
      and (p_ids is null or k.id=any(p_ids))
      and not exists(select 1 from koc_preferences pref where pref.user_id=actor.id and pref.koc_id=k.id and pref.hidden)
    order by k.id limit p_limit
  ), raw_posts as materialized (
    select h.koc_id,h.post_key,h.published_at,h.observed_at,h.data->>'caption' caption,
      h.data->>'source_url' source_url,h.id from koc_content_history h join selected s on s.id=h.koc_id
      where h.observed_at<=now() and h.published_at<=h.observed_at and h.published_at>=now()-interval '365 days'
        and h.data->>'is_demo' is distinct from 'true'
    union all
    select p.koc_id,p.post_key,p.published_at,p.observed_at,p.caption,p.source_url,p.id from koc_posts p join selected s on s.id=p.koc_id
      where p.observed_at<=now() and p.published_at<=p.observed_at and p.published_at>=now()-interval '365 days'
  ), posts as materialized (
    select distinct on(koc_id,post_key) * from raw_posts where length(trim(coalesce(caption,'')))>=5
      and source_url like 'https://www.tiktok.com/@%'
    order by koc_id,post_key,observed_at desc,id
  ), comments as materialized (
    select distinct on(c.koc_id,c.comment_key) c.* from koc_comment_observations c join selected s on s.id=c.koc_id
      where c.observed_at<=now() and c.published_at<=c.observed_at and c.published_at>=now()-interval '90 days'
        and c.data->>'is_demo' is distinct from 'true'
    order by c.koc_id,c.comment_key,c.observed_at desc,c.id
  )
  select jsonb_build_object('as_of',now(),'campaign',case when campaign.id is null then null else to_jsonb(campaign) end,
    'policies',coalesce((select policies from platform_settings where singleton),'{}'),
    'brand',(select to_jsonb(b) from brands b where b.id=campaign.brand_id and b.company_id=actor.company_id),
    'profiles',coalesce((select jsonb_agg(jsonb_build_object('id',s.id,'display_name',s.display_name,'handle',s.handle,
      'platform',s.platform,'categories',s.categories,'follower_count',s.follower_count,'fee_million',
      coalesce((select coalesce(ck.final_fee_million,ck.offered_fee_million,ck.quoted_fee_million) from campaign_kocs ck
        join companies tenant on tenant.id=ck.company_id
        where ck.company_id=actor.company_id and ck.campaign_id=campaign.id and ck.koc_id=s.id
          and tenant.metadata->>'is_demo' is distinct from 'true'
          and campaign.metadata->>'is_demo' is distinct from 'true'),s.avg_fee_million),
      'bio',s.metadata->>'bio','profile_url',case when s.platform='TikTok' and s.handle~'^[A-Za-z0-9._]+$'
        then 'https://www.tiktok.com/@'||s.handle end,
      'posts',coalesce((select jsonb_agg(to_jsonb(p)-'koc_id'-'id' order by p.published_at desc,p.post_key)
        from (select * from posts p where p.koc_id=s.id order by published_at desc,post_key limit 50) p),'[]'),
      'post_count_365d',(select count(*) from posts p where p.koc_id=s.id),
      'comments',coalesce((select jsonb_agg(jsonb_build_object('id',c.id,'post_key',c.post_key,'text',c.data->>'text',
        'published_at',c.published_at,'observed_at',c.observed_at,'source_url',c.data->>'source_url') order by c.published_at desc,c.id)
        from (select * from comments c where c.koc_id=s.id order by published_at desc,id limit 100) c),'[]')) order by s.id) from selected s),'[]'),
    'total_eligible',(select count(*) from koc_profiles k where k.metadata->>'is_demo' is distinct from 'true'
      and (p_ids is null or k.id=any(p_ids))
      and not exists(select 1 from koc_preferences pref where pref.user_id=actor.id and pref.koc_id=k.id and pref.hidden)),
    'source_limit',p_limit,'history_complete',false) into result;
  return result;
end $$;

create or replace function public.ai_memory_documents()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles;
begin
  actor:=workspace_actor(); if actor.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  return coalesce((select jsonb_agg(to_jsonb(d) order by d.updated_at desc,d.id) from (
    select c.id,c.name,c.brief,c.status::text status,c.updated_at,
      (coalesce(c.metadata->>'is_demo','false')='true' or coalesce(tenant.metadata->>'is_demo','false')='true') is_demo,
      '#/campaigns/'||c.id||'/overview' url,
      coalesce((select jsonb_agg(jsonb_build_object('source',r.source,'views',r.views,'engagements',r.engagements,
        'measured_from',r.measured_from,'measured_to',r.measured_to)) from campaign_actual_results r
        where r.company_id=actor.company_id and r.campaign_id=c.id and nullif(btrim(r.source),'') is not null
          and r.measured_from is not null and r.measured_to>=r.measured_from
          and r.measured_to<=(now() at time zone 'Asia/Ho_Chi_Minh')::date),'[]') results
    from campaigns c join companies tenant on tenant.id=c.company_id
    where c.company_id=actor.company_id order by c.updated_at desc,c.id limit 100) d),'[]');
end $$;

create or replace function public.ai_assistance_log(p_task text,p_campaign uuid,p_models jsonb,p_summary jsonb)
returns uuid language plpgsql security definer set search_path=public,pg_temp as $$
declare actor profiles; event_id uuid;
begin
  actor:=workspace_actor(); if actor.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  if p_campaign is not null and not exists(select 1 from campaigns where id=p_campaign and company_id=actor.company_id) then raise exception 'workspace_record'; end if;
  if length(p_summary::text)>5000 or length(p_models::text)>3000 then raise exception 'workspace_invalid'; end if;
  insert into ai_assistance_events(company_id,actor_id,campaign_id,task,model_versions,result_summary)
    values(actor.company_id,actor.id,p_campaign,p_task,p_models,p_summary) returning id into event_id;
  return event_id;
end $$;

revoke all on function public.ai_runtime_models(boolean),public.ai_runtime_register(jsonb,text),
  public.ai_runtime_activate(uuid,boolean,boolean),public.ai_koc_corpus(uuid,uuid[],integer),public.ai_memory_documents(),
  public.ai_assistance_log(text,uuid,jsonb,jsonb) from public,anon;
grant execute on function public.ai_runtime_models(boolean),public.ai_runtime_register(jsonb,text),
  public.ai_runtime_activate(uuid,boolean,boolean),public.ai_koc_corpus(uuid,uuid[],integer),public.ai_memory_documents(),
  public.ai_assistance_log(text,uuid,jsonb,jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
