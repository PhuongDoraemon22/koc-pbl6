-- Remaining manual web workflows. Run after 013. No seed, models or approval-role changes.
begin;
alter table public.brands add column if not exists competitors text[] not null default '{}';
alter table public.campaigns add column if not exists budget_group_id uuid references public.company_budget_limits(id);
alter table public.content_items add column if not exists draft_due_date date;
alter table public.content_items add column if not exists review_due_date date;
do $$ declare t text; f text; begin
  foreach t in array array['campaign_actual_results','koc_performance_results'] loop
    foreach f in array array['views','engagements','clicks'] loop
      execute format('alter table public.%I alter column %I drop not null',t,f);
      execute format('alter table public.%I alter column %I drop default',t,f);
    end loop;
    foreach f in array array['likes','comments','shares','saves','orders'] loop
      execute format('alter table public.%I add column if not exists %I bigint check (%I>=0)',t,f,f);
    end loop;
    execute format('alter table public.%I add column if not exists attribution_method text check(attribution_method in (''utm'',''coupon'',''affiliate'',''unknown''))',t);
  end loop;
end $$;
alter table public.koc_performance_results add column if not exists cost_million numeric(12,2) check(cost_million>=0);
create index if not exists campaign_budget_groups on public.campaigns(company_id,budget_group_id,status);

create or replace function public.check_group_budget()
returns trigger language plpgsql security definer set search_path=public,pg_temp as $$
declare lim company_budget_limits; used numeric;
begin
  if new.budget_group_id is null then
    if tg_op='UPDATE' and old.budget_group_id is not null and old.status in ('waiting_approval','waiting_high_approval','approved','running','completed','analyzed') then raise exception 'campaign_state'; end if;
    return new;
  end if;
  select * into lim from company_budget_limits where id=new.budget_group_id for update;
  if not found or lim.company_id<>new.company_id then raise exception 'campaign_record'; end if;
  if new.status in ('waiting_approval','waiting_high_approval','approved','running','completed','analyzed') then
    select coalesce(sum(total_budget_million),0) into used from campaigns
      where company_id=new.company_id and budget_group_id=lim.id and id<>new.id
      and status in ('waiting_approval','waiting_high_approval','approved','running','completed','analyzed');
    if used+new.total_budget_million>lim.limit_million then raise exception 'campaign_group_budget'; end if;
  end if;
  return new;
end $$;
drop trigger if exists campaign_group_budget_guard on public.campaigns;
create trigger campaign_group_budget_guard before insert or update of budget_group_id,total_budget_million,status
  on public.campaigns for each row execute function public.check_group_budget();
revoke all on function public.check_group_budget() from public,anon,authenticated;

create or replace function public.check_group_limit()
returns trigger language plpgsql security definer set search_path=public,pg_temp as $$
begin
  if (select coalesce(sum(total_budget_million),0) from campaigns where budget_group_id=new.id
    and status in ('waiting_approval','waiting_high_approval','approved','running','completed','analyzed'))>new.limit_million then raise exception 'workspace_budget_used'; end if;
  return new;
end $$;
drop trigger if exists group_limit_guard on public.company_budget_limits;
create trigger group_limit_guard before update of limit_million on public.company_budget_limits
  for each row execute function public.check_group_limit();
revoke all on function public.check_group_limit() from public,anon,authenticated;

create or replace function public.campaign_extra_command(p_campaign uuid,p_action text,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; c campaigns; rec campaign_commands; result jsonb; before_data jsonb; inserted jsonb;
  field text; n numeric; total bigint; rid uuid; kid uuid; group_id uuid; item content_items;
  row jsonb; ids uuid[]; idx integer:=0; version timestamptz; kind text;
begin
  p:=campaign_actor();
  select * into c from campaigns where id=p_campaign and company_id=p.company_id for update;
  if not found then raise exception 'campaign_not_found'; end if;
  if not ((p.role='marketing' and c.owner_id=p.id) or (p_action='risk_create' and p.role in ('marketing_manager','business_admin'))) then raise exception 'campaign_forbidden'; end if;
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>600000 then raise exception 'campaign_invalid'; end if;
  select * into rec from campaign_commands where request_id=p_request;
  if found then
    if rec.actor_id<>p.id or rec.campaign_id<>c.id or rec.action<>p_action or rec.payload<>p_data then raise exception 'campaign_duplicate'; end if;
    return rec.response;
  end if;
  if c.updated_at<>p_version then raise exception 'campaign_stale'; end if;
  if c.status='closed' then raise exception 'campaign_state'; end if;
  before_data:=to_jsonb(c);
  if p_action='risk_create' then
    if exists(select 1 from jsonb_object_keys(p_data) k where k not in ('title','description','level','source','source_url','koc_id'))
      or length(trim(coalesce(p_data->>'title',''))) not between 3 and 300 or length(trim(coalesce(p_data->>'description',''))) not between 3 and 3000
      or length(trim(coalesce(p_data->>'source',''))) not between 3 and 2000 or coalesce(p_data->>'level','') not in ('low','medium','high')
      or (nullif(p_data->>'source_url','') is not null and p_data->>'source_url' !~ '^https://[^[:space:]]+$') then raise exception 'campaign_invalid'; end if;
    kid:=(p_data->>'koc_id')::uuid;
    if kid is not null and not exists(select 1 from campaign_kocs where campaign_id=c.id and company_id=p.company_id and koc_id=kid) then raise exception 'campaign_record'; end if;
    insert into brand_safety_flags(company_id,campaign_id,koc_id,title,description,level,evidence)
      values(p.company_id,c.id,kid,trim(p_data->>'title'),trim(p_data->>'description'),(p_data->>'level')::risk_level,
        jsonb_build_object('source','manual','source_description',p_data->>'source','source_url',p_data->>'source_url','recorded_at',now(),'reported_by',p.id,'not_ai_finding',true))
      returning to_jsonb(brand_safety_flags.*) into inserted;
    rid:=(inserted->>'id')::uuid;
  elsif p_action in ('actual_save','performance_add') then
    if exists(select 1 from jsonb_object_keys(p_data) k where k not in ('campaign_koc_id','views','engagements','likes','comments','shares','saves','clicks','orders','revenue_million','cost_million','attribution_method','source','measured_from','measured_to','note')) then raise exception 'campaign_invalid'; end if;
    if p_action='actual_save' and (p_data?'campaign_koc_id' or p_data?'note') then raise exception 'campaign_invalid'; end if;
    if jsonb_typeof(p_data->'source') is distinct from 'string' or jsonb_typeof(p_data->'measured_from') is distinct from 'string' or jsonb_typeof(p_data->'measured_to') is distinct from 'string'
      or length(trim(coalesce(p_data->>'source',''))) not between 3 and 2000 or length(coalesce(p_data->>'note',''))>3000
      or (p_data->>'measured_from')::date is null or (p_data->>'measured_to')::date is null
      or (p_data->>'measured_to')::date<(p_data->>'measured_from')::date
      or (p_data->>'measured_to')::date>(now() at time zone 'Asia/Ho_Chi_Minh')::date
      or coalesce(p_data->>'attribution_method','unknown') not in ('utm','coupon','affiliate','unknown') then raise exception 'campaign_invalid'; end if;
    foreach field in array array['views','engagements','likes','comments','shares','saves','clicks','orders'] loop
      n:=(p_data->>field)::numeric;
      if n is not null and (jsonb_typeof(p_data->field)<>'number' or n<0 or n>2147483647 or n<>trunc(n)) then raise exception 'campaign_invalid'; end if;
    end loop;
    foreach field in array array['revenue_million','cost_million'] loop
      n:=(p_data->>field)::numeric;
      if n is not null and (n<0 or n>100000000 or n<>round(n,2)) then raise exception 'campaign_invalid'; end if;
    end loop;
    if not exists(select 1 from jsonb_each(p_data) e where e.key in ('views','engagements','clicks','orders','likes','comments','shares','saves','revenue_million','cost_million') and e.value<>'null'::jsonb) then raise exception 'campaign_invalid'; end if;
    total:=(p_data->>'likes')::bigint+(p_data->>'comments')::bigint+(p_data->>'shares')::bigint+(p_data->>'saves')::bigint;
    if total is not null and ((p_data->>'engagements')::bigint is not null and (p_data->>'engagements')::bigint<>total) then raise exception 'campaign_invalid'; end if;
    if total>2147483647 then raise exception 'campaign_invalid'; end if;
    if p_action='actual_save' then
      insert into campaign_actual_results(company_id,campaign_id,views,engagements,likes,comments,shares,saves,clicks,orders,revenue_million,cost_million,attribution_method,source,measured_from,measured_to,created_by)
      values(p.company_id,c.id,(p_data->>'views')::int,coalesce(total,(p_data->>'engagements')::bigint),(p_data->>'likes')::bigint,(p_data->>'comments')::bigint,(p_data->>'shares')::bigint,(p_data->>'saves')::bigint,(p_data->>'clicks')::int,(p_data->>'orders')::bigint,(p_data->>'revenue_million')::numeric,(p_data->>'cost_million')::numeric,p_data->>'attribution_method',trim(p_data->>'source'),(p_data->>'measured_from')::date,(p_data->>'measured_to')::date,p.id)
      returning to_jsonb(campaign_actual_results.*) into inserted;
    else
      kid:=(p_data->>'campaign_koc_id')::uuid;
      if not exists(select 1 from campaign_kocs where id=kid and campaign_id=c.id and company_id=p.company_id) then raise exception 'campaign_record'; end if;
      insert into koc_performance_results(company_id,campaign_koc_id,views,engagements,likes,comments,shares,saves,clicks,orders,revenue_million,cost_million,attribution_method,source,measured_from,measured_to,note,created_by)
      values(p.company_id,kid,(p_data->>'views')::int,coalesce(total,(p_data->>'engagements')::bigint),(p_data->>'likes')::bigint,(p_data->>'comments')::bigint,(p_data->>'shares')::bigint,(p_data->>'saves')::bigint,(p_data->>'clicks')::int,(p_data->>'orders')::bigint,(p_data->>'revenue_million')::numeric,(p_data->>'cost_million')::numeric,p_data->>'attribution_method',trim(p_data->>'source'),(p_data->>'measured_from')::date,(p_data->>'measured_to')::date,p_data->>'note',p.id)
      returning to_jsonb(koc_performance_results.*) into inserted;
    end if;
    rid:=(inserted->>'id')::uuid;
  elsif p_action='results_import' then
    if exists(select 1 from jsonb_object_keys(p_data) k where k not in ('kind','rows')) or coalesce(p_data->>'kind','') not in ('actuals','performance')
      or jsonb_typeof(p_data->'rows') is distinct from 'array' or jsonb_array_length(p_data->'rows') not between 1 and 200 then raise exception 'campaign_invalid'; end if;
    if jsonb_array_length(p_data->'rows')<>(select count(distinct (v->>'campaign_koc_id',v->>'measured_from',v->>'measured_to')) from jsonb_array_elements(p_data->'rows') v) then raise exception 'campaign_invalid'; end if;
    kind:=case p_data->>'kind' when 'actuals' then 'actual_save' else 'performance_add' end;
    version:=c.updated_at;
    for row in select value from jsonb_array_elements(p_data->'rows') loop
      idx:=idx+1;
      perform campaign_extra_command(c.id,kind,md5(p_request::text||':'||idx)::uuid,version,row);
      select updated_at into version from campaigns where id=c.id;
    end loop;
  elsif p_action in ('content_bulk_submit','brief_bulk_sent') then
    if exists(select 1 from jsonb_object_keys(p_data) k where k<>'ids') or jsonb_typeof(p_data->'ids') is distinct from 'array' or jsonb_array_length(p_data->'ids') not between 1 and 50 then raise exception 'campaign_invalid'; end if;
    ids:=array(select jsonb_array_elements_text(p_data->'ids')::uuid);
    if cardinality(ids)<>(select count(distinct x) from unnest(ids) x) then raise exception 'campaign_invalid'; end if;
    version:=c.updated_at;
    foreach rid in array ids loop
      perform campaign_command(c.id,case p_action when 'brief_bulk_sent' then 'brief_sent' else 'content_stage' end,md5(p_request::text||':'||rid::text)::uuid,version,
        case p_action when 'brief_bulk_sent' then jsonb_build_object('id',rid) else jsonb_build_object('id',rid,'status','submitted','published_url','','reason','') end);
      select updated_at into version from campaigns where id=c.id; idx:=idx+1;
    end loop;
  elsif p_action='budget_group_set' then
    if exists(select 1 from jsonb_object_keys(p_data) k where k<>'budget_group_id') then raise exception 'campaign_invalid'; end if;
    if c.status not in ('draft','planning','koc_search','shortlisted','negotiating','revision_required','rejected') then raise exception 'campaign_state'; end if;
    group_id:=(p_data->>'budget_group_id')::uuid;
    if group_id is not null and not exists(select 1 from company_budget_limits where id=group_id and company_id=p.company_id) then raise exception 'campaign_record'; end if;
    update campaigns set budget_group_id=group_id where id=c.id;
  elsif p_action='content_schedule' then
    if exists(select 1 from jsonb_object_keys(p_data) k where k not in ('id','publish_date','publish_time','draft_due_date','review_due_date')) then raise exception 'campaign_invalid'; end if;
    select * into item from content_items where id=(p_data->>'id')::uuid and campaign_id=c.id and company_id=p.company_id for update;
    if not found then raise exception 'campaign_record'; end if;
    if item.status='published' then raise exception 'campaign_state'; end if;
    if (p_data->>'draft_due_date')::date>(p_data->>'review_due_date')::date or (p_data->>'review_due_date')::date>(p_data->>'publish_date')::date
      or (p_data->>'draft_due_date')::date>(p_data->>'publish_date')::date then raise exception 'campaign_invalid'; end if;
    before_data:=to_jsonb(item);
    update content_items set publish_date=(p_data->>'publish_date')::date,publish_time=(p_data->>'publish_time')::time,
      draft_due_date=(p_data->>'draft_due_date')::date,review_due_date=(p_data->>'review_due_date')::date where id=item.id returning to_jsonb(content_items.*) into inserted;
    perform campaign_notify(p.company_id,c.id,'marketing_manager',null,'Lịch nội dung được cập nhật',item.title);
  else raise exception 'campaign_invalid'; end if;
  update campaigns set updated_at=clock_timestamp() where id=c.id returning updated_at into version;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,before_data,after_data)
    values(p.company_id,p.id,case when p_action='risk_create' then 'brand_safety_flags' when p_action='actual_save' then 'campaign_actual_results' when p_action='performance_add' then 'koc_performance_results' when p_action='content_schedule' then 'content_items' else 'campaigns' end,coalesce(rid,item.id,c.id),p_action,before_data,coalesce(inserted,p_data));
  result:=jsonb_build_object('message','Đã lưu thay đổi.','id',coalesce(rid,item.id),'campaign_id',c.id,'updated_at',version,'count',greatest(idx,1));
  insert into campaign_commands(request_id,company_id,campaign_id,actor_id,action,payload,response) values(p_request,p.company_id,c.id,p.id,p_action,p_data,result);
  return result;
exception when invalid_text_representation or numeric_value_out_of_range or check_violation or not_null_violation or datetime_field_overflow then raise exception 'campaign_invalid';
end $$;
revoke all on function public.campaign_extra_command(uuid,text,uuid,timestamptz,jsonb) from public,anon;
grant execute on function public.campaign_extra_command(uuid,text,uuid,timestamptz,jsonb) to authenticated;

do $$ begin
  if to_regprocedure('public.manual_workspace_pre014(uuid)') is null then alter function public.manual_workspace(uuid) rename to manual_workspace_pre014; end if;
end $$;
revoke all on function public.manual_workspace_pre014(uuid) from public,anon,authenticated;
create or replace function public.manual_workspace(p_campaign uuid)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; begin
  p:=campaign_actor();
  return manual_workspace_pre014(p_campaign)||jsonb_build_object('business_schema_version',1,
    'budget_limits',coalesce((select jsonb_agg(to_jsonb(b)||jsonb_build_object('reserved_million',
      (select coalesce(sum(total_budget_million),0) from campaigns c where c.budget_group_id=b.id and c.company_id=p.company_id
        and c.status in ('waiting_approval','waiting_high_approval','approved','running','completed','analyzed')))) from company_budget_limits b where b.company_id=p.company_id),'[]'));
end $$;
revoke all on function public.manual_workspace(uuid) from public,anon;
grant execute on function public.manual_workspace(uuid) to authenticated;

create or replace function public.campaign_strategy_v2(p_campaign uuid,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; c campaigns; rec campaign_commands; result jsonb; control numeric;
begin
  p:=campaign_actor();
  select * into c from campaigns where id=p_campaign and company_id=p.company_id for update;
  if not found then raise exception 'campaign_not_found'; end if;
  if p.role<>'marketing' or c.owner_id is distinct from p.id then raise exception 'campaign_forbidden'; end if;
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' then raise exception 'campaign_invalid'; end if;
  select * into rec from campaign_commands where request_id=p_request;
  if found then
    if rec.actor_id<>p.id or rec.campaign_id<>c.id or rec.action<>'strategy' or rec.payload<>p_data then raise exception 'campaign_duplicate'; end if;
    return rec.response;
  end if;
  control:=(p_data->>'content_control')::numeric;
  if jsonb_typeof(p_data->'content_control') is distinct from 'number' or control not between 0 and 100 or control<>trunc(control) then raise exception 'campaign_invalid'; end if;
  perform campaign_strategy_command(c.id,p_request,p_version,p_data-'content_control');
  update campaigns set metadata=jsonb_set(metadata,'{planning,content_control}',to_jsonb(control::int)) where id=c.id;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,before_data,after_data)
    values(p.company_id,p.id,'campaigns',c.id,'strategy_control',to_jsonb(c),(select to_jsonb(x) from campaigns x where id=c.id));
  result:=campaign_workspace(c.id);
  update campaign_commands set payload=p_data,response=result where request_id=p_request;
  return result;
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'campaign_invalid';
end $$;
revoke all on function public.campaign_strategy_v2(uuid,uuid,timestamptz,jsonb) from public,anon;
grant execute on function public.campaign_strategy_v2(uuid,uuid,timestamptz,jsonb) to authenticated;

create or replace function public.brand_command(p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; c companies; rec workspace_commands; rid uuid; before_data jsonb; result jsonb;
begin
  p:=workspace_actor(); if p.role<>'business_admin' then raise exception 'workspace_forbidden'; end if;
  perform pg_advisory_xact_lock(7642176007);
  select * into c from companies where id=p.company_id for update;
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' then raise exception 'workspace_invalid'; end if;
  select * into rec from workspace_commands where request_id=p_request;
  if found then
    if rec.actor_id<>p.id or rec.action<>'brand_save' or rec.payload<>p_data then raise exception 'workspace_duplicate'; end if;
    return rec.response;
  end if;
  if c.updated_at<>p_version then raise exception 'workspace_stale'; end if;
  if exists(select 1 from jsonb_object_keys(p_data) k where k not in ('id','name','industry','tone','primary_color','secondary_color','avoid_keywords','competitors','disclosure'))
    or length(p_data::text)>30000 or length(trim(coalesce(p_data->>'name',''))) not between 2 and 160
    or length(coalesce(p_data->>'industry',''))>100 or length(coalesce(p_data->>'tone',''))>1000 or length(coalesce(p_data->>'disclosure',''))>200
    or coalesce(p_data->>'primary_color','')!~'^#[0-9a-fA-F]{6}$' or coalesce(p_data->>'secondary_color','')!~'^#[0-9a-fA-F]{6}$'
    or jsonb_typeof(p_data->'avoid_keywords') is distinct from 'array' or jsonb_typeof(p_data->'competitors') is distinct from 'array'
    or jsonb_array_length(p_data->'avoid_keywords')>100 or jsonb_array_length(p_data->'competitors')>100 then raise exception 'workspace_invalid'; end if;
  if exists(select 1 from jsonb_array_elements((p_data->'avoid_keywords')||(p_data->'competitors')) x where jsonb_typeof(x)<>'string' or length(trim(x#>>'{}')) not between 1 and 100) then raise exception 'workspace_invalid'; end if;
  rid:=(p_data->>'id')::uuid;
  if rid is null then
    insert into brands(company_id,name,industry,tone,primary_color,secondary_color,avoid_keywords,competitors,brand_rules,created_by)
      values(p.company_id,trim(p_data->>'name'),p_data->>'industry',p_data->>'tone',p_data->>'primary_color',p_data->>'secondary_color',array(select jsonb_array_elements_text(p_data->'avoid_keywords')),array(select jsonb_array_elements_text(p_data->'competitors')),jsonb_build_object('required_disclosure',p_data->>'disclosure'),p.id) returning id into rid;
  else
    select to_jsonb(b) into before_data from brands b where id=rid and company_id=p.company_id;
    if not found then raise exception 'workspace_record'; end if;
    update brands set name=trim(p_data->>'name'),industry=p_data->>'industry',tone=p_data->>'tone',primary_color=p_data->>'primary_color',secondary_color=p_data->>'secondary_color',avoid_keywords=array(select jsonb_array_elements_text(p_data->'avoid_keywords')),competitors=array(select jsonb_array_elements_text(p_data->'competitors')),brand_rules=brand_rules||jsonb_build_object('required_disclosure',p_data->>'disclosure') where id=rid;
  end if;
  update companies set updated_at=clock_timestamp() where id=p.company_id;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,before_data,after_data)
    values(p.company_id,p.id,'brands',rid,'brand_save',before_data,(select to_jsonb(b) from brands b where id=rid));
  result:=role_workspace();
  insert into workspace_commands(request_id,actor_id,action,payload,response) values(p_request,p.id,'brand_save',p_data,result);
  return result;
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;
revoke all on function public.brand_command(uuid,timestamptz,jsonb) from public,anon;
grant execute on function public.brand_command(uuid,timestamptz,jsonb) to authenticated;

do $$ begin
  if to_regprocedure('public.role_workspace_pre014()') is null then alter function public.role_workspace() rename to role_workspace_pre014; end if;
end $$;
revoke all on function public.role_workspace_pre014() from public,anon,authenticated;
create or replace function public.role_workspace()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb;
begin
  p:=workspace_actor(); result:=role_workspace_pre014();
  if p.company_id is not null then
    result:=result||jsonb_build_object('budget_limits',coalesce((select jsonb_agg(to_jsonb(b)||jsonb_build_object('reserved_million',
      (select coalesce(sum(total_budget_million),0) from campaigns c where c.budget_group_id=b.id and c.company_id=p.company_id
        and c.status in ('waiting_approval','waiting_high_approval','approved','running','completed','analyzed')))) from company_budget_limits b where b.company_id=p.company_id),'[]'));
  elsif p.role='system_admin' then
    result:=result||jsonb_build_object('audit',coalesce((select jsonb_agg(case when x->>'company_id' is not null
      then (x-'before_data'-'after_data'-'reason')||jsonb_build_object('tenant_payload_redacted',true) else x end)
      from jsonb_array_elements(coalesce(result->'audit','[]')) x),'[]'));
  end if;
  return result;
end $$;
revoke all on function public.role_workspace() from public,anon;
grant execute on function public.role_workspace() to authenticated;

create or replace function public.protect_risk_original()
returns trigger language plpgsql security definer set search_path=public,pg_temp as $$
begin
  if tg_op='DELETE' then raise exception 'workspace_risk_immutable'; end if;
  if (new.company_id,new.campaign_id,new.koc_id,new.content_item_id,new.title,new.description,new.level,new.evidence,new.created_at)
    is distinct from (old.company_id,old.campaign_id,old.koc_id,old.content_item_id,old.title,old.description,old.level,old.evidence,old.created_at) then raise exception 'workspace_risk_immutable'; end if;
  return new;
end $$;
drop trigger if exists risk_original_guard on public.brand_safety_flags;
create trigger risk_original_guard before update or delete on public.brand_safety_flags for each row execute function public.protect_risk_original();
revoke all on function public.protect_risk_original() from public,anon,authenticated;

create index if not exists audit_tenant_time on public.audit_logs(company_id,created_at desc,id);
-- Detailed audit payloads are served only through tenant-checked RPCs.
revoke select on public.audit_logs from public,anon,authenticated;
create or replace function public.audit_search(p_query jsonb)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb; page_no integer;
begin
  p:=workspace_actor();
  if p.role not in ('marketing_manager','business_admin','system_admin') then raise exception 'workspace_forbidden'; end if;
  if jsonb_typeof(p_query) is distinct from 'object' or exists(select 1 from jsonb_object_keys(p_query) k where k not in ('search','from_date','to_date','actor_id','page'))
    or length(coalesce(p_query->>'search',''))>100 then raise exception 'workspace_invalid'; end if;
  page_no:=coalesce((p_query->>'page')::int,1);
  if page_no not between 1 and 100000 or (p_query->>'from_date')::date>(p_query->>'to_date')::date then raise exception 'workspace_invalid'; end if;
  with matches as materialized (
    select a.id,a.company_id,a.actor_id,a.entity_table,a.entity_id,a.action,
      case when p.role='system_admin' and a.company_id is not null then null else a.reason end as reason,a.created_at,
      coalesce(u.full_name,'Hệ thống') as actor_name,coalesce(c.name,'Nền tảng') as company_name
    from audit_logs a left join profiles u on u.id=a.actor_id left join companies c on c.id=a.company_id
    where (p.role='system_admin' or a.company_id=p.company_id)
      and ((p_query->>'actor_id')::uuid is null or a.actor_id=(p_query->>'actor_id')::uuid)
      and ((p_query->>'from_date')::date is null or (a.created_at at time zone 'Asia/Ho_Chi_Minh')::date>=(p_query->>'from_date')::date)
      and ((p_query->>'to_date')::date is null or (a.created_at at time zone 'Asia/Ho_Chi_Minh')::date<=(p_query->>'to_date')::date)
      and (coalesce(p_query->>'search','')='' or strpos(lower(concat_ws(' ',a.action,a.entity_table,
        case when p.role<>'system_admin' or a.company_id is null then a.reason end,u.full_name,c.name)),lower(p_query->>'search'))>0)
  ), totals as (select count(*) as total,greatest(1,least(page_no,ceil(count(*)/50.0)::int)) as page from matches)
  select jsonb_build_object('total',t.total,'page',t.page,'page_size',50,
    'items',coalesce((select jsonb_agg(to_jsonb(a) order by a.created_at desc,a.id desc)
      from (select * from matches order by created_at desc,id desc offset (t.page-1)*50 limit 50) a),'[]')) into result from totals t;
  return result;
exception when invalid_text_representation or datetime_field_overflow then raise exception 'workspace_invalid';
end $$;
create or replace function public.audit_record(p_id uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; a audit_logs; result jsonb;
begin
  p:=workspace_actor();
  if p.role not in ('marketing_manager','business_admin','system_admin') then raise exception 'workspace_forbidden'; end if;
  select * into a from audit_logs where id=p_id and (p.role='system_admin' or company_id=p.company_id);
  if not found then raise exception 'workspace_record'; end if;
  result:=to_jsonb(a);
  if p.role='system_admin' and a.company_id is not null then
    result:=(result-'before_data'-'after_data'-'reason')||jsonb_build_object('tenant_payload_redacted',true);
  end if;
  return result;
end $$;
revoke all on function public.audit_search(jsonb),public.audit_record(uuid) from public,anon;
grant execute on function public.audit_search(jsonb),public.audit_record(uuid) to authenticated;

do $$ begin
  if to_regprocedure('public.marketing_home_pre014()') is null then alter function public.marketing_home() rename to marketing_home_pre014; end if;
end $$;
revoke all on function public.marketing_home_pre014() from public,anon,authenticated;
create or replace function public.marketing_home()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb; metrics jsonb;
begin
  p:=workspace_actor();
  if p.role<>'marketing' then raise exception 'workspace_forbidden'; end if;
  result:=marketing_home_pre014();
  with measurements as materialized (
    select distinct on(r.campaign_id) r.* from campaign_actual_results r join campaigns c on c.id=r.campaign_id
    where r.company_id=p.company_id and c.company_id=p.company_id and c.owner_id=p.id
      and nullif(trim(r.source),'') is not null and r.measured_from is not null and r.measured_to>=r.measured_from
      and r.measured_to<=(now() at time zone 'Asia/Ho_Chi_Minh')::date
    order by r.campaign_id,r.measured_to desc,r.created_at desc,r.id desc
  )
  select jsonb_build_object('measured_campaigns',count(*),'views',sum(views),'engagements',sum(engagements),
    'er',(select round(sum(engagements)*100.0/nullif(sum(views),0),2) from measurements where engagements is not null and views is not null),
    'roas',(select round(sum(revenue_million)/nullif(sum(cost_million),0),2) from measurements where attribution_method in ('utm','coupon','affiliate') and revenue_million is not null and cost_million is not null),
    'roas_campaigns',count(*) filter(where attribution_method in ('utm','coupon','affiliate') and revenue_million is not null and cost_million is not null),
    'cpm',(select round(sum(cost_million)*1000000000.0/nullif(sum(views),0),0) from measurements where cost_million is not null and views is not null),
    'cpm_campaigns',count(*) filter(where cost_million is not null and views is not null)
  ) into metrics from measurements;
  return result||jsonb_build_object('metrics',metrics);
end $$;
revoke all on function public.marketing_home() from public,anon;
grant execute on function public.marketing_home() to authenticated;

create table if not exists public.business_reminder_receipts (
  event_key text not null, user_id uuid not null references public.profiles(id),
  reminder_date date not null, notification_id uuid not null references public.notifications(id),
  created_at timestamptz not null default now(), primary key(event_key,user_id,reminder_date)
);
alter table public.business_reminder_receipts enable row level security;
revoke all on public.business_reminder_receipts from public,anon,authenticated,service_role;
create or replace function public.send_business_reminders(p_send boolean default false,p_limit integer default 500)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare today date:=(now() at time zone 'Asia/Ho_Chi_Minh')::date; item record; nid uuid; due_count integer:=0;
begin
  if p_send is null or p_limit is null or p_limit not between 1 and 500 then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(7642176014);
  for item in
    with queue as (
      select 'sla:'||a.id as event_key,c.company_id,c.id as campaign_id,c.name as campaign_name,
        'Hồ sơ phê duyệt đã quá hạn' as title,'campaign/packets' as route,null::uuid as user_id,
        case when a.current_level='high_level' then 'business_admin' else 'marketing_manager' end as role
      from approval_packets a join campaigns c on c.id=a.campaign_id and c.company_id=a.company_id
        join sla_records s on s.packet_id=a.id and s.company_id=a.company_id
      where a.status in ('waiting','waiting_high_approval') and s.closed_at is null and s.due_at<now()
      union all
      select 'condition:'||a.id,c.company_id,c.id,c.name,'Điều kiện phê duyệt đến hạn','campaign/budget',a.assigned_to,'marketing'
      from approval_conditions a join campaigns c on c.id=a.campaign_id and c.company_id=a.company_id
      where a.status in ('open','reopened') and a.due_date<=today+1
      union all
      select 'task:'||t.id,c.company_id,c.id,c.name,'Công việc đến hạn: '||t.title,'campaign/dashboard',coalesce(t.assigned_to,c.owner_id),'marketing'
      from campaign_tasks t join campaigns c on c.id=t.campaign_id and c.company_id=t.company_id
      where t.completed_at is null and t.due_date<=today+1
      union all
      select 'content:'||i.id,c.company_id,c.id,c.name,'Nội dung đến lịch đăng: '||i.title,'content/calendar',c.owner_id,'marketing'
      from content_items i join campaigns c on c.id=i.campaign_id and c.company_id=i.company_id
      where i.status<>'published' and i.publish_date<=today+1
      union all
      select 'content:'||i.id||':'||d.kind,c.company_id,c.id,c.name,d.title||i.title,'content/calendar',c.owner_id,'marketing'
      from content_items i join campaigns c on c.id=i.campaign_id and c.company_id=i.company_id
        cross join lateral (values ('draft','Bản nháp đến hạn: ',i.draft_due_date),('review','Nội dung đến hạn duyệt: ',i.review_due_date)) d(kind,title,due_date)
      where i.status<>'published' and d.due_date<=today+1
      union all
      select 'risk:'||a.id,c.company_id,c.id,c.name,'Rủi ro đến hạn xử lý: '||r.title,'collaboration/coordination',a.assigned_to,'marketing'
      from risk_assignments a join brand_safety_flags r on r.id=a.risk_id and r.company_id=a.company_id
        join campaigns c on c.id=r.campaign_id and c.company_id=r.company_id
      where a.status in ('open','reopened') and r.status not in ('closed','overridden') and a.due_date<=today+1
      union all
      select 'payment:'||pay.id,c.company_id,c.id,c.name,'Khoản chi đến hạn: '||pay.label,'collaboration/payments',c.owner_id,'marketing'
      from payments pay join campaign_kocs k on k.id=pay.campaign_koc_id and k.company_id=pay.company_id
        join campaigns c on c.id=k.campaign_id and c.company_id=k.company_id
      where pay.status in ('planned','waiting_approval','approved') and pay.due_date<=today+1
    )
    select q.*,p.id as recipient,p.role as recipient_role from queue q
      join campaigns c on c.id=q.campaign_id and c.company_id=q.company_id
      join companies co on co.id=q.company_id and co.status='active'
      join profiles p on p.company_id=q.company_id and p.is_active and p.role<>'system_admin'
        and ((q.user_id is not null and p.id=q.user_id) or (q.user_id is null and p.role::text=q.role))
    where c.status not in ('closed','rejected','completed','analyzed') and not exists(
      select 1 from business_reminder_receipts r where r.event_key=q.event_key and r.user_id=p.id and r.reminder_date=today)
    order by q.event_key,p.id limit p_limit
  loop
    due_count:=due_count+1;
    if p_send then
      insert into notifications(company_id,user_id,role,title,body,link_path,severity)
        values(item.company_id,item.recipient,item.recipient_role,item.title,item.campaign_name,
          '/app#/'||item.route||'?campaign='||item.campaign_id,'medium') returning id into nid;
      insert into business_reminder_receipts(event_key,user_id,reminder_date,notification_id)
        values(item.event_key,item.recipient,today,nid);
    end if;
  end loop;
  if p_send then
    update sla_records s set last_reminded_at=now(),reminder_count=reminder_count+1
      where (s.last_reminded_at is null or (s.last_reminded_at at time zone 'Asia/Ho_Chi_Minh')::date<today)
        and exists(select 1 from business_reminder_receipts r where r.event_key='sla:'||s.packet_id and r.reminder_date=today);
  end if;
  return jsonb_build_object('date',today,'due_count',due_count,'sent_count',case when p_send then due_count else 0 end,'batch_limit',p_limit);
end $$;
revoke all on function public.send_business_reminders(boolean,integer) from public,anon,authenticated;
grant execute on function public.send_business_reminders(boolean,integer) to service_role;
notify pgrst,'reload schema';
commit;
