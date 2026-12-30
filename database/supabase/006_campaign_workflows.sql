-- Run after 001, 003, 004. Safe to rerun. No KOC, AI output or measurements are seeded.
begin;

create table if not exists public.campaign_notes (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  author_id uuid references public.profiles(id) on delete set null,
  text text not null check (length(trim(text)) between 1 and 6000),
  created_at timestamptz not null default now()
);
create table if not exists public.campaign_tasks (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  title text not null check (length(trim(title)) between 1 and 300),
  assigned_to uuid references public.profiles(id) on delete set null,
  due_date date, completed_at timestamptz,
  created_at timestamptz not null default now()
);
create table if not exists public.campaign_expenses (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  title text not null check (length(trim(title)) between 1 and 300),
  amount_million numeric(12,2) not null check (amount_million > 0 and amount_million <= 100000000),
  spent_on date not null, created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now()
);
create table if not exists public.campaign_manual_checks (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  key text not null check (key in ('utm', 'promotion', 'support', 'stock')),
  done boolean not null default false,
  checked_by uuid references public.profiles(id) on delete set null,
  checked_at timestamptz not null default now(),
  unique (campaign_id, key)
);
create table if not exists public.campaign_commands (
  request_id uuid primary key, company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  actor_id uuid not null references public.profiles(id), action text not null, payload jsonb not null,
  response jsonb not null, created_at timestamptz not null default now()
);
alter table public.sla_records add column if not exists last_reminded_at timestamptz;
do $$ declare t text; begin
  foreach t in array array['campaign_notes','campaign_tasks','campaign_expenses','campaign_manual_checks','campaign_commands'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists campaign_read on public.%I', t);
    execute format('create policy campaign_read on public.%I for select to authenticated using (company_id = public.current_company_id())', t);
    execute format('grant select on public.%I to authenticated', t);
    execute format('create index if not exists %I on public.%I(campaign_id)', t || '_campaign', t);
  end loop;
  -- Writes to workflow records must not bypass transaction validation through PostgREST.
  foreach t in array array['campaign_notes','campaign_tasks','campaign_expenses','campaign_manual_checks','campaign_commands',
    'campaign_milestones','campaign_scenarios','approval_packets','approval_decisions','approval_questions',
    'approval_conditions','sla_records','budget_requests','delegations'] loop
    execute format('revoke insert, update, delete on public.%I from authenticated, anon', t);
  end loop;
end $$;

-- Existing draft wizard may update its own draft, but may not self-approve a campaign.
create or replace function public.guard_campaign_direct_write()
returns trigger language plpgsql set search_path = public, pg_temp as $$
begin
  if current_user in ('authenticated', 'anon') then
    if not exists(select 1 from public.profiles p join public.companies c on c.id=p.company_id
      where p.id=auth.uid() and p.id=new.owner_id and p.company_id=new.company_id
      and p.role='marketing' and p.is_active and c.status='active') or new.status<>'draft' then
      raise exception 'campaign_forbidden';
    end if;
    if tg_op='UPDATE' then
      if old.status<>'draft' or old.owner_id is distinct from new.owner_id or old.company_id<>new.company_id then
        raise exception 'campaign_forbidden';
      end if;
    end if;
  end if;
  return new;
end $$;
drop trigger if exists campaign_direct_guard on public.campaigns;
create trigger campaign_direct_guard before insert or update on public.campaigns
for each row execute function public.guard_campaign_direct_write();
revoke delete on public.campaigns from authenticated, anon;

create or replace function public.campaign_actor()
returns public.profiles language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles;
begin
  select x.* into p from public.profiles x join public.companies c on c.id=x.company_id
  where x.id=auth.uid() and x.is_active and c.status='active'
    and x.role in ('marketing','marketing_manager','business_admin');
  if not found then raise exception 'campaign_forbidden'; end if;
  return p;
end $$;

-- Only business configuration is compared; notes/tasks/check confirmations do not invalidate approval.
create or replace function public.campaign_snapshot(p_campaign uuid)
returns jsonb language sql stable security definer set search_path=public,pg_temp as $$
  select jsonb_build_object(
    'schema_version', 1,
    'campaign', jsonb_build_object('id',c.id,'name',c.name,'brand_id',c.brand_id,'objective',c.objective,
      'goal_type',c.goal_type,'tone',c.tone,'brief',c.brief,'kpi',c.kpi,'planning',c.metadata->'planning',
      'start_date',c.start_date,'end_date',c.end_date,'total_budget_million',c.total_budget_million,
      'reserve_budget_million',c.reserve_budget_million,'target_revenue_million',c.target_revenue_million),
    'kocs', coalesce((select jsonb_agg((to_jsonb(k)-'created_at'-'updated_at')||jsonb_build_object('display_name',p.display_name,'platform',p.platform) order by k.id)
      from public.campaign_kocs k join public.koc_profiles p on p.id=k.koc_id where k.campaign_id=c.id and k.company_id=c.company_id),'[]'::jsonb),
    'expenses', coalesce((select jsonb_agg(to_jsonb(e)-'created_at' order by e.id)
      from public.campaign_expenses e where e.campaign_id=c.id),'[]'::jsonb),
    'scenario', (select to_jsonb(s)-'created_at'-'updated_at' from public.campaign_scenarios s
      where s.campaign_id=c.id and s.id::text=c.metadata->>'selected_scenario_id'),
    'exclude_from_ai_training',coalesce(c.metadata->'exclude_from_ai_training','false'::jsonb)
  ) from public.campaigns c where c.id=p_campaign
$$;

create or replace function public.campaign_checks(p_campaign uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare c public.campaigns; n integer; fees numeric; extras numeric; cap numeric; result jsonb;
begin
  select * into c from public.campaigns where id=p_campaign;
  select count(*),coalesce(sum(coalesce(final_fee_million,offered_fee_million,quoted_fee_million,0)),0)
    into n,fees from public.campaign_kocs where campaign_id=c.id and group_type='main';
  select coalesce(sum(amount_million),0) into extras from public.campaign_expenses where campaign_id=c.id;
  cap := (c.total_budget_million-c.reserve_budget_million);
  if c.metadata->'planning'->>'koc_percent' is not null then
    cap := least(cap,c.total_budget_million*(c.metadata->'planning'->>'koc_percent')::numeric/100
      +coalesce((c.metadata->'budget_adjustments'->>'reserve_released_million')::numeric,0));
  end if;
  select jsonb_build_object('main_count',n,'commitment_million',fees,'expenses_million',extras,'koc_cap_million',cap,
    'remaining_million',c.total_budget_million-fees-extras,
    'paid_million',coalesce((select sum(p.amount_million) from public.payments p join public.campaign_kocs k
      on k.id=p.campaign_koc_id where k.campaign_id=c.id and p.company_id=c.company_id and p.status='paid'),0),
    'checks',jsonb_build_array(
      jsonb_build_object('key','kocs','ok',n>=3,'title','Đã chọn ít nhất 3 KOC chính'),
      jsonb_build_object('key','prices','ok',n>0 and not exists(select 1 from public.campaign_kocs k
        where k.campaign_id=c.id and k.group_type='main' and (k.final_fee_million is null or k.negotiation_status<>'finalized')),'title','Đã chốt giá với mọi KOC'),
      jsonb_build_object('key','briefs','ok',n>0 and not exists(select 1 from public.campaign_kocs k
        where k.campaign_id=c.id and k.group_type='main' and not exists(select 1 from public.content_items i
          where i.campaign_koc_id=k.id and length(trim(coalesce(i.brief,'')))>0)),'title','Đã có brief cho mọi KOC'),
      jsonb_build_object('key','contracts','ok',n>0 and not exists(select 1 from public.campaign_kocs k
        where k.campaign_id=c.id and k.group_type='main' and not exists(select 1 from public.koc_contracts t
          where t.campaign_koc_id=k.id and t.status='signed')),'title','Hợp đồng đã ký đủ'),
      jsonb_build_object('key','deposits','ok',n>0 and not exists(select 1 from public.campaign_kocs k
        where k.campaign_id=c.id and k.group_type='main' and not exists(select 1 from public.payments p
          where p.campaign_koc_id=k.id and not p.is_final and p.status='paid')),'title','Đã thanh toán đợt đầu'),
      jsonb_build_object('key','compliance','ok',n>0 and not exists(select 1 from public.campaign_kocs k
        where k.campaign_id=c.id and k.group_type='main' and not exists(select 1 from public.content_items i
          join public.content_compliance_checks h on h.content_item_id=i.id
          where i.campaign_koc_id=k.id and h.status in ('passed','overridden'))),'title','Nội dung đã qua tuân thủ'),
      jsonb_build_object('key','budget','ok',fees<=cap and fees+extras<=c.total_budget_million-c.reserve_budget_million,'title','Cam kết và chi phí trong ngân sách khả dụng'),
      jsonb_build_object('key','risks','ok',not exists(select 1 from public.brand_safety_flags r
        where r.campaign_id=c.id and r.level='high' and r.status not in ('closed','overridden')),'title','Không còn rủi ro cao chưa xử lý')
    )) into result;
  return result;
end $$;

create or replace function public.campaign_workspace(p_campaign uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p public.profiles; c public.campaigns; snap jsonb; pkt public.approval_packets;
begin
  p:=public.campaign_actor();
  select * into c from public.campaigns where id=p_campaign and company_id=p.company_id;
  if not found then raise exception 'campaign_not_found'; end if;
  snap:=public.campaign_snapshot(c.id);
  select * into pkt from public.approval_packets where campaign_id=c.id order by packet_no desc limit 1;
  return jsonb_build_object('campaign',to_jsonb(c),'finance',public.campaign_checks(c.id),
    'preview',snap,'drift',pkt.status='approved' and pkt.snapshot is distinct from snap,
    'can_manage',c.owner_id=p.id and p.role='marketing','role',p.role,'actor_id',p.id,
    'rules',coalesce((select jsonb_agg(r) from public.rule_configs r where r.company_id=p.company_id),'[]'::jsonb),
    'delegations',coalesce((select jsonb_agg(d) from public.delegations d where d.company_id=p.company_id and d.is_active and d.active_until>=(now() at time zone 'Asia/Ho_Chi_Minh')::date),'[]'::jsonb),
    'notes',coalesce((select jsonb_agg(n order by n.created_at desc,n.id) from public.campaign_notes n where campaign_id=c.id),'[]'::jsonb),
    'tasks',coalesce((select jsonb_agg(t order by t.due_date,t.id) from public.campaign_tasks t where campaign_id=c.id),'[]'::jsonb),
    'expenses',coalesce((select jsonb_agg(e order by e.spent_on desc,e.id) from public.campaign_expenses e where campaign_id=c.id),'[]'::jsonb),
    'checks',coalesce((select jsonb_agg(h order by h.key) from public.campaign_manual_checks h where campaign_id=c.id),'[]'::jsonb),
    'milestones',coalesce((select jsonb_agg(m order by m.sort_order,m.id) from public.campaign_milestones m where campaign_id=c.id),'[]'::jsonb),
    'scenarios',coalesce((select jsonb_agg(s order by s.created_at,s.id) from public.campaign_scenarios s where campaign_id=c.id),'[]'::jsonb),
    'budgets',coalesce((select jsonb_agg(b order by b.created_at desc,b.id) from public.budget_requests b where campaign_id=c.id),'[]'::jsonb),
    'conditions',coalesce((select jsonb_agg(d order by d.due_date,d.id) from public.approval_conditions d where campaign_id=c.id),'[]'::jsonb),
    'approvals',coalesce((select jsonb_agg(a order by a.packet_no desc) from public.approval_packets a where campaign_id=c.id),'[]'::jsonb),
    'questions',coalesce((select jsonb_agg(q order by q.created_at desc,q.id) from public.approval_questions q join public.approval_packets a on a.id=q.packet_id where a.campaign_id=c.id),'[]'::jsonb),
    'decisions',coalesce((select jsonb_agg(d order by d.decided_at desc,d.id) from public.approval_decisions d join public.approval_packets a on a.id=d.packet_id where a.campaign_id=c.id),'[]'::jsonb),
    'sla',coalesce((select jsonb_agg(s) from public.sla_records s join public.approval_packets a on a.id=s.packet_id where a.campaign_id=c.id),'[]'::jsonb),
    'members',coalesce((select jsonb_agg(jsonb_build_object('id',m.id,'full_name',m.full_name,'role',m.role) order by m.full_name) from public.profiles m where m.company_id=p.company_id and m.is_active),'[]'::jsonb),
    'history',coalesce((select jsonb_agg(h order by h.created_at desc,h.id) from (select id,actor_id,action,after_data,created_at from public.audit_logs where company_id=p.company_id and entity_table='campaigns' and entity_id=c.id order by created_at desc,id limit 100) h),'[]'::jsonb));
end $$;

create or replace function public.campaign_portfolio()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p public.profiles; result jsonb;
begin
  p:=public.campaign_actor();
  select jsonb_build_object('total',count(*),'budget_million',coalesce(sum(total_budget_million),0),
    'running',count(*) filter(where status='running'),
    'pending',count(*) filter(where status in ('waiting_approval','waiting_high_approval')),
    'items',coalesce(jsonb_agg(jsonb_build_object('id',id,'name',name,'status',status,'owner_id',owner_id,
      'start_date',start_date,'end_date',end_date,'updated_at',updated_at,'total_budget_million',total_budget_million,
      'finance',public.campaign_checks(id)) order by created_at desc,id),'[]'::jsonb)) into result
  from public.campaigns where company_id=p.company_id;
  return result;
end $$;

create or replace function public.campaign_notify(p_company uuid,p_campaign uuid,p_role public.app_role,p_user uuid,p_title text,p_body text)
returns void language sql security definer set search_path=public,pg_temp as $$
  insert into public.notifications(company_id,user_id,role,title,body,link_path)
  select p_company,p.id,p.role,p_title,p_body,'/app#/campaign/'||case when p_title ilike '%ngân sách%' or p_title ilike '%điều kiện%' then 'budget' when p_title ilike '%câu hỏi%' or p_title ilike '%trả lời%' then 'questions' else 'packets' end||'?campaign='||p_campaign
  from public.profiles p where p.company_id=p_company and p.is_active
    and ((p_user is not null and p.id=p_user) or (p_user is null and p.role=p_role))
$$;

create or replace function public.campaign_command(p_campaign uuid,p_action text,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; c public.campaigns; receipt public.campaign_commands; result jsonb;
  rid uuid; amount numeric; txt text; target text; editable boolean; financial jsonb; latest public.approval_packets;
  b public.budget_requests; cond public.approval_conditions; q public.approval_questions;
  rules public.rule_configs; snap jsonb; next_status public.campaign_status; lvl public.approval_level;
  prior jsonb; assignment uuid; fields text[]; field text; decision text; delegated uuid;
begin
  p:=public.campaign_actor();
  -- Serializes commands and protects request/decision races for the same campaign.
  select * into c from public.campaigns where id=p_campaign and company_id=p.company_id for update;
  if not found then raise exception 'campaign_not_found'; end if;
  if p.role='marketing' and c.owner_id is distinct from p.id and p_action not in ('condition_report','budget_seen','task_toggle') then raise exception 'campaign_forbidden'; end if;
  if p_request is null or p_version is null or p_data is null or jsonb_typeof(p_data)<>'object' then raise exception 'campaign_invalid'; end if;
  select * into receipt from public.campaign_commands where request_id=p_request;
  if found then
    if receipt.actor_id<>p.id or receipt.campaign_id<>c.id or receipt.action<>p_action or receipt.payload<>p_data then raise exception 'campaign_duplicate'; end if;
    return receipt.response;
  end if;
  if c.updated_at<>p_version then raise exception 'campaign_stale'; end if;
  -- SQL validation is required too: authenticated clients can call the RPC directly.
  fields:=case p_action
    when 'note_add' then array['text'] when 'note_delete' then array['id']
    when 'task_save' then array['id','title','due_date','assigned_to'] when 'milestone_save' then array['id','title','due_date','assigned_to']
    when 'task_toggle' then array['id','done'] when 'milestone_toggle' then array['id','done']
    when 'task_delete' then array['id'] when 'milestone_delete' then array['id']
    when 'expense_add' then array['title','amount_million','spent_on'] when 'expense_delete' then array['id']
    when 'schedule' then array['start_date','end_date']
    when 'targets' then array['target_views','target_engagements','target_orders','target_er','target_content_count','target_revenue_million']
    when 'brief' then array['text'] when 'check' then array['key','done']
    when 'scenario_save' then array['id','name','description','estimated_cost_million','koc_percent','ads_percent','large_count','medium_count','micro_count','platform','format']
    when 'scenario_select' then array['id'] when 'scenario_delete' then array['id']
    when 'budget_request' then array['request_type','amount_million','reason']
    when 'budget_cancel' then array['id'] when 'budget_seen' then array['id']
    when 'condition_report' then array['id','text'] when 'answer' then array['id','text']
    when 'transition' then array['status'] when 'packet_submit' then array[]::text[]
    when 'packet_withdraw' then array['id'] when 'packet_remind' then array['id']
    when 'packet_decide' then array['id','decision','reason'] when 'budget_decide' then array['id','decision','reason']
    when 'question_add' then array['id','text'] when 'condition_add' then array['content','assigned_to','due_date']
    when 'condition_update' then array['id','content','assigned_to','due_date']
    when 'condition_confirm' then array['id','done'] else null end;
  if fields is null or exists(select 1 from jsonb_object_keys(p_data) k where not(k=any(fields))) then raise exception 'campaign_invalid'; end if;
  if p.role<>'marketing' and p_action not in ('packet_decide','budget_decide','question_add','condition_add','condition_update','condition_confirm','note_add') then raise exception 'campaign_forbidden'; end if;
  if p.role='marketing' and p_action in ('packet_decide','budget_decide','question_add','condition_add','condition_update','condition_confirm') then raise exception 'campaign_forbidden'; end if;
  editable:=c.status in ('draft','planning','koc_search','shortlisted','negotiating','revision_required','rejected');
  if p_action in ('schedule','targets','brief','scenario_save','scenario_delete','scenario_select') and not editable then raise exception 'campaign_state'; end if;
  if c.status='closed' and p_action not in ('note_add','budget_seen') then raise exception 'campaign_state'; end if;
  rid:=nullif(p_data->>'id','')::uuid;
  txt:=trim(coalesce(p_data->>'text',p_data->>'reason',p_data->>'title',''));
  if p_action in ('note_add','brief','answer','condition_report','question_add') and length(txt) not between 1 and 6000 then raise exception 'campaign_invalid'; end if;
  if p_data ? 'done' and jsonb_typeof(p_data->'done')<>'boolean' then raise exception 'campaign_invalid'; end if;
  financial:=public.campaign_checks(c.id);
  select * into rules from public.rule_configs where company_id=p.company_id;
  select * into latest from public.approval_packets where campaign_id=c.id order by packet_no desc limit 1;
  prior:=jsonb_build_object('status',c.status,'budget',c.total_budget_million,'reserve',c.reserve_budget_million);
  if p_action='expense_delete' then prior:=prior||jsonb_build_object('record',(select to_jsonb(e) from public.campaign_expenses e where e.id=rid and e.campaign_id=c.id)); end if;
  if p_action='scenario_delete' then prior:=prior||jsonb_build_object('record',(select to_jsonb(s) from public.campaign_scenarios s where s.id=rid and s.campaign_id=c.id)); end if;

  if p_action='note_add' then
    insert into public.campaign_notes(company_id,campaign_id,author_id,text) values(p.company_id,c.id,p.id,txt);
  elsif p_action='note_delete' then
    delete from public.campaign_notes where id=rid and campaign_id=c.id and author_id=p.id;
    if not found then raise exception 'campaign_record'; end if;
  elsif p_action in ('task_save','milestone_save') then
    if length(txt) not between 1 and 300 then raise exception 'campaign_invalid'; end if;
    assignment:=nullif(p_data->>'assigned_to','')::uuid;
    if assignment is not null and not exists(select 1 from public.profiles where id=assignment and company_id=p.company_id and is_active) then raise exception 'campaign_invalid'; end if;
    if p_action='task_save' then
      if rid is null then
        insert into public.campaign_tasks(company_id,campaign_id,title,due_date,assigned_to) values(p.company_id,c.id,txt,(p_data->>'due_date')::date,coalesce(assignment,p.id));
      else
        update public.campaign_tasks set title=txt,due_date=(p_data->>'due_date')::date,assigned_to=assignment where id=rid and campaign_id=c.id;
        if not found then raise exception 'campaign_record'; end if;
      end if;
    else
      if rid is null then
        insert into public.campaign_milestones(company_id,campaign_id,title,due_date,sort_order) values(p.company_id,c.id,txt,(p_data->>'due_date')::date,(select coalesce(max(sort_order),0)+1 from public.campaign_milestones where campaign_id=c.id));
      else
        update public.campaign_milestones set title=txt,due_date=(p_data->>'due_date')::date where id=rid and campaign_id=c.id;
        if not found then raise exception 'campaign_record'; end if;
      end if;
    end if;
  elsif p_action in ('task_toggle','milestone_toggle','task_delete','milestone_delete') then
    if rid is null or (p_action like '%toggle' and not(p_data?'done')) then raise exception 'campaign_invalid'; end if;
    if p_action='task_toggle' then update public.campaign_tasks set completed_at=case when (p_data->>'done')::boolean then now() end where id=rid and campaign_id=c.id and (c.owner_id=p.id or assigned_to=p.id);
    elsif p_action='milestone_toggle' then update public.campaign_milestones set completed_at=case when (p_data->>'done')::boolean then now() end where id=rid and campaign_id=c.id;
    elsif p_action='task_delete' then delete from public.campaign_tasks where id=rid and campaign_id=c.id;
    else delete from public.campaign_milestones where id=rid and campaign_id=c.id; end if;
    if not found then raise exception 'campaign_record'; end if;
  elsif p_action='expense_add' then
    amount:=(p_data->>'amount_million')::numeric;
    if amount is null or amount<=0 or amount>100000000 or amount<>round(amount,2) or length(txt) not between 1 and 300 or p_data->>'spent_on' is null then raise exception 'campaign_invalid'; end if;
    if c.status in ('waiting_approval','waiting_high_approval') then raise exception 'campaign_state'; end if;
    if (financial->>'commitment_million')::numeric+(financial->>'expenses_million')::numeric+amount>c.total_budget_million-c.reserve_budget_million then raise exception 'campaign_over_budget'; end if;
    insert into public.campaign_expenses(company_id,campaign_id,title,amount_million,spent_on,created_by) values(p.company_id,c.id,txt,amount,(p_data->>'spent_on')::date,p.id);
  elsif p_action='expense_delete' then
    if c.status in ('waiting_approval','waiting_high_approval') then raise exception 'campaign_state'; end if;
    delete from public.campaign_expenses where id=rid and campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
  elsif p_action='schedule' then
    if p_data->>'start_date' is null or p_data->>'end_date' is null or (p_data->>'end_date')::date<(p_data->>'start_date')::date then raise exception 'campaign_invalid'; end if;
    c.start_date:=(p_data->>'start_date')::date; c.end_date:=(p_data->>'end_date')::date;
  elsif p_action='brief' then c.brief:=txt;
  elsif p_action='targets' then
    foreach field in array array['target_views','target_engagements','target_orders','target_content_count'] loop
      amount:=(p_data->>field)::numeric;
      if amount is not null and (amount<0 or amount>2147483647 or amount<>trunc(amount)) then raise exception 'campaign_invalid'; end if;
    end loop;
    if coalesce((p_data->>'target_content_count')::integer,0) not between 1 and 10000 then raise exception 'campaign_invalid'; end if;
    amount:=(p_data->>'target_er')::numeric;
    if amount is not null and (amount<0 or amount>100 or amount<>round(amount,3)) then raise exception 'campaign_invalid'; end if;
    amount:=(p_data->>'target_revenue_million')::numeric;
    if amount is not null and (amount<0 or amount>100000000 or amount<>round(amount,2)) then raise exception 'campaign_invalid'; end if;
    c.target_revenue_million:=amount;
    c.kpi:=c.kpi||(p_data-'target_revenue_million')||'{"metrics_type":"planning_targets_not_measurements"}'::jsonb;
  elsif p_action='check' then
    if p_data->>'key' is null or p_data->>'key' not in ('utm','promotion','support','stock') or not(p_data?'done') then raise exception 'campaign_invalid'; end if;
    insert into public.campaign_manual_checks(company_id,campaign_id,key,done,checked_by) values(p.company_id,c.id,p_data->>'key',(p_data->>'done')::boolean,p.id)
    on conflict(campaign_id,key) do update set done=excluded.done,checked_by=excluded.checked_by,checked_at=now();
  elsif p_action='scenario_save' then
    amount:=(p_data->>'estimated_cost_million')::numeric;
    if amount is null or amount<=0 or amount>100000000 or amount<>round(amount,2) or length(trim(coalesce(p_data->>'name',''))) not between 1 and 160
      or length(coalesce(p_data->>'description',''))>2000 or length(trim(coalesce(p_data->>'format',''))) not between 1 and 100
      or coalesce(p_data->>'platform','') not in ('TikTok','Instagram','YouTube','Facebook') then raise exception 'campaign_invalid'; end if;
    foreach field in array array['koc_percent','ads_percent','large_count','medium_count','micro_count'] loop
      if p_data->>field is null or (p_data->>field)::numeric<>trunc((p_data->>field)::numeric) or (p_data->>field)::numeric not between 0 and (case when field like '%percent' then 100 else 1000 end) then raise exception 'campaign_invalid'; end if;
    end loop;
    if (p_data->>'koc_percent')::int+(p_data->>'ads_percent')::int>100 then raise exception 'campaign_invalid'; end if;
    snap:=(p_data-'id'-'name'-'description'-'estimated_cost_million')||'{"source":"manual_planning","ai_prediction":false}'::jsonb;
    if rid is null then
      insert into public.campaign_scenarios(company_id,campaign_id,name,description,estimated_cost_million,explanation,created_by)
      values(p.company_id,c.id,trim(p_data->>'name'),p_data->>'description',amount,snap,p.id);
    else
      update public.campaign_scenarios set name=trim(p_data->>'name'),description=p_data->>'description',estimated_cost_million=amount,
        explanation=explanation||snap,predicted_views_min=null,predicted_views_max=null,predicted_engagement_min=null,predicted_engagement_max=null,confidence_score=null
      where id=rid and campaign_id=c.id;
      if not found then raise exception 'campaign_record'; end if;
    end if;
  elsif p_action in ('scenario_delete','scenario_select') then
    perform 1 from public.campaign_scenarios where id=rid and campaign_id=c.id;
    if not found then raise exception 'campaign_record'; end if;
    if p_action='scenario_select' then
      if (select estimated_cost_million from public.campaign_scenarios where id=rid)>c.total_budget_million then raise exception 'campaign_over_budget'; end if;
      c.metadata:=c.metadata||jsonb_build_object('selected_scenario_id',rid);
    else
      delete from public.campaign_scenarios where id=rid and campaign_id=c.id;
      if c.metadata->>'selected_scenario_id'=rid::text then c.metadata:=c.metadata-'selected_scenario_id'; end if;
    end if;
  elsif p_action='budget_request' then
    amount:=(p_data->>'amount_million')::numeric;
    if amount is null or amount<=0 or amount>100000000 or amount<>round(amount,2) or length(txt) not between 3 and 3000
      or coalesce(p_data->>'request_type','') not in ('add_budget','move_from_reserve') then raise exception 'campaign_invalid'; end if;
    if p_data->>'request_type'='move_from_reserve' and amount>c.reserve_budget_million then raise exception 'campaign_reserve'; end if;
    if not exists(select 1 from public.profiles where company_id=p.company_id and role='marketing_manager' and is_active) then raise exception 'campaign_reviewer'; end if;
    insert into public.budget_requests(company_id,campaign_id,request_type,amount_million,reason,requested_by)
      values(p.company_id,c.id,(p_data->>'request_type')::public.budget_request_type,amount,txt,p.id);
    perform public.campaign_notify(p.company_id,c.id,'marketing_manager',null,'Đề nghị ngân sách mới',c.name||': '||txt);
  elsif p_action in ('budget_cancel','budget_seen','budget_decide') then
    select * into b from public.budget_requests where id=rid and campaign_id=c.id for update;
    if not found then raise exception 'campaign_record'; end if;
    if p_action='budget_decide' then
      decision:=p_data->>'decision';
      if p.id=b.requested_by or b.status<>'waiting' or coalesce(decision,'') not in ('approve','reject') or length(coalesce(p_data->>'reason',''))>3000
        or (decision='reject' and length(trim(coalesce(p_data->>'reason','')))=0) then raise exception 'campaign_state'; end if;
      if decision='approve' then
        if b.request_type='move_from_reserve' then
          if b.amount_million>c.reserve_budget_million then raise exception 'campaign_reserve'; end if;
          c.reserve_budget_million:=c.reserve_budget_million-b.amount_million;
          c.metadata:=jsonb_set(c.metadata,'{budget_adjustments}',coalesce(c.metadata->'budget_adjustments','{}'::jsonb)
            ||jsonb_build_object('reserve_released_million',coalesce((c.metadata->'budget_adjustments'->>'reserve_released_million')::numeric,0)+b.amount_million),true);
        else
          c.total_budget_million:=c.total_budget_million+b.amount_million;
          if c.total_budget_million>100000000 then raise exception 'campaign_invalid'; end if;
        end if;
      end if;
      update public.budget_requests set status=case when decision='approve' then 'approved'::public.request_status else 'rejected'::public.request_status end,
        decided_by=p.id,decision_reason=p_data->>'reason',decided_at=now(),seen_by_requester=false where id=b.id;
      perform public.campaign_notify(p.company_id,c.id,null,b.requested_by,'Đề nghị ngân sách đã có phản hồi',c.name);
    else
      if b.requested_by is distinct from p.id then raise exception 'campaign_forbidden'; end if;
      if p_action='budget_cancel' then
        if b.status<>'waiting' then raise exception 'campaign_state'; end if;
        update public.budget_requests set status='cancelled' where id=b.id;
      else update public.budget_requests set seen_by_requester=true where id=b.id; end if;
    end if;
  elsif p_action in ('condition_report','condition_confirm') then
    select * into cond from public.approval_conditions where id=rid and campaign_id=c.id for update;
    if not found then raise exception 'campaign_record'; end if;
    if p_action='condition_report' then
      if cond.assigned_to is distinct from p.id then raise exception 'campaign_forbidden'; end if;
      if cond.status not in ('open','reopened') then raise exception 'campaign_state'; end if;
      update public.approval_conditions set status='reported',report_note=txt,reported_at=now() where id=rid;
      perform public.campaign_notify(p.company_id,c.id,'marketing_manager',null,'Điều kiện chờ xác nhận',c.name||': '||txt);
    else
      if not(p_data?'done') or cond.assigned_to=p.id then raise exception 'campaign_forbidden'; end if;
      if (p_data->>'done')::boolean and cond.status<>'reported' then raise exception 'campaign_state'; end if;
      update public.approval_conditions set status=case when (p_data->>'done')::boolean then 'confirmed'::public.condition_status else 'reopened'::public.condition_status end,
        confirmed_by=case when (p_data->>'done')::boolean then p.id end,confirmed_at=case when (p_data->>'done')::boolean then now() end where id=rid;
      perform public.campaign_notify(p.company_id,c.id,null,cond.assigned_to,'Điều kiện đã được cập nhật',c.name);
    end if;
  elsif p_action in ('condition_add','condition_update') then
    assignment:=(p_data->>'assigned_to')::uuid;
    if length(trim(coalesce(p_data->>'content',''))) not between 1 and 3000 or p_data->>'due_date' is null
      or not exists(select 1 from public.profiles where id=assignment and company_id=p.company_id and is_active and role='marketing') then raise exception 'campaign_invalid'; end if;
    if p_action='condition_add' then
      insert into public.approval_conditions(company_id,campaign_id,packet_id,content,assigned_to,due_date,created_by)
        values(p.company_id,c.id,latest.id,p_data->>'content',assignment,(p_data->>'due_date')::date,p.id);
    else
      update public.approval_conditions set content=p_data->>'content',assigned_to=assignment,due_date=(p_data->>'due_date')::date,
        status='open',report_note=null,reported_at=null,confirmed_by=null,confirmed_at=null where id=rid and campaign_id=c.id and status<>'confirmed';
      if not found then raise exception 'campaign_record'; end if;
    end if;
    perform public.campaign_notify(p.company_id,c.id,null,assignment,'Điều kiện mới cần thực hiện',c.name);
  elsif p_action='answer' then
    select x.* into q from public.approval_questions x join public.approval_packets a on a.id=x.packet_id
      where x.id=rid and a.campaign_id=c.id for update of x;
    if not found then raise exception 'campaign_record'; end if;
    if q.answered_at is not null then raise exception 'campaign_state'; end if;
    update public.approval_questions set answer=txt,answered_by=p.id,answered_at=now() where id=q.id;
    perform public.campaign_notify(p.company_id,c.id,null,q.asked_by,'Marketing đã trả lời câu hỏi',c.name||': '||txt);
  elsif p_action='question_add' then
    perform 1 from public.approval_packets where id=rid and campaign_id=c.id and status in ('waiting','waiting_high_approval');
    if not found then raise exception 'campaign_record'; end if;
    insert into public.approval_questions(company_id,packet_id,asked_by,question) values(p.company_id,rid,p.id,txt);
    perform public.campaign_notify(p.company_id,c.id,null,c.owner_id,'Người duyệt cần làm rõ hồ sơ',c.name||': '||txt);
  elsif p_action='transition' then
    target:=p_data->>'status';
    if not coalesce((c.status='draft' and target='planning') or (c.status='planning' and target in ('draft','koc_search'))
      or (c.status='koc_search' and target in ('planning','shortlisted')) or (c.status='shortlisted' and target='negotiating')
      or (c.status in ('rejected','revision_required') and target='planning') or (c.status='approved' and target='running')
      or (c.status='approved' and target='planning') or (c.status='running' and target='completed') or (c.status='completed' and target='analyzed') or (c.status='analyzed' and target='closed'),false) then raise exception 'campaign_state'; end if;
    if target in ('shortlisted','negotiating') and (financial->>'main_count')::int=0 then raise exception 'campaign_koc_required'; end if;
    if target='running' then
      if exists(select 1 from jsonb_array_elements(financial->'checks') x where not (x->>'ok')::boolean)
        or (select count(*) from public.campaign_manual_checks where campaign_id=c.id and done)<>4
        or exists(select 1 from public.approval_conditions where campaign_id=c.id and status<>'confirmed') then raise exception 'campaign_not_ready'; end if;
      if latest.status is distinct from 'approved' or latest.snapshot is distinct from public.campaign_snapshot(c.id) then raise exception 'campaign_drift'; end if;
    end if;
    if target='completed' and (not exists(select 1 from public.content_items where campaign_id=c.id)
      or exists(select 1 from public.content_items where campaign_id=c.id and status<>'published')) then raise exception 'campaign_not_ready'; end if;
    if target='analyzed' and not exists(select 1 from public.campaign_actual_results where campaign_id=c.id and length(trim(source))>0) then raise exception 'campaign_not_ready'; end if;
    if target='closed' and (exists(select 1 from public.approval_conditions where campaign_id=c.id and status<>'confirmed')
      or exists(select 1 from public.budget_requests where campaign_id=c.id and status='waiting')
      or exists(select 1 from public.payments x join public.campaign_kocs k on k.id=x.campaign_koc_id where k.campaign_id=c.id and x.status not in ('paid','rejected'))) then raise exception 'campaign_not_ready'; end if;
    c.status:=target::public.campaign_status;
  elsif p_action='packet_submit' then
    if latest.status in ('waiting','waiting_high_approval') then raise exception 'campaign_pending'; end if;
    if not editable and c.status<>'approved' then raise exception 'campaign_state'; end if;
    if (financial->>'main_count')::int=0 or exists(select 1 from public.campaign_kocs where campaign_id=c.id and group_type='main'
      and (final_fee_million is null or negotiation_status<>'finalized')) then raise exception 'campaign_koc_required'; end if;
    if not (financial->'checks'->6->>'ok')::boolean then raise exception 'campaign_over_budget'; end if;
    if exists(select 1 from public.campaign_kocs where campaign_id=c.id and group_type='risky' and length(trim(coalesce(notes,'')))=0) then raise exception 'campaign_not_ready'; end if;
    if not exists(select 1 from public.profiles where company_id=p.company_id and role='marketing_manager' and is_active) then raise exception 'campaign_reviewer'; end if;
    snap:=public.campaign_snapshot(c.id);
    insert into public.approval_packets(company_id,campaign_id,packet_no,snapshot,submitted_by)
      values(p.company_id,c.id,coalesce(latest.packet_no,0)+1,snap,p.id) returning id into rid;
    insert into public.sla_records(company_id,packet_id,due_at) values(p.company_id,rid,now()+coalesce(rules.approval_sla_days,2)*interval '1 day');
    c.status:='waiting_approval';
    perform public.campaign_notify(p.company_id,c.id,'marketing_manager',null,'Hồ sơ chiến dịch mới cần duyệt',c.name);
  elsif p_action in ('packet_withdraw','packet_remind','packet_decide') then
    if rid is null or latest.id is distinct from rid or latest.status not in ('waiting','waiting_high_approval') then raise exception 'campaign_state'; end if;
    if p_action='packet_withdraw' then
      update public.approval_packets set status='cancelled',resolved_at=now() where id=rid;
      update public.sla_records set closed_at=now() where packet_id=rid;
      c.status:='planning';
      perform public.campaign_notify(p.company_id,c.id,case when latest.current_level='high_level' then 'business_admin'::public.app_role else 'marketing_manager'::public.app_role end,null,'Marketing đã rút hồ sơ',c.name);
    elsif p_action='packet_remind' then
      update public.sla_records set reminder_count=reminder_count+1,last_reminded_at=now()
        where packet_id=rid and closed_at is null and due_at<now() and (last_reminded_at is null or last_reminded_at<now()-interval '1 day');
      if not found then raise exception 'campaign_cooldown'; end if;
      perform public.campaign_notify(p.company_id,c.id,case when latest.current_level='high_level' then 'business_admin'::public.app_role else 'marketing_manager'::public.app_role end,null,'Nhắc hồ sơ quá hạn duyệt',c.name);
    else
      if latest.current_level='level_1' and p.role<>'marketing_manager' then
        select d.delegator_id into delegated from public.delegations d join public.profiles x on x.id=d.delegator_id
        where d.company_id=p.company_id and d.delegate_id=p.id and d.level='level_1' and d.is_active
          and d.active_until>=(now() at time zone 'Asia/Ho_Chi_Minh')::date and x.company_id=p.company_id and x.role='marketing_manager' and x.is_active
        order by d.created_at desc,d.id limit 1;
        if delegated is null then raise exception 'campaign_forbidden'; end if;
      end if;
      if p.id=c.owner_id or (latest.current_level='high_level' and p.role<>'business_admin') then raise exception 'campaign_forbidden'; end if;
      decision:=p_data->>'decision';
      if coalesce(decision,'') not in ('approve','reject','request_revision') or length(coalesce(p_data->>'reason',''))>3000
        or (decision<>'approve' and length(trim(coalesce(p_data->>'reason','')))=0) then raise exception 'campaign_invalid'; end if;
      if latest.snapshot is distinct from public.campaign_snapshot(c.id) then raise exception 'campaign_drift'; end if;
      insert into public.approval_decisions(company_id,packet_id,level,decision,reason,decided_by,delegated_from)
        values(p.company_id,rid,latest.current_level,decision::public.decision_type,p_data->>'reason',p.id,delegated);
      if decision='approve' and latest.current_level='level_1' and c.total_budget_million>coalesce(rules.high_approval_threshold_million,45) then
        if not exists(select 1 from public.profiles where company_id=p.company_id and role='business_admin' and is_active) then raise exception 'campaign_reviewer'; end if;
        update public.approval_packets set status='waiting_high_approval',current_level='high_level' where id=rid;
        update public.sla_records set started_at=now(),due_at=now()+coalesce(rules.approval_sla_days,2)*interval '1 day',last_reminded_at=null where packet_id=rid;
        c.status:='waiting_high_approval';
        perform public.campaign_notify(p.company_id,c.id,'business_admin',null,'Hồ sơ cần phê duyệt cấp cao',c.name);
      else
        target:=case decision when 'approve' then 'approved' when 'reject' then 'rejected' else 'revision_required' end;
        update public.approval_packets set status=target::public.approval_status,resolved_at=now() where id=rid;
        update public.sla_records set closed_at=now() where packet_id=rid;
        c.status:=target::public.campaign_status;
      end if;
      perform public.campaign_notify(p.company_id,c.id,null,c.owner_id,'Hồ sơ chiến dịch đã có phản hồi',c.name||': '||coalesce(p_data->>'reason',''));
    end if;
  end if;

  update public.campaigns set status=c.status,brief=c.brief,kpi=c.kpi,metadata=c.metadata,
    start_date=c.start_date,end_date=c.end_date,total_budget_million=c.total_budget_million,
    reserve_budget_million=c.reserve_budget_million,target_revenue_million=c.target_revenue_million,
    updated_at=clock_timestamp() where id=c.id returning updated_at into c.updated_at;
  insert into public.audit_logs(company_id,actor_id,entity_table,entity_id,action,before_data,after_data)
    values(p.company_id,p.id,'campaigns',c.id,p_action,prior,p_data);
  result:=jsonb_build_object('campaign_id',c.id,'updated_at',c.updated_at,'message','Đã lưu thay đổi.');
  insert into public.campaign_commands(request_id,company_id,campaign_id,actor_id,action,payload,response)
    values(p_request,p.company_id,c.id,p.id,p_action,p_data,result);
  return result;
exception when unique_violation then raise exception 'campaign_duplicate';
when invalid_text_representation or datetime_field_overflow or numeric_value_out_of_range or check_violation or not_null_violation then
  raise exception 'campaign_invalid';
end $$;

revoke all on function public.campaign_actor(),public.campaign_snapshot(uuid),public.campaign_checks(uuid),
  public.campaign_notify(uuid,uuid,public.app_role,uuid,text,text) from public,anon,authenticated;
revoke all on function public.campaign_workspace(uuid),public.campaign_portfolio(),
  public.campaign_command(uuid,text,uuid,timestamptz,jsonb) from public,anon;
grant execute on function public.campaign_workspace(uuid),public.campaign_portfolio(),
  public.campaign_command(uuid,text,uuid,timestamptz,jsonb) to authenticated;
notify pgrst, 'reload schema';
commit;
