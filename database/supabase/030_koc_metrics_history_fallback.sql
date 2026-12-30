-- Prefer a reliable 90-day sample; when fewer than 10 ER-valid posts exist,
-- use the latest sourced history instead of returning an empty metric panel.
-- This does not create observations or infer missing counters.
begin;

create or replace function public.koc_directory_source_profiles()
returns setof public.koc_profiles language sql stable security definer
set search_path=public,pg_temp as $$
  with latest as materialized (
    select distinct on(o.koc_id,o.post_key) o.*
    from public.koc_post_observations o
    join public.koc_profiles k on k.id=o.koc_id
    where not o.is_demo
      and k.metadata->>'is_demo' is distinct from 'true'
      and o.published_at<=o.observed_at
      and o.observed_at<=now()
      and nullif(trim(o.source),'') is not null
    order by o.koc_id,o.post_key,o.observed_at desc,o.id desc
  ), ranked as materialized (
    select l.*,
      count(*) filter(where l.published_at>=now()-interval '90 days') over(partition by l.koc_id) as observed_posts_90d,
      count(*) over(partition by l.koc_id) as observed_posts_history,
      count(*) filter(where l.published_at>=now()-interval '90 days'
        and l.views>0 and l.likes is not null and l.comments is not null and l.shares is not null) over(partition by l.koc_id) as er_posts_90d,
      row_number() over(partition by l.koc_id order by l.published_at desc,l.post_key desc) as history_rank
    from latest l
  ), sampled as materialized (
    select * from ranked
    where history_rank<=20
      and ((er_posts_90d>=10 and published_at>=now()-interval '90 days') or er_posts_90d<10)
  ), measured as (
    select koc_id,
      bool_or(er_posts_90d<10) as history_fallback,
      max(observed_posts_90d) as observed_posts_90d,
      max(observed_posts_history) as observed_posts_history,
      max(observed_at) as latest_observed_at,
      min(published_at) as sample_from,
      max(published_at) as sample_to,
      count(*) as sample_count,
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
      'method','median_public_er_lcs_20_posts_90d_or_history_v2',
      'window_days',case when coalesce(m.history_fallback,true) then null else 90 end,
      'history_fallback',coalesce(m.history_fallback,true),
      'as_of',now(),'latest_observed_at',m.latest_observed_at,
      'sample_from',m.sample_from,'sample_to',m.sample_to,
      'sample_count',coalesce(m.sample_count,0),
      'observed_posts_90d',coalesce(m.observed_posts_90d,0),
      'observed_posts_history',coalesce(m.observed_posts_history,0),
      'er_sample_count',coalesce(m.er_sample_count,0),
      'er_percent',m.er_percent,'er_out_of_range',coalesce(m.er_percent>999.999,false),
      'er_with_saves_percent',m.er_with_saves_percent,
      'er_with_saves_sample_count',coalesce(m.er_with_saves_sample_count,0),
      'views',m.views,'likes',m.likes,'comments',m.comments,'shares',m.shares,'saves',m.saves,
      'views_known_posts',coalesce(m.views_known_posts,0),'likes_known_posts',coalesce(m.likes_known_posts,0),
      'comments_known_posts',coalesce(m.comments_known_posts,0),'shares_known_posts',coalesce(m.shares_known_posts,0),
      'saves_known_posts',coalesce(m.saves_known_posts,0),
      'source_post_keys',coalesce(m.source_post_keys,'[]'::jsonb),
      'is_campaign_forecast',false))))).*
  from public.koc_profiles k left join measured m on m.koc_id=k.id;
$$;

create or replace function public.koc_metric_inputs(p_koc uuid,p_campaign uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; k koc_profiles; c campaigns; industry text; band text; result jsonb;
begin
  p:=workspace_actor();
  if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  select * into k from public.koc_profiles where id=p_koc;
  if not found then raise exception 'workspace_record'; end if;
  if p_campaign is not null then
    select * into c from public.campaigns where id=p_campaign and company_id=p.company_id;
    if not found then raise exception 'workspace_record'; end if;
  end if;
  industry:=coalesce(nullif(trim(c.metadata->'planning'->>'industry'),''),
    (select nullif(trim(b.industry),'') from public.brands b where b.id=c.brand_id and b.company_id=p.company_id),k.categories[1]);
  band:=case when k.follower_count<=0 then null when k.follower_count<10000 then 'under_10k'
    when k.follower_count<100000 then '10k_100k' when k.follower_count<500000 then '100k_500k' else '500k_plus' end;
  with peers as materialized (
    select v.id,v.follower_count from public.koc_profiles v where v.id=k.id or (
      industry=any(k.categories) and industry=any(v.categories) and v.platform=k.platform
      and v.metadata->>'is_demo' is distinct from 'true' and v.follower_count>0
      and case when v.follower_count<10000 then 'under_10k' when v.follower_count<100000 then '10k_100k'
        when v.follower_count<500000 then '100k_500k' else '500k_plus' end=band)
  ), latest as materialized (
    select distinct on(o.koc_id,o.post_key) o.* from public.koc_post_observations o
      join peers v on v.id=o.koc_id join public.koc_profiles kp on kp.id=o.koc_id
    where o.observed_at<=now() and o.published_at<=o.observed_at and not o.is_demo
      and kp.metadata->>'is_demo' is distinct from 'true' and nullif(trim(o.source),'') is not null
    order by o.koc_id,o.post_key,o.observed_at desc,o.id desc
  ), target_quality as (
    select count(*) filter(where published_at>=now()-interval '90 days' and views>0
      and likes is not null and comments is not null and shares is not null) as valid_er_posts
    from latest where koc_id=k.id
  ), window_choice as (
    select case when valid_er_posts>=10 then 90 else null::integer end as metric_window_days,
      valid_er_posts from target_quality
  ), observations as materialized (
    select l.* from latest l cross join window_choice w
    where w.metric_window_days is null or l.published_at>=now()-make_interval(days=>w.metric_window_days)
  )
  select jsonb_build_object(
    -- Keep the existing RPC contract version: these fields are additive.
    'schema_version',1,'as_of',now(),'koc_id',k.id,
    'goal_type',c.goal_type,'budget_million',c.total_budget_million,
    'metric_window_days',(select metric_window_days from window_choice),
    'history_fallback',(select metric_window_days is null from window_choice),
    'recent_er_posts_90d',(select valid_er_posts from window_choice),
    'fee_million',coalesce((select coalesce(ck.final_fee_million,ck.offered_fee_million,ck.quoted_fee_million)
      from public.campaign_kocs ck where ck.campaign_id=c.id and ck.koc_id=k.id and ck.company_id=p.company_id),k.avg_fee_million),
    'cohort',jsonb_build_object('industry',industry,'tier',band,'platform',k.platform,
      'eligible',band is not null and industry=any(k.categories) and k.metadata->>'is_demo' is distinct from 'true'),
    'members',(select jsonb_agg(jsonb_build_object(
      'id',v.id,'follower_count',v.follower_count,
      'post_count_metric_window',(select count(*) from observations o where o.koc_id=v.id),
      'post_count_90d',(select count(*) from latest o where o.koc_id=v.id and o.published_at>=now()-interval '90 days'),
      'posts',coalesce((select jsonb_agg(to_jsonb(o)-'id'-'koc_id'-'created_at' order by o.published_at desc,o.post_key)
        from (select * from observations o where o.koc_id=v.id order by o.published_at desc,o.post_key limit 20) o),'[]'::jsonb)) order by v.id) from peers v)
  ) into result;
  return result;
end $$;

revoke all on function public.koc_metric_inputs(uuid,uuid) from public,anon;
grant execute on function public.koc_metric_inputs(uuid,uuid) to authenticated;
notify pgrst,'reload schema';
commit;
