-- Prefill draft labels from existing KOC profiles; human confirmation stays required.
-- Run after 019. Existing versions and annotations are preserved.
begin;

create or replace function public.ai_dataset_quality(p_dataset uuid)
returns jsonb language sql stable security definer set search_path=public,pg_temp as $$
  with active as (select * from ai_dataset_items where dataset_id=p_dataset and not excluded),
  stats as (select count(*) total,count(*) filter(where label is not null) labeled,
    count(*) filter(where label is not null and annotated_by is not null and annotated_at is not null) reviewed,
    count(*) filter(where label is not null and annotated_at is null) prefilled,
    count(distinct koc_id) kocs,count(distinct label) classes,
    count(*) filter(where split='train') train,count(*) filter(where split='validation') validation,count(*) filter(where split='test') test,
    count(distinct label) filter(where split='train') train_classes from active)
  select to_jsonb(s)||jsonb_build_object('pending_review',total-reviewed,
    'excluded',(select count(*) from ai_dataset_items where dataset_id=p_dataset and excluded),
    'label_counts',coalesce((select jsonb_object_agg(label,n) from (select label,count(*) n from active where label is not null group by label) x),'{}'),
    'can_approve',total>0 and reviewed=total and kocs>=3 and classes>=2 and train_classes>=2 and train>0 and validation>0 and test>0,
    'split_method','koc_group_v1','pilot_only',true) from stats s
$$;
revoke all on function public.ai_dataset_quality(uuid) from public,anon,authenticated,service_role;

create or replace function public.ai_dataset_create(p_request uuid,p_input jsonb)
returns jsonb language plpgsql security definer set search_path=public,extensions,pg_temp as $$
declare actor profiles; d ai_dataset_snapshots; ids uuid[]; dataset uuid; n integer;
  fingerprint text; samples jsonb; labels jsonb; stored_input jsonb;
begin
  actor:=koc_import_actor();
  if p_request is null or jsonb_typeof(p_input) is distinct from 'object'
    or (select count(*) from jsonb_object_keys(p_input))<>5
    or exists(select 1 from jsonb_object_keys(p_input) k where k not in ('name','version','days','koc_ids','labels'))
    or jsonb_typeof(p_input->'name') is distinct from 'string' or length(btrim(p_input->>'name')) not between 2 and 100
    or coalesce(p_input->>'version','')!~'^v[1-9][0-9]{0,5}$' or p_input->>'days' not in ('90','180','365')
    or jsonb_typeof(p_input->'koc_ids') is distinct from 'array' or jsonb_array_length(p_input->'koc_ids') not between 1 and 50
    or jsonb_typeof(p_input->'labels') not in ('array','null') then raise exception 'workspace_invalid'; end if;
  labels:=p_input->'labels';
  if labels<>'null'::jsonb then
    if jsonb_array_length(labels) not between 1 and 20
      or exists(select 1 from jsonb_array_elements(labels) v where jsonb_typeof(v) is distinct from 'string' or length(btrim(v#>>'{}')) not between 2 and 100)
      or (select count(distinct lower(normalize(btrim(v),NFC))) from jsonb_array_elements_text(labels) v)<>jsonb_array_length(labels)
      then raise exception 'workspace_invalid'; end if;
  end if;
  select array_agg(value::uuid) into ids from jsonb_array_elements_text(p_input->'koc_ids');
  if cardinality(ids)<>(select count(distinct v) from unnest(ids) v) then raise exception 'workspace_invalid'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_request::text,19));
  select * into d from ai_dataset_snapshots where request_id=p_request;
  if found then
    stored_input:=case when d.input ? 'requested_labels' then (d.input-'requested_labels')||jsonb_build_object('labels',d.input->'requested_labels') else d.input end;
    if d.created_by<>actor.id or stored_input<>p_input then raise exception 'workspace_duplicate'; end if;
    return ai_dataset_detail(d.id);
  end if;
  if exists(select 1 from unnest(ids) i where not exists(select 1 from koc_profiles k where k.id=i and k.metadata->>'is_demo' is distinct from 'true')) then raise exception 'workspace_invalid'; end if;
  select coalesce(jsonb_agg(to_jsonb(s)),'[]') into samples from (
    select distinct on(text_digest) * from ai_dataset_sources((p_input->>'days')::integer)
    where koc_id=any(ids) and issue is null order by text_digest,observed_at desc,koc_id,post_key limit 1001
  ) s;
  n:=jsonb_array_length(samples);
  if n not between 1 and 1000 then raise exception 'ai_dataset_size'; end if;
  if labels='null'::jsonb then
    select coalesce(jsonb_agg(category order by category),'[]') into labels from (
      select min(normalize(btrim(category),NFC)) category from koc_profiles k cross join lateral unnest(k.categories) category
      where k.id in (select (v->>'koc_id')::uuid from jsonb_array_elements(samples) v)
        and length(btrim(category)) between 2 and 100
      group by lower(normalize(btrim(category),NFC))
    ) categories;
    if jsonb_array_length(labels) not between 1 and 20 then raise exception 'ai_dataset_labels'; end if;
    stored_input:=p_input||jsonb_build_object('labels',labels,'requested_labels',null);
  else
    stored_input:=p_input;
  end if;
  dataset:=gen_random_uuid();
  insert into ai_datasets(id,name,version,row_count,created_by,quality_report) values(dataset,btrim(p_input->>'name'),p_input->>'version',n,actor.id,jsonb_build_object('status','draft','task','content_category'));
  insert into ai_dataset_snapshots(id,created_by,request_id,name,version,input,snapshot_digest)
    values(dataset,actor.id,p_request,btrim(p_input->>'name'),p_input->>'version',stored_input,'pending');
  with unique_text as (select * from jsonb_to_recordset(samples) as s(koc_id uuid,post_key text,caption text,text_digest text,source jsonb,suggested_label text)),
  groups as (select koc_id,row_number() over(order by md5('ai-koc-split-v1:'||koc_id::text)) rn,count(*) over() total from unique_text group by koc_id),
  splits as (select *,case when total<3 then total else least(total-2,greatest(1,floor(total*0.7)::integer)) end train_n,
    greatest(1,floor(total*0.15)::integer) val_n from groups)
  insert into ai_dataset_items(dataset_id,koc_id,post_key,caption,text_digest,source,suggested_label,label,split)
    select dataset,s.koc_id,s.post_key,s.caption,s.text_digest,s.source,s.suggested_label,
      (select v from jsonb_array_elements_text(labels) v where lower(normalize(btrim(v),NFC))=lower(normalize(btrim(s.suggested_label),NFC)) limit 1),
      case when g.rn<=g.train_n then 'train' when g.rn<=g.train_n+g.val_n then 'validation' else 'test' end
    from unique_text s join splits g on g.koc_id=s.koc_id;
  select encode(digest(string_agg(text_digest||source::text||split,'|' order by koc_id,post_key,id),'sha256'),'hex') into fingerprint from ai_dataset_items where dataset_id=dataset;
  update ai_dataset_snapshots set snapshot_digest=fingerprint where id=dataset;
  update ai_datasets set source_uri='database://ai_dataset_snapshots/'||dataset,quality_report=ai_dataset_quality(dataset) where id=dataset;
  insert into audit_logs(actor_id,action,entity_table,entity_id,after_data) values(actor.id,'ai_dataset_created','ai_datasets',dataset,jsonb_build_object('rows',n,'snapshot_digest',fingerprint,'prefilled',(select count(*) from ai_dataset_items where dataset_id=dataset and label is not null)));
  return ai_dataset_detail(dataset);
end $$;
revoke all on function public.ai_dataset_create(uuid,jsonb) from public,anon,authenticated,service_role;
grant execute on function public.ai_dataset_create(uuid,jsonb) to authenticated;
commit;
