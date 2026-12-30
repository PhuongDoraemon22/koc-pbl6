-- BUSINESS DEMO ONLY. Run manually in Supabase SQL Editor after 001, 003, 004.
-- Prerequisite: the four accounts from create_demo_accounts.py --create.
-- No Auth users/passwords, KOC profiles, AI data or measured performance are created.
-- Existing rows are never updated/deleted. Demo records stay in the selected demo tenant.
begin;
set local timezone = 'Asia/Ho_Chi_Minh';

create temporary table if not exists pbl6_demo_seed_summary (
  singleton boolean primary key default true check (singleton),
  company_id uuid not null, summary jsonb not null
) on commit preserve rows;

create or replace function pg_temp.pbl6_demo_id(p_company uuid, p_key text)
returns uuid language sql immutable as $$
  select md5(p_company::text || ':pbl6_business_demo_v1:' || p_key)::uuid
$$;

do $seed$
declare
  -- Leave NULL when there is only one demo company. Never enter a real company ID.
  v_company uuid := null;
  -- OPTIONAL: up to three EXISTING REAL KOC IDs. Empty = no KOC-linked demo workflows.
  v_real_koc_ids uuid[] := '{}'::uuid[];
  v_seed constant text := 'pbl6_business_demo_v1';
  v_batch text; v_company_name text; v_count integer;
  v_marketing uuid; v_manager uuid; v_admin uuid; v_system uuid;
  v_marketing_email text; v_owner_email text;
  v_brand_ids uuid[]; v_campaign uuid; v_packet uuid; v_content uuid; v_risk uuid;
  v_link uuid; v_koc uuid; v_inserted uuid; v_row record; v_person record;
  v_i integer; v_j integer; v_index integer;
  v_start date; v_end date; v_created timestamptz; v_submitted timestamptz;
  v_packet_status public.approval_status; v_level public.approval_level;
  v_resolved timestamptz; v_decision public.decision_type;
  v_marker jsonb; v_counts jsonb;
begin
  if (select count(*) from information_schema.columns where table_schema = 'public'
      and table_name = 'invitations' and column_name in ('expires_at', 'delivery_status', 'last_sent_at')) <> 3 then
    raise exception 'Hay chay 004_member_invitations.sql truoc khi seed du lieu nghiep vu.';
  end if;
  if v_company is null then
    select count(*), (array_agg(id order by id))[1] into v_count, v_company
    from public.companies where metadata ->> 'is_demo' = 'true'
      and metadata ->> 'purpose' = 'ui_and_business_flow_testing_not_ai_training';
    if v_count <> 1 then
      raise exception 'Can dung 1 doanh nghiep demo. Hay chay create_demo_accounts --create truoc; neu co nhieu demo, dien v_company o dau file.';
    end if;
  end if;
  select name, metadata ->> 'demo_batch_id' into v_company_name, v_batch
  from public.companies where id = v_company and status = 'active'
    and metadata ->> 'is_demo' = 'true'
    and metadata ->> 'purpose' = 'ui_and_business_flow_testing_not_ai_training' for update;
  if not found or nullif(v_batch, '') is null then
    raise exception 'Tu choi seed: doanh nghiep khong phai demo dang hoat dong do script tao.';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(v_seed || v_company::text, 0));
  select count(*) into v_count from public.profiles where company_id = v_company and is_active
    and role in ('marketing', 'marketing_manager', 'business_admin')
    and metadata ->> 'is_demo' = 'true' and metadata ->> 'demo_batch_id' = v_batch;
  if v_count <> 3 then raise exception 'Can dung 3 profile demo nghiep vu ban dau trong doanh nghiep.'; end if;
  select id, email into v_marketing, v_marketing_email from public.profiles
    where company_id = v_company and role = 'marketing' and is_active
      and metadata ->> 'is_demo' = 'true' and metadata ->> 'demo_batch_id' = v_batch;
  select id into v_manager from public.profiles where company_id = v_company
    and role = 'marketing_manager' and is_active and metadata ->> 'is_demo' = 'true'
    and metadata ->> 'demo_batch_id' = v_batch;
  select id, email into v_admin, v_owner_email from public.profiles where company_id = v_company
    and role = 'business_admin' and is_active and metadata ->> 'is_demo' = 'true'
    and metadata ->> 'demo_batch_id' = v_batch;
  select count(*), (array_agg(id order by id))[1] into v_count, v_system from public.profiles
    where role = 'system_admin' and company_id is null and is_active
      and metadata ->> 'is_demo' = 'true' and metadata ->> 'demo_batch_id' = v_batch;
  if v_marketing is null or v_manager is null or v_admin is null or v_count <> 1 then
    raise exception 'Thieu tai khoan demo dung vai tro/batch. File nay khong tu tao hoac nang quyen user.';
  end if;
  if v_real_koc_ids is null or cardinality(v_real_koc_ids) > 3 or array_position(v_real_koc_ids, null) is not null then
    raise exception 'Chi nhap toi da 3 UUID KOC that, khong nhap NULL.';
  end if;
  select count(distinct id) into v_count from public.koc_profiles where id = any(v_real_koc_ids)
    and metadata ->> 'is_demo' is distinct from 'true';
  if v_count <> cardinality(v_real_koc_ids) then
    raise exception 'UUID KOC bi trung, khong ton tai hoac da duoc danh dau demo. Khong tao KOC thay the.';
  end if;
  v_marker := jsonb_build_object('is_demo', true, 'seed_tag', v_seed, 'demo_batch_id', v_batch,
    'exclude_from_ai_training', true, 'purpose', 'business_ui_testing');

  -- Three brands; planned business inputs only, not legal claims or AI output.
  v_brand_ids := array[pg_temp.pbl6_demo_id(v_company, 'brand:1'),
    pg_temp.pbl6_demo_id(v_company, 'brand:2'), pg_temp.pbl6_demo_id(v_company, 'brand:3')];
  for v_row in select * from (values
    (1, '[DEMO] Mộc Mỗi Ngày', 'Chăm sóc cá nhân', 'Chân thật, gần gũi', '#B5D8C5', '#FFE7A3'),
    (2, '[DEMO] Nhịp Sống', 'Phong cách sống', 'Năng động, tích cực', '#F4B6C8', '#B7D9F2'),
    (3, '[DEMO] Chạm Sáng Tạo', 'Sách và sáng tạo', 'Tò mò, nhiều ý tưởng', '#C9C3F2', '#FFC9A8')
  ) as b(n, name, industry, tone, primary_color, secondary_color) loop
    insert into public.brands(id, company_id, name, industry, tone, primary_color, secondary_color,
      avoid_keywords, brand_rules, created_by)
    values (v_brand_ids[v_row.n], v_company, v_row.name, v_row.industry, v_row.tone,
      v_row.primary_color, v_row.secondary_color, array['cam kết tuyệt đối', 'chữa khỏi', 'hiệu quả 100%'],
      v_marker || jsonb_build_object('required_disclosure', '#QuangCao',
        'review_rule', 'Chỉ mô tả trải nghiệm và thông tin đã được kiểm chứng.'), v_admin)
    on conflict (id) do nothing;
  end loop;
  insert into public.rule_configs(company_id) values (v_company) on conflict (company_id) do nothing;

  -- All 14 campaign states for UI testing. Later states are illustrative, not proof of delivery.
  for v_row in select * from (values
    (1, '[DEMO] Một ngày xanh', 'draft', 30, 1, 14, 35),
    (2, '[DEMO] Sống nhẹ mùa mới', 'planning', 40, 2, 10, 31),
    (3, '[DEMO] Chạm nhịp riêng', 'koc_search', 55, 3, 8, 29),
    (4, '[DEMO] Bật chất sáng tạo', 'shortlisted', 38, 3, 7, 28),
    (5, '[DEMO] Thử thách 7 ngày', 'negotiating', 48, 2, 6, 27),
    (6, '[DEMO] Chuyện nhỏ, lan xa', 'waiting_approval', 42, 1, 5, 26),
    (7, '[DEMO] Ngày hội ý tưởng', 'waiting_high_approval', 95, 3, 4, 25),
    (8, '[DEMO] Phiên bản của bạn', 'approved', 35, 2, 3, 24),
    (9, '[DEMO] Kể chuyện theo cách bạn', 'running', 65, 1, -5, 16),
    (10, '[DEMO] Hành trình rực rỡ', 'completed', 45, 2, -35, -14),
    (11, '[DEMO] Mùa sáng tạo', 'analyzed', 60, 3, -38, -17),
    (12, '[DEMO] Chất riêng lên sóng', 'closed', 50, 2, -40, -19),
    (13, '[DEMO] Kết nối điều khác biệt', 'revision_required', 40, 1, 9, 30),
    (14, '[DEMO] Thử một hướng mới', 'rejected', 25, 3, 12, 33)
  ) as c(n, name, status, budget, brand_no, start_offset, end_offset) loop
    v_i := v_row.n;
    v_campaign := pg_temp.pbl6_demo_id(v_company, 'campaign:' || v_i);
    v_start := current_date + v_row.start_offset;
    v_end := current_date + v_row.end_offset;
    v_created := now() - (70 - v_i) * interval '1 day';
    insert into public.campaigns(id, company_id, brand_id, owner_id, name, objective, goal_type,
      tone, total_budget_million, reserve_budget_million, target_revenue_million, start_date,
      end_date, status, brief, kpi, metadata, created_at)
    values (v_campaign, v_company, v_brand_ids[v_row.brand_no], v_marketing, v_row.name,
      'Giới thiệu câu chuyện thương hiệu bằng nội dung trải nghiệm có công bố hợp tác.',
      case when v_i % 2 = 0 then 'Nhận biết thương hiệu' else 'Tương tác' end,
      'Tích cực, rõ ràng, giữ chất riêng của người sáng tạo', v_row.budget,
      case when v_i = 9 then 6 else round(v_row.budget * 0.2, 2) end,
      v_row.budget * 3, v_start, v_end, v_row.status::public.campaign_status,
      '[DEMO] Brief nội bộ: 01 video dọc, 01 bài ảnh; mở bằng tình huống quen thuộc, kể trải nghiệm, '
      || 'có thông tin công bố hợp tác. Chưa phải hợp đồng hay xác nhận kết quả thực tế.',
      jsonb_build_object('target_views', 100000 + v_i * 10000, 'target_engagements', 5000 + v_i * 500,
        'target_content_count', 2, 'metrics_type', 'planning_targets_not_measurements'),
      v_marker || jsonb_build_object('seed_index', v_i, 'workflow_state_is_illustrative', true), v_created)
    on conflict (id) do nothing returning id into v_inserted;
    -- Preserve edits and deleted children of an already-seeded campaign on subsequent runs.
    if v_inserted is null then continue; end if;

    for v_j in 1..3 loop
      insert into public.campaign_milestones(id, company_id, campaign_id, title, due_date, sort_order)
      values (pg_temp.pbl6_demo_id(v_company, 'milestone:' || v_i || ':' || v_j), v_company, v_campaign,
        (array['[DEMO] Chốt brief và thông điệp', '[DEMO] Kiểm tra hồ sơ, quyền nội dung',
          '[DEMO] Đối soát và tổng kết'])[v_j],
        case v_j when 1 then v_start - 7 when 2 then v_start - 2 else v_end + 3 end, v_j)
      on conflict (id) do nothing;
    end loop;
    for v_j in 1..2 loop
      insert into public.campaign_scenarios(id, company_id, campaign_id, name, description,
        estimated_cost_million, explanation, created_by)
      values (pg_temp.pbl6_demo_id(v_company, 'scenario:' || v_i || ':' || v_j), v_company, v_campaign,
        case v_j when 1 then '[DEMO] Phương án gọn' else '[DEMO] Phương án mở rộng' end,
        'Phương án ngân sách do người dùng lập, chưa chọn KOC; không phải dự đoán của AI.',
        round(v_row.budget * case v_j when 1 then 0.7 else 0.9 end, 2),
        v_marker || jsonb_build_object('source', 'manual_planning', 'ai_prediction', false), v_marketing)
      on conflict (id) do nothing;
      v_content := pg_temp.pbl6_demo_id(v_company, 'content:' || v_i || ':' || v_j);
      insert into public.content_items(id, company_id, campaign_id, title, platform, brief,
        caption, publish_date, publish_time, status)
      values (v_content, v_company, v_campaign,
        case v_j when 1 then '[DEMO] Video trải nghiệm - bản brief' else '[DEMO] Bộ ảnh kể chuyện - bản brief' end,
        case v_j when 1 then 'TikTok' else 'Instagram' end,
        '[DEMO] Brief chưa giao KOC. Nêu thông điệp rõ ràng, có công bố hợp tác và bước kiểm tra nội dung.',
        '[DEMO] Một góc nhìn mới từ câu chuyện hằng ngày. #QuangCao #ChuyenCuaBan',
        v_start + v_j * 3, case v_j when 1 then '19:00'::time else '12:00'::time end, 'not_assigned')
      on conflict (id) do nothing;
      insert into public.content_compliance_checks(id, company_id, content_item_id, status, checklist)
      values (pg_temp.pbl6_demo_id(v_company, 'compliance:' || v_i || ':' || v_j), v_company,
        v_content, 'pending', jsonb_build_array(
          jsonb_build_object('label', 'Công bố hợp tác', 'checked', false, 'source', 'demo_manual_checklist'),
          jsonb_build_object('label', 'Không có khẳng định chưa kiểm chứng', 'checked', false, 'source', 'demo_manual_checklist')))
      on conflict (id) do nothing;
    end loop;

    if v_i < 6 then continue; end if;
    v_packet := pg_temp.pbl6_demo_id(v_company, 'packet:' || v_i);
    v_packet_status := case v_row.status
      when 'waiting_approval' then 'waiting' when 'waiting_high_approval' then 'waiting_high_approval'
      when 'revision_required' then 'revision_required' when 'rejected' then 'rejected'
      else 'approved' end::public.approval_status;
    v_level := case when v_row.budget > 45 and v_i not in (13, 14)
      then 'high_level' else 'level_1' end::public.approval_level;
    v_submitted := now() - (case when v_i in (6, 7) then 3 else 45 end) * interval '1 day';
    v_resolved := case when v_packet_status in ('waiting', 'waiting_high_approval') then null
      else v_submitted + interval '1 day' end;
    insert into public.approval_packets(id, company_id, campaign_id, packet_no, snapshot, status,
      current_level, submitted_by, submitted_at, resolved_at, created_at)
    values (v_packet, v_company, v_campaign, 1, v_marker || jsonb_build_object(
      'campaign', jsonb_build_object('id', v_campaign, 'name', v_row.name, 'budget_million', v_row.budget),
      'kocs', '[]'::jsonb, 'ai_prediction', null,
      'submission_readiness', 'illustrative_only_missing_real_koc_and_documents'),
      v_packet_status, v_level, v_marketing, v_submitted, v_resolved, v_submitted)
    on conflict do nothing;
    insert into public.sla_records(id, company_id, packet_id, started_at, due_at, reminder_count, closed_at)
    values (pg_temp.pbl6_demo_id(v_company, 'sla:' || v_i), v_company, v_packet,
      v_submitted, v_submitted + interval '2 days', case when v_i in (6, 7) then 1 else 0 end, v_resolved)
    on conflict do nothing;
    if v_i <> 6 then
      v_decision := case v_i when 13 then 'request_revision' when 14 then 'reject' else 'approve' end::public.decision_type;
      insert into public.approval_decisions(id, company_id, packet_id, level, decision, reason, decided_by, decided_at, metadata)
      values (pg_temp.pbl6_demo_id(v_company, 'decision:level1:' || v_i), v_company, v_packet,
        'level_1', v_decision, '[DEMO] Quyết định mô phỏng để kiểm tra giao diện, không xác nhận hồ sơ thực tế.',
        v_manager, v_submitted + interval '12 hours', v_marker) on conflict (id) do nothing;
      if v_level = 'high_level' and v_packet_status = 'approved' then
        insert into public.approval_decisions(id, company_id, packet_id, level, decision, reason, decided_by, decided_at, metadata)
        values (pg_temp.pbl6_demo_id(v_company, 'decision:high:' || v_i), v_company, v_packet,
          'high_level', 'approve', '[DEMO] Phê duyệt cấp cao minh họa.', v_admin, v_resolved, v_marker)
        on conflict (id) do nothing;
      end if;
    end if;
    insert into public.approval_questions(id, company_id, packet_id, asked_by, question,
      answered_by, answer, answered_at, created_at)
    values (pg_temp.pbl6_demo_id(v_company, 'question:' || v_i), v_company, v_packet, v_manager,
      '[DEMO] Brief đã tách ngân sách dự phòng và yêu cầu công bố hợp tác chưa?',
      case when v_i = 6 then null else v_marketing end,
      case when v_i = 6 then null else '[DEMO] Đã ghi trong brief; còn cần dữ liệu KOC và chứng từ thật khi triển khai.' end,
      case when v_i = 6 then null else v_submitted + interval '6 hours' end, v_submitted)
    on conflict (id) do nothing;
    insert into public.approval_conditions(id, company_id, packet_id, campaign_id, content,
      assigned_to, due_date, status, report_note, reported_at, confirmed_by, confirmed_at, created_by)
    values (pg_temp.pbl6_demo_id(v_company, 'condition:' || v_i), v_company, v_packet, v_campaign,
      '[DEMO] Bổ sung đối soát ngân sách và thông tin công bố hợp tác trước khi triển khai.',
      v_marketing, v_start - 1,
      case when v_i in (10, 11, 12) then 'confirmed' when v_i = 9 then 'reported' else 'open' end::public.condition_status,
      case when v_i in (9, 10, 11, 12) then '[DEMO] Đã gửi báo cáo minh họa.' end,
      case when v_i in (9, 10, 11, 12) then v_submitted + interval '2 days' end,
      case when v_i in (10, 11, 12) then v_manager end,
      case when v_i in (10, 11, 12) then v_submitted + interval '3 days' end, v_manager)
    on conflict (id) do nothing;
  end loop;

  -- Requests are demo transactions only. Never alter the user's current campaign budget.
  for v_row in select * from (values
    (1, 7, 'add_budget', 10, 'waiting', 'Chờ duyệt ngân sách cho phương án mở rộng.'),
    (2, 9, 'add_budget', 15, 'approved', 'Ngân sách mẫu 65 triệu đã bao gồm khoản bổ sung 15 triệu.'),
    (3, 9, 'move_from_reserve', 4, 'approved', 'Dự phòng mẫu còn 6 triệu sau khi phân bổ 4 triệu.'),
    (4, 13, 'add_budget', 5, 'rejected', 'Cần bổ sung lý do và đối soát trước khi đề nghị lại.'),
    (5, 2, 'add_budget', 5, 'cancelled', 'Người gửi rút đề nghị để điều chỉnh phương án.')
  ) as r(n, campaign_no, kind, amount, status, reason) loop
    insert into public.budget_requests(id, company_id, campaign_id, request_type, amount_million,
      reason, status, requested_by, decided_by, decision_reason, decided_at, seen_by_requester)
    values (pg_temp.pbl6_demo_id(v_company, 'budget:' || v_row.n), v_company,
      pg_temp.pbl6_demo_id(v_company, 'campaign:' || v_row.campaign_no), v_row.kind::public.budget_request_type,
      v_row.amount, '[DEMO] ' || v_row.reason, v_row.status::public.request_status, v_marketing,
      case when v_row.status in ('approved', 'rejected') then v_admin end,
      case when v_row.status in ('approved', 'rejected') then '[DEMO] Quyết định ngân sách minh họa.' end,
      case when v_row.status in ('approved', 'rejected') then now() - interval '2 days' end,
      v_row.status <> 'waiting') on conflict (id) do nothing;
  end loop;
  insert into public.delegations(id, company_id, level, delegator_id, delegate_id, active_until, is_active)
  values (pg_temp.pbl6_demo_id(v_company, 'delegation:1'), v_company, 'level_1', v_manager, v_admin, current_date + 7, true),
    (pg_temp.pbl6_demo_id(v_company, 'delegation:2'), v_company, 'level_1', v_manager, v_admin, current_date - 7, false)
  on conflict (id) do nothing;

  for v_row in select * from (values
    (1, 'high', 'open', 'Brief cần bổ sung công bố hợp tác', 'Kiểm tra nhãn công bố hợp tác trước khi giao nội dung.'),
    (2, 'medium', 'assigned', 'Lịch kiểm tra brief đang sát hạn', 'Cần phân công người đối chiếu yêu cầu nội dung.'),
    (3, 'medium', 'reported', 'Đang chờ xác nhận đối soát ngân sách', 'Marketing đã gửi ghi chú minh họa, chờ quản lý xác nhận.'),
    (4, 'low', 'closed', 'Đã làm rõ thông điệp trong brief', 'Cảnh báo quy trình đã được xử lý trong tình huống minh họa.'),
    (5, 'low', 'overridden', 'Cho phép điều chỉnh lịch đăng nội bộ', 'Ngoại lệ lịch nội bộ đã có ghi chú minh họa.')
  ) as r(n, level, status, title, description) loop
    v_risk := pg_temp.pbl6_demo_id(v_company, 'risk:' || v_row.n);
    insert into public.brand_safety_flags(id, company_id, campaign_id, content_item_id, level,
      title, description, evidence, status, override_reason, resolved_by, resolved_at)
    values (v_risk, v_company, pg_temp.pbl6_demo_id(v_company, 'campaign:9'),
      pg_temp.pbl6_demo_id(v_company, 'content:9:1'), v_row.level::public.risk_level,
      '[DEMO] ' || v_row.title, '[DEMO] ' || v_row.description,
      v_marker || jsonb_build_object('source', 'manual_workflow_fixture', 'not_an_ai_finding', true),
      v_row.status::public.risk_status,
      case when v_row.status = 'overridden' then '[DEMO] Ngoại lệ thử giao diện, không áp dụng vào dữ liệu thật.' end,
      case when v_row.status in ('closed', 'overridden') then v_manager end,
      case when v_row.status in ('closed', 'overridden') then now() - interval '1 day' end)
    on conflict (id) do nothing;
    if v_row.n > 1 then
      insert into public.risk_assignments(id, company_id, risk_id, assigned_to, assigned_by, due_date,
        status, report_note, reported_at, confirmed_by, confirmed_at)
      values (pg_temp.pbl6_demo_id(v_company, 'risk-assignment:' || v_row.n), v_company, v_risk,
        v_marketing, v_manager, current_date + 2,
        case v_row.n when 2 then 'open' when 3 then 'reported' else 'confirmed' end::public.condition_status,
        case when v_row.n >= 3 then '[DEMO] Báo cáo xử lý quy trình minh họa.' end,
        case when v_row.n >= 3 then now() - interval '2 days' end,
        case when v_row.n >= 4 then v_manager end,
        case when v_row.n >= 4 then now() - interval '1 day' end)
      on conflict (id) do nothing;
    end if;
  end loop;
  insert into public.alert_dismissals(id, company_id, user_id, alert_key, hidden_until)
  values (pg_temp.pbl6_demo_id(v_company, 'dismissal:1'), v_company, v_marketing,
    'demo:' || v_seed || ':internal_schedule', now() + interval '1 day') on conflict do nothing;

  -- Invitation codes are random, generated only for new rows. Reruns do not rotate links.
  for v_i in 1..5 loop
    insert into public.invitations(id, company_id, email, full_name, role, invited_by, accepted_by,
      accepted_at, revoked_at, expires_at, delivery_status, created_at)
    values (pg_temp.pbl6_demo_id(v_company, 'invitation:' || v_i), v_company,
      case when v_i = 5 then v_marketing_email
        else 'demo.invite.' || v_i || '.' || left(v_company::text, 8) || '@example.org' end,
      (array['[DEMO] Thành viên mới', '[DEMO] Quản lý mới', '[DEMO] Lời mời hết hạn',
        '[DEMO] Lời mời thu hồi', 'Marketing Demo'])[v_i],
      case when v_i = 2 then 'marketing_manager' else 'marketing' end::public.app_role,
      v_admin, case when v_i = 5 then v_marketing end,
      case when v_i = 5 then now() - interval '19 days' end,
      case when v_i = 4 then now() - interval '2 days' end,
      case when v_i = 3 then now() - interval '7 days' when v_i = 5 then now() - interval '13 days'
        else now() + interval '5 days' end,
      'manual', case when v_i = 3 then now() - interval '14 days' when v_i = 5 then now() - interval '20 days'
        else now() - interval '2 days' end)
    on conflict (id) do nothing;
  end loop;
  for v_person in select id, role from public.profiles where id in (v_marketing, v_manager, v_admin, v_system) loop
    for v_i in 1..3 loop
      insert into public.notifications(id, company_id, user_id, role, title, body, link_path, severity, read_at, created_at)
      values (pg_temp.pbl6_demo_id(v_company, 'notification:' || v_person.id || ':' || v_i),
        v_company, v_person.id, v_person.role,
        case v_i when 1 then '[DEMO] Bộ dữ liệu nghiệp vụ đã sẵn sàng'
          when 2 then '[DEMO] Có công việc đang chờ xử lý' else '[DEMO] Nhắc lịch đối soát nội bộ' end,
        '[DEMO] Dữ liệu kiểm thử giao diện; không phải thông báo giao dịch thật. KOC và kho AI không bị thay đổi.',
        '/app', case when v_i = 2 then 'medium' else 'low' end::public.risk_level,
        case when v_i = 3 then now() - interval '1 day' end, now() - v_i * interval '1 hour')
      on conflict (id) do nothing;
    end loop;
  end loop;
  -- Historical demo approval only: no fake storage files or legally verified documents.
  insert into public.company_registration_applications(id, applicant_id, company_name, email,
    representative_name, representative_position, status, created_company_id, reviewed_by,
    review_note, reviewed_at, documents, consents, created_at)
  values (pg_temp.pbl6_demo_id(v_company, 'registration:approved'), v_admin, v_company_name,
    v_owner_email, 'Quản trị doanh nghiệp Demo', 'Người đại diện theo pháp luật', 'active',
    v_company, v_system, '[DEMO] Lịch sử bootstrap tài khoản, không phải xác minh pháp lý hoặc hồ sơ thật.',
    now() - interval '70 days', '{}'::jsonb, v_marker || jsonb_build_object('not_legal_verification', true),
    now() - interval '71 days')
  on conflict do nothing;

  -- OPTIONAL operational examples attached to explicitly selected real KOCs.
  -- No fit scores, audience facts, predictions or measured KOC performance are fabricated.
  v_index := 0;
  foreach v_koc in array v_real_koc_ids loop
    v_index := v_index + 1;
    v_campaign := pg_temp.pbl6_demo_id(v_company, 'campaign:9');
    v_link := pg_temp.pbl6_demo_id(v_company, 'campaign-koc:' || v_koc);
    insert into public.company_koc_relationships(id, company_id, koc_id, owner_id, stage, notes, metadata)
    values (pg_temp.pbl6_demo_id(v_company, 'crm:' || v_koc), v_company, v_koc, v_marketing,
      'contacted', '[DEMO] Quan hệ hợp tác mô phỏng, không phải liên hệ thực tế.', v_marker)
    on conflict (id) do nothing;
    insert into public.campaign_kocs(id, company_id, campaign_id, koc_id, group_type,
      quoted_fee_million, offered_fee_million, final_fee_million, negotiation_status, contract_status,
      content_rights, notes)
    values (v_link, v_company, v_campaign, v_koc,
      case when v_index = 3 then 'backup' else 'main' end::public.campaign_koc_group,
      8, 6, case when v_index <= 2 then 6 end,
      case when v_index <= 2 then 'finalized' else 'negotiating' end::public.negotiation_status,
      case when v_index = 1 then 'signed' when v_index = 2 then 'sent' else 'draft' end::public.contract_status,
      v_marker || jsonb_build_object('channels', jsonb_build_array('social'), 'months', 3),
      '[DEMO] Phí và tiến trình giả lập thuộc doanh nghiệp demo, không phải thông tin thương mại thật của KOC.')
    on conflict do nothing returning id into v_inserted;
    if v_inserted is null then continue; end if;
    for v_j in 1..2 loop
      insert into public.negotiation_offers(id, company_id, campaign_koc_id, from_party, amount_million,
        deliverables, deadline, note, created_by)
      values (pg_temp.pbl6_demo_id(v_company, 'offer:' || v_koc || ':' || v_j), v_company, v_link,
        case when v_j = 1 then 'koc' else 'company' end, case when v_j = 1 then 8 else 6 end,
        '[DEMO] 01 video dọc và 01 bài ảnh', current_date + 7,
        '[DEMO] Báo giá giả lập, không phải phát ngôn hoặc báo giá thật của KOC.',
        case when v_j = 2 then v_marketing end) on conflict (id) do nothing;
    end loop;
    insert into public.koc_contracts(id, company_id, campaign_koc_id, status, deliverables,
      usage_channels, usage_months, signed_at)
    values (pg_temp.pbl6_demo_id(v_company, 'contract:' || v_koc), v_company, v_link,
      case when v_index = 1 then 'signed' when v_index = 2 then 'sent' else 'draft' end::public.contract_status,
      '[DEMO] Hợp đồng minh họa, không có giá trị pháp lý và không có tệp đã ký.', array['social'], 3,
      case when v_index = 1 then now() - interval '2 days' end) on conflict (id) do nothing;
    insert into public.content_items(id, company_id, campaign_id, campaign_koc_id, title, platform, brief,
      publish_date, status)
    values (pg_temp.pbl6_demo_id(v_company, 'linked-content:' || v_koc), v_company, v_campaign, v_link,
      '[DEMO] Nội dung hợp tác mô phỏng', 'TikTok', '[DEMO] Bài kiểm thử, không phải nội dung do KOC thực hiện.',
      current_date + 5, case when v_index = 1 then 'needs_revision' else 'assigned' end::public.content_status)
    on conflict (id) do nothing;
    insert into public.payments(id, company_id, campaign_koc_id, label, amount_million, due_date,
      status, approval_required)
    values (pg_temp.pbl6_demo_id(v_company, 'payment:' || v_koc), v_company, v_link,
      '[DEMO] Tạm ứng mô phỏng, không chuyển tiền thật', 3, current_date + 2,
      case when v_index = 1 then 'waiting_approval' else 'planned' end::public.payment_status, true)
    on conflict (id) do nothing;
    insert into public.approval_koc_decisions(id, company_id, packet_id, campaign_koc_id, decision, reason, decided_by)
    values (pg_temp.pbl6_demo_id(v_company, 'koc-decision:' || v_koc), v_company,
      pg_temp.pbl6_demo_id(v_company, 'packet:9'), v_link, 'keep',
      '[DEMO] Quyết định hiển thị thử, không phải đánh giá năng lực KOC.', v_manager) on conflict do nothing;
  end loop;

  insert into public.audit_logs(id, company_id, entity_table, entity_id, action, after_data, reason)
  values (pg_temp.pbl6_demo_id(v_company, 'seed-audit'), v_company, 'companies', v_company,
    'seed_demo_business', v_marker, '[DEMO] Import bộ dữ liệu kiểm thử bằng SQL Editor; không phải lịch sử thao tác thật của user.')
  on conflict (id) do nothing;
  v_counts := jsonb_build_object(
    'brands', (select count(*) from public.brands where company_id = v_company and brand_rules ->> 'seed_tag' = v_seed),
    'campaigns', (select count(*) from public.campaigns where company_id = v_company and metadata ->> 'seed_tag' = v_seed),
    'milestones', (select count(*) from public.campaign_milestones where company_id = v_company),
    'scenarios', (select count(*) from public.campaign_scenarios where company_id = v_company),
    'content_briefs', (select count(*) from public.content_items where company_id = v_company),
    'approval_packets', (select count(*) from public.approval_packets where company_id = v_company),
    'budget_requests', (select count(*) from public.budget_requests where company_id = v_company),
    'risks', (select count(*) from public.brand_safety_flags where company_id = v_company),
    'invitations', (select count(*) from public.invitations where company_id = v_company),
    'notifications', (select count(*) from public.notifications where company_id = v_company),
    'selected_real_kocs', cardinality(v_real_koc_ids),
    'linked_demo_kocs', (select count(*) from public.campaign_kocs where company_id = v_company),
    'ai_or_koc_profiles_inserted', 0);
  insert into pg_temp.pbl6_demo_seed_summary(singleton, company_id, summary) values (true, v_company, v_counts)
  on conflict (singleton) do update set company_id = excluded.company_id, summary = excluded.summary;
  raise notice 'Demo seed complete for %. No KOC/AI/performance source records were created. Summary: %', v_company_name, v_counts;
end;
$seed$;
commit;

-- Summary includes current tenant totals for child tables, not only freshly inserted rows.
select company_id, summary from pg_temp.pbl6_demo_seed_summary;
