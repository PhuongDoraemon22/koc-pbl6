-- Admin-reviewed, versioned content datasets. Run after 018; no training/provider calls.
begin;
create table if not exists public.ai_dataset_snapshots (
  id uuid primary key references public.ai_datasets(id) on delete cascade,
  created_by uuid not null references public.profiles(id), request_id uuid not null unique,
  name text not null, version text not null, task text not null default 'content_category' check(task='content_category'),
  status text not null default 'draft' check(status in ('draft','ready','revoked')),
  input jsonb not null, snapshot_digest text not null,
  rights_note text, rights_reference text, reviewed_by uuid references public.profiles(id), reviewed_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  unique(created_by,name,version)
);
create table if not exists public.ai_dataset_items (
  id uuid primary key default gen_random_uuid(), dataset_id uuid not null references public.ai_dataset_snapshots(id) on delete cascade,
  koc_id uuid not null, post_key text not null, caption text not null, text_digest text not null,
  source jsonb not null, suggested_label text, label text, excluded boolean not null default false,
  split text not null check(split in ('train','validation','test')),
  annotated_by uuid references public.profiles(id), annotated_at timestamptz,
  unique(dataset_id,text_digest)
);
create index if not exists ai_dataset_items_page on public.ai_dataset_items(dataset_id,koc_id,post_key,id);
create table if not exists public.ai_dataset_commands (
  request_id uuid primary key, dataset_id uuid not null references public.ai_dataset_snapshots(id) on delete cascade,
  actor_id uuid not null references public.profiles(id), input jsonb not null, response jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.ai_dataset_snapshots enable row level security;
alter table public.ai_dataset_items enable row level security;
alter table public.ai_dataset_commands enable row level security;
revoke all on public.ai_dataset_snapshots,public.ai_dataset_items,public.ai_dataset_commands from public,anon,authenticated,service_role;

-- Internal only: one most recent observation per post, as of this transaction.
create or replace function public.ai_dataset_sources(p_days integer)
returns table(koc_id uuid,post_key text,caption text,published_at timestamptz,observed_at timestamptz,
  source jsonb,suggested_label text,issue text,text_digest text,source_count bigint)
language sql stable security definer set search_path=public,extensions,pg_temp as $$
  with raw as (
    select h.koc_id,h.post_key,h.data->>'caption' caption,h.published_at,h.observed_at,h.id,
      'koc_content_history'::text source_table,h.collection_id origin_id,h.data->>'source_url' source_url,
      coalesce(h.data->>'is_demo','false')='true' source_demo
    from koc_content_history h where h.observed_at<=now()
    union all
    select p.koc_id,p.post_key,p.caption,p.published_at,p.observed_at,p.id,
      'koc_posts',p.import_batch_id,p.source_url,false from koc_posts p where p.observed_at<=now()
  ), latest as (
    select r.*,row_number() over(partition by r.koc_id,r.post_key order by r.observed_at desc,r.source_table,r.id) rn,
      count(*) over(partition by r.koc_id,r.post_key) source_count
    from raw r
  ), checked as (
    select r.*,k.categories[1] suggested_label,
      case when k.metadata->>'is_demo'='true' or r.source_demo then 'demo'
        when r.published_at>r.observed_at or r.published_at>now() then 'invalid_time'
        when coalesce(r.source_url,'')!~'^https://www[.]tiktok[.]com/@[A-Za-z0-9._]+/(video|photo)/[0-9]{5,40}$'
          or split_part(r.source_url,'/',6)<>r.post_key then 'missing_source'
        when length(btrim(regexp_replace(coalesce(r.caption,''),'\s+',' ','g')))<10 then 'missing_caption'
        when length(r.caption)>10000 then 'long_caption'
        else null end issue
    from latest r join koc_profiles k on k.id=r.koc_id
    where rn=1 and r.published_at>=now()-make_interval(days=>p_days)
  ) select koc_id,post_key,caption,published_at,observed_at,
    jsonb_build_object('table',source_table,'id',id,'origin_id',origin_id,'url',source_url,
      'published_at',published_at,'observed_at',observed_at,'raw_excluded_from_training',true),
    suggested_label,issue,encode(digest(normalize(lower(regexp_replace(btrim(coalesce(caption,'')),'\s+',' ','g')),NFC),'sha256'),'hex'),source_count
  from checked
$$;
revoke all on function public.ai_dataset_sources(integer) from public,anon,authenticated,service_role;

create or replace function public.ai_dataset_audit(p_days integer default 365,p_search text default '',p_page integer default 1)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles; result jsonb;
begin
  actor:=koc_import_actor();
  if p_days not in (90,180,365) or p_page not between 1 and 100000 or length(coalesce(p_search,''))>100 then raise exception 'workspace_invalid'; end if;
  with sources as materialized (select * from ai_dataset_sources(p_days)),
  groups as (
    select k.id,k.display_name,k.handle,k.platform,k.categories,
      count(s.post_key) posts,count(*) filter(where s.post_key is not null and s.issue is null) usable_posts,
      count(*) filter(where s.issue='missing_caption') missing_caption,
      count(*) filter(where s.issue in ('missing_source','invalid_time','long_caption')) invalid_posts
    from koc_profiles k left join sources s on s.koc_id=k.id
    where k.metadata->>'is_demo' is distinct from 'true'
      and (coalesce(p_search,'')='' or position(lower(p_search) in lower(k.display_name||' '||coalesce(k.handle,'')))>0)
    group by k.id
  ), page as (select * from groups order by usable_posts desc,display_name,id limit 20 offset (p_page-1)*20)
  select jsonb_build_object('days',p_days,'as_of',now(),'task','content_category','page',p_page,'page_size',20,
    'total',(select count(*) from groups),'items',coalesce((select jsonb_agg(to_jsonb(p) order by usable_posts desc,display_name,id) from page p),'[]'),
    'counts',jsonb_build_object('profiles',(select count(*) from koc_profiles),
      'demo_profiles',(select count(*) from koc_profiles where metadata->>'is_demo'='true'),
      'missing_followers',(select count(*) from koc_profiles where metadata->>'is_demo' is distinct from 'true' and follower_count is null),
      'missing_categories',(select count(*) from koc_profiles where metadata->>'is_demo' is distinct from 'true' and coalesce(cardinality(categories),0)=0),
      'posts',(select count(*) from sources),'usable_posts',(select count(*) from sources where issue is null),
      'unique_texts',(select count(distinct text_digest) from sources where issue is null),
      'duplicate_texts',(select count(*)-count(distinct text_digest) from sources where issue is null),
      'duplicate_observations',(select coalesce(sum(source_count-1),0) from sources),
      'missing_caption',(select count(*) from sources where issue='missing_caption'),
      'invalid_posts',(select count(*) from sources where issue in ('invalid_time','missing_source','long_caption')),
      'demo_posts',(select count(*) from sources where issue='demo'),
      'comments',(select count(*) from (select distinct c.koc_id,c.comment_key from koc_comment_observations c join koc_profiles k on k.id=c.koc_id
        where k.metadata->>'is_demo' is distinct from 'true' and c.observed_at<=now() and c.published_at<=c.observed_at
          and c.published_at>=now()-make_interval(days=>p_days)) c)),
    'raw_training_allowed',false) into result;
  return result;
end $$;

create or replace function public.ai_dataset_quality(p_dataset uuid)
returns jsonb language sql stable security definer set search_path=public,pg_temp as $$
  with active as (select * from ai_dataset_items where dataset_id=p_dataset and not excluded),
  stats as (select count(*) total,count(*) filter(where label is not null) labeled,count(distinct koc_id) kocs,count(distinct label) classes,
    count(*) filter(where split='train') train,count(*) filter(where split='validation') validation,count(*) filter(where split='test') test,
    count(distinct label) filter(where split='train') train_classes from active)
  select to_jsonb(s)||jsonb_build_object('excluded',(select count(*) from ai_dataset_items where dataset_id=p_dataset and excluded),
    'label_counts',coalesce((select jsonb_object_agg(label,n) from (select label,count(*) n from active where label is not null group by label) x),'{}'),
    'can_approve',total>0 and labeled=total and kocs>=3 and classes>=2 and train_classes>=2 and train>0 and validation>0 and test>0,
    'split_method','koc_group_v1','pilot_only',true) from stats s
$$;
revoke all on function public.ai_dataset_quality(uuid) from public,anon,authenticated,service_role;

create or replace function public.ai_dataset_detail(p_dataset uuid,p_page integer default 1)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles; d ai_dataset_snapshots; result jsonb;
begin
  actor:=koc_import_actor();
  if p_page not between 1 and 100000 then raise exception 'workspace_invalid'; end if;
  select * into d from ai_dataset_snapshots where id=p_dataset and created_by=actor.id;
  if not found then raise exception 'workspace_record'; end if;
  select to_jsonb(d)||jsonb_build_object('quality',ai_dataset_quality(d.id),'page',p_page,'page_size',25,
    'total',(select count(*) from ai_dataset_items where dataset_id=d.id),
    'items',coalesce((select jsonb_agg(to_jsonb(i) order by koc_id,post_key,id) from
      (select s.*,k.display_name creator_name,k.handle creator_handle from ai_dataset_items s left join koc_profiles k on k.id=s.koc_id
        where s.dataset_id=d.id order by s.koc_id,s.post_key,s.id limit 25 offset (p_page-1)*25) i),'[]')) into result;
  return result;
end $$;

create or replace function public.ai_dataset_list()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles;
begin
  actor:=koc_import_actor();
  return jsonb_build_object('items',coalesce((select jsonb_agg(to_jsonb(d)||jsonb_build_object('quality',ai_dataset_quality(d.id)) order by created_at desc,id)
    from (select * from ai_dataset_snapshots where created_by=actor.id order by created_at desc,id limit 50) d),'[]'),
    'total',(select count(*) from ai_dataset_snapshots where created_by=actor.id),'limit',50);
end $$;

create or replace function public.ai_dataset_create(p_request uuid,p_input jsonb)
returns jsonb language plpgsql security definer set search_path=public,extensions,pg_temp as $$
declare actor profiles; d ai_dataset_snapshots; ids uuid[]; dataset uuid; n integer; fingerprint text; samples jsonb;
begin
  actor:=koc_import_actor();
  if p_request is null or jsonb_typeof(p_input) is distinct from 'object'
    or (select count(*) from jsonb_object_keys(p_input))<>5
    or exists(select 1 from jsonb_object_keys(p_input) k where k not in ('name','version','days','koc_ids','labels'))
    or jsonb_typeof(p_input->'name') is distinct from 'string' or length(btrim(p_input->>'name')) not between 2 and 100
    or coalesce(p_input->>'version','')!~'^v[1-9][0-9]{0,5}$' or p_input->>'days' not in ('90','180','365')
    or jsonb_typeof(p_input->'koc_ids') is distinct from 'array' or jsonb_array_length(p_input->'koc_ids') not between 1 and 50
    or jsonb_typeof(p_input->'labels') is distinct from 'array' or jsonb_array_length(p_input->'labels') not between 2 and 20 then raise exception 'workspace_invalid'; end if;
  if exists(select 1 from jsonb_array_elements(p_input->'labels') v where jsonb_typeof(v) is distinct from 'string' or length(btrim(v#>>'{}')) not between 2 and 100)
    or (select count(distinct lower(btrim(v))) from jsonb_array_elements_text(p_input->'labels') v)<>jsonb_array_length(p_input->'labels') then raise exception 'workspace_invalid'; end if;
  select array_agg(value::uuid) into ids from jsonb_array_elements_text(p_input->'koc_ids');
  if cardinality(ids)<>(select count(distinct v) from unnest(ids) v) then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_request::text,19));
  select * into d from ai_dataset_snapshots where request_id=p_request;
  if found then
    if d.created_by<>actor.id or d.input<>p_input then raise exception 'workspace_duplicate'; end if;
    return ai_dataset_detail(d.id);
  end if;
  if exists(select 1 from unnest(ids) i where not exists(select 1 from koc_profiles k where k.id=i and k.metadata->>'is_demo' is distinct from 'true')) then raise exception 'workspace_invalid'; end if;
  select coalesce(jsonb_agg(to_jsonb(s)),'[]') into samples from (
    select distinct on(text_digest) * from ai_dataset_sources((p_input->>'days')::integer)
    where koc_id=any(ids) and issue is null order by text_digest,observed_at desc,koc_id,post_key limit 1001
  ) s;
  n:=jsonb_array_length(samples);
  if n not between 1 and 1000 then raise exception 'ai_dataset_size'; end if;
  dataset:=gen_random_uuid();
  insert into ai_datasets(id,name,version,row_count,created_by,quality_report) values(dataset,btrim(p_input->>'name'),p_input->>'version',n,actor.id,jsonb_build_object('status','draft','task','content_category'));
  insert into ai_dataset_snapshots(id,created_by,request_id,name,version,input,snapshot_digest)
    values(dataset,actor.id,p_request,btrim(p_input->>'name'),p_input->>'version',p_input,'pending');
  with unique_text as (select * from jsonb_to_recordset(samples) as s(koc_id uuid,post_key text,caption text,text_digest text,source jsonb,suggested_label text)),
  groups as (select koc_id,row_number() over(order by md5('ai-koc-split-v1:'||koc_id::text)) rn,count(*) over() total from unique_text group by koc_id),
  splits as (select *,case when total<3 then total else least(total-2,greatest(1,floor(total*0.7)::integer)) end train_n,
    greatest(1,floor(total*0.15)::integer) val_n from groups)
  insert into ai_dataset_items(dataset_id,koc_id,post_key,caption,text_digest,source,suggested_label,split)
    select dataset,s.koc_id,s.post_key,s.caption,s.text_digest,s.source,s.suggested_label,
      case when g.rn<=g.train_n then 'train' when g.rn<=g.train_n+g.val_n then 'validation' else 'test' end
    from unique_text s join splits g on g.koc_id=s.koc_id;
  select encode(digest(string_agg(text_digest||source::text||split,'|' order by koc_id,post_key,id),'sha256'),'hex') into fingerprint from ai_dataset_items where dataset_id=dataset;
  update ai_dataset_snapshots set snapshot_digest=fingerprint where id=dataset;
  update ai_datasets set source_uri='database://ai_dataset_snapshots/'||dataset,quality_report=ai_dataset_quality(dataset) where id=dataset;
  insert into audit_logs(actor_id,action,entity_table,entity_id,after_data) values(actor.id,'ai_dataset_created','ai_datasets',dataset,jsonb_build_object('rows',n,'snapshot_digest',fingerprint));
  return ai_dataset_detail(dataset);
end $$;

create or replace function public.ai_dataset_command(p_dataset uuid,p_request uuid,p_version timestamptz,p_action text,p_payload jsonb)
returns jsonb language plpgsql security definer set search_path=public,extensions,pg_temp as $$
declare actor profiles; d ai_dataset_snapshots; cmd ai_dataset_commands; input jsonb; item jsonb; result jsonb; q jsonb; labels_digest text;
begin
  actor:=koc_import_actor();
  if p_request is null or p_version is null or p_action not in ('label','approve','revoke') or jsonb_typeof(p_payload) is distinct from 'object' then raise exception 'workspace_invalid'; end if;
  input:=jsonb_build_object('version',p_version,'action',p_action,'payload',p_payload);
  perform pg_advisory_xact_lock(hashtextextended(p_request::text,19));
  select * into cmd from ai_dataset_commands where request_id=p_request;
  if found then
    if cmd.dataset_id<>p_dataset or cmd.actor_id<>actor.id or cmd.input<>input then raise exception 'workspace_duplicate'; end if;
    return ai_dataset_detail(p_dataset);
  end if;
  select * into d from ai_dataset_snapshots where id=p_dataset and created_by=actor.id for update;
  if not found then raise exception 'workspace_record'; end if;
  if d.updated_at<>p_version then raise exception 'workspace_stale'; end if;
  if p_action='label' then
    if d.status<>'draft' or (select count(*) from jsonb_object_keys(p_payload))<>1
      or jsonb_typeof(p_payload->'items') is distinct from 'array' or jsonb_array_length(p_payload->'items') not between 1 and 100 then raise exception 'workspace_invalid'; end if;
    if (select count(distinct v->>'id') from jsonb_array_elements(p_payload->'items') v)<>jsonb_array_length(p_payload->'items') then raise exception 'workspace_invalid'; end if;
    for item in select value from jsonb_array_elements(p_payload->'items') loop
      if jsonb_typeof(item) is distinct from 'object' or (select count(*) from jsonb_object_keys(item))<>3
        or exists(select 1 from jsonb_object_keys(item) k where k not in ('id','label','excluded'))
        or jsonb_typeof(item->'excluded') is distinct from 'boolean'
        or coalesce(jsonb_typeof(item->'label'),'missing') not in ('string','null')
        or (item->'label' is distinct from 'null'::jsonb and not(d.input->'labels' ? (item->>'label')))
        or not exists(select 1 from ai_dataset_items where dataset_id=d.id and id=(item->>'id')::uuid) then raise exception 'workspace_invalid'; end if;
      update ai_dataset_items set label=item->>'label',excluded=(item->>'excluded')::boolean,annotated_by=actor.id,annotated_at=clock_timestamp()
        where dataset_id=d.id and id=(item->>'id')::uuid;
    end loop;
  elsif p_action='approve' then
    q:=ai_dataset_quality(d.id);
    if d.status<>'draft' or not(q->>'can_approve')::boolean then raise exception 'ai_dataset_not_ready'; end if;
    if (select count(*) from jsonb_object_keys(p_payload))<>4
      or exists(select 1 from jsonb_object_keys(p_payload) k where k not in ('acknowledge_rights','acknowledge_labels','rights_note','rights_reference'))
      or p_payload->'acknowledge_rights' is distinct from 'true'::jsonb or p_payload->'acknowledge_labels' is distinct from 'true'::jsonb
      or jsonb_typeof(p_payload->'rights_note') is distinct from 'string' or length(btrim(p_payload->>'rights_note')) not between 20 and 2000
      or jsonb_typeof(p_payload->'rights_reference') is distinct from 'string' or length(btrim(p_payload->>'rights_reference')) not between 5 and 500 then raise exception 'workspace_invalid'; end if;
    select encode(digest(d.snapshot_digest||string_agg(id::text||coalesce(label,'')||excluded::text,'|' order by id),'sha256'),'hex') into labels_digest from ai_dataset_items where dataset_id=d.id;
    update ai_dataset_snapshots set status='ready',rights_note=btrim(p_payload->>'rights_note'),rights_reference=btrim(p_payload->>'rights_reference'),
      reviewed_by=actor.id,reviewed_at=clock_timestamp(),snapshot_digest=labels_digest where id=d.id;
  else
    if d.status<>'ready' or (select count(*) from jsonb_object_keys(p_payload))<>1 or length(btrim(coalesce(p_payload->>'reason',''))) not between 10 and 1000 then raise exception 'workspace_invalid'; end if;
    update ai_dataset_snapshots set status='revoked' where id=d.id;
  end if;
  update ai_dataset_snapshots set updated_at=greatest(clock_timestamp(),d.updated_at+interval '1 microsecond') where id=d.id;
  q:=ai_dataset_quality(d.id);
  update ai_datasets set row_count=(q->>'total')::integer,quality_report=q||jsonb_build_object('status',(select status from ai_dataset_snapshots where id=d.id)) where id=d.id;
  insert into audit_logs(actor_id,action,entity_table,entity_id,after_data,reason) values(actor.id,'ai_dataset_'||p_action,'ai_datasets',d.id,jsonb_build_object('request_id',p_request),case when p_action='revoke' then p_payload->>'reason' end);
  result:=ai_dataset_detail(d.id);
  insert into ai_dataset_commands values(p_request,d.id,actor.id,input,result,now());
  return result;
end $$;

create or replace function public.ai_dataset_export(p_dataset uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles; d ai_dataset_snapshots;
begin
  actor:=koc_import_actor();
  select * into d from ai_dataset_snapshots where id=p_dataset and created_by=actor.id;
  if not found then raise exception 'workspace_record'; end if;
  if d.status<>'ready' then raise exception 'ai_dataset_not_ready'; end if;
  return jsonb_build_object('name',d.name,'version',d.version,'task',d.task,'snapshot_digest',d.snapshot_digest,
    'items',coalesce((select jsonb_agg(jsonb_build_object('id',id,'text',caption,'label',label,'split',split,'koc_id',koc_id,'source',source) order by koc_id,post_key,id)
      from ai_dataset_items where dataset_id=d.id and not excluded),'[]'));
end $$;

revoke all on function public.ai_dataset_audit(integer,text,integer),public.ai_dataset_detail(uuid,integer),public.ai_dataset_list(),
  public.ai_dataset_create(uuid,jsonb),public.ai_dataset_command(uuid,uuid,timestamptz,text,jsonb),public.ai_dataset_export(uuid) from public,anon,authenticated,service_role;
grant execute on function public.ai_dataset_audit(integer,text,integer),public.ai_dataset_detail(uuid,integer),public.ai_dataset_list(),
  public.ai_dataset_create(uuid,jsonb),public.ai_dataset_command(uuid,uuid,timestamptz,text,jsonb),public.ai_dataset_export(uuid) to authenticated;
commit;
