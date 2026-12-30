-- Reuse the authorized directory and its existing filters for the larger map pages.
begin;
do $migration$
declare
  fn text := pg_get_functiondef('public.manual_koc_directory(jsonb)'::regprocedure);
begin
  if position('map_size' in fn) = 0 then
    if position('ceil(count(*)/12.0)' in fn) = 0 or position('between (t.page-1)*12+1 and t.page*12' in fn) = 0
       or position('''page'',''mode''' in fn) = 0 or position('field text;' in fn) = 0 then
      raise exception 'Unexpected KOC directory definition';
    end if;
    fn := replace(fn, 'field text;', 'field text; map_size integer := coalesce((p_query->>''page_size'')::integer,12);');
    fn := replace(fn, 'p:=workspace_actor();', 'if map_size not in (12,100) then raise exception ''workspace_invalid''; end if; p:=workspace_actor();');
    fn := replace(fn, '''page'',''mode''', '''page'',''mode'',''page_size''');
    fn := replace(fn, 'ceil(count(*)/12.0)', 'ceil(count(*)::numeric/map_size)');
    fn := replace(fn, '''page_size'',12,', '''page_size'',map_size,');
    fn := replace(fn, 'between (t.page-1)*12+1 and t.page*12', 'between (t.page-1)*map_size+1 and t.page*map_size');
    execute fn;
  end if;
end $migration$;

-- If older imports contain a corrupted alias beside a real label, use the
-- readable label when choosing peers. Keep the stored source record intact.
do $migration$
declare
  fn text := pg_get_functiondef('public.koc_metric_inputs(uuid,uuid)'::regprocedure);
  prior text := 'k.categories[1]);';
  updated text := '(select label from unnest(k.categories) with ordinality as cat(label,ord)
                        where nullif(trim(label),'''') is not null and label !~ ''[?�]''
                        order by ord limit 1));';
begin
  if position(updated in fn) = 0 then
    if position(prior in fn) = 0 then raise exception 'Unexpected KOC comparison group definition'; end if;
    execute replace(fn, prior, updated);
  end if;
end $migration$;
notify pgrst,'reload schema';
commit;
