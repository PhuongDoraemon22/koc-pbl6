-- Keep zero-post / zero-valid-ER accounts out of discovery and AI matching.
-- Existing campaign/profile records are retained; no KOC or metric is deleted.
begin;

do $$
declare
  definition text;
  needle text;
  replacement text;
begin
  -- The directory source function already derives engagement_rate from sourced
  -- post observations and sets it to NULL for missing or out-of-range samples.
  definition:=pg_get_functiondef('public.manual_koc_directory(jsonb)'::regprocedure);
  needle:='select * from facts k where';
  replacement:=needle||' k.engagement_rate is not null and';
  if position(replacement in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected manual KOC directory definition'; end if;
    definition:=replace(definition,needle,replacement);
    begin execute definition;
    exception when others then raise exception 'manual_koc_directory update failed: %',sqlerrm; end;
  end if;

  definition:=pg_get_functiondef('public.ai_koc_corpus(uuid,uuid[],integer)'::regprocedure);
  needle:='select k.* from public.koc_directory_source_profiles() k where k.metadata->>''is_demo'' is distinct from ''true''';
  replacement:=needle||' and k.engagement_rate is not null';
  if position(replacement in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Expected source-backed AI KOC directory'; end if;
    definition:=replace(definition,needle,replacement);
  end if;
  needle:='select count(*) from koc_profiles k where k.metadata->>''is_demo'' is distinct from ''true''';
  replacement:='select count(*) from public.koc_directory_source_profiles() k where k.metadata->>''is_demo'' is distinct from ''true'' and k.engagement_rate is not null';
  if position(replacement in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected AI KOC eligible-count definition'; end if;
    definition:=replace(definition,needle,replacement);
  end if;
  begin execute definition;
  exception when others then raise exception 'ai_koc_corpus update failed: %',sqlerrm; end;

  definition:=pg_get_functiondef('public.ai_koc_corpus_filtered(uuid,text,text,integer)'::regprocedure);
  if position('from koc_profiles k' in definition)>0 then
    definition:=replace(definition,'from koc_profiles k','from public.koc_directory_source_profiles() k');
  elsif position('from public.koc_directory_source_profiles() k' in definition)=0 then
    raise exception 'Unexpected filtered AI KOC corpus definition';
  end if;
  needle:='where k.metadata->>''is_demo'' is distinct from ''true''';
  replacement:=needle||' and k.engagement_rate is not null';
  if position(replacement in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected filtered AI KOC source condition'; end if;
    definition:=replace(definition,needle,replacement);
  end if;
  begin execute definition;
  exception when others then raise exception 'ai_koc_corpus_filtered update failed: %',sqlerrm; end;
end $$;

notify pgrst,'reload schema';
commit;
