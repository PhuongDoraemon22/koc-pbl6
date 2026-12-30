-- Scenario workbench after 010. Manual cost assumptions only; no AI/demo rows.
begin;
create or replace function public.scenario_costs(p_budget numeric,p_plan jsonb)
returns jsonb language sql immutable set search_path=public,pg_temp as $$
  with lines as (
    select (p_plan->>'large_count')::int as n,(p_plan->>'large_fee_million')::numeric as fee
    union all select (p_plan->>'medium_count')::int,(p_plan->>'medium_fee_million')::numeric
    union all select (p_plan->>'micro_count')::int,(p_plan->>'micro_fee_million')::numeric
  ), fees as (
    select case when bool_or(n>0 and fee is null) then null else coalesce(sum(n*coalesce(fee,0)),0) end as amount from lines
  )
  select jsonb_build_object('fees',f.amount,'production',(p_plan->>'production_cost_million')::numeric,
    'ads',round(p_budget*coalesce((p_plan->>'ads_percent')::numeric,0)/100,2),
    'total',f.amount+(p_plan->>'production_cost_million')::numeric+round(p_budget*coalesce((p_plan->>'ads_percent')::numeric,0)/100,2),
    'koc_cap',round(p_budget*(p_plan->>'koc_percent')::numeric/100,2)) from fees f
$$;
revoke all on function public.scenario_costs(numeric,jsonb) from public,anon,authenticated;

-- Enforce the original three-option limit even through the older public RPC.
create or replace function public.guard_scenario_count()
returns trigger language plpgsql security definer set search_path=public,pg_temp as $$
begin
  perform 1 from campaigns where id=new.campaign_id for update;
  if (select count(*) from campaign_scenarios where campaign_id=new.campaign_id)>=3 then raise exception 'campaign_scenario_limit'; end if;
  return new;
end $$;
drop trigger if exists scenario_count_guard on public.campaign_scenarios;
create trigger scenario_count_guard before insert on public.campaign_scenarios for each row execute function public.guard_scenario_count();
revoke all on function public.guard_scenario_count() from public,anon,authenticated;

create or replace function public.campaign_scenario_command(p_campaign uuid,p_action text,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; c campaigns; rec campaign_commands; s campaign_scenarios; rid uuid; amount numeric; field text; value numeric; plan jsonb; costs jsonb; before_state jsonb; result jsonb;
begin
  p:=public.campaign_actor();
  select * into c from campaigns where id=p_campaign and company_id=p.company_id for update;
  if not found then raise exception 'campaign_not_found'; end if;
  if p.role<>'marketing' or c.owner_id is distinct from p.id then raise exception 'campaign_forbidden'; end if;
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' then raise exception 'campaign_invalid'; end if;
  select * into rec from campaign_commands where request_id=p_request;
  if found then
    if rec.actor_id<>p.id or rec.campaign_id<>c.id or rec.action<>p_action or rec.payload<>p_data then raise exception 'campaign_duplicate'; end if;
    return rec.response;
  end if;
  if c.updated_at<>p_version then raise exception 'campaign_stale'; end if;
  if c.status not in ('draft','planning','koc_search','shortlisted','negotiating','revision_required','rejected') then raise exception 'campaign_state'; end if;
  if p_action is null or p_action not in ('scenario_save','scenario_select','scenario_delete') then raise exception 'campaign_invalid'; end if;
  rid:=nullif(p_data->>'id','')::uuid;
  before_state:=jsonb_build_object('selected_scenario_id',c.metadata->'selected_scenario_id',
    'scenario',(select to_jsonb(x) from campaign_scenarios x where x.id=rid and x.campaign_id=c.id and x.company_id=p.company_id));
  if p_action='scenario_save' then
    if exists(select 1 from jsonb_object_keys(p_data) k where k not in ('id','name','description','estimated_cost_million','koc_percent','ads_percent','large_count','medium_count','micro_count','platform','format','large_fee_million','medium_fee_million','micro_fee_million','production_cost_million','cost_source')) then raise exception 'campaign_invalid'; end if;
    foreach field in array array['name','format','platform'] loop
      if jsonb_typeof(p_data->field) is distinct from 'string' then raise exception 'campaign_invalid'; end if;
    end loop;
    foreach field in array array['description','cost_source'] loop
      if p_data?field and jsonb_typeof(p_data->field) is distinct from 'string' then raise exception 'campaign_invalid'; end if;
    end loop;
    amount:=(p_data->>'estimated_cost_million')::numeric;
    if amount is null or amount not between 0.01 and 100000000 or amount<>round(amount,2)
      or length(trim(coalesce(p_data->>'name',''))) not between 1 and 160 or length(coalesce(p_data->>'description',''))>2000
      or length(trim(coalesce(p_data->>'format',''))) not between 1 and 100 or coalesce(p_data->>'platform','') not in ('TikTok','Instagram','YouTube','Facebook') then raise exception 'campaign_invalid'; end if;
    foreach field in array array['koc_percent','ads_percent','large_count','medium_count','micro_count'] loop
      if jsonb_typeof(p_data->field) is distinct from 'number' then raise exception 'campaign_invalid'; end if;
      value:=(p_data->>field)::numeric;
      if value is null or value<>trunc(value) or value not between 0 and (case when field like '%percent' then 100 else 1000 end) then raise exception 'campaign_invalid'; end if;
    end loop;
    if (p_data->>'koc_percent')::int+(p_data->>'ads_percent')::int>100 then raise exception 'campaign_invalid'; end if;
    foreach field in array array['large_fee_million','medium_fee_million','micro_fee_million','production_cost_million'] loop
      value:=(p_data->>field)::numeric;
      if value is not null and (value<0 or value>100000000 or value<>round(value,2) or length(trim(coalesce(p_data->>'cost_source','')))<3) then raise exception 'campaign_invalid'; end if;
    end loop;
    if length(coalesce(p_data->>'cost_source',''))>2000 then raise exception 'campaign_invalid'; end if;
    plan:=(p_data-'id'-'name'-'description'-'estimated_cost_million')||jsonb_build_object('source','manual_planning','ai_prediction',false,'plan_version',2);
    if rid is null then
      rid:=gen_random_uuid();
      insert into campaign_scenarios(id,company_id,campaign_id,name,description,estimated_cost_million,explanation,created_by)
        values(rid,p.company_id,c.id,trim(p_data->>'name'),p_data->>'description',amount,plan,p.id);
    else
      update campaign_scenarios set name=trim(p_data->>'name'),description=p_data->>'description',estimated_cost_million=amount,
        explanation=explanation||plan,predicted_views_min=null,predicted_views_max=null,predicted_engagement_min=null,predicted_engagement_max=null,confidence_score=null
        where id=rid and campaign_id=c.id and company_id=p.company_id;
      if not found then raise exception 'campaign_record'; end if;
    end if;
  else
    if exists(select 1 from jsonb_object_keys(p_data) k where k<>'id') then raise exception 'campaign_invalid'; end if;
    select * into s from campaign_scenarios where id=rid and campaign_id=c.id and company_id=p.company_id;
    if not found then raise exception 'campaign_record'; end if;
    if p_action='scenario_select' then
      costs:=public.scenario_costs(s.estimated_cost_million,s.explanation);
      if s.estimated_cost_million>c.total_budget_million or (costs->>'total')::numeric>s.estimated_cost_million or (costs->>'fees')::numeric>(costs->>'koc_cap')::numeric then raise exception 'campaign_over_budget'; end if;
      c.metadata:=c.metadata||jsonb_build_object('selected_scenario_id',rid);
    else
      delete from campaign_scenarios where id=rid and campaign_id=c.id;
      if c.metadata->>'selected_scenario_id'=rid::text then c.metadata:=c.metadata-'selected_scenario_id'; end if;
    end if;
  end if;
  update campaigns set metadata=c.metadata,updated_at=now() where id=c.id;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,before_data,after_data)
    values(p.company_id,p.id,'campaigns',c.id,p_action,before_state,jsonb_build_object('selected_scenario_id',c.metadata->'selected_scenario_id',
      'scenario',(select to_jsonb(x) from campaign_scenarios x where x.id=rid and x.campaign_id=c.id and x.company_id=p.company_id)));
  result:=public.campaign_workspace(c.id)||jsonb_build_object('scenario_id',rid);
  insert into campaign_commands(request_id,company_id,campaign_id,actor_id,action,payload,response)
    values(p_request,p.company_id,c.id,p.id,p_action,p_data,result);
  return result;
exception when unique_violation then raise exception 'campaign_duplicate';
when invalid_text_representation or numeric_value_out_of_range or check_violation or not_null_violation then
  raise exception 'campaign_invalid';
end $$;
revoke all on function public.campaign_scenario_command(uuid,text,uuid,timestamptz,jsonb) from public,anon;
grant execute on function public.campaign_scenario_command(uuid,text,uuid,timestamptz,jsonb) to authenticated;

do $$ begin
  if to_regprocedure('public.campaign_command_manual_v1(uuid,text,uuid,timestamptz,jsonb)') is null then
    alter function public.campaign_command(uuid,text,uuid,timestamptz,jsonb) rename to campaign_command_manual_v1;
  end if;
end $$;
revoke all on function public.campaign_command_manual_v1(uuid,text,uuid,timestamptz,jsonb) from public,anon,authenticated;
create or replace function public.campaign_command(p_campaign uuid,p_action text,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; c campaigns; s campaign_scenarios; costs jsonb;
begin
  if p_action in ('scenario_save','scenario_select','scenario_delete') then
    return public.campaign_scenario_command(p_campaign,p_action,p_request,p_version,p_data);
  end if;
  if p_action='packet_submit' then
    p:=public.campaign_actor();
    select * into c from campaigns where id=p_campaign and company_id=p.company_id for update;
    if not found then raise exception 'campaign_not_found'; end if;
    if p.role<>'marketing' or c.owner_id is distinct from p.id then raise exception 'campaign_forbidden'; end if;
    if not exists(select 1 from campaign_commands where request_id=p_request) then
      select * into s from campaign_scenarios where campaign_id=c.id and id::text=c.metadata->>'selected_scenario_id';
      if found then
        costs:=public.scenario_costs(s.estimated_cost_million,s.explanation);
        if s.estimated_cost_million>c.total_budget_million or (costs->>'total')::numeric>s.estimated_cost_million or (costs->>'fees')::numeric>(costs->>'koc_cap')::numeric then raise exception 'campaign_over_budget'; end if;
      end if;
    end if;
  end if;
  return public.campaign_command_manual_v1(p_campaign,p_action,p_request,p_version,p_data);
end $$;
revoke all on function public.campaign_command(uuid,text,uuid,timestamptz,jsonb) from public,anon;
grant execute on function public.campaign_command(uuid,text,uuid,timestamptz,jsonb) to authenticated;
commit;
