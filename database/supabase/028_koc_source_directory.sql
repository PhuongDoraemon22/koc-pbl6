-- Connect the directory and AI retrieval to measured public post counters.
-- No profile, quote, follower, outcome, training label or workflow is updated.
begin;

create or replace function public.koc_directory_source_profiles()
returns setof public.koc_profiles language sql stable security definer
set search_path=public,pg_temp as $$
  with latest as materialized (
    select distinct on(o.koc_id,o.post_key) o.*
    from public.koc_post_observations o join public.koc_profiles k on k.id=o.koc_id
    where not o.is_demo and k.metadata->>'is_demo' is distinct from 'true'
      and o.published_at>=now()-interval '90 days'
      and o.published_at<=o.observed_at and o.observed_at<=now()
      and nullif(trim(o.source),'') is not null
    order by o.koc_id,o.post_key,o.observed_at desc,o.id desc
  ), ranked as (
    select *,row_number() over(partition by koc_id order by published_at desc,post_key desc) as sample_rank,
      count(*) over(partition by koc_id) as observed_posts_90d
    from latest
  ), sampled as materialized (select * from ranked where sample_rank<=20), measured as (
    select koc_id,count(*) as sample_count,max(observed_posts_90d) as observed_posts_90d,
      max(observed_at) as latest_observed_at,
      percentile_cont(0.5) within group(order by 100.0*(likes::numeric+comments+shares)/nullif(views,0))
        filter(where views>0 and likes is not null and comments is not null and shares is not null) as er_percent,
      count(*) filter(where views>0 and likes is not null and comments is not null and shares is not null) as er_sample_count,
      percentile_cont(0.5) within group(order by 100.0*(likes::numeric+comments+shares+saves)/nullif(views,0))
        filter(where views>0 and likes is not null and comments is not null and shares is not null and saves is not null) as er_with_saves_percent,
      count(*) filter(where views>0 and likes is not null and comments is not null and shares is not null and saves is not null) as er_with_saves_sample_count,
      sum(views) as views,sum(likes) as likes,sum(comments) as comments,sum(shares) as shares,sum(saves) as saves,
      count(views) as views_known_posts,count(likes) as likes_known_posts,count(comments) as comments_known_posts,
      count(shares) as shares_known_posts,count(saves) as saves_known_posts,
      jsonb_agg(post_key order by published_at desc,post_key desc) as source_post_keys
    from sampled group by koc_id
  )
  select (jsonb_populate_record(null::public.koc_profiles,to_jsonb(k)||jsonb_build_object(
    'engagement_rate',case when m.er_percent between 0 and 999.999 then round(m.er_percent::numeric,3) end,
    'metadata',coalesce(k.metadata,'{}')||jsonb_build_object('source_metrics',jsonb_build_object(
      'method','median_public_er_lcs_20_posts_90d_v1','window_days',90,'sample_limit',20,
      'as_of',now(),'latest_observed_at',m.latest_observed_at,'sample_count',coalesce(m.sample_count,0),
      'observed_posts_90d',coalesce(m.observed_posts_90d,0),'er_sample_count',coalesce(m.er_sample_count,0),
      'er_percent',m.er_percent,'er_out_of_range',coalesce(m.er_percent>999.999,false),
      'er_with_saves_percent',m.er_with_saves_percent,'er_with_saves_sample_count',coalesce(m.er_with_saves_sample_count,0),
      'views',m.views,'likes',m.likes,'comments',m.comments,'shares',m.shares,'saves',m.saves,
      'views_known_posts',coalesce(m.views_known_posts,0),'likes_known_posts',coalesce(m.likes_known_posts,0),
      'comments_known_posts',coalesce(m.comments_known_posts,0),'shares_known_posts',coalesce(m.shares_known_posts,0),
      'saves_known_posts',coalesce(m.saves_known_posts,0),'source_post_keys',coalesce(m.source_post_keys,'[]'),
      'is_campaign_forecast',false))))).*
  from public.koc_profiles k left join measured m on m.koc_id=k.id;
$$;
-- Only existing authorized SECURITY DEFINER workspaces may use this helper.
revoke all on function public.koc_directory_source_profiles() from public,anon,authenticated,service_role;

do $$
declare definition text; needle text; target regprocedure;
begin
  definition:=pg_get_functiondef('public.manual_koc_directory(jsonb)'::regprocedure);
  needle:='from koc_profiles k left join koc_preferences pref';
  if position('from public.koc_directory_source_profiles() k left join koc_preferences pref' in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected directory definition; inspect before applying'; end if;
    execute replace(definition,needle,'from public.koc_directory_source_profiles() k left join koc_preferences pref');
  end if;

  target:=coalesce(to_regprocedure('public.koc_profile_workspace_pre015(uuid,uuid)'),to_regprocedure('public.koc_profile_workspace(uuid,uuid)'));
  definition:=pg_get_functiondef(target);
  needle:='select * into k from koc_profiles where id=p_koc;';
  if position('select * into k from public.koc_directory_source_profiles() where id=p_koc;' in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected profile workspace definition; inspect before applying'; end if;
    execute replace(definition,needle,'select * into k from public.koc_directory_source_profiles() where id=p_koc;');
  end if;

  definition:=pg_get_functiondef('public.ai_koc_corpus(uuid,uuid[],integer)'::regprocedure);
  needle:='select k.* from koc_profiles k where k.metadata';
  if position('select k.* from public.koc_directory_source_profiles() k where k.metadata' in definition)=0 then
    if position(needle in definition)=0 then raise exception 'Unexpected AI corpus definition; inspect before applying'; end if;
    definition:=replace(definition,needle,'select k.* from public.koc_directory_source_profiles() k where k.metadata');
    needle:='''follower_count'',s.follower_count,''fee_million'',';
    if position(needle in definition)=0 then raise exception 'Unexpected AI corpus profile fields; inspect before applying'; end if;
    definition:=replace(definition,needle,'''follower_count'',s.follower_count,''engagement_rate'',s.engagement_rate,''source_metrics'',s.metadata->''source_metrics'',''fee_million'',');
    execute definition;
  end if;
end $$;
notify pgrst,'reload schema';
commit;
