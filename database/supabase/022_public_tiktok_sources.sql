-- Free public TikTok metadata follows the existing reviewed import workflow.
-- Run after 021. No scraping, seed, paid request or training approval occurs here.
begin;
do $$ begin
  if to_regprocedure('public.validate_koc_import_apify_v1(jsonb)') is null then
    alter function public.validate_koc_import(jsonb) rename to validate_koc_import_apify_v1;
  end if;
end $$;
revoke all on function public.validate_koc_import_apify_v1(jsonb) from public,anon,authenticated,service_role;

create or replace function public.validate_koc_import(p_data jsonb)
returns void language plpgsql set search_path=public,pg_temp as $$
begin
  if p_data->>'provider'='tiktok/public-web' then
    if jsonb_typeof(p_data->'source_url') is distinct from 'string'
      or coalesce(p_data->>'source_url','')!~'^https://www[.]tiktok[.]com(/@[A-Za-z0-9._]+(/(video|photo)/[0-9]{5,40})?)?/?$' then
      raise exception 'workspace_invalid';
    end if;
    -- Reuse all identity, counter, source-link, time-window and size checks.
    -- Only the private validation copy uses the legacy provider marker. The
    -- original public-web provider and source URL are persisted unchanged.
    perform validate_koc_import_apify_v1(p_data||jsonb_build_object('provider','apify/clockworks-tiktok','source_url',''));
  else
    perform validate_koc_import_apify_v1(p_data);
  end if;
end $$;
revoke all on function public.validate_koc_import(jsonb) from public,anon,authenticated,service_role;

-- Keep the existing collision, stale-write, idempotency and exclusion logic;
-- replace only fixed provider/provenance literals in the reviewed commit RPC.
do $$
declare definition text;
begin
  definition:=pg_get_functiondef('public.koc_import_decide(uuid,uuid,timestamptz,text,boolean)'::regprocedure);
  if position('TikTok public web' in definition)=0 then
    definition:=replace(definition,'''apify/clockworks-tiktok''','(b.payload->>''provider'')');
    definition:=replace(definition,'''Apify / Clockworks''',
      '(case when b.payload->>''provider''=''tiktok/public-web'' then ''TikTok public web'' else ''Apify / Clockworks'' end)');
    definition:=replace(definition,'''Apify / Clockworks; declared observation time''',
      '(case when b.payload->>''provider''=''tiktok/public-web'' then ''TikTok public web; observed at retrieval'' else ''Apify / Clockworks; declared observation time'' end)');
    definition:=replace(definition,'metadata=metadata||jsonb_build_object(''bio'',',
      'metadata=metadata||jsonb_build_object(''ingestion_provider'',b.payload->>''provider'',''source'',case when b.payload->>''provider''=''tiktok/public-web'' then ''TikTok public web'' else ''Apify / Clockworks'' end,''bio'',');
    execute definition;
  end if;
end $$;
do $$
declare definition text;
begin
  definition:=pg_get_functiondef('public.koc_import_detail(uuid)'::regprocedure);
  if position('''provider'',b.payload->''provider''' in definition)=0 then
    definition:=replace(definition,'''file_name'',b.payload->''file_name''','''provider'',b.payload->''provider'',''file_name'',b.payload->''file_name''');
    execute definition;
  end if;
end $$;
notify pgrst,'reload schema';
commit;
