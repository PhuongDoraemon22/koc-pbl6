-- Marketing personal Studio. Run after 008. Read-only; no KOC, AI or demo rows.
begin;
create or replace function public.marketing_home()
returns jsonb language plpgsql stable security definer set search_path=public,pg_temp as $$
declare p public.profiles; result jsonb; today date := (now() at time zone 'Asia/Ho_Chi_Minh')::date;
begin
  p:=public.workspace_actor();
  if p.role<>'marketing' then raise exception 'workspace_forbidden'; end if;
  -- Aggregate in PostgreSQL, before display limits, rather than over one REST page.
  with owned as materialized (
    select * from campaigns where company_id=p.company_id and owner_id=p.id
  ), active as (
    select * from owned where status not in ('completed','analyzed','closed','rejected')
  ), kocs as (
    select k.* from campaign_kocs k join active c on c.id=k.campaign_id where k.company_id=p.company_id and k.group_type='main'
  ), posts as (
    select i.*,coalesce((select h.status::text from content_compliance_checks h where h.content_item_id=i.id and h.company_id=p.company_id order by h.created_at desc,h.id desc limit 1),'pending') as compliance
    from content_items i join active c on c.id=i.campaign_id where i.company_id=p.company_id
  ), milestones as (
    select m.* from campaign_milestones m join active c on c.id=m.campaign_id where m.company_id=p.company_id
  ), measurements as (
    select distinct on (r.campaign_id) r.* from campaign_actual_results r join owned c on c.id=r.campaign_id
    where r.company_id=p.company_id and nullif(trim(r.source),'') is not null
      and r.measured_from is not null and r.measured_to>=r.measured_from and r.measured_to<=today
    order by r.campaign_id,r.measured_to desc,r.created_at desc,r.id desc
  ), quests as (
    select 'contracts' as key,'Ký đủ hợp đồng KOC' as title,'collaboration/contracts' as route,
      count(*) filter(where contract_status='signed') as done,count(*) as total from kocs
    union all select 'compliance','Duyệt tuân thủ bài đăng','content/compliance',count(*) filter(where compliance in ('passed','overridden')),count(*) from posts
    union all select 'fees','Chốt giá với KOC','collaboration/negotiation',count(*) filter(where negotiation_status='finalized'),count(*) from kocs
    union all select 'milestones','Hoàn thành các mốc triển khai','content/calendar',count(*) filter(where completed_at is not null),count(*) from milestones
    union all select 'results','Nhập số liệu có nguồn','results/overview',count(*) filter(where exists(select 1 from measurements r where r.campaign_id=c.id)),count(*) from owned c where status in ('running','completed','analyzed','closed')
  ), queue as (
    select 'condition:'||a.id as id,'condition' as kind,a.content as title,c.id as campaign_id,c.name as campaign_name,a.due_date,'campaign/budget' as route,'Xử lý' as action
      from approval_conditions a join campaigns c on c.id=a.campaign_id and c.company_id=p.company_id
      where a.company_id=p.company_id and a.assigned_to=p.id and a.status in ('open','reopened') and c.status not in ('closed','rejected')
    union all select 'task:'||t.id,'task',t.title,c.id,c.name,t.due_date,'campaign/dashboard','Mở công việc'
      from campaign_tasks t join campaigns c on c.id=t.campaign_id and c.company_id=p.company_id
      where t.company_id=p.company_id and t.completed_at is null and (t.assigned_to=p.id or (t.assigned_to is null and c.owner_id=p.id)) and c.status not in ('closed','rejected')
    union all select 'risk:'||a.id,'risk',r.title,c.id,c.name,a.due_date,'collaboration/coordination','Báo cáo xử lý'
      from risk_assignments a join brand_safety_flags r on r.id=a.risk_id and r.company_id=p.company_id join campaigns c on c.id=r.campaign_id and c.company_id=p.company_id
      where a.company_id=p.company_id and a.assigned_to=p.id and a.status in ('open','reopened') and r.status not in ('closed','overridden') and c.status not in ('closed','rejected')
    union all select 'budget:'||b.id,'budget',b.amount_million||' triệu: '||case b.status when 'approved' then 'đã được duyệt' else 'bị từ chối' end,c.id,c.name,null::date,'campaign/budget','Xem phản hồi'
      from budget_requests b join campaigns c on c.id=b.campaign_id and c.company_id=p.company_id where b.company_id=p.company_id and b.requested_by=p.id and b.status in ('approved','rejected') and not b.seen_by_requester
    union all select 'packet:'||a.id,'approval',case when a.status='waiting_high_approval' then 'Đang chờ phê duyệt cấp cao' else 'Hồ sơ đang chờ Quản lý duyệt' end,c.id,c.name,(s.due_at at time zone 'Asia/Ho_Chi_Minh')::date,'campaign/packets','Theo dõi hồ sơ'
      from approval_packets a join active c on c.id=a.campaign_id left join sla_records s on s.packet_id=a.id and s.company_id=p.company_id
      where a.company_id=p.company_id and a.submitted_by=p.id and a.status in ('waiting','waiting_high_approval')
    union all select 'content:'||i.id,'content',i.title,c.id,c.name,i.publish_date,'content/posts','Mở bài đăng'
      from posts i join active c on c.id=i.campaign_id where i.status in ('not_assigned','assigned','needs_revision')
  ), agenda as (
    select 'milestone:'||m.id as id,'milestone' as kind,m.title,c.id as campaign_id,c.name as campaign_name,m.due_date,'content/calendar' as route
      from milestones m join active c on c.id=m.campaign_id where m.completed_at is null and m.due_date between today and today+14
    union all select 'content:'||i.id,'content',i.title,c.id,c.name,i.publish_date,'content/calendar' from posts i join active c on c.id=i.campaign_id where i.status<>'published' and i.publish_date between today and today+14
    union all select id,kind,title,campaign_id,campaign_name,due_date,route from queue where kind in ('condition','task','risk') and due_date between today and today+14
  )
  select jsonb_build_object(
    'today',today,
    'alert_campaign_ids',(select coalesce(jsonb_agg(id),'[]') from (select id from active union select campaign_id from queue) x),
    'counts',jsonb_build_object('campaigns',(select count(*) from owned),'running',(select count(*) from owned where status='running'),'waiting',(select count(*) from owned where status in ('waiting_approval','waiting_high_approval')),'completed',(select count(*) from owned where status in ('completed','analyzed','closed'))),
    'quests',(select jsonb_agg(to_jsonb(q)||jsonb_build_object('campaign_id',case q.key
      when 'contracts' then (select campaign_id from kocs where contract_status<>'signed' order by campaign_id,id limit 1)
      when 'fees' then (select campaign_id from kocs where negotiation_status<>'finalized' order by campaign_id,id limit 1)
      when 'compliance' then (select campaign_id from posts where compliance not in ('passed','overridden') order by publish_date nulls last,id limit 1)
      when 'milestones' then (select campaign_id from milestones where completed_at is null order by due_date nulls last,id limit 1)
      when 'results' then (select id from owned c where status in ('running','completed','analyzed','closed') and not exists(select 1 from measurements r where r.campaign_id=c.id) order by updated_at desc,id limit 1)
      end) order by q.key) from quests q),
    'xp',20*(select count(*) from owned)+30*(select count(*) from owned where status='closed')
      +15*(select count(*) from campaign_kocs k join owned c on c.id=k.campaign_id where k.company_id=p.company_id and k.contract_status='signed')
      +10*(select count(*) from campaign_kocs k join owned c on c.id=k.campaign_id where k.company_id=p.company_id and k.negotiation_status='finalized')
      +10*(select count(*) from content_items i join owned c on c.id=i.campaign_id where i.company_id=p.company_id and (select h.status from content_compliance_checks h where h.content_item_id=i.id and h.company_id=p.company_id order by h.created_at desc,h.id desc limit 1) in ('passed','overridden'))
      +5*(select count(*) from campaign_milestones m join owned c on c.id=m.campaign_id where m.company_id=p.company_id and m.completed_at is not null),
    'queue_counts',jsonb_build_object('all',(select count(*) from queue),'overdue',(select count(*) from queue where due_date<today),'soon',(select count(*) from queue where due_date between today and today+7)),
    'queue',coalesce((select jsonb_agg(x order by x.due_date nulls last,x.id) from queue x),'[]'),
    'agenda_total',(select count(*) from agenda),
    'agenda',coalesce((select jsonb_agg(x order by x.due_date,x.id) from (select * from agenda order by due_date,id limit 8) x),'[]'),
    'recent_campaigns',coalesce((select jsonb_agg(to_jsonb(x) order by x.updated_at desc,x.id) from (select * from active order by updated_at desc,id limit 3) x),'[]'),
    'activity',coalesce((select jsonb_agg(x order by x.created_at desc,x.id) from (select id,action,entity_table,created_at from audit_logs where company_id=p.company_id and actor_id=p.id order by created_at desc,id limit 6) x),'[]'),
    'unread_count',(select count(*) from notifications n where n.company_id=p.company_id and (n.user_id=p.id or (n.user_id is null and (n.role=p.role or n.role is null))) and n.read_at is null and not exists(select 1 from notification_receipts r where r.user_id=p.id and r.notification_id=n.id and r.kind='notification'))
      +(select count(*) from system_announcements a where a.active_from<=now() and (a.active_until is null or a.active_until>now()) and not exists(select 1 from notification_receipts r where r.user_id=p.id and r.notification_id=a.id and r.kind='announcement')),
    'metrics',jsonb_build_object('measured_campaigns',(select count(*) from measurements),
      'views',(select sum(views) from measurements),'engagements',(select sum(engagements) from measurements),
      'er',(select round(sum(engagements)*100.0/nullif(sum(views),0),2) from measurements),
      'roas',(select round(sum(revenue_million)/nullif(sum(cost_million),0),2) from measurements where revenue_million is not null and cost_million is not null),
      'cpm',(select round(sum(cost_million)*1000000000.0/nullif(sum(views),0),0) from measurements where cost_million is not null),
      'roas_campaigns',(select count(*) from measurements where revenue_million is not null and cost_million is not null),
      'cpm_campaigns',(select count(*) from measurements where cost_million is not null)),
    'chart',coalesce((select jsonb_agg(x order by x.views desc,x.campaign_id) from (select r.campaign_id,c.name,r.views,r.measured_from,r.measured_to from measurements r join owned c on c.id=r.campaign_id order by r.views desc,r.campaign_id limit 8) x),'[]')
  ) into result;
  return result;
end $$;
revoke all on function public.marketing_home() from public,anon;
grant execute on function public.marketing_home() to authenticated;
commit;
