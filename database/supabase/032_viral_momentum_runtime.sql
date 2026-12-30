-- Register the source-backed early-view-growth ranker as a pilot runtime task.
-- Run after 031. It does not grant public access to raw post observations.
begin;

do $$
declare
  definition text;
  needle text;
  replacement text;
begin
  definition:=pg_get_functiondef('public.ai_runtime_register(jsonb,text)'::regprocedure);
  needle:='p_manifest->>''task'' not in (''content_category'',''sentiment'',''er_forecast'')';
  replacement:='p_manifest->>''task'' not in (''content_category'',''sentiment'',''er_forecast'',''viral_momentum'')';
  if position(replacement in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected ai_runtime_register task list'; end if;
    definition:=replace(definition,needle,replacement);
    execute definition;
  end if;

  definition:=pg_get_functiondef('public.ai_runtime_activate(uuid,boolean,boolean)'::regprocedure);
  needle:='if model.task=''er_forecast'' and model.manifest->>''beats_validation_baseline'' is distinct from ''true'' then raise exception ''workspace_invalid''; end if;';
  replacement:=needle||' if model.task=''viral_momentum'' and model.manifest->>''beats_validation_baseline'' is distinct from ''true'' then raise exception ''workspace_invalid''; end if;';
  if position(replacement in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected ai_runtime_activate validation guard'; end if;
    definition:=replace(definition,needle,replacement);
    execute definition;
  end if;
end $$;

notify pgrst,'reload schema';
commit;
