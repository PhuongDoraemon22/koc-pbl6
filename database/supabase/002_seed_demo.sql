-- Optional demo data. Run after 001_init_schema.sql.
-- LEGACY: includes FAKE KOC profiles, industry memory and AI model metrics.
-- Use 005_seed_business_demo.sql instead when KOC/AI data must remain real.

begin;

insert into public.companies (id, name, legal_name, tax_code, industry, email, status)
values
  ('00000000-0000-0000-0000-000000000001', 'Lumi Beauty', 'Cong ty TNHH Lumi Beauty', '0100000001', 'My pham', 'hello@lumi.vn', 'active')
on conflict (id) do nothing;

insert into public.brands (id, company_id, name, industry, tone, primary_color, secondary_color, avoid_keywords)
values
  ('00000000-0000-0000-0000-000000000101', '00000000-0000-0000-0000-000000000001', 'Lumi Beauty', 'My pham', 'Tu nhien, gan gui', '#C9C3F2', '#FFC9A8', array['doi thu', 'giam can cap toc', 'cam ket khoi benh'])
on conflict (id) do nothing;

insert into public.koc_profiles (id, display_name, platform, handle, categories, follower_count, engagement_rate, avg_fee_million, audience, content_stats, risk_summary)
values
  ('00000000-0000-0000-0000-000000001001', 'Mai Linh', 'TikTok', '@mailinh.review', array['My pham','Lifestyle'], 182000, 7.8, 6, '{"female_18_25": 78}', '{"avg_views": 95000}', '{}'),
  ('00000000-0000-0000-0000-000000001002', 'Thao Vy', 'TikTok', '@thaovy.daily', array['My pham','Review'], 96000, 9.4, 4, '{"female_18_25": 72}', '{"avg_views": 62000}', '{"warning": "Follower tang nhanh tuan 3"}'),
  ('00000000-0000-0000-0000-000000001003', 'Bao Ngoc', 'YouTube', '@baongocbeauty', array['My pham'], 410000, 5.1, 14, '{"female_18_25": 64}', '{"avg_views": 120000}', '{"warning": "Phi cao"}'),
  ('00000000-0000-0000-0000-000000001004', 'Phuong Nhi', 'TikTok', '@phuongnhi.skin', array['My pham'], 64000, 11.2, 2.5, '{"female_18_25": 69}', '{"avg_views": 38000}', '{"warning": "41% binh luan trung lap"}')
on conflict (id) do nothing;

insert into public.campaigns (id, company_id, brand_id, name, objective, goal_type, tone, total_budget_million, reserve_budget_million, target_revenue_million, start_date, end_date, status, brief, kpi)
values
  ('00000000-0000-0000-0000-000000002001', '00000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000000101', 'Glow Up Mua Thu', 'Tang nhan dien serum vitamin C', 'Nhan biet', 'Tu nhien', 50, 10, 160, '2026-10-01', '2026-10-31', 'waiting_approval', 'Review serum vitamin C, nhan manh trai nghiem that va cong bo hop tac ro rang.', '{"views": 100000, "engagements": 8000}')
on conflict (id) do nothing;

insert into public.campaign_kocs (company_id, campaign_id, koc_id, group_type, fit_score, quoted_fee_million, offered_fee_million, final_fee_million, negotiation_status, contract_status, content_rights)
values
  ('00000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000002001', '00000000-0000-0000-0000-000000001001', 'main', 87, 8, 6, 6, 'finalized', 'signed', '{"channels": ["social"], "months": 6}'),
  ('00000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000002001', '00000000-0000-0000-0000-000000001002', 'main', 82, 5, 4, 4, 'finalized', 'sent', '{"channels": ["social"], "months": 3}'),
  ('00000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000002001', '00000000-0000-0000-0000-000000001003', 'backup', 78, 14, 10, null, 'negotiating', 'draft', '{"channels": ["social", "paid_ads"], "months": 12}'),
  ('00000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000002001', '00000000-0000-0000-0000-000000001004', 'risky', 71, 3, 2.5, null, 'negotiating', 'draft', '{"channels": ["social"], "months": 3}')
on conflict (campaign_id, koc_id) do nothing;

insert into public.industry_memory (company_id, industry, campaign_count, avg_roas, avg_fee_million, effective_kocs, content_insights, last_refreshed_at)
values
  ('00000000-0000-0000-0000-000000000001', 'My pham', 12, 3.2, 5.8, '[{"name":"Mai Linh","roas":3.8},{"name":"Thao Vy","roas":3.4}]', '{"format":"Review trai nghiem that tang hieu qua 18%"}', now())
on conflict (company_id, industry) do nothing;

insert into public.ai_model_versions (id, name, task, algorithm, version, status, metrics, trained_at, activated_at)
values
  ('00000000-0000-0000-0000-000000003001', 'koc_matcher', 'recommend_koc', 'rule_baseline + LightGBM', '1.0', 'active', '{"mae": 8.4}', now(), now()),
  ('00000000-0000-0000-0000-000000003002', 'campaign_predictor', 'predict_performance', 'LightGBM', '1.0', 'active', '{"mae_percent": 8.4, "r2": 0.74}', now(), now())
on conflict (name, version) do nothing;

commit;

