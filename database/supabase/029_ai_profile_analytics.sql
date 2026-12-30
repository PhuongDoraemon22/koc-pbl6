-- Add source-linked public profile snapshots to the authorized KOC profile workspace.
-- These snapshots can support review-only anomaly flags; they remain excluded from training.
begin;

do $$
declare
  definition text;
  needle text := 'return result;';
  replacement text := $body$
  if result->'profile' is not null then
    result:=result||jsonb_build_object('profile_observations',coalesce((
      select jsonb_agg(jsonb_build_object(
        'observed_at',sample.observed_at,
        'follower_count',case
          when sample.profile_data->>'follower_count' ~ '^[0-9]{1,18}$'
          then (sample.profile_data->>'follower_count')::bigint
          else null
        end,
        'source_url',coalesce(nullif(sample.profile_data->>'profile_url',''),nullif(sample.profile_data->>'source_url','')),
        'provider',sample.provider,
        'excluded_from_training',sample.exclude_from_ai_training
      ) order by sample.observed_at)
      from (
        select distinct on (o.observed_at) o.observed_at,o.profile_data,o.provider,o.exclude_from_ai_training
        from public.koc_profile_observations o
        where o.koc_id=p_koc and o.observed_at<=now()
        order by o.observed_at desc,o.id desc
        limit 24
      ) sample
    ),'[]'::jsonb));
  end if;
  return result;
$body$;
begin
  definition:=pg_get_functiondef('public.koc_profile_workspace(uuid,uuid)'::regprocedure);
  if position('profile_observations' in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected koc_profile_workspace definition; inspect before applying'; end if;
    definition:=replace(definition,needle,replacement);
    execute definition;
  end if;
end $$;

notify pgrst,'reload schema';
commit;
