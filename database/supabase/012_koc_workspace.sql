-- KOC discovery, profiles, shortlist operations and CRM. Run after 011. No seed/AI data.
begin;
alter table public.company_koc_relationships add column if not exists health smallint check(health between 1 and 5);
create table if not exists public.koc_relationship_events (
  id uuid primary key default gen_random_uuid(), company_id uuid not null references public.companies(id),
  relationship_id uuid not null references public.company_koc_relationships(id) on delete cascade,
  actor_id uuid references public.profiles(id), kind text not null check(kind in ('created','updated','stage','contact')),
  note text not null, occurred_at timestamptz not null default now(), created_at timestamptz not null default now()
);
create index if not exists koc_events_relationship on public.koc_relationship_events(relationship_id,occurred_at desc,id);
alter table public.koc_relationship_events enable row level security;
drop policy if exists koc_events_read on public.koc_relationship_events;
create policy koc_events_read on public.koc_relationship_events for select to authenticated
  using(company_id=(select p.company_id from public.profiles p join public.companies c on c.id=p.company_id where p.id=auth.uid() and p.is_active and c.status='active'));
revoke all on public.koc_relationship_events from anon,authenticated;
grant select on public.koc_relationship_events to authenticated;

create or replace function public.koc_stage_label(p_stage text)
returns text language sql immutable set search_path=public,pg_temp as $$
  select case p_stage when 'new' then 'Phát hiện' when 'contacted' then 'Tiếp cận' when 'interested' then 'Quan tâm'
    when 'negotiating' then 'Đàm phán' when 'collaborating' then 'Hợp tác' when 'completed' then 'Đã hợp tác' when 'partner' then 'Đối tác lâu dài' else 'Tạm dừng' end
$$;
revoke all on function public.koc_stage_label(text) from public,anon,authenticated;
create or replace function public.log_koc_relationship()
returns trigger language plpgsql security definer set search_path=public,pg_temp as $$
begin
  if auth.uid() is null then return new; end if;
  if tg_op='INSERT' then
    insert into koc_relationship_events(company_id,relationship_id,actor_id,kind,note)
      values(new.company_id,new.id,auth.uid(),'created','Thêm vào quan hệ KOC: '||koc_stage_label(new.stage));
  elsif old.stage is distinct from new.stage then
    insert into koc_relationship_events(company_id,relationship_id,actor_id,kind,note)
      values(new.company_id,new.id,auth.uid(),'stage','Chuyển từ '||koc_stage_label(old.stage)||' sang '||koc_stage_label(new.stage));
  elsif (old.owner_id,old.health,old.notes,old.next_contact_at) is distinct from (new.owner_id,new.health,new.notes,new.next_contact_at) then
    insert into koc_relationship_events(company_id,relationship_id,actor_id,kind,note)
      values(new.company_id,new.id,auth.uid(),'updated','Cập nhật người phụ trách, ghi chú hoặc lịch hẹn.');
  end if;
  return new;
end $$;
drop trigger if exists koc_relationship_history on public.company_koc_relationships;
create trigger koc_relationship_history after insert or update on public.company_koc_relationships for each row execute function public.log_koc_relationship();
revoke all on function public.log_koc_relationship() from public,anon,authenticated;

-- Only explicit numeric percentages are accepted. Missing is not zero.
create or replace function public.koc_percentage(p_value jsonb)
returns numeric language sql immutable set search_path=public,pg_temp as $$
  select case when jsonb_typeof(p_value)='number' then case when (p_value#>>'{}')::numeric between 0 and 100 then (p_value#>>'{}')::numeric end end
$$;
revoke all on function public.koc_percentage(jsonb) from public,anon,authenticated;

create or replace function public.koc_hub()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; begin
  p:=workspace_actor();
  if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  return role_workspace()||jsonb_build_object('schema_version',2,
    'koc_profiles',coalesce((select jsonb_agg(to_jsonb(k) order by k.display_name,k.id) from koc_profiles k where exists(select 1 from company_koc_relationships r where r.company_id=p.company_id and r.koc_id=k.id) or exists(select 1 from campaign_kocs ck where ck.company_id=p.company_id and ck.koc_id=k.id)),'[]'));
end $$;

create or replace function public.koc_profile_workspace(p_koc uuid,p_campaign uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; k koc_profiles; r company_koc_relationships; begin
  p:=workspace_actor(); if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  select * into k from koc_profiles where id=p_koc;
  if not found then raise exception 'workspace_record'; end if;
  if p_campaign is not null and not exists(select 1 from campaigns where id=p_campaign and company_id=p.company_id) then raise exception 'workspace_record'; end if;
  select * into r from company_koc_relationships where company_id=p.company_id and koc_id=k.id;
  return jsonb_build_object('profile',to_jsonb(k),'relationship',case when r.id is not null then to_jsonb(r) end,
    'preference',(select to_jsonb(x) from koc_preferences x where x.user_id=p.id and x.koc_id=k.id),
    'events',coalesce((select jsonb_agg(to_jsonb(x) order by x.occurred_at desc,x.id) from (select e.*,a.full_name as actor_name from koc_relationship_events e left join profiles a on a.id=e.actor_id where e.company_id=p.company_id and e.relationship_id=r.id order by e.occurred_at desc,e.id limit 100) x),'[]'),
    'events_total',(select count(*) from koc_relationship_events where company_id=p.company_id and relationship_id=r.id),
    'history',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from (select ck.id,ck.campaign_id,c.name as campaign_name,c.status as campaign_status,ck.group_type,ck.final_fee_million,ck.contract_status,ck.created_at from campaign_kocs ck join campaigns c on c.id=ck.campaign_id where ck.company_id=p.company_id and c.company_id=p.company_id and ck.koc_id=k.id) x),'[]'),
    'performance',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from (select v.* from koc_performance_results v join campaign_kocs ck on ck.id=v.campaign_koc_id where ck.koc_id=k.id and ck.company_id=p.company_id and v.company_id=p.company_id and nullif(trim(v.source),'') is not null and v.measured_from is not null and v.measured_to>=v.measured_from and v.measured_to<=(now() at time zone 'Asia/Ho_Chi_Minh')::date order by v.created_at desc,v.id limit 100) x),'[]'),
    'risks',coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id) from (select b.* from brand_safety_flags b where b.company_id=p.company_id and (b.koc_id=k.id or exists(select 1 from content_items i join campaign_kocs ck on ck.id=i.campaign_koc_id where i.id=b.content_item_id and ck.koc_id=k.id and ck.company_id=p.company_id)) order by b.created_at desc,b.id limit 100) x),'[]'));
end $$;

create or replace function public.manual_koc_directory(p_query jsonb)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; result jsonb; field text;
begin
  p:=workspace_actor(); if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  if jsonb_typeof(p_query) is distinct from 'object' or length(p_query::text)>12000 then raise exception 'workspace_invalid'; end if;
  if exists(select 1 from jsonb_object_keys(p_query) x where x not in ('search','platform','category','platforms','categories','tiers','region','tone','max_fee','min_er','sort','cooperated','no_open_risks','audience_gender','audience_age','page','mode')) then raise exception 'workspace_invalid'; end if;
  if coalesce(p_query->>'sort','followers') not in ('followers','engagement','fee','name') or coalesce(p_query->>'mode','discover') not in ('discover','hidden','followed')
    or coalesce((p_query->>'page')::int,1) not between 1 and 10000 then raise exception 'workspace_invalid'; end if;
  foreach field in array array['platforms','categories','tiers'] loop
    if p_query?field and (jsonb_typeof(p_query->field) is distinct from 'array') then raise exception 'workspace_invalid'; end if;
    if jsonb_array_length(coalesce(p_query->field,'[]'))>20 or exists(select 1 from jsonb_array_elements(coalesce(p_query->field,'[]')) x where jsonb_typeof(x)<>'string' or length(x#>>'{}')>100) then raise exception 'workspace_invalid'; end if;
  end loop;
  if nullif(p_query->>'max_fee','') is not null and (p_query->>'max_fee')::numeric not between 0 and 100000000 then raise exception 'workspace_invalid'; end if;
  if coalesce((p_query->>'min_er')::numeric,0) not between 0 and 100 then raise exception 'workspace_invalid'; end if;
  if coalesce(p_query->>'audience_gender','') not in ('','female','male') or coalesce(p_query->>'audience_age','') not in ('','13-17','18-24','25-34','35+') then raise exception 'workspace_invalid'; end if;
  with facts as materialized (
    select k.*,case when k.follower_count>=300000 then 'large' when k.follower_count>=100000 then 'medium' else 'micro' end as tier,
      coalesce(pref.watching,false) as watching,coalesce(pref.hidden,false) as hidden,coalesce(pref.notes,'') as personal_notes,
      exists(select 1 from campaign_kocs ck join campaigns c on c.id=ck.campaign_id where ck.company_id=p.company_id and c.company_id=p.company_id and ck.koc_id=k.id and (ck.contract_status='signed' or c.status in ('completed','analyzed','closed'))) as cooperated,
      (select count(*) from brand_safety_flags b where b.company_id=p.company_id and b.status not in ('closed','overridden') and (b.koc_id=k.id or exists(select 1 from content_items i join campaign_kocs ck on ck.id=i.campaign_koc_id where i.id=b.content_item_id and ck.koc_id=k.id and ck.company_id=p.company_id))) as open_risks
    from koc_profiles k left join koc_preferences pref on pref.user_id=p.id and pref.koc_id=k.id
  ), candidates as materialized (
    select * from facts k where
      (coalesce(p_query->>'search','')='' or strpos(lower(concat_ws(' ',k.display_name,k.handle,array_to_string(k.categories,' '),k.metadata->>'tags')),lower(p_query->>'search'))>0)
      and (coalesce(p_query->>'platform','')='' or k.platform=p_query->>'platform')
      and (coalesce(p_query->>'category','')='' or p_query->>'category'=any(k.categories))
      and (jsonb_array_length(coalesce(p_query->'platforms','[]'))=0 or k.platform in (select jsonb_array_elements_text(p_query->'platforms')))
      and (jsonb_array_length(coalesce(p_query->'categories','[]'))=0 or k.categories && array(select jsonb_array_elements_text(p_query->'categories')))
      and (jsonb_array_length(coalesce(p_query->'tiers','[]'))=0 or k.tier in (select jsonb_array_elements_text(p_query->'tiers')))
      and (coalesce(p_query->>'region','')='' or strpos(lower(k.region),lower(p_query->>'region'))>0)
      and (coalesce(p_query->>'tone','')='' or k.metadata->>'tone'=p_query->>'tone')
      and (nullif(p_query->>'max_fee','') is null or k.avg_fee_million<=(p_query->>'max_fee')::numeric)
      and (coalesce((p_query->>'min_er')::numeric,0)=0 or k.engagement_rate>=(p_query->>'min_er')::numeric)
      and (not coalesce((p_query->>'cooperated')::boolean,false) or k.cooperated)
      and (not coalesce((p_query->>'no_open_risks')::boolean,false) or k.open_risks=0)
      and (coalesce(p_query->>'audience_gender','')='' or public.koc_percentage(k.audience->'gender'->(p_query->>'audience_gender'))>=case when p_query->>'audience_gender'='female' then 70 else 60 end)
      and (coalesce(p_query->>'audience_age','')='' or public.koc_percentage(k.audience->'age'->(p_query->>'audience_age'))>=35)
      and (case coalesce(p_query->>'mode','discover') when 'hidden' then hidden when 'followed' then watching and not hidden else not hidden end)
  ), ranked as (
    select *,row_number() over(order by case when p_query->>'sort'='fee' then avg_fee_million end asc nulls last,
      case when p_query->>'sort'='engagement' then engagement_rate end desc nulls last,
      case when p_query->>'sort'='name' then display_name end,
      case when coalesce(p_query->>'sort','followers')='followers' then follower_count end desc nulls last,id) as rn from candidates
  ), totals as (select count(*) as total,greatest(1,least(coalesce((p_query->>'page')::int,1),ceil(count(*)/12.0)::int)) as page from candidates)
  select jsonb_build_object('schema_version',2,'total',t.total,'page',t.page,'page_size',12,
    'summary',jsonb_build_object('avg_fee',(select round(avg(avg_fee_million),2) from candidates),'fee_count',(select count(avg_fee_million) from candidates),
      'avg_er',(select round(avg(engagement_rate),2) from candidates),'er_count',(select count(engagement_rate) from candidates),'with_risks',(select count(*) from candidates where open_risks>0)),
    'facets',jsonb_build_object('categories',(select coalesce(jsonb_agg(v order by v),'[]') from (select distinct unnest(categories) v from facts) x),'tones',(select coalesce(jsonb_agg(v order by v),'[]') from (select distinct metadata->>'tone' v from facts where nullif(metadata->>'tone','') is not null) x)),
    'items',coalesce((select jsonb_agg(to_jsonb(x)-'rn' order by rn) from ranked x where rn between (t.page-1)*12+1 and t.page*12),'[]')) into result from totals t;
  return result;
exception when invalid_text_representation or numeric_value_out_of_range then raise exception 'workspace_invalid';
end $$;

create table if not exists public.koc_commands (
  request_id uuid primary key, company_id uuid not null references public.companies(id), actor_id uuid not null references public.profiles(id),
  campaign_id uuid, action text not null, payload jsonb not null,response jsonb not null,created_at timestamptz not null default now()
);
alter table public.koc_commands enable row level security;
revoke all on public.koc_commands from anon,authenticated;

create or replace function public.koc_command(p_action text,p_request uuid,p_version timestamptz,p_data jsonb,p_campaign uuid default null)
returns jsonb language plpgsql security definer set search_path=public,pg_temp as $$
declare p profiles; c campaigns; company companies; receipt koc_commands; r company_koc_relationships; k campaign_kocs;
  ids uuid[]; kid uuid; rid uuid; owner uuid; field text; response jsonb; before_data jsonb; version timestamptz; n integer:=0; subrequest uuid;
begin
  p:=workspace_actor(); if p.role<>'marketing' then raise exception 'workspace_forbidden'; end if;
  if p_request is null or p_version is null or jsonb_typeof(p_data) is distinct from 'object' or length(p_data::text)>20000 then raise exception 'workspace_invalid'; end if;
  if p_action in ('shortlist_bulk','shortlist_swap','shortlist_contact') then
    select * into c from campaigns where id=p_campaign and company_id=p.company_id for update;
    if not found then raise exception 'workspace_record'; end if;
    if c.owner_id is distinct from p.id then raise exception 'workspace_forbidden'; end if;
    version:=c.updated_at;
  else
    if p_campaign is not null then raise exception 'workspace_invalid'; end if;
    select * into company from companies where id=p.company_id for update; version:=company.updated_at;
  end if;
  select * into receipt from koc_commands where request_id=p_request;
  if found then
    if receipt.actor_id<>p.id or receipt.company_id<>p.company_id or receipt.campaign_id is distinct from p_campaign or receipt.action<>p_action or receipt.payload<>p_data then raise exception 'workspace_duplicate'; end if;
    return receipt.response;
  end if;
  if version<>p_version then raise exception 'workspace_stale'; end if;
  if p_action in ('shortlist_bulk','shortlist_swap','shortlist_contact') and c.status not in ('draft','planning','koc_search','shortlisted','negotiating','revision_required','rejected') then raise exception 'campaign_state'; end if;
  if p_action in ('preferences_bulk','shortlist_bulk') then
    if jsonb_typeof(p_data->'ids') is distinct from 'array' or jsonb_array_length(p_data->'ids') not between 1 and 50 then raise exception 'workspace_invalid'; end if;
    ids:=array(select jsonb_array_elements_text(p_data->'ids')::uuid);
    if cardinality(ids)<>(select count(distinct x) from unnest(ids) x) or (select count(*) from koc_profiles where id=any(ids))<>cardinality(ids) then raise exception 'workspace_record'; end if;
  end if;
  if p_action='preferences_bulk' then
    if exists(select 1 from jsonb_object_keys(p_data) x where x not in ('ids','operation')) or coalesce(p_data->>'operation','') not in ('watch','unwatch','hide','restore') then raise exception 'workspace_invalid'; end if;
    foreach kid in array ids loop
      insert into koc_preferences(user_id,koc_id,watching,hidden) values(p.id,kid,p_data->>'operation'='watch',p_data->>'operation'='hide')
      on conflict(user_id,koc_id) do update set watching=case p_data->>'operation' when 'watch' then true when 'unwatch' then false else koc_preferences.watching end,
        hidden=case p_data->>'operation' when 'hide' then true when 'restore' then false else koc_preferences.hidden end;
      n:=n+1;
    end loop;
  elsif p_action='shortlist_bulk' then
    if exists(select 1 from jsonb_object_keys(p_data) x where x not in ('ids','group_type','notes')) then raise exception 'workspace_invalid'; end if;
    foreach kid in array ids loop
      subrequest:=md5(p_request::text||':'||kid::text)::uuid;
      perform campaign_command(c.id,'shortlist_save',subrequest,version,jsonb_build_object('koc_id',kid,'group_type',p_data->>'group_type','notes',coalesce(p_data->>'notes','')));
      select updated_at into version from campaigns where id=c.id; n:=n+1;
    end loop;
  elsif p_action='shortlist_swap' then
    if exists(select 1 from jsonb_object_keys(p_data) x where x not in ('main_id','backup_id')) or p_data->>'main_id'=p_data->>'backup_id' then raise exception 'workspace_invalid'; end if;
    select * into k from campaign_kocs where id=(p_data->>'main_id')::uuid and campaign_id=c.id and company_id=p.company_id and group_type='main';
    if not found then raise exception 'workspace_record'; end if;
    rid:=k.koc_id;
    select * into k from campaign_kocs where id=(p_data->>'backup_id')::uuid and campaign_id=c.id and company_id=p.company_id and group_type='backup';
    if not found then raise exception 'workspace_record'; end if;
    foreach kid in array array[rid,k.koc_id] loop
      perform campaign_command(c.id,'shortlist_save',md5(p_request::text||':'||kid::text)::uuid,version,
        jsonb_build_object('koc_id',kid,'group_type',case when kid=rid then 'backup' else 'main' end,
          'notes',(select notes from campaign_kocs where campaign_id=c.id and koc_id=kid)));
      select updated_at into version from campaigns where id=c.id;
    end loop; n:=2;
  elsif p_action='shortlist_contact' then
    if p_data<>'{}'::jsonb then raise exception 'workspace_invalid'; end if;
    for k in select * from campaign_kocs where campaign_id=c.id and company_id=p.company_id and group_type='main' order by id loop
      insert into company_koc_relationships(company_id,koc_id,owner_id,stage) values(p.company_id,k.koc_id,p.id,'contacted')
      on conflict(company_id,koc_id) do update set stage='contacted' where company_koc_relationships.stage='new';
      n:=n+1;
    end loop;
  elsif p_action in ('crm_save','crm_contact') then
    kid:=(p_data->>'koc_id')::uuid;
    if not exists(select 1 from koc_profiles where id=kid) then raise exception 'workspace_record'; end if;
    select * into r from company_koc_relationships where company_id=p.company_id and koc_id=kid for update;
    if r.id is not null and (p_data->>'record_version')::timestamptz is distinct from r.updated_at then raise exception 'workspace_stale'; end if;
    before_data:=case when r.id is not null then to_jsonb(r) end;
    if p_action='crm_save' then
      if exists(select 1 from jsonb_object_keys(p_data) x where x not in ('koc_id','owner_id','health','stage','notes','next_contact_at','record_version'))
        or coalesce(p_data->>'stage','') not in ('new','contacted','interested','negotiating','collaborating','completed','partner','inactive')
        or length(coalesce(p_data->>'notes',''))>3000 or (p_data->>'health')::int not between 1 and 5 then raise exception 'workspace_invalid'; end if;
      owner:=(p_data->>'owner_id')::uuid;
      if owner is not null and not exists(select 1 from profiles where id=owner and company_id=p.company_id and role='marketing' and is_active) then raise exception 'workspace_forbidden'; end if;
      insert into company_koc_relationships(company_id,koc_id,owner_id,stage,health,notes,next_contact_at)
        values(p.company_id,kid,owner,p_data->>'stage',(p_data->>'health')::smallint,p_data->>'notes',(p_data->>'next_contact_at')::timestamptz)
        on conflict(company_id,koc_id) do update set owner_id=excluded.owner_id,stage=excluded.stage,health=excluded.health,notes=excluded.notes,next_contact_at=excluded.next_contact_at;
    else
      if r.id is null then raise exception 'workspace_record'; end if;
      if exists(select 1 from jsonb_object_keys(p_data) x where x not in ('koc_id','note','next_contact_at','record_version')) or length(trim(coalesce(p_data->>'note',''))) not between 1 and 3000 then raise exception 'workspace_invalid'; end if;
      insert into koc_relationship_events(company_id,relationship_id,actor_id,kind,note) values(p.company_id,r.id,p.id,'contact',trim(p_data->>'note'));
      update company_koc_relationships set last_contact_at=now(),next_contact_at=(p_data->>'next_contact_at')::timestamptz where id=r.id;
    end if;
    n:=1;
  else raise exception 'workspace_invalid'; end if;
  if c.id is not null then update campaigns set updated_at=clock_timestamp() where id=c.id;
  else update companies set updated_at=clock_timestamp() where id=p.company_id; end if;
  insert into audit_logs(company_id,actor_id,entity_table,entity_id,action,before_data,after_data)
    values(p.company_id,p.id,case when c.id is null then 'company_koc_relationships' else 'campaigns' end,coalesce(c.id,kid,p.company_id),'koc_'||p_action,before_data,p_data);
  response:=jsonb_build_object('count',n,'message','Đã lưu thay đổi.');
  insert into koc_commands(request_id,company_id,actor_id,campaign_id,action,payload,response) values(p_request,p.company_id,p.id,p_campaign,p_action,p_data,response);
  return response;
exception when unique_violation then raise exception 'workspace_duplicate';
when invalid_text_representation or numeric_value_out_of_range or check_violation or not_null_violation or datetime_field_overflow then raise exception 'workspace_invalid';
end $$;
revoke all on function public.koc_hub(),public.koc_profile_workspace(uuid,uuid),public.manual_koc_directory(jsonb),public.koc_command(text,uuid,timestamptz,jsonb,uuid) from public,anon;
grant execute on function public.koc_hub(),public.koc_profile_workspace(uuid,uuid),public.manual_koc_directory(jsonb),public.koc_command(text,uuid,timestamptz,jsonb,uuid) to authenticated;
notify pgrst,'reload schema';
commit;
