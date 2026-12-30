-- Frozen server forecasts, source-matched outcomes and weekly retraining flags.
-- Run after 026. No synthetic history, model training or automatic activation.
begin;
alter table public.ai_retraining_requests drop constraint if exists ai_retraining_requests_source_check;
alter table public.ai_retraining_requests drop constraint if exists ai_retraining_requests_threshold_verified_check;
alter table public.ai_retraining_requests add constraint ai_retraining_requests_source_check check(source in ('manual','automatic'));
alter table public.ai_retraining_requests add constraint ai_retraining_requests_threshold_verified_check
 check((source='manual' and not threshold_verified) or (source='automatic' and threshold_verified));
alter table public.ai_retraining_requests add column if not exists automatic_evidence jsonb;

create table if not exists public.ai_forecast_snapshots (
 id uuid primary key default gen_random_uuid(),
 company_id uuid not null references public.companies(id),campaign_id uuid not null references public.campaigns(id),
 campaign_koc_id uuid not null references public.campaign_kocs(id),model_id uuid not null references public.ai_model_versions(id),
 event_id uuid not null references public.ai_assistance_events(id),
 metric text not null check(metric in ('er_percent','views','engagements','clicks')),
 prediction numeric not null check(prediction>=0 and prediction<1e15),
 lower_bound numeric not null check(lower_bound>=0),upper_bound numeric not null check(upper_bound>=lower_bound and upper_bound<1e15),
 measured_from date not null,measured_to date not null check(measured_to=measured_from+6),
 features_as_of timestamptz not null,features jsonb not null,created_at timestamptz not null default clock_timestamp(),
 check(prediction between lower_bound and upper_bound),
 unique(company_id,campaign_koc_id,model_id,metric,measured_from,measured_to)
);
create table if not exists public.ai_forecast_outcomes (
 prediction_id uuid primary key references public.ai_forecast_snapshots(id),
 actual_id uuid not null references public.koc_performance_results(id),actual_value numeric not null check(actual_value>=0),
 source text not null,paired_at timestamptz not null default clock_timestamp()
);
create table if not exists public.ai_monitoring_policies (
 company_id uuid primary key references public.companies(id),
 deviation_threshold numeric not null default .09 check(deviation_threshold between .01 and 1),
 mape_threshold numeric not null default .10 check(mape_threshold between .01 and 1),
 coverage_threshold numeric not null default .70 check(coverage_threshold between .1 and .99),
 min_weekly_samples integer not null default 5 check(min_weekly_samples between 1 and 1000),
 updated_by uuid not null references public.profiles(id),updated_at timestamptz not null default clock_timestamp()
);
create table if not exists public.ai_monitoring_alerts (
 id uuid primary key default gen_random_uuid(),company_id uuid not null references public.companies(id),
 model_id uuid not null references public.ai_model_versions(id),metric text not null,week_start date not null,
 request_id uuid references public.ai_retraining_requests(id),evidence jsonb not null,
 created_at timestamptz not null default clock_timestamp(),unique(company_id,model_id,metric,week_start)
);
create table if not exists public.ai_monitoring_policy_receipts (
 id uuid primary key,actor_id uuid not null references public.profiles(id),payload jsonb not null,response jsonb not null
);
alter table public.ai_forecast_snapshots enable row level security;
alter table public.ai_forecast_outcomes enable row level security;
alter table public.ai_monitoring_policies enable row level security;
alter table public.ai_monitoring_alerts enable row level security;
alter table public.ai_monitoring_policy_receipts enable row level security;
revoke all on public.ai_forecast_snapshots,public.ai_forecast_outcomes,public.ai_monitoring_policies,public.ai_monitoring_alerts,public.ai_monitoring_policy_receipts from public,anon,authenticated,service_role;
create index if not exists ai_forecast_company_period on public.ai_forecast_snapshots(company_id,measured_to,model_id);

-- Only the backend service may persist numerical model output. Browser callers
-- cannot supply forecasts or use an entered scenario as a model prediction.
create or replace function public.ai_monitoring_record(p_actor uuid,p_event uuid,p_rows jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare actor profiles; event ai_assistance_events; row jsonb; c campaigns; member campaign_kocs; model ai_model_versions; n integer:=0; first_day date; last_day date;
begin
 select * into actor from profiles where id=p_actor and is_active;
 if not found or actor.role not in ('marketing','marketing_manager','business_admin') then raise exception 'workspace_forbidden'; end if;
 select * into event from ai_assistance_events where id=p_event and actor_id=actor.id and company_id=actor.company_id and task='forecast';
 if not found or jsonb_typeof(p_rows) is distinct from 'array' or jsonb_array_length(p_rows) not between 1 and 30 or length(p_rows::text)>1000000 then raise exception 'workspace_invalid'; end if;
 select * into c from campaigns where id=event.campaign_id and company_id=actor.company_id;
 if not found or coalesce(c.metadata->>'is_demo','false')='true' then raise exception 'ai_monitoring_demo'; end if;
 first_day:=c.start_date;last_day:=c.end_date;
 if first_day is null or last_day<>first_day+6 or (first_day::timestamp at time zone 'Asia/Ho_Chi_Minh')<=clock_timestamp() then raise exception 'ai_monitoring_period'; end if;
 for row in select value from jsonb_array_elements(p_rows) loop
  if row-array['koc_id','model_id','prediction','lower','upper','features_as_of','features']<>'{}'::jsonb then raise exception 'workspace_invalid'; end if;
  select * into member from campaign_kocs where campaign_id=c.id and koc_id=(row->>'koc_id')::uuid;
  if not found then raise exception 'workspace_record'; end if;
  select * into model from ai_model_versions where id=(row->>'model_id')::uuid and task='er_forecast' and status='active'
    and manifest->>'runtime'='koc-ai-v1' and version=event.model_versions->>'er_forecast';
  if not found then raise exception 'ai_monitoring_model'; end if;
  if (row->>'features_as_of')::timestamptz>clock_timestamp() or jsonb_typeof(row->'features')<>'object'
    or (row->'features'->>'historical_post_count')::integer<10 then raise exception 'workspace_invalid'; end if;
  insert into ai_forecast_snapshots(company_id,campaign_id,campaign_koc_id,model_id,event_id,metric,prediction,lower_bound,upper_bound,measured_from,measured_to,features_as_of,features)
  values(c.company_id,c.id,member.id,model.id,event.id,'er_percent',(row->>'prediction')::numeric,(row->>'lower')::numeric,(row->>'upper')::numeric,first_day,last_day,(row->>'features_as_of')::timestamptz,row->'features')
  on conflict(company_id,campaign_koc_id,model_id,metric,measured_from,measured_to) do nothing;
  if found then n:=n+1;end if;
 end loop;
 return jsonb_build_object('recorded',n,'first_forecast_per_model_period_is_frozen',true);
end $$;

create or replace view public.ai_monitoring_weekly as
 select p.company_id,p.model_id,p.metric,date_trunc('week',p.measured_to::timestamp)::date week_start,
 count(*)::integer samples,count(*) filter(where o.actual_value>0)::integer mape_samples,
 avg(abs(o.actual_value-p.prediction)/nullif(o.actual_value,0)) mape,
 avg((o.actual_value-p.prediction)/nullif(p.prediction,0)) bias,
 avg(case when o.actual_value between p.lower_bound and p.upper_bound then 1.0 else 0.0 end) coverage
 from ai_forecast_snapshots p join ai_forecast_outcomes o on o.prediction_id=p.id
 group by p.company_id,p.model_id,p.metric,date_trunc('week',p.measured_to::timestamp)::date;
revoke all on public.ai_monitoring_weekly from public,anon,authenticated,service_role;

create or replace function public.ai_monitoring_tick()
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare pair record; series record; policy record; request uuid; evidence jsonb; mape_weeks integer; coverage_weeks integer;
 paired integer:=0; alerts integer:=0; created integer:=0; latest_week date:=(date_trunc('week',now() at time zone 'Asia/Ho_Chi_Minh')::date-7);
begin
 perform pg_advisory_xact_lock(7642176027);
 -- Freeze the first valid exact-period source measurement. Never sum overlapping
 -- measurements or pair a later model output with an already known result.
 for pair in select p.id prediction_id,a.id actual_id,a.source,
  case p.metric when 'er_percent' then 100.0*(a.likes::numeric+a.comments+a.shares+a.saves)/nullif(a.views,0)
       when 'views' then a.views::numeric when 'engagements' then (a.likes::numeric+a.comments+a.shares+a.saves) when 'clicks' then a.clicks::numeric end actual_value
  from ai_forecast_snapshots p join campaigns c on c.id=p.campaign_id join lateral (
   select r.* from koc_performance_results r where r.company_id=p.company_id and r.campaign_koc_id=p.campaign_koc_id
    and r.measured_from=p.measured_from and r.measured_to=p.measured_to
    and length(trim(coalesce(r.source,'')))>=3 and r.measured_to<(now() at time zone 'Asia/Ho_Chi_Minh')::date
    and r.created_at>=p.created_at and p.created_at<(r.measured_from::timestamp at time zone 'Asia/Ho_Chi_Minh')
    and (p.metric<>'er_percent' or (r.views>0 and r.likes>=0 and r.comments>=0 and r.shares>=0 and r.saves>=0))
    order by r.created_at,r.id limit 1
  ) a on true where not exists(select 1 from ai_forecast_outcomes o where o.prediction_id=p.id) and coalesce(c.metadata->>'is_demo','false')<>'true'
 loop
  if pair.actual_value is not null and pair.actual_value>=0 then
   insert into ai_forecast_outcomes(prediction_id,actual_id,actual_value,source) values(pair.prediction_id,pair.actual_id,pair.actual_value,pair.source) on conflict do nothing;
   if found then paired:=paired+1;end if;
  end if;
 end loop;
 for series in select distinct w.company_id,w.model_id,w.metric,m.task from ai_monitoring_weekly w
  join ai_model_versions m on m.id=w.model_id and m.status='active' join companies c on c.id=w.company_id and c.status='active'
 loop
  select coalesce(p.mape_threshold,.10) mape_threshold,coalesce(p.coverage_threshold,.70) coverage_threshold,coalesce(p.min_weekly_samples,5) min_weekly_samples
   into policy from (select 1) seed left join ai_monitoring_policies p on p.company_id=series.company_id;
  select count(*) into mape_weeks from ai_monitoring_weekly w where w.company_id=series.company_id and w.model_id=series.model_id and w.metric=series.metric
   and w.week_start in (latest_week,latest_week-7,latest_week-14) and w.mape_samples>=policy.min_weekly_samples and w.mape>policy.mape_threshold;
  select count(*) into coverage_weeks from ai_monitoring_weekly w where w.company_id=series.company_id and w.model_id=series.model_id and w.metric=series.metric
   and w.week_start in (latest_week,latest_week-7,latest_week-14,latest_week-21) and w.samples>=policy.min_weekly_samples and w.coverage<policy.coverage_threshold;
  if mape_weeks<3 and coverage_weeks<4 then continue;end if;
  if exists(select 1 from ai_monitoring_alerts a where a.company_id=series.company_id and a.model_id=series.model_id and a.metric=series.metric and a.week_start=latest_week) then continue;end if;
  evidence:=jsonb_build_object('model_id',series.model_id,'metric',series.metric,'latest_complete_week',latest_week,'mape_weeks',mape_weeks,'coverage_weeks',coverage_weeks,
    'mape_threshold',policy.mape_threshold,'coverage_threshold',policy.coverage_threshold,'min_weekly_samples',policy.min_weekly_samples,
    'weeks',(select jsonb_agg(to_jsonb(w) order by w.week_start) from ai_monitoring_weekly w where w.company_id=series.company_id and w.model_id=series.model_id and w.metric=series.metric and w.week_start between latest_week-21 and latest_week));
  perform pg_advisory_xact_lock(hashtext('ai-retrain-company:'||series.company_id::text||':'||series.task));
  select id into request from ai_retraining_requests r where r.company_id=series.company_id and r.task=series.task and r.campaign_id is null and r.status in ('requested','in_review','training') order by r.created_at limit 1;
  if request is null then
   insert into ai_retraining_requests(company_id,task,reason,source,threshold_verified,base_model_id,automatic_evidence)
    values(series.company_id,series.task,'Sai lệch dự báo vượt ngưỡng trên các tuần đầy đủ có bản đo đúng kỳ. Admin cần đối chiếu bằng chứng trước khi quyết định train.','automatic',true,series.model_id,evidence) returning id into request;
   created:=created+1;
   insert into audit_logs(company_id,entity_table,entity_id,action,after_data) values(series.company_id,'ai_retraining_requests',request,'ai_retrain_automatic_requested',evidence);
  end if;
  insert into ai_monitoring_alerts(company_id,model_id,metric,week_start,request_id,evidence) values(series.company_id,series.model_id,series.metric,latest_week,request,evidence);
  alerts:=alerts+1;
 end loop;
 return jsonb_build_object('paired_outcomes',paired,'new_alerts',alerts,'new_requests',created,'automatic_training',false);
end $$;

create or replace function public.ai_monitoring_list(p_company uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles; company uuid; weeks jsonb; items jsonb; alerts jsonb; policy jsonb; companies jsonb;
begin
 actor:=workspace_actor();
 if actor.role not in ('system_admin','marketing','marketing_manager','business_admin') then raise exception 'workspace_forbidden';end if;
 if actor.role<>'system_admin' and actor.company_id is null then raise exception 'workspace_forbidden';end if;
 company:=case when actor.role='system_admin' then p_company else actor.company_id end;
 if actor.role<>'system_admin' and p_company is not null and p_company is distinct from actor.company_id then raise exception 'workspace_forbidden';end if;
 select coalesce(jsonb_agg(to_jsonb(w)||jsonb_build_object('model_version',m.version) order by w.week_start desc,m.version,w.metric),'[]') into weeks
 from ai_monitoring_weekly w join ai_model_versions m on m.id=w.model_id where (company is null or w.company_id=company)
 and actor.role<>'marketing';
 -- Marketing only sees its own campaigns, recomputed from the frozen pairs.
 if actor.role='marketing' then
  select coalesce(jsonb_agg(to_jsonb(w) order by w.week_start desc),'[]') into weeks from (
   select p.model_id,m.version model_version,p.metric,date_trunc('week',p.measured_to::timestamp)::date week_start,count(*) samples,
    count(*) filter(where o.actual_value>0) mape_samples,avg(abs(o.actual_value-p.prediction)/nullif(o.actual_value,0)) mape,
    avg((o.actual_value-p.prediction)/nullif(p.prediction,0)) bias,
    avg(case when o.actual_value between p.lower_bound and p.upper_bound then 1.0 else 0.0 end) coverage
   from ai_forecast_snapshots p join ai_forecast_outcomes o on o.prediction_id=p.id join campaigns c on c.id=p.campaign_id join ai_model_versions m on m.id=p.model_id
   where p.company_id=company and c.owner_id=actor.id group by p.model_id,m.version,p.metric,date_trunc('week',p.measured_to::timestamp)::date
  ) w;
 end if;
 select coalesce(jsonb_agg(item order by created_at desc),'[]') into items from (
  select p.created_at,to_jsonb(p)-'features'||jsonb_build_object('model_version',m.version,'campaign_name',c.name,'actual_value',o.actual_value,'source',o.source,
    'actual_id',o.actual_id,'relative_error',(o.actual_value-p.prediction)/nullif(p.prediction,0),
    'outside_interval',case when o.prediction_id is not null then not(o.actual_value between p.lower_bound and p.upper_bound) else null end) item
  from ai_forecast_snapshots p join campaigns c on c.id=p.campaign_id join ai_model_versions m on m.id=p.model_id left join ai_forecast_outcomes o on o.prediction_id=p.id
  where (company is null or p.company_id=company) and (actor.role<>'marketing' or c.owner_id=actor.id) order by p.created_at desc limit 100
 ) selected;
 select coalesce(jsonb_agg(to_jsonb(a) order by a.created_at desc),'[]') into alerts from ai_monitoring_alerts a
 where (company is null or a.company_id=company) and actor.role<>'marketing';
 select jsonb_build_object('company_id',company,'deviation_threshold',coalesce(p.deviation_threshold,.09),'mape_threshold',coalesce(p.mape_threshold,.10),
  'coverage_threshold',coalesce(p.coverage_threshold,.70),'min_weekly_samples',coalesce(p.min_weekly_samples,5),'updated_at',p.updated_at) into policy
 from (select 1) seed left join ai_monitoring_policies p on p.company_id=company;
 select coalesce(jsonb_agg(jsonb_build_object('id',c.id,'name',c.name) order by c.name),'[]') into companies from public.companies c where actor.role='system_admin' and c.status='active';
 return jsonb_build_object('weeks',weeks,'items',items,'alerts',alerts,'policy',policy,'companies',companies,'automatic_requests_enabled',true,
  'automatic_training',false,'metric_note','MAPE bỏ Actual=0; Bias bỏ Predicted=0; không coi tuần thiếu mẫu là tuần đạt.');
end $$;

create or replace function public.ai_monitoring_policy_save(p_request uuid,p_company uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare actor profiles; old ai_monitoring_policies; receipt ai_monitoring_policy_receipts; result jsonb; payload jsonb;
begin
 actor:=workspace_actor();if actor.role<>'system_admin' then raise exception 'workspace_forbidden';end if;
 if p_request is null or p_company is null or not exists(select 1 from companies where id=p_company and status='active')
  or jsonb_typeof(p_data) is distinct from 'object' or p_data-array['deviation_threshold','mape_threshold','coverage_threshold','min_weekly_samples']<>'{}'::jsonb then raise exception 'workspace_invalid';end if;
 payload:=jsonb_build_object('company_id',p_company,'version',p_version,'data',p_data);
 perform pg_advisory_xact_lock(hashtext('ai-monitor-policy:'||p_company::text));
 select * into receipt from ai_monitoring_policy_receipts where id=p_request;
 if found then
  if receipt.actor_id<>actor.id or receipt.payload is distinct from payload then raise exception 'workspace_duplicate';end if;
  return receipt.response;
 end if;
 select * into old from ai_monitoring_policies where company_id=p_company for update;
 if old.updated_at is distinct from p_version then raise exception 'workspace_stale';end if;
 insert into ai_monitoring_policies(company_id,deviation_threshold,mape_threshold,coverage_threshold,min_weekly_samples,updated_by)
 values(p_company,(p_data->>'deviation_threshold')::numeric,(p_data->>'mape_threshold')::numeric,(p_data->>'coverage_threshold')::numeric,(p_data->>'min_weekly_samples')::integer,actor.id)
 on conflict(company_id) do update set deviation_threshold=excluded.deviation_threshold,mape_threshold=excluded.mape_threshold,coverage_threshold=excluded.coverage_threshold,min_weekly_samples=excluded.min_weekly_samples,updated_by=actor.id,updated_at=clock_timestamp() returning to_jsonb(ai_monitoring_policies.*) into result;
 insert into ai_monitoring_policy_receipts values(p_request,actor.id,payload,result);
 insert into audit_logs(actor_id,company_id,entity_table,entity_id,action,after_data) values(actor.id,p_company,'ai_monitoring_policies',p_company,'ai_monitoring_policy_saved',result);
 return result;
end $$;
revoke all on function public.ai_monitoring_record(uuid,uuid,jsonb),public.ai_monitoring_tick(),public.ai_monitoring_list(uuid),public.ai_monitoring_policy_save(uuid,uuid,timestamptz,jsonb) from public,anon,authenticated,service_role;
grant execute on function public.ai_monitoring_record(uuid,uuid,jsonb),public.ai_monitoring_tick() to service_role;
grant execute on function public.ai_monitoring_list(uuid),public.ai_monitoring_policy_save(uuid,uuid,timestamptz,jsonb) to authenticated;
do $$ begin
 execute replace(pg_get_functiondef('public.ai_retraining_list(jsonb)'::regprocedure),'''automatic_requests_enabled'', false','''automatic_requests_enabled'', true');
 -- pg_get_functiondef retains the original function body's spacing.
 execute replace(pg_get_functiondef('public.ai_retraining_list(jsonb)'::regprocedure),'''automatic_requests_enabled'',false','''automatic_requests_enabled'',true');
end $$;
notify pgrst,'reload schema';
commit;
