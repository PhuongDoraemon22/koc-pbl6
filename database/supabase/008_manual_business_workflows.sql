-- Manual KOC/content/payment/result workflows, not AI. Requires 006 and 007.
begin;
create table if not exists public.campaign_attachments (
  id uuid primary key, company_id uuid not null references public.companies(id),
  campaign_id uuid not null references public.campaigns(id),path text not null unique,
  original_name text not null,uploaded_by uuid not null references public.profiles(id),created_at timestamptz not null default now()
);
alter table public.campaign_attachments enable row level security;
create or replace function public.record_campaign_attachment(p_actor uuid,p_campaign uuid,p_id uuid,p_path text,p_name text)
returns uuid language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles;
begin
  select * into p from profiles where id=p_actor and role='marketing' and is_active;
  if not found or not exists(select 1 from campaigns c join companies t on t.id=c.company_id where c.id=p_campaign and c.company_id=p.company_id and c.owner_id=p.id and c.status<>'closed' and t.status='active')
    or p_path not like p.company_id::text||'/'||p_campaign::text||'/%' then raise exception 'campaign_forbidden'; end if;
  insert into campaign_attachments(id,company_id,campaign_id,path,original_name,uploaded_by) values(p_id,p.company_id,p_campaign,p_path,left(p_name,200),p.id);
  return p_id;
end $$;
revoke all on function public.record_campaign_attachment(uuid,uuid,uuid,text,text) from public,anon,authenticated;
grant execute on function public.record_campaign_attachment(uuid,uuid,uuid,text,text) to service_role;
alter table public.content_items add column if not exists brief_sent_at timestamptz;
alter table public.koc_performance_results add column if not exists source text;
alter table public.koc_performance_results add column if not exists measured_from date;
alter table public.koc_performance_results add column if not exists measured_to date;
create table if not exists public.collaboration_reviews (
  id uuid primary key default gen_random_uuid(), company_id uuid not null references public.companies(id),
  campaign_koc_id uuid not null references public.campaign_kocs(id),
  content_score integer not null check(content_score between 1 and 5),
  timeliness_score integer not null check(timeliness_score between 1 and 5),
  communication_score integer not null check(communication_score between 1 and 5),
  decision text not null check(decision in ('repeat','consider','avoid')), note text not null,
  created_by uuid not null references public.profiles(id),created_at timestamptz not null default now()
);
alter table public.collaboration_reviews enable row level security;
-- Keep the tested 006 implementation intact and inaccessible as a bypass RPC.
do $$ begin
  if to_regprocedure('public.campaign_command_base(uuid,text,uuid,timestamp with time zone,jsonb)') is null then
    alter function public.campaign_command(uuid,text,uuid,timestamptz,jsonb) rename to campaign_command_base;
  end if;
end $$;

create or replace function public.manual_workspace(p_campaign uuid)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; c public.campaigns; result jsonb;
begin
  p:=public.campaign_actor();
  select * into c from campaigns where id=p_campaign and company_id=p.company_id;
  if not found then raise exception 'campaign_not_found'; end if;
  result:=public.campaign_workspace(c.id)||jsonb_build_object(
    'kocs',coalesce((select jsonb_agg(to_jsonb(k)||jsonb_build_object('display_name',q.display_name,'platform',q.platform)) from campaign_kocs k join koc_profiles q on q.id=k.koc_id where k.campaign_id=c.id),'[]'),
    'content',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from content_items x where x.campaign_id=c.id),'[]'),
    'compliance',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from content_compliance_checks x join content_items i on i.id=x.content_item_id where i.campaign_id=c.id),'[]'),
    'contracts',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from koc_contracts x join campaign_kocs k on k.id=x.campaign_koc_id where k.campaign_id=c.id),'[]'),
    'offers',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from negotiation_offers x join campaign_kocs k on k.id=x.campaign_koc_id where k.campaign_id=c.id),'[]'),
    'payments',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from payments x join campaign_kocs k on k.id=x.campaign_koc_id where k.campaign_id=c.id),'[]'),
    'actuals',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from campaign_actual_results x where x.campaign_id=c.id),'[]'),
    'performance',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from koc_performance_results x join campaign_kocs k on k.id=x.campaign_koc_id where k.campaign_id=c.id),'[]'),
    'reviews',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from collaboration_reviews x join campaign_kocs k on k.id=x.campaign_koc_id where k.campaign_id=c.id),'[]'),
    'risks',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from brand_safety_flags x where x.campaign_id=c.id),'[]'),
    'risk_assignments',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from risk_assignments x join brand_safety_flags r on r.id=x.risk_id where r.campaign_id=c.id),'[]'),
    'koc_decisions',coalesce((select jsonb_agg(to_jsonb(x) order by x.decided_at desc) from approval_koc_decisions x join approval_packets a on a.id=x.packet_id where a.campaign_id=c.id),'[]'),
    'brand',(select to_jsonb(b) from brands b where b.id=c.brand_id and b.company_id=p.company_id),
    'relationships',coalesce((select jsonb_agg(to_jsonb(r)) from company_koc_relationships r where r.company_id=p.company_id),'[]'),
    'export_allowed',coalesce((select report_export_enabled from rule_configs where company_id=p.company_id),true) and coalesce((select (policies->>'allow_exports')::boolean from platform_settings where singleton),true));
  return result;
end $$;

create or replace function public.campaign_command(p_campaign uuid,p_action text,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; c public.campaigns; k public.campaign_kocs; item public.content_items;
  pay public.payments; contract public.koc_contracts; risk public.brand_safety_flags; assignment public.risk_assignments;
  receipt public.campaign_commands; pkt public.approval_packets; checkrow public.content_compliance_checks;
  rules public.rule_configs; brand public.brands; result jsonb; fields text[]; rid uuid; kid uuid; amount numeric;
  txt text; target text; issues jsonb; checklist jsonb; key text; reviewer boolean; editable boolean; raw_data jsonb:=p_data;
begin
  if p_action in ('packet_decide','budget_decide','payment_decide') and p_data->>'decision'='reject' then
    p:=public.campaign_actor();
    perform 1 from campaigns where id=p_campaign and company_id=p.company_id for update;
    if not found then raise exception 'campaign_not_found'; end if;
    if not exists(select 1 from campaign_commands where request_id=p_request)
      and length(trim(coalesce(p_data->>'reason','')))=0
      and coalesce((select (policies->>'require_rejection_reason')::boolean from platform_settings where singleton),true)=false then
      p_data:=jsonb_set(p_data,'{reason}',to_jsonb('Người duyệt không nhập lý do; chính sách hiện tại không bắt buộc.'::text));
    end if;
  end if;
  if p_action not in ('shortlist_save','shortlist_remove','relationship_save','offer_add','fee_finalize','contract_save','contract_stage',
      'payment_save','payment_submit','payment_decide','payment_paid','content_save','content_delete','content_stage','brief_sent',
      'compliance_check','compliance_review','actual_save','performance_add','review_add','risk_assign','risk_report','risk_resolve','risk_reopen','koc_decide','packet_partial','drift_review') then
    -- A full approval cannot silently ignore requested KOC replacements.
    if p_action='packet_decide' and p_data->>'decision'='approve' then
      p:=public.campaign_actor();
      perform 1 from campaigns where id=p_campaign and company_id=p.company_id for update;
      if exists(select 1 from approval_koc_decisions where packet_id=(p_data->>'id')::uuid and decision<>'keep') then raise exception 'campaign_not_ready'; end if;
    end if;
    result:=public.campaign_command_base(p_campaign,p_action,p_request,p_version,p_data);
    if raw_data is distinct from p_data then update campaign_commands set payload=raw_data where request_id=p_request and actor_id=auth.uid() and campaign_id=p_campaign; end if;
    return result;
  end if;
  p:=public.campaign_actor();
  select * into c from campaigns where id=p_campaign and company_id=p.company_id for update;
  if not found then raise exception 'campaign_not_found'; end if;
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' then raise exception 'campaign_invalid'; end if;
  select * into receipt from campaign_commands where request_id=p_request;
  if found then
    if receipt.actor_id<>p.id or receipt.campaign_id<>c.id or receipt.action<>p_action or receipt.payload<>p_data then raise exception 'campaign_duplicate'; end if;
    return receipt.response;
  end if;
  if c.updated_at<>p_version then raise exception 'campaign_stale'; end if;
  reviewer:=p.role in ('marketing_manager','business_admin');
  if p_action in ('payment_decide','compliance_review','risk_assign','risk_resolve','risk_reopen','koc_decide','packet_partial','drift_review') then
    if not reviewer then raise exception 'campaign_forbidden'; end if;
    if p.id=c.owner_id and p_action in ('payment_decide','compliance_review','koc_decide','packet_partial','drift_review') then raise exception 'campaign_forbidden'; end if;
  elsif p.role<>'marketing' or (c.owner_id<>p.id and p_action<>'risk_report') then raise exception 'campaign_forbidden'; end if;
  if c.status='closed' then raise exception 'campaign_state'; end if;
  editable:=c.status in ('draft','planning','koc_search','shortlisted','negotiating','revision_required','rejected');
  if p_action in ('shortlist_save','shortlist_remove','offer_add','fee_finalize') and not editable then raise exception 'campaign_state'; end if;
  fields:=case p_action
    when 'shortlist_save' then array['koc_id','group_type','notes'] when 'shortlist_remove' then array['id']
    when 'relationship_save' then array['koc_id','stage','notes','last_contact_at','next_contact_at']
    when 'offer_add' then array['campaign_koc_id','from_party','amount_million','deliverables','deadline','note']
    when 'fee_finalize' then array['campaign_koc_id','amount_million']
    when 'contract_save' then array['campaign_koc_id','deliverables','usage_channels','usage_months','exclusive_industry','file_url']
    when 'contract_stage' then array['id','status']
    when 'payment_save' then array['campaign_koc_id','label','amount_million','due_date','is_final']
    when 'payment_submit' then array['id'] when 'payment_paid' then array['id'] when 'payment_decide' then array['id','decision','reason']
    when 'content_save' then array['id','campaign_koc_id','title','platform','brief','caption','file_url','publish_date','publish_time']
    when 'content_delete' then array['id'] when 'brief_sent' then array['id'] when 'content_stage' then array['id','status','published_url','reason']
    when 'compliance_check' then array['id','disclosure','rights','claims'] when 'compliance_review' then array['id','decision','reason']
    when 'actual_save' then array['views','engagements','clicks','revenue_million','cost_million','source','measured_from','measured_to']
    when 'performance_add' then array['campaign_koc_id','views','engagements','clicks','revenue_million','source','measured_from','measured_to','note']
    when 'review_add' then array['campaign_koc_id','content_score','timeliness_score','communication_score','decision','note']
    when 'risk_assign' then array['id','assigned_to','due_date'] when 'risk_report' then array['id','text']
    when 'risk_resolve' then array['id','decision','reason'] when 'risk_reopen' then array['id','reason']
    when 'koc_decide' then array['id','campaign_koc_id','decision','reason'] when 'packet_partial' then array['id','reason']
    when 'drift_review' then array['decision','reason'] else null end;
  if exists(select 1 from jsonb_object_keys(p_data) x where not(x=any(fields))) or length(p_data::text)>30000 then raise exception 'campaign_invalid'; end if;
  rid:=nullif(p_data->>'id','')::uuid; kid:=nullif(p_data->>'campaign_koc_id','')::uuid;
  if kid is not null then
    select * into k from campaign_kocs where id=kid and campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
  end if;
  select * into rules from rule_configs where company_id=p.company_id;
  select * into brand from brands where id=c.brand_id and company_id=p.company_id;
  if p_data?'amount_million' then amount:=(p_data->>'amount_million')::numeric;
    if amount is null or amount<=0 or amount>100000000 or amount<>round(amount,2) then raise exception 'campaign_invalid'; end if; end if;
  txt:=trim(coalesce(p_data->>'reason',p_data->>'note',p_data->>'text',''));
  if nullif(p_data->>'file_url','') is not null then
    if p_data->>'file_url' like 'attachment:%' then
      if not exists(select 1 from campaign_attachments where id=substr(p_data->>'file_url',12)::uuid and campaign_id=c.id and company_id=p.company_id) then raise exception 'campaign_record'; end if;
    elsif p_data->>'file_url'!~'^https://[^[:space:]]+$' then raise exception 'campaign_invalid'; end if;
  end if;
  if p_action='shortlist_save' then
    kid:=(p_data->>'koc_id')::uuid;
    if not exists(select 1 from koc_profiles where id=kid) or coalesce(p_data->>'group_type','') not in ('main','backup','risky')
      or (p_data->>'group_type'='risky' and length(trim(coalesce(p_data->>'notes','')))<3) then raise exception 'campaign_invalid'; end if;
    select * into k from campaign_kocs where campaign_id=c.id and koc_id=kid;
    if k.id is not null and k.group_type::text<>p_data->>'group_type' then
      if k.contract_status in ('sent','signed') or exists(select 1 from payments where campaign_koc_id=k.id and status in ('waiting_approval','approved','paid')) then raise exception 'campaign_state'; end if;
      if p_data->>'group_type'='main' and coalesce(k.final_fee_million,0)+(select coalesce(sum(final_fee_million),0) from campaign_kocs where campaign_id=c.id and id<>k.id and group_type='main')>(public.campaign_checks(c.id)->>'koc_cap_million')::numeric then raise exception 'campaign_over_budget'; end if;
    end if;
    insert into campaign_kocs(company_id,campaign_id,koc_id,group_type,notes) values(p.company_id,c.id,kid,(p_data->>'group_type')::campaign_koc_group,p_data->>'notes')
      on conflict(campaign_id,koc_id) do update set group_type=excluded.group_type,notes=excluded.notes;
  elsif p_action='shortlist_remove' then
    select * into k from campaign_kocs where id=rid and campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
    if exists(select 1 from koc_contracts where campaign_koc_id=rid) or exists(select 1 from payments where campaign_koc_id=rid)
      or exists(select 1 from content_items where campaign_koc_id=rid) then raise exception 'campaign_state'; end if;
    delete from campaign_kocs where id=rid;
  elsif p_action='relationship_save' then
    kid:=(p_data->>'koc_id')::uuid;
    if not exists(select 1 from koc_profiles where id=kid) or coalesce(p_data->>'stage','') not in ('new','contacted','interested','negotiating','collaborating','completed','partner','inactive') then raise exception 'campaign_invalid'; end if;
    insert into company_koc_relationships(company_id,koc_id,owner_id,stage,notes,last_contact_at,next_contact_at)
      values(p.company_id,kid,p.id,p_data->>'stage',p_data->>'notes',(p_data->>'last_contact_at')::timestamptz,(p_data->>'next_contact_at')::timestamptz)
      on conflict(company_id,koc_id) do update set stage=excluded.stage,notes=excluded.notes,last_contact_at=excluded.last_contact_at,next_contact_at=excluded.next_contact_at;
  elsif p_action in ('offer_add','fee_finalize') then
    if kid is null or k.contract_status in ('sent','signed') or exists(select 1 from payments where campaign_koc_id=k.id and status in ('waiting_approval','approved','paid')) then raise exception 'campaign_state'; end if;
    if p_action='offer_add' then
      if coalesce(p_data->>'from_party','') not in ('company','koc') or length(trim(coalesce(p_data->>'deliverables','')))=0 then raise exception 'campaign_invalid'; end if;
      insert into negotiation_offers(company_id,campaign_koc_id,from_party,amount_million,deliverables,deadline,note,created_by)
        values(p.company_id,k.id,p_data->>'from_party',amount,p_data->>'deliverables',(p_data->>'deadline')::date,txt,p.id);
      update campaign_kocs set negotiation_status='negotiating',quoted_fee_million=case when p_data->>'from_party'='koc' then amount else quoted_fee_million end,
        offered_fee_million=case when p_data->>'from_party'='company' then amount else offered_fee_million end,final_fee_million=null where id=k.id;
    else
      if k.group_type='main' and amount+(select coalesce(sum(final_fee_million),0) from campaign_kocs where campaign_id=c.id and id<>k.id and group_type='main')>(public.campaign_checks(c.id)->>'koc_cap_million')::numeric then raise exception 'campaign_over_budget'; end if;
      if amount+(select coalesce(sum(final_fee_million),0) from campaign_kocs where campaign_id=c.id and id<>k.id and group_type='main')
        +(select coalesce(sum(amount_million),0) from campaign_expenses where campaign_id=c.id)>c.total_budget_million-c.reserve_budget_million then raise exception 'campaign_over_budget'; end if;
      update campaign_kocs set final_fee_million=amount,negotiation_status='finalized' where id=k.id;
    end if;
  elsif p_action='contract_save' then
    if kid is null or k.negotiation_status<>'finalized' or length(trim(coalesce(p_data->>'deliverables','')))=0 or (p_data->>'usage_months')::int not between 1 and 120
      or jsonb_typeof(p_data->'usage_channels') is distinct from 'array' or jsonb_typeof(p_data->'exclusive_industry') is distinct from 'boolean' then raise exception 'campaign_invalid'; end if;
    select * into contract from koc_contracts where campaign_koc_id=k.id order by created_at desc limit 1;
    if contract.status in ('sent','signed') then raise exception 'campaign_state'; end if;
    if contract.id is null then insert into koc_contracts(company_id,campaign_koc_id) values(p.company_id,k.id) returning * into contract; end if;
    update koc_contracts set deliverables=p_data->>'deliverables',usage_channels=array(select jsonb_array_elements_text(p_data->'usage_channels')),
      usage_months=(p_data->>'usage_months')::int,exclusive_industry=(p_data->>'exclusive_industry')::boolean,file_url=nullif(p_data->>'file_url',''),status='draft' where id=contract.id;
    update campaign_kocs set contract_status='draft' where id=k.id;
  elsif p_action='contract_stage' then
    select x.* into contract from koc_contracts x join campaign_kocs q on q.id=x.campaign_koc_id where x.id=rid and q.campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
    target:=p_data->>'status';
    if not coalesce((contract.status='draft' and target='sent') or (contract.status='sent' and target in ('signed','draft','cancelled')),false) then raise exception 'campaign_state'; end if;
    if target='signed' and nullif(contract.file_url,'') is null then raise exception 'campaign_not_ready'; end if;
    if target in ('sent','signed') and not exists(select 1 from campaign_kocs where id=contract.campaign_koc_id and negotiation_status='finalized' and final_fee_million is not null) then raise exception 'campaign_not_ready'; end if;
    update koc_contracts set status=target::contract_status,signed_at=case when target='signed' then now() end where id=rid;
    update campaign_kocs set contract_status=target::contract_status where id=contract.campaign_koc_id;
  elsif p_action='payment_save' then
    if kid is null or length(trim(coalesce(p_data->>'label','')))=0 or jsonb_typeof(p_data->'is_final') is distinct from 'boolean' then raise exception 'campaign_invalid'; end if;
    if amount+(select coalesce(sum(amount_million),0) from payments where campaign_koc_id=k.id and status<>'rejected')>coalesce(k.final_fee_million,0) then raise exception 'campaign_over_budget'; end if;
    insert into payments(company_id,campaign_koc_id,label,amount_million,due_date,is_final,approval_required)
      values(p.company_id,k.id,p_data->>'label',amount,(p_data->>'due_date')::date,(p_data->>'is_final')::boolean,amount>=coalesce(rules.payment_approval_threshold_million,10));
  elsif p_action in ('payment_submit','payment_decide','payment_paid') then
    select x.* into pay from payments x join campaign_kocs q on q.id=x.campaign_koc_id where x.id=rid and q.campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
    select * into k from campaign_kocs where id=pay.campaign_koc_id;
    if k.contract_status<>'signed' then raise exception 'campaign_not_ready'; end if;
    if p_action='payment_submit' then
      if pay.status not in ('planned','rejected') then raise exception 'campaign_state'; end if;
      if pay.amount_million+(select coalesce(sum(amount_million),0) from payments where campaign_koc_id=k.id and id<>pay.id and status<>'rejected')>coalesce(k.final_fee_million,0) then raise exception 'campaign_over_budget'; end if;
      update payments set approval_required=pay.amount_million>=coalesce(rules.payment_approval_threshold_million,10),status=case when pay.amount_million>=coalesce(rules.payment_approval_threshold_million,10) then 'waiting_approval'::payment_status else 'approved'::payment_status end,decision_reason=null where id=rid;
      perform campaign_notify(p.company_id,c.id,'marketing_manager',null,'Khoản chi cần kiểm tra',c.name);
    elsif p_action='payment_decide' then
      if pay.status<>'waiting_approval' or p_data->>'decision' not in ('approve','reject') or (p_data->>'decision'='reject' and length(txt)<3) then raise exception 'campaign_state'; end if;
      update payments set status=case when p_data->>'decision'='approve' then 'approved'::payment_status else 'rejected'::payment_status end,decided_by=p.id,decision_reason=txt where id=rid;
    else
      if pay.status<>'approved' then raise exception 'campaign_state'; end if;
      if pay.is_final and (not exists(select 1 from content_items where campaign_koc_id=k.id) or exists(select 1 from content_items where campaign_koc_id=k.id and status<>'published')) then raise exception 'campaign_not_ready'; end if;
      if pay.is_final and exists(select 1 from content_items i where i.campaign_koc_id=k.id and coalesce((select x.status from content_compliance_checks x where x.content_item_id=i.id order by x.created_at desc,x.id desc limit 1),'pending') not in ('passed','overridden')) then raise exception 'campaign_not_ready'; end if;
      update payments set status='paid',paid_at=now() where id=rid;
    end if;
  elsif p_action='content_save' then
    if length(trim(coalesce(p_data->>'title',''))) not between 1 and 300 or coalesce(p_data->>'platform','') not in ('TikTok','Instagram','Facebook','YouTube') then raise exception 'campaign_invalid'; end if;
    if rid is not null then
      select * into item from content_items where id=rid and campaign_id=c.id;
      if not found then raise exception 'campaign_record'; end if;
      if item.status='published' then raise exception 'campaign_state'; end if;
    else insert into content_items(company_id,campaign_id,title,platform) values(p.company_id,c.id,p_data->>'title',p_data->>'platform') returning * into item; end if;
    update content_items set campaign_koc_id=kid,title=p_data->>'title',platform=p_data->>'platform',brief=p_data->>'brief',caption=p_data->>'caption',file_url=nullif(p_data->>'file_url',''),
      publish_date=(p_data->>'publish_date')::date,publish_time=(p_data->>'publish_time')::time,brief_sent_at=null,
      status=case when kid is null then 'not_assigned'::content_status else 'assigned'::content_status end where id=item.id;
    insert into content_compliance_checks(company_id,content_item_id) values(p.company_id,item.id);
  elsif p_action in ('content_delete','content_stage','brief_sent','compliance_check','compliance_review') then
    select * into item from content_items where id=rid and campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
    if p_action='content_delete' then
      if item.status not in ('not_assigned','assigned','needs_revision') then raise exception 'campaign_state'; end if;
      delete from content_items where id=rid;
    elsif p_action='brief_sent' then
      if item.campaign_koc_id is null or length(trim(coalesce(item.brief,'')))=0 then raise exception 'campaign_not_ready'; end if;
      update content_items set brief_sent_at=now() where id=rid;
    elsif p_action='compliance_check' then
      issues:='[]';
      foreach key in array coalesce(brand.avoid_keywords,'{}'::text[]) loop
        if key<>'' and strpos(lower(coalesce(item.caption,'')),lower(key))>0 then issues:=issues||jsonb_build_array('Từ cần tránh: '||key); end if;
      end loop;
      if coalesce((select (policies->>'require_disclosure')::boolean from platform_settings where singleton),true)
        and strpos(lower(coalesce(item.caption,'')),lower(coalesce(brand.brand_rules->>'required_disclosure','#QuangCao')))=0 then issues:=issues||jsonb_build_array('Thiếu công bố hợp tác'); end if;
      checklist:='[]';
      foreach key in array array['disclosure','rights','claims'] loop
        if jsonb_typeof(p_data->key) is distinct from 'boolean' then raise exception 'campaign_invalid'; end if;
        checklist:=checklist||jsonb_build_array(jsonb_build_object('label',case key when 'disclosure' then 'Công bố hợp tác' when 'rights' then 'Quyền nội dung' else 'Thông tin đã kiểm chứng' end,'checked',(p_data->>key)::boolean));
      end loop;
      insert into content_compliance_checks(company_id,content_item_id,status,checklist,issues,checked_by,checked_at)
        values(p.company_id,rid,'pending',checklist,issues,p.id,now());
      perform campaign_notify(p.company_id,c.id,'marketing_manager',null,'Nội dung chờ kiểm tra tuân thủ',item.title);
    elsif p_action='compliance_review' then
      select * into checkrow from content_compliance_checks where content_item_id=rid order by created_at desc,id desc limit 1;
      if checkrow.id is null or checkrow.checked_by is null or checkrow.status<>'pending' or item.status<>'submitted' or p_data->>'decision' not in ('passed','failed','overridden') then raise exception 'campaign_not_ready'; end if;
      if p_data->>'decision'='passed' and (jsonb_array_length(checkrow.issues)>0 or jsonb_array_length(checkrow.checklist)<>3 or exists(select 1 from jsonb_array_elements(checkrow.checklist) x where (x->>'checked')::boolean is distinct from true)) then raise exception 'campaign_not_ready'; end if;
      if p_data->>'decision'<>'passed' and length(txt)<3 then raise exception 'campaign_invalid'; end if;
      update content_compliance_checks set status=(p_data->>'decision')::compliance_status,checked_by=p.id,checked_at=now(),override_reason=txt where id=checkrow.id;
      if p_data->>'decision'='failed' then update content_items set status='needs_revision' where id=rid; end if;
    else
      target:=p_data->>'status';
      if target='submitted' and item.status in ('assigned','needs_revision') and item.campaign_koc_id is not null and (length(coalesce(item.caption,''))>0 or item.file_url is not null) then
        update content_items set status='submitted' where id=rid;
      elsif target='published' and item.status='approved' and c.status='running' and coalesce(p_data->>'published_url','')~'^https://[^[:space:]]+$' then
        update content_items set status='published',published_url=p_data->>'published_url' where id=rid;
      else raise exception 'campaign_state'; end if;
    end if;
    -- Passing compliance is a human reviewer decision, never a Marketing self-approval.
    if p_action='compliance_review' and p_data->>'decision' in ('passed','overridden') then
      update content_items set status='approved' where id=rid and status='submitted';
    end if;
  elsif p_action in ('actual_save','performance_add') then
    if p_action='performance_add' and kid is null then raise exception 'campaign_invalid'; end if;
    if length(trim(coalesce(p_data->>'source',''))) not between 3 and 2000 or (p_data->>'measured_from')::date is null or (p_data->>'measured_to')::date is null
      or (p_data->>'measured_from')::date>(p_data->>'measured_to')::date or (p_data->>'measured_to')::date>(now() at time zone 'Asia/Ho_Chi_Minh')::date then raise exception 'campaign_invalid'; end if;
    foreach key in array array['views','engagements','clicks'] loop
      if (p_data->>key)::bigint is null or (p_data->>key)::bigint not between 0 and 2147483647 then raise exception 'campaign_invalid'; end if;
    end loop;
    if (p_data->>'revenue_million')::numeric<0 or (p_data->>'cost_million')::numeric<0 then raise exception 'campaign_invalid'; end if;
    if p_action='actual_save' then
      insert into campaign_actual_results(company_id,campaign_id,views,engagements,clicks,revenue_million,cost_million,source,measured_from,measured_to,created_by)
        values(p.company_id,c.id,(p_data->>'views')::int,(p_data->>'engagements')::int,(p_data->>'clicks')::int,(p_data->>'revenue_million')::numeric,(p_data->>'cost_million')::numeric,p_data->>'source',(p_data->>'measured_from')::date,(p_data->>'measured_to')::date,p.id);
    else insert into koc_performance_results(company_id,campaign_koc_id,views,engagements,clicks,revenue_million,source,measured_from,measured_to,note,created_by)
        values(p.company_id,k.id,(p_data->>'views')::int,(p_data->>'engagements')::int,(p_data->>'clicks')::int,(p_data->>'revenue_million')::numeric,p_data->>'source',(p_data->>'measured_from')::date,(p_data->>'measured_to')::date,txt,p.id); end if;
  elsif p_action='review_add' then
    if kid is null or (p_data->>'content_score')::int not between 1 and 5 or (p_data->>'timeliness_score')::int not between 1 and 5
      or (p_data->>'communication_score')::int not between 1 and 5 or coalesce(p_data->>'decision','') not in ('repeat','consider','avoid') or length(txt)<3 then raise exception 'campaign_invalid'; end if;
    insert into collaboration_reviews(company_id,campaign_koc_id,content_score,timeliness_score,communication_score,decision,note,created_by)
      values(p.company_id,k.id,(p_data->>'content_score')::int,(p_data->>'timeliness_score')::int,(p_data->>'communication_score')::int,p_data->>'decision',txt,p.id);
    insert into company_koc_relationships(company_id,koc_id,owner_id,stage,notes) values(p.company_id,k.koc_id,p.id,case when p_data->>'decision'='avoid' then 'inactive' else 'partner' end,txt)
      on conflict(company_id,koc_id) do update set stage=excluded.stage,notes=excluded.notes;
  elsif p_action in ('risk_assign','risk_report','risk_resolve','risk_reopen') then
    select * into risk from brand_safety_flags where id=rid and campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
    if p_action='risk_assign' then
      if risk.status in ('closed','overridden') or (p_data->>'due_date')::date is null or not exists(select 1 from profiles where id=(p_data->>'assigned_to')::uuid and company_id=p.company_id and is_active and role='marketing') then raise exception 'campaign_invalid'; end if;
      insert into risk_assignments(company_id,risk_id,assigned_to,assigned_by,due_date) values(p.company_id,rid,(p_data->>'assigned_to')::uuid,p.id,(p_data->>'due_date')::date);
      update brand_safety_flags set status='assigned' where id=rid;
    elsif p_action='risk_report' then
      select * into assignment from risk_assignments where risk_id=rid order by created_at desc limit 1;
      if assignment.assigned_to is distinct from p.id or assignment.status not in ('open','reopened') or length(txt)<3 then raise exception 'campaign_forbidden'; end if;
      update risk_assignments set status='reported',report_note=txt,reported_at=now() where id=assignment.id;
      update brand_safety_flags set status='reported' where id=rid;
    elsif p_action='risk_reopen' then
      if length(txt)<3 then raise exception 'campaign_invalid'; end if;
      update brand_safety_flags set status='open',resolved_by=null,resolved_at=null where id=rid;
    else
      if length(txt)<3 or p_data->>'decision' not in ('closed','overridden') then raise exception 'campaign_invalid'; end if;
      update brand_safety_flags set status=(p_data->>'decision')::risk_status,resolved_by=p.id,resolved_at=now(),override_reason=txt where id=rid;
      update risk_assignments set status='confirmed',confirmed_by=p.id,confirmed_at=now() where risk_id=rid and status='reported';
    end if;
  elsif p_action in ('koc_decide','packet_partial') then
    select * into pkt from approval_packets where id=rid and campaign_id=c.id and status in ('waiting','waiting_high_approval');
    if not found then raise exception 'campaign_state'; end if;
    if (pkt.current_level='level_1' and p.role<>'marketing_manager') or (pkt.current_level='high_level' and p.role<>'business_admin') or p.id=c.owner_id then raise exception 'campaign_forbidden'; end if;
    if p_action='koc_decide' then
      if kid is null or coalesce(p_data->>'decision','') not in ('keep','replace','remove') or (p_data->>'decision'<>'keep' and length(txt)<3) then raise exception 'campaign_invalid'; end if;
      insert into approval_koc_decisions(company_id,packet_id,campaign_koc_id,decision,reason,decided_by) values(p.company_id,pkt.id,k.id,(p_data->>'decision')::koc_decision_type,txt,p.id)
        on conflict(packet_id,campaign_koc_id) do update set decision=excluded.decision,reason=excluded.reason,decided_by=excluded.decided_by,decided_at=now();
    else
      if length(txt)<3 or not exists(select 1 from approval_koc_decisions where packet_id=pkt.id and decision<>'keep') then raise exception 'campaign_not_ready'; end if;
      insert into approval_decisions(company_id,packet_id,level,decision,reason,decided_by) values(p.company_id,pkt.id,pkt.current_level,'approve_partial',txt,p.id);
      update approval_packets set status='revision_required',resolved_at=now() where id=pkt.id;
      update sla_records set closed_at=now() where packet_id=pkt.id;
      update campaigns set status='revision_required' where id=c.id;
    end if;
  elsif p_action='drift_review' then
    if length(txt)<3 or p_data->>'decision'<>'request_revision' then raise exception 'campaign_invalid'; end if;
    select * into pkt from approval_packets where campaign_id=c.id order by packet_no desc limit 1;
    if pkt.status is distinct from 'approved' or pkt.snapshot is not distinct from public.campaign_snapshot(c.id) then raise exception 'campaign_state'; end if;
    update campaigns set status='revision_required' where id=c.id;
    -- Original approved snapshot remains immutable and available for comparison.
  end if;
  update campaigns set updated_at=clock_timestamp() where id=c.id;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,after_data,reason) values(p.company_id,p.id,'campaigns',c.id,p_action,p_data,txt);
  perform campaign_notify(p.company_id,c.id,null,case when reviewer then c.owner_id else null end,'Cập nhật nghiệp vụ: '||c.name,'Một nghiệp vụ trong chiến dịch đã được cập nhật.');
  result:=jsonb_build_object('message','Đã lưu nghiệp vụ.','campaign',(select to_jsonb(x) from campaigns x where id=c.id));
  insert into campaign_commands(request_id,company_id,campaign_id,actor_id,action,payload,response) values(p_request,p.company_id,c.id,p.id,p_action,raw_data,result);
  return result;
end $$;
-- These tables must follow state/tenant/role checks even for direct Supabase clients.
create or replace function public.guard_manual_direct_write()
returns trigger language plpgsql set search_path=public,pg_temp as $$
begin
  if current_user in ('authenticated','anon') then raise exception 'campaign_forbidden'; end if;
  if tg_op='DELETE' then return old; end if;
  return new;
end $$;
do $$ declare t text; begin
  foreach t in array array['campaign_kocs','company_koc_relationships','negotiation_offers','koc_contracts','payments','content_items','content_compliance_checks','campaign_actual_results','koc_performance_results','collaboration_reviews','brand_safety_flags','risk_assignments'] loop
    execute format('drop trigger if exists guard_manual_write on public.%I',t);
    execute format('create trigger guard_manual_write before insert or update or delete on public.%I for each row execute function public.guard_manual_direct_write()',t);
  end loop;
end $$;
revoke all on function public.campaign_command_base(uuid,text,uuid,timestamptz,jsonb),public.manual_workspace(uuid),public.campaign_command(uuid,text,uuid,timestamptz,jsonb) from public,anon,authenticated;
grant execute on function public.manual_workspace(uuid),public.campaign_command(uuid,text,uuid,timestamptz,jsonb) to authenticated;
create or replace function public.weekly_report(p_from date)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; v_end date;
begin
  p:=public.campaign_actor(); v_end:=p_from+6;
  if p_from is null then raise exception 'campaign_invalid'; end if;
  return jsonb_build_object('from',p_from,'to',v_end,
    'decisions',coalesce((select jsonb_agg(to_jsonb(x) order by x.decided_at desc) from (
      select d.*,c.name as campaign_name from approval_decisions d join approval_packets a on a.id=d.packet_id join campaigns c on c.id=a.campaign_id
      where d.company_id=p.company_id and (d.decided_at at time zone 'Asia/Ho_Chi_Minh')::date between p_from and v_end) x),'[]'),
    'payments',coalesce((select jsonb_agg(to_jsonb(x) order by x.paid_at desc) from (
      select t.*,c.name as campaign_name from payments t join campaign_kocs k on k.id=t.campaign_koc_id join campaigns c on c.id=k.campaign_id
      where t.company_id=p.company_id and t.status='paid' and (t.paid_at at time zone 'Asia/Ho_Chi_Minh')::date between p_from and v_end) x),'[]'),
    'actuals',coalesce((select jsonb_agg(to_jsonb(x)) from (
      select distinct on(r.campaign_id) r.*,c.name as campaign_name from campaign_actual_results r join campaigns c on c.id=r.campaign_id
      where r.company_id=p.company_id and r.measured_from=p_from and r.measured_to=v_end order by r.campaign_id,r.created_at desc,r.id desc) x),'[]'),
    'open_risks',(select count(*) from brand_safety_flags where company_id=p.company_id and status in ('open','assigned','reported')),
    'overdue_conditions',(select count(*) from approval_conditions where company_id=p.company_id and status<>'confirmed' and due_date<(now() at time zone 'Asia/Ho_Chi_Minh')::date),
    'export_allowed',coalesce((select report_export_enabled from rule_configs where company_id=p.company_id),true) and coalesce((select (policies->>'allow_exports')::boolean from platform_settings where singleton),true));
end $$;
revoke all on function public.weekly_report(date) from public,anon,authenticated;
grant execute on function public.weekly_report(date) to authenticated;
notify pgrst,'reload schema';
commit;
