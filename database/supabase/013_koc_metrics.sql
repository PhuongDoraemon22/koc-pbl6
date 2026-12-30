-- SRS 0.1 metric inputs only. Run after 012. No seed, training or approval changes.
begin;
create table if not exists public.koc_post_observations (
  id uuid primary key default gen_random_uuid(),
  koc_id uuid not null references public.koc_profiles(id) on delete cascade,
  post_key text not null check(length(trim(post_key)) between 1 and 500),
  published_at timestamptz not null,
  observed_at timestamptz not null,
  views bigint check(views>=0), likes bigint check(likes>=0),
  comments bigint check(comments>=0), shares bigint check(shares>=0), saves bigint check(saves>=0),
  followers_at_post bigint check(followers_at_post>=0),
  source text not null check(length(trim(source)) between 3 and 2000),
  source_url text check(source_url is null or source_url ~ '^https://'),
  schema_version integer not null default 1 check(schema_version=1),
  is_demo boolean not null default false,
  created_at timestamptz not null default now(),
  check(observed_at>=published_at),
  unique(koc_id,post_key,observed_at)
);
create index if not exists koc_observations_latest
  on public.koc_post_observations(koc_id,post_key,observed_at desc);
create index if not exists koc_observations_window
  on public.koc_post_observations(koc_id,published_at desc);
alter table public.koc_post_observations enable row level security;
-- Raw ingestion is a privileged, append-only operation, never a browser score override.
revoke all on public.koc_post_observations from public,anon,authenticated,service_role;
grant select,insert on public.koc_post_observations to service_role;

create or replace function public.koc_metric_inputs(p_koc uuid,p_campaign uuid default null)
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p profiles; k koc_profiles; c campaigns; industry text; band text; result jsonb;
begin
  p:=workspace_actor();
  if p.role='system_admin' then raise exception 'workspace_forbidden'; end if;
  select * into k from koc_profiles where id=p_koc;
  if not found then raise exception 'workspace_record'; end if;
  if p_campaign is not null then
    select * into c from campaigns where id=p_campaign and company_id=p.company_id;
    if not found then raise exception 'workspace_record'; end if;
  end if;
  industry:=coalesce(nullif(trim(c.metadata->'planning'->>'industry'),''),
    (select nullif(trim(b.industry),'') from brands b where b.id=c.brand_id and b.company_id=p.company_id),k.categories[1]);
  band:=case when k.follower_count<=0 then null when k.follower_count<10000 then 'under_10k'
    when k.follower_count<100000 then '10k_100k' when k.follower_count<500000 then '100k_500k' else '500k_plus' end;
  with peers as materialized (
    select v.id,v.follower_count from koc_profiles v where v.id=k.id or (
      industry=any(k.categories) and industry=any(v.categories) and v.platform=k.platform
      and v.metadata->>'is_demo' is distinct from 'true' and v.follower_count>0
      and case when v.follower_count<10000 then 'under_10k' when v.follower_count<100000 then '10k_100k'
        when v.follower_count<500000 then '100k_500k' else '500k_plus' end=band)
  ), observations as materialized (
    select distinct on(o.koc_id,o.post_key) o.* from koc_post_observations o join peers v on v.id=o.koc_id
      join koc_profiles kp on kp.id=o.koc_id
    where o.published_at>=now()-interval '90 days' and o.observed_at<=now() and not o.is_demo
      and kp.metadata->>'is_demo' is distinct from 'true'
    order by o.koc_id,o.post_key,o.observed_at desc,o.id desc
  )
  select jsonb_build_object('schema_version',1,'as_of',now(),'koc_id',k.id,
    'goal_type',c.goal_type,'budget_million',c.total_budget_million,
    'fee_million',coalesce((select coalesce(ck.final_fee_million,ck.offered_fee_million,ck.quoted_fee_million)
      from campaign_kocs ck where ck.campaign_id=c.id and ck.koc_id=k.id and ck.company_id=p.company_id),k.avg_fee_million),
    'cohort',jsonb_build_object('industry',industry,'tier',band,'platform',k.platform,
      'eligible',band is not null and industry=any(k.categories) and k.metadata->>'is_demo' is distinct from 'true'),
    'members',(select jsonb_agg(jsonb_build_object('id',v.id,'follower_count',v.follower_count,
      'post_count_90d',(select count(*) from observations o where o.koc_id=v.id),
      'posts',coalesce((select jsonb_agg(to_jsonb(o)-'id'-'koc_id'-'created_at' order by o.published_at desc,o.post_key)
        from (select * from observations o where o.koc_id=v.id order by o.published_at desc,o.post_key limit 20) o),'[]')) order by v.id) from peers v)) into result;
  -- Count the complete window for Act; transfer at most 20 observations per cohort member.
  return result;
end $$;
revoke all on function public.koc_metric_inputs(uuid,uuid) from public,anon;
grant execute on function public.koc_metric_inputs(uuid,uuid) to authenticated;
notify pgrst,'reload schema';
commit;
