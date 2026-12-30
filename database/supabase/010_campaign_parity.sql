-- Campaign catalogue and readiness parity. Run after 008/009. No seed data.
begin;
create or replace function public.campaign_checks(p_campaign uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare c public.campaigns; n integer; fees numeric; extras numeric; cap numeric; checks jsonb; manual_done integer;
begin
  select * into c from public.campaigns where id=p_campaign;
  select count(*),coalesce(sum(coalesce(final_fee_million,offered_fee_million,quoted_fee_million,0)),0)
    into n,fees from public.campaign_kocs where campaign_id=c.id and company_id=c.company_id and group_type='main';
  select coalesce(sum(amount_million),0) into extras from public.campaign_expenses where campaign_id=c.id and company_id=c.company_id;
  cap:=c.total_budget_million-c.reserve_budget_million;
  if c.metadata->'planning'->>'koc_percent' is not null then
    cap:=least(cap,c.total_budget_million*(c.metadata->'planning'->>'koc_percent')::numeric/100
      +coalesce((c.metadata->'budget_adjustments'->>'reserve_released_million')::numeric,0));
  end if;
  checks:=jsonb_build_array(
    jsonb_build_object('key','kocs','ok',n>=3,'title','Đã chọn ít nhất 3 KOC chính'),
    jsonb_build_object('key','prices','ok',n>0 and not exists(select 1 from campaign_kocs k where k.campaign_id=c.id and k.company_id=c.company_id and k.group_type='main' and (k.final_fee_million is null or k.negotiation_status<>'finalized')),'title','Đã chốt giá với mọi KOC'),
    jsonb_build_object('key','briefs','ok',n>0 and not exists(select 1 from campaign_kocs k where k.campaign_id=c.id and k.company_id=c.company_id and k.group_type='main' and (
      not exists(select 1 from content_items i where i.campaign_koc_id=k.id and i.company_id=c.company_id)
      or exists(select 1 from content_items i where i.campaign_koc_id=k.id and i.company_id=c.company_id and (length(trim(coalesce(i.brief,'')))=0 or i.brief_sent_at is null)))),'title','Đã gửi đủ brief cho mọi KOC'),
    jsonb_build_object('key','contracts','ok',n>0 and not exists(select 1 from campaign_kocs k where k.campaign_id=c.id and k.company_id=c.company_id and k.group_type='main'
      and coalesce((select t.status from koc_contracts t where t.campaign_koc_id=k.id and t.company_id=c.company_id order by t.created_at desc,t.id desc limit 1),'draft')<>'signed'),'title','Hợp đồng hiện tại đã ký đủ'),
    jsonb_build_object('key','deposits','ok',n>0 and not exists(select 1 from campaign_kocs k where k.campaign_id=c.id and k.company_id=c.company_id and k.group_type='main'
      and not exists(select 1 from payments pay where pay.campaign_koc_id=k.id and pay.company_id=c.company_id and not pay.is_final and pay.status='paid')),'title','Đã thanh toán đợt đầu'),
    jsonb_build_object('key','compliance','ok',n>0 and not exists(select 1 from campaign_kocs k where k.campaign_id=c.id and k.company_id=c.company_id and k.group_type='main' and (
      not exists(select 1 from content_items i where i.campaign_koc_id=k.id and i.company_id=c.company_id)
      or exists(select 1 from content_items i where i.campaign_koc_id=k.id and i.company_id=c.company_id and coalesce((select h.status from content_compliance_checks h where h.content_item_id=i.id and h.company_id=c.company_id order by h.created_at desc,h.id desc limit 1),'pending') not in ('passed','overridden')))),'title','Mọi bài của KOC chính đã qua tuân thủ hiện tại'),
    jsonb_build_object('key','budget','ok',fees<=cap and fees+extras<=c.total_budget_million-c.reserve_budget_million,'title','Cam kết và chi phí trong ngân sách khả dụng'),
    jsonb_build_object('key','risks','ok',not exists(select 1 from brand_safety_flags r where r.campaign_id=c.id and r.company_id=c.company_id and r.level='high' and r.status not in ('closed','overridden')),'title','Không còn rủi ro cao chưa xử lý')
  );
  select count(*) into manual_done from campaign_manual_checks where campaign_id=c.id and company_id=c.company_id and done;
  return jsonb_build_object('main_count',n,'commitment_million',fees,'expenses_million',extras,'koc_cap_million',cap,
    'remaining_million',c.total_budget_million-fees-extras,
    'paid_million',coalesce((select sum(pay.amount_million) from payments pay join campaign_kocs k on k.id=pay.campaign_koc_id where k.campaign_id=c.id and pay.company_id=c.company_id and pay.status='paid'),0),
    'manual_done',manual_done,'readiness_percent',round(((select count(*) from jsonb_array_elements(checks) x where (x->>'ok')::boolean)+manual_done)*100.0/12),
    'conditions_open',(select count(*) from approval_conditions where campaign_id=c.id and company_id=c.company_id and status<>'confirmed'),
    'checks',checks);
end $$;

create or replace function public.campaign_portfolio()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p public.profiles; result jsonb;
begin
  p:=public.campaign_actor();
  select jsonb_build_object('total',count(*),'budget_million',coalesce(sum(c.total_budget_million),0),
    'running',count(*) filter(where c.status='running'),
    'pending',count(*) filter(where c.status in ('waiting_approval','waiting_high_approval')),
    'items',coalesce(jsonb_agg((to_jsonb(c)-'brief')||jsonb_build_object('finance',public.campaign_checks(c.id)) order by c.created_at desc,c.id),'[]')) into result
    from campaigns c where c.company_id=p.company_id;
  return result;
end $$;
revoke all on function public.campaign_checks(uuid) from public,anon,authenticated;
revoke all on function public.campaign_portfolio() from public,anon;
grant execute on function public.campaign_portfolio() to authenticated;

create or replace function public.campaign_strategy_command(p_campaign uuid,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; c campaigns; rec campaign_commands; before_state jsonb; result jsonb; field text;
begin
  p:=public.campaign_actor();
  if p.role<>'marketing' then raise exception 'campaign_forbidden'; end if;
  select * into c from campaigns where id=p_campaign and company_id=p.company_id for update;
  if not found then raise exception 'campaign_not_found'; end if;
  if c.owner_id is distinct from p.id then raise exception 'campaign_forbidden'; end if;
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' then raise exception 'campaign_invalid'; end if;
  select * into rec from campaign_commands where request_id=p_request;
  if found then
    if rec.campaign_id<>c.id or rec.actor_id<>p.id or rec.action<>'strategy' or rec.payload<>p_data then raise exception 'campaign_duplicate'; end if;
    return rec.response;
  end if;
  if c.updated_at<>p_version then raise exception 'campaign_stale'; end if;
  if c.status not in ('draft','planning','koc_search','shortlisted','negotiating','revision_required','rejected') then raise exception 'campaign_state'; end if;
  if (select count(*) from jsonb_object_keys(p_data))<>9 or exists(select 1 from jsonb_object_keys(p_data) k where k not in ('objective','goal_type','product','platform','audience_age','audience_gender','region','styles','desired_koc_count')) then raise exception 'campaign_invalid'; end if;
  foreach field in array array['objective','goal_type','product','audience_age','audience_gender','region','platform'] loop
    if jsonb_typeof(p_data->field) is distinct from 'string' or length(trim(p_data->>field))=0 then raise exception 'campaign_invalid'; end if;
  end loop;
  if length(trim(p_data->>'objective')) not between 3 and 2000 or length(p_data->>'goal_type') not between 2 and 100 or length(p_data->>'product')>300
    or length(p_data->>'audience_age')>100 or length(p_data->>'audience_gender')>50 or length(p_data->>'region')>150
    or p_data->>'platform' not in ('TikTok','Instagram','YouTube','Facebook') or jsonb_typeof(p_data->'desired_koc_count') is distinct from 'number'
    or (p_data->>'desired_koc_count')::numeric<>trunc((p_data->>'desired_koc_count')::numeric) or (p_data->>'desired_koc_count')::numeric not between 1 and 1000
    or jsonb_typeof(p_data->'styles') is distinct from 'array' then raise exception 'campaign_invalid'; end if;
  if jsonb_array_length(p_data->'styles') not between 1 and 8 or exists(select 1 from jsonb_array_elements(p_data->'styles') x where jsonb_typeof(x)<>'string' or length(trim(x#>>'{}')) not between 1 and 80) then raise exception 'campaign_invalid'; end if;
  before_state:=to_jsonb(c);
  update campaigns set objective=trim(p_data->>'objective'),goal_type=p_data->>'goal_type',
    tone=(select string_agg(s,', ' order by ord) from jsonb_array_elements_text(p_data->'styles') with ordinality as x(s,ord)),
    metadata=metadata||jsonb_build_object('planning',coalesce(metadata->'planning','{}')||(p_data-'objective'-'goal_type'))
    where id=c.id;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,before_data,after_data)
    values(p.company_id,p.id,'campaigns',c.id,'strategy',before_state,(select to_jsonb(x) from campaigns x where id=c.id));
  result:=public.campaign_workspace(c.id);
  insert into campaign_commands(request_id,company_id,campaign_id,actor_id,action,payload,response)
    values(p_request,p.company_id,c.id,p.id,'strategy',p_data,result);
  return result;
end $$;
revoke all on function public.campaign_strategy_command(uuid,uuid,timestamptz,jsonb) from public,anon;
grant execute on function public.campaign_strategy_command(uuid,uuid,timestamptz,jsonb) to authenticated;
commit;
