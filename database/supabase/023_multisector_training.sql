-- Source-linked multi-industry datasets. Existing snapshots/splits stay immutable.
-- Public archive imports may cover one year, matching the dataset audit window.
begin;
do $$
declare definition text;
begin
  if to_regprocedure('public.validate_koc_import_public_year(jsonb)') is null then
    definition:=pg_get_functiondef('public.validate_koc_import_apify_v1(jsonb)'::regprocedure);
    definition:=replace(definition,'validate_koc_import_apify_v1','validate_koc_import_public_year');
    definition:=replace(definition,'interval ''90 days''','interval ''365 days''');
    execute definition;
  end if;
end $$;
revoke all on function public.validate_koc_import_public_year(jsonb) from public,anon,authenticated,service_role;
create or replace function public.validate_koc_import(p_data jsonb)
returns void language plpgsql set search_path=public,pg_temp as $$
begin
  if p_data->>'provider'='tiktok/public-web' then
    if jsonb_typeof(p_data->'source_url') is distinct from 'string'
      or coalesce(p_data->>'source_url','')!~'^https://www[.]tiktok[.]com(/@[A-Za-z0-9._]+(/(video|photo)/[0-9]{5,40})?)?/?$' then
      raise exception 'workspace_invalid';
    end if;
    perform validate_koc_import_public_year(p_data||jsonb_build_object('provider','apify/clockworks-tiktok','source_url',''));
  else
    perform validate_koc_import_apify_v1(p_data);
  end if;
end $$;
revoke all on function public.validate_koc_import(jsonb) from public,anon,authenticated,service_role;

do $$ begin
  if to_regprocedure('public.ai_dataset_quality_legacy(uuid)') is null then
    alter function public.ai_dataset_quality(uuid) rename to ai_dataset_quality_legacy;
  end if;
end $$;
revoke all on function public.ai_dataset_quality_legacy(uuid) from public,anon,authenticated,service_role;
create or replace function public.ai_dataset_quality(p_dataset uuid)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare base jsonb; good boolean; counts jsonb;
begin
  base:=ai_dataset_quality_legacy(p_dataset);
  if (select input->>'split_method' from ai_dataset_snapshots where id=p_dataset) is distinct from 'koc_stratified_v2' then return base; end if;
  with labels as (select jsonb_array_elements_text(input->'labels') label from ai_dataset_snapshots where id=p_dataset),
  stats as (select l.label,count(i.id) filter(where split='train') train,
    count(i.id) filter(where split='validation') validation,count(i.id) filter(where split='test') test
    from labels l left join ai_dataset_items i on i.dataset_id=p_dataset and not i.excluded and i.label=l.label group by l.label)
  select bool_and(train>=5 and validation>=1 and test>=1),jsonb_agg(to_jsonb(stats) order by label) into good,counts from stats;
  return base||jsonb_build_object('split_method','koc_stratified_v2','per_label_splits',counts,
    'can_approve',coalesce((base->>'can_approve')::boolean and good,false));
end $$;
revoke all on function public.ai_dataset_quality(uuid) from public,anon,authenticated,service_role;

create or replace function public.ai_dataset_create_reviewed(p_request uuid,p_input jsonb)
returns jsonb language plpgsql security definer set search_path=public,extensions,pg_temp as $$
declare actor profiles; prior ai_dataset_snapshots; dataset uuid; n integer; sources jsonb; fingerprint text;
begin
  actor:=koc_import_actor();
  if p_request is null or jsonb_typeof(p_input) is distinct from 'object' or length(p_input::text)>3000000
    or (select count(*) from jsonb_object_keys(p_input))<>6
    or exists(select 1 from jsonb_object_keys(p_input) k where k not in ('name','version','days','labels','items','annotation_note'))
    or jsonb_typeof(p_input->'name') is distinct from 'string' or length(btrim(p_input->>'name')) not between 2 and 100
    or coalesce(p_input->>'version','')!~'^v[1-9][0-9]{0,5}$' or p_input->>'days' not in ('90','180','365')
    or jsonb_typeof(p_input->'annotation_note') is distinct from 'string' or length(btrim(p_input->>'annotation_note')) not between 20 and 2000
    or jsonb_typeof(p_input->'labels') is distinct from 'array' or jsonb_array_length(p_input->'labels') not between 2 and 30
    or jsonb_typeof(p_input->'items') is distinct from 'array' or jsonb_array_length(p_input->'items') not between 1 and 10000 then raise exception 'workspace_invalid'; end if;
  if exists(select 1 from jsonb_array_elements(p_input->'labels') v where jsonb_typeof(v) is distinct from 'string' or length(btrim(v#>>'{}')) not between 2 and 100)
    or (select count(distinct lower(normalize(btrim(v),NFC))) from jsonb_array_elements_text(p_input->'labels') v)<>jsonb_array_length(p_input->'labels') then raise exception 'workspace_invalid'; end if;
  if exists(select 1 from jsonb_array_elements(p_input->'items') i where jsonb_typeof(i) is distinct from 'object'
    or (select count(*) from jsonb_object_keys(i))<>4
    or exists(select 1 from jsonb_object_keys(i) k where k not in ('koc_id','post_key','label','split'))
    or jsonb_typeof(i->'koc_id') is distinct from 'string' or jsonb_typeof(i->'label') is distinct from 'string'
    or jsonb_typeof(i->'split') is distinct from 'string' or coalesce(i->>'post_key','')!~'^[0-9]{5,40}$'
    or not(p_input->'labels' ? (i->>'label')) or coalesce(i->>'split','') not in ('train','validation','test')) then raise exception 'workspace_invalid'; end if;
  if (select count(distinct i->>'koc_id') from jsonb_array_elements(p_input->'items') i)>200
    or (select count(distinct (i->>'koc_id',i->>'post_key')) from jsonb_array_elements(p_input->'items') i)<>jsonb_array_length(p_input->'items')
    or exists(select 1 from jsonb_array_elements(p_input->'items') i group by i->>'koc_id' having count(distinct i->>'split')>1) then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_request::text,19));
  select * into prior from ai_dataset_snapshots where request_id=p_request;
  if found then
    if prior.created_by<>actor.id or prior.input->'reviewed_request' is distinct from p_input then raise exception 'workspace_duplicate'; end if;
    return ai_dataset_detail(prior.id);
  end if;
  -- Captions, timestamps, URLs and source identifiers come from stored source
  -- rows only. The caller cannot upload arbitrary text as a verified sample.
  select coalesce(jsonb_agg(to_jsonb(s)||jsonb_build_object('label',i->>'label','split',i->>'split')),'[]') into sources
    from jsonb_array_elements(p_input->'items') i join ai_dataset_sources((p_input->>'days')::integer) s
    on s.koc_id=(i->>'koc_id')::uuid and s.post_key=i->>'post_key' and s.issue is null;
  n:=jsonb_array_length(sources);
  if n<>jsonb_array_length(p_input->'items') or (select count(distinct v->>'text_digest') from jsonb_array_elements(sources) v)<>n then raise exception 'ai_dataset_size'; end if;
  dataset:=gen_random_uuid();
  insert into ai_datasets(id,name,version,row_count,created_by,quality_report)
    values(dataset,btrim(p_input->>'name'),p_input->>'version',n,actor.id,jsonb_build_object('status','draft','task','content_category'));
  insert into ai_dataset_snapshots(id,created_by,request_id,name,version,input,snapshot_digest)
    values(dataset,actor.id,p_request,btrim(p_input->>'name'),p_input->>'version',p_input||jsonb_build_object('split_method','koc_stratified_v2','reviewed_request',p_input),'pending');
  insert into ai_dataset_items(dataset_id,koc_id,post_key,caption,text_digest,source,suggested_label,label,split)
    select dataset,(v->>'koc_id')::uuid,v->>'post_key',v->>'caption',v->>'text_digest',v->'source',v->>'suggested_label',v->>'label',v->>'split' from jsonb_array_elements(sources) v;
  select encode(digest(string_agg(text_digest||source::text||split,'|' order by koc_id,post_key,id),'sha256'),'hex') into fingerprint from ai_dataset_items where dataset_id=dataset;
  update ai_dataset_snapshots set snapshot_digest=fingerprint where id=dataset;
  update ai_datasets set source_uri='database://ai_dataset_snapshots/'||dataset,quality_report=ai_dataset_quality(dataset) where id=dataset;
  insert into audit_logs(actor_id,action,entity_table,entity_id,after_data)
    values(actor.id,'ai_dataset_created','ai_datasets',dataset,jsonb_build_object('rows',n,'snapshot_digest',fingerprint,'split_method','koc_stratified_v2','annotation_note',p_input->>'annotation_note'));
  return ai_dataset_detail(dataset);
end $$;
revoke all on function public.ai_dataset_create_reviewed(uuid,jsonb) from public,anon,authenticated,service_role;
grant execute on function public.ai_dataset_create_reviewed(uuid,jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
