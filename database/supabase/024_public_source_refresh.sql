-- Permit later reviewed observations of a public-web profile and list it in
-- the same Admin catalog. Identity collisions and demo exclusions stay intact.
begin;
do $$
declare definition text;
begin
  definition:=pg_get_functiondef('public.koc_import_prepare(uuid,jsonb)'::regprocedure);
  definition:=replace(definition,
    'k.metadata->>''ingestion_provider'' is distinct from ''apify/clockworks-tiktok''',
    'coalesce(k.metadata->>''ingestion_provider'','''') not in (''apify/clockworks-tiktok'',''tiktok/public-web'')');
  execute definition;
  definition:=pg_get_functiondef('public.koc_import_catalog(jsonb)'::regprocedure);
  definition:=replace(definition,'k.metadata->>''ingestion_provider''=''apify/clockworks-tiktok''',
    'k.metadata->>''ingestion_provider'' in (''apify/clockworks-tiktok'',''tiktok/public-web'')');
  execute definition;
end $$;
notify pgrst,'reload schema';
commit;
