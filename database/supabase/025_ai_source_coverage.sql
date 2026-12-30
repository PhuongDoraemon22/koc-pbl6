-- Larger reviewed training corpora and category filtering before source limits.
-- No changes to approved snapshots, business permissions or active models.
begin;
do $$
declare definition text;
begin
  definition:=pg_get_functiondef('public.ai_dataset_create_reviewed(uuid,jsonb)'::regprocedure);
  definition:=replace(definition,')>200',')>500');
  execute definition;
end $$;

create or replace function public.ai_koc_corpus_filtered(p_campaign uuid default null,p_category text default '',p_platform text default '',p_limit integer default 100)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare actor profiles; ids uuid[]; total integer; result jsonb;
begin
  actor:=workspace_actor();
  if actor.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  if p_limit not between 1 and 100 or p_category is null or length(p_category)>100
    or p_platform is null or p_platform not in ('','TikTok','YouTube','Facebook','Instagram') then raise exception 'workspace_invalid'; end if;
  select count(*) into total from koc_profiles k
    where k.metadata->>'is_demo' is distinct from 'true'
      and (p_category='' or exists(select 1 from unnest(k.categories) category where lower(normalize(category,NFC))=lower(normalize(p_category,NFC))))
      and (p_platform='' or lower(k.platform)=lower(p_platform))
      and not exists(select 1 from koc_preferences pref where pref.user_id=actor.id and pref.koc_id=k.id and pref.hidden);
  select coalesce(array_agg(id),'{}'::uuid[]) into ids from (
    select k.id from koc_profiles k where k.metadata->>'is_demo' is distinct from 'true'
      and (p_category='' or exists(select 1 from unnest(k.categories) category where lower(normalize(category,NFC))=lower(normalize(p_category,NFC))))
      and (p_platform='' or lower(k.platform)=lower(p_platform))
      and not exists(select 1 from koc_preferences pref where pref.user_id=actor.id and pref.koc_id=k.id and pref.hidden)
    order by k.id limit p_limit
  ) selected;
  -- The existing RPC owns campaign/tenant authorization and all source checks.
  result:=ai_koc_corpus(p_campaign,ids,p_limit);
  return result||jsonb_build_object('total_eligible',total,'filters',jsonb_build_object('category',p_category,'platform',p_platform),'filter_before_limit',true);
end $$;
revoke all on function public.ai_koc_corpus_filtered(uuid,text,text,integer) from public,anon,authenticated,service_role;
grant execute on function public.ai_koc_corpus_filtered(uuid,text,text,integer) to authenticated;
notify pgrst,'reload schema';
commit;
