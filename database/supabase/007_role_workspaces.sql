-- Non-AI role workspaces. Run after 001, 003, 004 and 006. No demo/AI rows.
begin;
alter table public.company_legal_documents add column if not exists original_name text;
alter table public.company_legal_documents add column if not exists uploaded_by uuid references public.profiles(id);
insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('business-private','business-private',false,5242880,array['application/pdf','image/jpeg','image/png']) on conflict(id) do nothing;
do $$ begin
  if exists(select 1 from storage.buckets where id='business-private' and public) then
    raise exception 'business-private must be a PRIVATE Storage bucket before running this migration';
  end if;
end $$;
create table if not exists public.platform_settings (
  singleton boolean primary key default true check(singleton),
  policies jsonb not null default '{"require_rejection_reason":true,"require_disclosure":true,"allow_exports":true}',
  updated_at timestamptz not null default now()
);
insert into public.platform_settings(singleton) values(true) on conflict do nothing;
create table if not exists public.workspace_commands (
  request_id uuid primary key, actor_id uuid not null references public.profiles(id),
  action text not null, payload jsonb not null, response jsonb not null,
  created_at timestamptz not null default now()
);
create table if not exists public.notification_receipts (
  user_id uuid not null references public.profiles(id) on delete cascade,
  notification_id uuid not null, kind text not null check(kind in ('notification','announcement')),
  read_at timestamptz not null default now(), primary key(user_id,notification_id,kind)
);
create table if not exists public.koc_preferences (
  user_id uuid not null references public.profiles(id) on delete cascade,
  koc_id uuid not null references public.koc_profiles(id) on delete cascade,
  watching boolean not null default false, hidden boolean not null default false,
  notes text not null default '', primary key(user_id,koc_id)
);
create table if not exists public.saved_koc_searches (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references public.profiles(id) on delete cascade,
  name text not null check(length(name) between 1 and 100), filters jsonb not null,
  created_at timestamptz not null default now()
);
create table if not exists public.company_budget_limits (
  id uuid primary key default gen_random_uuid(),company_id uuid not null references public.companies(id),
  name text not null check(length(name) between 1 and 160),limit_million numeric(12,2) not null check(limit_million>=0),
  created_at timestamptz not null default now(),unique(company_id,name)
);
alter table public.company_budget_limits enable row level security;
alter table public.platform_settings enable row level security;
alter table public.workspace_commands enable row level security;
alter table public.notification_receipts enable row level security;
alter table public.koc_preferences enable row level security;
alter table public.saved_koc_searches enable row level security;

create or replace function public.workspace_actor()
returns public.profiles language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles;
begin
  select * into p from public.profiles where id=auth.uid() and is_active;
  if not found then raise exception 'workspace_forbidden'; end if;
  if p.role<>'system_admin' and not exists(select 1 from public.companies where id=p.company_id and status='active') then
    raise exception 'workspace_forbidden';
  end if;
  return p;
end $$;

create or replace function public.role_workspace()
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; result jsonb; cid uuid;
begin
  p:=public.workspace_actor(); cid:=p.company_id;
  result:=jsonb_build_object('profile',jsonb_build_object('id',p.id,'full_name',p.full_name,'email',p.email,'role',p.role),
    'today',(now() at time zone 'Asia/Ho_Chi_Minh')::date,
    'announcements',coalesce((select jsonb_agg(to_jsonb(x) order by x.active_from desc) from (
      select a.*,exists(select 1 from notification_receipts r where r.user_id=p.id and r.notification_id=a.id and r.kind='announcement') as is_read
      from system_announcements a where a.active_from<=now() and (a.active_until is null or a.active_until>now()) order by a.active_from desc limit 100) x),'[]'),
    'notifications',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from (
      select n.*,exists(select 1 from notification_receipts r where r.user_id=p.id and r.notification_id=n.id and r.kind='notification') or n.read_at is not null as is_read
      from notifications n where (p.role='system_admin' and n.user_id=p.id) or (n.company_id=cid and (n.user_id=p.id or (n.user_id is null and (n.role=p.role or n.role is null))))
      order by n.created_at desc limit 200) x),'[]'));
  if p.role='system_admin' then
    result:=result||jsonb_build_object(
      'version',(select updated_at from platform_settings where singleton),
      'policies',(select policies from platform_settings where singleton),
      'companies',coalesce((select jsonb_agg(to_jsonb(x)) from (select id,name,legal_name,industry,status,created_at,updated_at from companies order by created_at desc limit 1000) x),'[]'),
      'members',coalesce((select jsonb_agg(to_jsonb(x)) from (select id,company_id,full_name,email,role,is_active,created_at,updated_at from profiles order by created_at desc limit 1000) x),'[]'),
      'audit',coalesce((select jsonb_agg(to_jsonb(x)) from (select id,company_id,actor_id,entity_table,entity_id,action,reason,created_at from audit_logs order by created_at desc limit 500) x),'[]'),
      'broadcasts',coalesce((select jsonb_agg(to_jsonb(x)) from (select * from system_announcements order by created_at desc limit 200) x),'[]'),
      'legal',coalesce((select jsonb_agg(to_jsonb(x)) from (select id,company_id,document_type,original_name,status,review_note,created_at from company_legal_documents order by created_at desc limit 500) x),'[]'),
      'counts',jsonb_build_object('companies',(select count(*) from companies),'members',(select count(*) from profiles),'audit',(select count(*) from audit_logs)));
  else
    result:=result||jsonb_build_object('company',(select to_jsonb(c) from companies c where c.id=cid),
      'version',(select updated_at from companies where id=cid),
      'members',coalesce((select jsonb_agg(jsonb_build_object('id',id,'full_name',full_name,'email',email,'role',role,'is_active',is_active)) from profiles where company_id=cid),'[]'),
      'brands',coalesce((select jsonb_agg(to_jsonb(b) order by b.name) from brands b where company_id=cid),'[]'),
      'budget_limits',coalesce((select jsonb_agg(to_jsonb(b) order by b.name) from company_budget_limits b where company_id=cid),'[]'),
      'relationships',coalesce((select jsonb_agg(to_jsonb(r)||jsonb_build_object('display_name',k.display_name)) from company_koc_relationships r join koc_profiles k on k.id=r.koc_id where r.company_id=cid),'[]'),
      'rules',(select to_jsonb(r) from rule_configs r where company_id=cid),
      'delegations',coalesce((select jsonb_agg(to_jsonb(d) order by d.created_at desc) from delegations d where company_id=cid),'[]'),
      'audit',case when p.role in ('marketing_manager','business_admin') then coalesce((select jsonb_agg(to_jsonb(x)) from (select id,actor_id,entity_table,entity_id,action,reason,created_at from audit_logs where company_id=cid order by created_at desc limit 500) x),'[]') else '[]'::jsonb end,
      'searches',coalesce((select jsonb_agg(to_jsonb(s) order by s.created_at desc) from saved_koc_searches s where user_id=p.id),'[]'),
      'preferences',coalesce((select jsonb_agg(to_jsonb(s)) from koc_preferences s where user_id=p.id),'[]'),
      'legal',case when p.role='business_admin' then coalesce((select jsonb_agg(to_jsonb(x)) from (select id,document_type,original_name,status,review_note,created_at from company_legal_documents where company_id=cid order by created_at desc) x),'[]') else '[]'::jsonb end,
      'dismissals',coalesce((select jsonb_agg(to_jsonb(s)) from alert_dismissals s where user_id=p.id and hidden_until>now()),'[]'));
    result:=result||jsonb_build_object('alerts',coalesce((select jsonb_agg(x) from (
      select 'milestone:'||m.id as key,m.title as title,'Mốc triển khai đã quá hạn.' as body,c.id as campaign_id from campaign_milestones m join campaigns c on c.id=m.campaign_id where m.company_id=cid and m.completed_at is null and m.due_date<(now() at time zone 'Asia/Ho_Chi_Minh')::date
      union all
      select 'condition:'||a.id,a.content,'Điều kiện phê duyệt đã quá hạn.',a.campaign_id from approval_conditions a where a.company_id=cid and a.status<>'confirmed' and a.due_date<(now() at time zone 'Asia/Ho_Chi_Minh')::date
      union all
      select 'content:'||i.id,i.title,'Bài sắp đến lịch đăng nhưng chưa được duyệt.',i.campaign_id from content_items i where i.company_id=cid and i.status not in ('approved','published') and i.publish_date<=(now() at time zone 'Asia/Ho_Chi_Minh')::date+coalesce((select content_warning_days from rule_configs where company_id=cid),2)
      union all
      select 'contract:'||c.id,c.name,'Chiến dịch sắp bắt đầu nhưng còn hợp đồng chưa ký.',c.id from campaigns c where c.company_id=cid and c.status not in ('closed','rejected') and c.start_date<=(now() at time zone 'Asia/Ho_Chi_Minh')::date+coalesce((select contract_warning_days from rule_configs where company_id=cid),7)
        and exists(select 1 from campaign_kocs k where k.campaign_id=c.id and k.group_type='main' and k.contract_status<>'signed')
      union all
      select 'budget:'||c.id,c.name,'Cam kết và chi phí đã chạm ngưỡng cảnh báo ngân sách.',c.id from campaigns c where c.company_id=cid and c.total_budget_million>0 and c.status not in ('closed','rejected')
        and (coalesce((public.campaign_checks(c.id)->>'commitment_million')::numeric,0)+coalesce((public.campaign_checks(c.id)->>'expenses_million')::numeric,0))/c.total_budget_million*100>=coalesce((select budget_warning_percent from rule_configs where company_id=cid),90)
    ) x where not exists(select 1 from alert_dismissals a where a.user_id=p.id and a.alert_key=x.key and a.hidden_until>now())),'[]'));
  end if;
  return result;
end $$;

create or replace function public.workspace_command(p_action text,p_request uuid,p_version timestamptz,p_data jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; c public.companies; member public.profiles; rec public.workspace_commands;
  rid uuid; fields text[]; result jsonb; version timestamptz; v_level public.approval_level;
begin
  p:=public.workspace_actor();
  -- One lock order for member/tenant status, last-admin safety and retry receipts.
  perform pg_advisory_xact_lock(7642176007);
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>30000 then raise exception 'workspace_invalid'; end if;
  select * into rec from workspace_commands where request_id=p_request;
  if found then
    if rec.actor_id<>p.id or rec.action<>p_action or rec.payload<>p_data then raise exception 'workspace_duplicate'; end if;
    return rec.response;
  end if;
  if p.role='system_admin' then select updated_at into version from platform_settings where singleton for update;
  else select * into c from companies where id=p.company_id for update; version:=c.updated_at; end if;
  if version<>p_version then raise exception 'workspace_stale'; end if;
  fields:=case p_action
    when 'company_save' then array['name','industry','email','phone','address']
    when 'brand_save' then array['id','name','industry','tone','primary_color','secondary_color','avoid_keywords','disclosure']
    when 'brand_delete' then array['id'] when 'member_update' then array['id','role','is_active']
    when 'budget_limit_save' then array['id','name','limit_million'] when 'budget_limit_delete' then array['id']
    when 'rules_save' then array['high_approval_threshold_million','payment_approval_threshold_million','approval_sla_days','budget_warning_percent','contract_warning_days','content_warning_days','condition_due_days','report_export_enabled']
    when 'delegation_save' then array['delegate_id','level','active_until','is_active']
    when 'company_status' then array['id','status','reason'] when 'system_user_update' then array['id','is_active','reason']
    when 'policies_save' then array['require_rejection_reason','require_disclosure','allow_exports']
    when 'broadcast_save' then array['title','body','active_from','active_until']
    when 'broadcast_end' then array['id'] when 'notification_read' then array['id','kind']
    when 'legal_review' then array['id','status','reason']
    when 'alerts_hide' then array['key'] when 'alerts_restore' then array[]::text[]
    when 'preference_save' then array['koc_id','watching','hidden','notes']
    when 'crm_save' then array['koc_id','stage','notes','last_contact_at','next_contact_at']
    when 'search_save' then array['name','filters'] when 'search_delete' then array['id'] else null end;
  if fields is null or exists(select 1 from jsonb_object_keys(p_data) k where not(k=any(fields))) then raise exception 'workspace_invalid'; end if;
  if p_action in ('company_save','brand_save','brand_delete','member_update','rules_save','budget_limit_save','budget_limit_delete') and p.role<>'business_admin' then raise exception 'workspace_forbidden'; end if;
  if p_action in ('company_status','system_user_update','policies_save','broadcast_save','broadcast_end','legal_review') and p.role<>'system_admin' then raise exception 'workspace_forbidden'; end if;
  if p_action in ('preference_save','search_save','search_delete','alerts_hide','alerts_restore') and p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  rid:=nullif(p_data->>'id','')::uuid;
  if p_action='crm_save' and p.role<>'marketing' then raise exception 'workspace_forbidden'; end if;
  if p_action='company_save' then
    if length(trim(p_data->>'name')) not between 2 and 160 then raise exception 'workspace_invalid'; end if;
    update companies set name=p_data->>'name',industry=p_data->>'industry',email=p_data->>'email',phone=p_data->>'phone',address=p_data->>'address' where id=p.company_id;
  elsif p_action='brand_save' then
    if length(trim(coalesce(p_data->>'name',''))) not between 2 and 160
      or coalesce(p_data->>'primary_color','')!~'^#[0-9a-fA-F]{6}$' or coalesce(p_data->>'secondary_color','')!~'^#[0-9a-fA-F]{6}$'
      or jsonb_typeof(p_data->'avoid_keywords') is distinct from 'array' or jsonb_array_length(p_data->'avoid_keywords')>100 then raise exception 'workspace_invalid'; end if;
    if rid is null then
      insert into brands(company_id,name,industry,tone,primary_color,secondary_color,avoid_keywords,brand_rules,created_by)
      values(p.company_id,p_data->>'name',p_data->>'industry',p_data->>'tone',p_data->>'primary_color',p_data->>'secondary_color',array(select jsonb_array_elements_text(p_data->'avoid_keywords')),jsonb_build_object('required_disclosure',p_data->>'disclosure'),p.id);
    else
      update brands set name=p_data->>'name',industry=p_data->>'industry',tone=p_data->>'tone',primary_color=p_data->>'primary_color',secondary_color=p_data->>'secondary_color',
        avoid_keywords=array(select jsonb_array_elements_text(p_data->'avoid_keywords')),brand_rules=brand_rules||jsonb_build_object('required_disclosure',p_data->>'disclosure') where id=rid and company_id=p.company_id;
      if not found then raise exception 'workspace_record'; end if;
    end if;
  elsif p_action='brand_delete' then
    if exists(select 1 from campaigns where brand_id=rid) then raise exception 'workspace_in_use'; end if;
    delete from brands where id=rid and company_id=p.company_id;
    if not found then raise exception 'workspace_record'; end if;
  elsif p_action='budget_limit_save' then
    if length(trim(coalesce(p_data->>'name',''))) not between 1 and 160 or (p_data->>'limit_million')::numeric is null or (p_data->>'limit_million')::numeric not between 0 and 100000000 then raise exception 'workspace_invalid'; end if;
    if rid is null then insert into company_budget_limits(company_id,name,limit_million) values(p.company_id,p_data->>'name',(p_data->>'limit_million')::numeric);
    else update company_budget_limits set name=p_data->>'name',limit_million=(p_data->>'limit_million')::numeric where id=rid and company_id=p.company_id;
      if not found then raise exception 'workspace_record'; end if;
    end if;
  elsif p_action='budget_limit_delete' then
    delete from company_budget_limits where id=rid and company_id=p.company_id;
    if not found then raise exception 'workspace_record'; end if;
  elsif p_action in ('member_update','system_user_update') then
    select * into member from profiles where id=rid and (p.role='system_admin' or company_id=p.company_id) for update;
    if not found then raise exception 'workspace_record'; end if;
    if rid=p.id or (p_action='member_update' and member.role not in ('marketing','marketing_manager')) then raise exception 'workspace_forbidden'; end if;
    if jsonb_typeof(p_data->'is_active') is distinct from 'boolean' then raise exception 'workspace_invalid'; end if;
    if p_action='member_update' and coalesce(p_data->>'role','') not in ('marketing','marketing_manager') then raise exception 'workspace_invalid'; end if;
    if member.role='system_admin' and not (p_data->>'is_active')::boolean and (select count(*) from profiles where role='system_admin' and is_active)<=1 then raise exception 'workspace_last_admin'; end if;
    if p_action='system_user_update' and length(trim(coalesce(p_data->>'reason',''))) <3 then raise exception 'workspace_invalid'; end if;
    update profiles set is_active=(p_data->>'is_active')::boolean,role=case when p_action='member_update' then (p_data->>'role')::app_role else role end where id=member.id;
  elsif p_action='rules_save' then
    if (p_data->>'high_approval_threshold_million')::numeric<0 or (p_data->>'payment_approval_threshold_million')::numeric<0
      or (p_data->>'approval_sla_days')::int not between 1 and 365 or (p_data->>'budget_warning_percent')::int not between 1 and 200
      or (p_data->>'contract_warning_days')::int not between 1 and 365 or (p_data->>'content_warning_days')::int not between 1 and 365
      or (p_data->>'condition_due_days')::int not between 1 and 365 or jsonb_typeof(p_data->'report_export_enabled') is distinct from 'boolean'
      or (select count(*) from jsonb_object_keys(p_data))<>8 then raise exception 'workspace_invalid'; end if;
    update rule_configs set high_approval_threshold_million=(p_data->>'high_approval_threshold_million')::numeric,
      payment_approval_threshold_million=(p_data->>'payment_approval_threshold_million')::numeric,approval_sla_days=(p_data->>'approval_sla_days')::int,
      budget_warning_percent=(p_data->>'budget_warning_percent')::int,contract_warning_days=(p_data->>'contract_warning_days')::int,
      content_warning_days=(p_data->>'content_warning_days')::int,condition_due_days=(p_data->>'condition_due_days')::int,
      report_export_enabled=(p_data->>'report_export_enabled')::boolean where company_id=p.company_id;
  elsif p_action='delegation_save' then
    v_level:=(p_data->>'level')::approval_level;
    if (p.role='marketing_manager' and v_level<>'level_1') or (p.role='business_admin' and v_level<>'high_level') or p.role not in ('marketing_manager','business_admin') then raise exception 'workspace_forbidden'; end if;
    if jsonb_typeof(p_data->'is_active') is distinct from 'boolean' then raise exception 'workspace_invalid'; end if;
    if (p_data->>'is_active')::boolean and ((p_data->>'active_until')::date<(now() at time zone 'Asia/Ho_Chi_Minh')::date or not exists(select 1 from profiles where id=(p_data->>'delegate_id')::uuid and id<>p.id and company_id=p.company_id and role=p.role and is_active)) then raise exception 'workspace_invalid'; end if;
    update delegations set is_active=false where delegator_id=p.id and company_id=p.company_id and level=v_level;
    if (p_data->>'is_active')::boolean then
      insert into delegations(company_id,level,delegator_id,delegate_id,active_until,is_active) values(p.company_id,v_level,p.id,(p_data->>'delegate_id')::uuid,(p_data->>'active_until')::date,true);
    end if;
  elsif p_action='company_status' then
    if coalesce(p_data->>'status','') not in ('active','suspended') or length(trim(coalesce(p_data->>'reason','')))<3 then raise exception 'workspace_invalid'; end if;
    update companies set status=(p_data->>'status')::company_status where id=rid and status in ('active','suspended');
    if not found then raise exception 'workspace_record'; end if;
  elsif p_action='policies_save' then
    if (select count(*) from jsonb_each(p_data))<>3 or exists(select 1 from jsonb_each(p_data) x where jsonb_typeof(x.value)<>'boolean') then raise exception 'workspace_invalid'; end if;
    update platform_settings set policies=p_data where singleton;
  elsif p_action='broadcast_save' then
    if length(trim(coalesce(p_data->>'title',''))) not between 2 and 160 or length(trim(coalesce(p_data->>'body',''))) not between 2 and 6000
      or nullif(p_data->>'active_from','') is null or ((p_data->>'active_until')::timestamptz is not null and (p_data->>'active_until')::timestamptz<=(p_data->>'active_from')::timestamptz) then raise exception 'workspace_invalid'; end if;
    insert into system_announcements(title,body,created_by,active_from,active_until) values(p_data->>'title',p_data->>'body',p.id,(p_data->>'active_from')::timestamptz,(p_data->>'active_until')::timestamptz);
  elsif p_action='broadcast_end' then
    update system_announcements set active_until=now() where id=rid;
    if not found then raise exception 'workspace_record'; end if;
  elsif p_action='legal_review' then
    if coalesce(p_data->>'status','') not in ('valid','rejected') or length(trim(coalesce(p_data->>'reason','')))<3 then raise exception 'workspace_invalid'; end if;
    update company_legal_documents set status=(p_data->>'status')::document_status,reviewed_by=p.id,reviewed_at=now(),review_note=p_data->>'reason' where id=rid and status='pending';
    if not found then raise exception 'workspace_record'; end if;
  elsif p_action='notification_read' then
    if p_data->>'kind'='notification' then
      perform 1 from notifications where id=rid and ((p.role='system_admin' and user_id=p.id) or (company_id=p.company_id and (user_id=p.id or (user_id is null and (role is null or role=p.role)))));
    elsif p_data->>'kind'='announcement' then perform 1 from system_announcements where id=rid and active_from<=now();
    else raise exception 'workspace_invalid'; end if;
    if not found then raise exception 'workspace_record'; end if;
    insert into notification_receipts(user_id,notification_id,kind) values(p.id,rid,p_data->>'kind') on conflict do nothing;
    if p_data->>'kind'='notification' then update notifications set read_at=now() where id=rid and user_id=p.id; end if;
  elsif p_action='alerts_hide' then
    if length(coalesce(p_data->>'key','')) not between 1 and 200 then raise exception 'workspace_invalid'; end if;
    insert into alert_dismissals(company_id,user_id,alert_key,hidden_until) values(p.company_id,p.id,p_data->>'key',now()+interval '1 day')
      on conflict(user_id,alert_key) do update set hidden_until=excluded.hidden_until;
  elsif p_action='alerts_restore' then delete from alert_dismissals where user_id=p.id;
  elsif p_action='crm_save' then
    rid:=(p_data->>'koc_id')::uuid;
    if not exists(select 1 from koc_profiles where id=rid) or coalesce(p_data->>'stage','') not in ('new','contacted','interested','negotiating','collaborating','completed','partner','inactive') or length(coalesce(p_data->>'notes',''))>3000 then raise exception 'workspace_invalid'; end if;
    insert into company_koc_relationships(company_id,koc_id,owner_id,stage,notes,last_contact_at,next_contact_at)
      values(p.company_id,rid,p.id,p_data->>'stage',p_data->>'notes',(p_data->>'last_contact_at')::timestamptz,(p_data->>'next_contact_at')::timestamptz)
      on conflict(company_id,koc_id) do update set stage=excluded.stage,notes=excluded.notes,last_contact_at=excluded.last_contact_at,next_contact_at=excluded.next_contact_at;
  elsif p_action='preference_save' then
    rid:=(p_data->>'koc_id')::uuid;
    if not exists(select 1 from koc_profiles where id=rid) or jsonb_typeof(p_data->'watching') is distinct from 'boolean' or jsonb_typeof(p_data->'hidden') is distinct from 'boolean' or length(coalesce(p_data->>'notes',''))>3000 then raise exception 'workspace_invalid'; end if;
    insert into koc_preferences(user_id,koc_id,watching,hidden,notes) values(p.id,rid,(p_data->>'watching')::boolean,(p_data->>'hidden')::boolean,coalesce(p_data->>'notes',''))
      on conflict(user_id,koc_id) do update set watching=excluded.watching,hidden=excluded.hidden,notes=excluded.notes;
  elsif p_action='search_save' then
    if length(trim(coalesce(p_data->>'name',''))) not between 1 and 100 or jsonb_typeof(p_data->'filters') is distinct from 'object' or length(p_data->>'filters')>5000 then raise exception 'workspace_invalid'; end if;
    if (select count(*) from saved_koc_searches where user_id=p.id)>=30 then raise exception 'workspace_limit'; end if;
    insert into saved_koc_searches(user_id,name,filters) values(p.id,p_data->>'name',p_data->'filters');
  elsif p_action='search_delete' then
    delete from saved_koc_searches where id=rid and user_id=p.id;
    if not found then raise exception 'workspace_record'; end if;
  end if;
  if p.role='system_admin' then update platform_settings set updated_at=clock_timestamp() where singleton returning updated_at into version;
  else update companies set updated_at=clock_timestamp() where id=p.company_id returning updated_at into version; end if;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,reason)
    values(p.company_id,p.id,'role_workspace',rid,p_action,p_data->>'reason');
  result:=jsonb_build_object('message','Đã lưu thay đổi.','version',version);
  insert into workspace_commands(request_id,actor_id,action,payload,response) values(p_request,p.id,p_action,p_data,result);
  return result;
end $$;
create or replace function public.record_company_document(p_actor uuid,p_path text,p_type text,p_name text)
returns uuid language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; rid uuid;
begin
  select * into p from profiles where id=p_actor and role='business_admin' and is_active;
  if not found or not exists(select 1 from companies where id=p.company_id and status='active') or p_path not like p.company_id::text||'/legal/%'
    or p_type not in ('dkkd','cccd','uq','tm') then raise exception 'workspace_forbidden'; end if;
  insert into company_legal_documents(company_id,document_type,file_url,original_name,uploaded_by)
    values(p.company_id,p_type,p_path,left(p_name,200),p.id) returning id into rid;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action) values(p.company_id,p.id,'company_legal_documents',rid,'legal_document_submit');
  return rid;
end $$;
revoke all on function public.record_company_document(uuid,text,text,text) from public,anon,authenticated;
grant execute on function public.record_company_document(uuid,text,text,text) to service_role;
create or replace function public.manual_koc_directory(p_query jsonb)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p public.profiles; result jsonb;
begin
  p:=workspace_actor();
  if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  with candidates as (
    select k.* from koc_profiles k
    left join koc_preferences pref on pref.koc_id=k.id and pref.user_id=p.id
    where (coalesce(p_query->>'search','')='' or strpos(lower(k.display_name),lower(p_query->>'search'))>0)
      and (coalesce(p_query->>'platform','')='' or k.platform=p_query->>'platform')
      and (coalesce(p_query->>'category','')='' or (p_query->>'category')=any(k.categories))
      and (coalesce(p_query->>'region','')='' or strpos(lower(k.region),lower(p_query->>'region'))>0)
      and (nullif(p_query->>'max_fee','') is null or k.avg_fee_million<=(p_query->>'max_fee')::numeric)
      and (coalesce((p_query->>'min_er')::numeric,0)=0 or k.engagement_rate>=(p_query->>'min_er')::numeric)
      and (case coalesce(p_query->>'mode','discover') when 'hidden' then coalesce(pref.hidden,false)
        when 'followed' then coalesce(pref.watching,false) and not coalesce(pref.hidden,false) else not coalesce(pref.hidden,false) end)
  ), ranked as (
    select *,row_number() over(order by
      case when p_query->>'sort'='fee' then avg_fee_million end asc nulls last,
      case when p_query->>'sort'='engagement' then engagement_rate end desc nulls last,
      case when coalesce(p_query->>'sort','followers')='followers' then follower_count end desc nulls last,id) as rn from candidates
  ), totals as (select count(*) as total,greatest(1,least(coalesce((p_query->>'page')::int,1),ceil(count(*)/12.0)::int)) as page from candidates)
  select jsonb_build_object('total',t.total,'page',t.page,'page_size',12,'items',coalesce((select jsonb_agg(to_jsonb(x)-'rn' order by rn) from ranked x where rn between (t.page-1)*12+1 and t.page*12),'[]')) into result from totals t;
  return result;
end $$;
revoke all on function public.manual_koc_directory(jsonb) from public,anon,authenticated;
grant execute on function public.manual_koc_directory(jsonb) to authenticated;

create or replace function public.guard_workspace_direct_write()
returns trigger language plpgsql set search_path=public,pg_temp as $$
begin
  if current_user in ('authenticated','anon') then raise exception 'workspace_forbidden'; end if;
  if tg_op='DELETE' then return old; end if;
  return new;
end $$;
do $$ declare t text; begin
  foreach t in array array['companies','profiles','brands','rule_configs','delegations','system_announcements','company_legal_documents','audit_logs'] loop
    execute format('drop trigger if exists guard_workspace_write on public.%I',t);
    execute format('create trigger guard_workspace_write before insert or update or delete on public.%I for each row execute function public.guard_workspace_direct_write()',t);
  end loop;
end $$;
revoke all on function public.workspace_actor(), public.role_workspace(),public.workspace_command(text,uuid,timestamptz,jsonb) from public,anon,authenticated;
grant execute on function public.role_workspace(),public.workspace_command(text,uuid,timestamptz,jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
