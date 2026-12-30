-- KOC.AI Supabase schema
-- Run this file in Supabase SQL Editor.

begin;

create extension if not exists pgcrypto;

do $$ begin create type public.app_role as enum ('marketing', 'marketing_manager', 'business_admin', 'system_admin'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.company_status as enum ('pending_review', 'active', 'suspended', 'rejected'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.document_status as enum ('pending', 'valid', 'rejected'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.campaign_status as enum ('draft', 'planning', 'koc_search', 'shortlisted', 'negotiating', 'waiting_approval', 'waiting_high_approval', 'approved', 'running', 'completed', 'analyzed', 'closed', 'revision_required', 'rejected'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.campaign_koc_group as enum ('main', 'backup', 'risky'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.negotiation_status as enum ('quoted', 'negotiating', 'finalized', 'cancelled'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.contract_status as enum ('draft', 'sent', 'signed', 'expired', 'cancelled'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.content_status as enum ('not_assigned', 'assigned', 'submitted', 'needs_revision', 'approved', 'published'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.compliance_status as enum ('pending', 'passed', 'failed', 'overridden'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.approval_status as enum ('waiting', 'waiting_high_approval', 'approved', 'revision_required', 'rejected', 'cancelled'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.approval_level as enum ('level_1', 'high_level'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.decision_type as enum ('approve', 'approve_partial', 'request_revision', 'reject'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.koc_decision_type as enum ('keep', 'replace', 'remove'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.condition_status as enum ('open', 'reported', 'confirmed', 'reopened'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.budget_request_type as enum ('add_budget', 'move_from_reserve'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.request_status as enum ('waiting', 'approved', 'rejected', 'cancelled'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.payment_status as enum ('planned', 'waiting_approval', 'approved', 'rejected', 'paid'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.risk_level as enum ('low', 'medium', 'high'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.risk_status as enum ('open', 'assigned', 'reported', 'closed', 'overridden'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.model_status as enum ('draft', 'training', 'evaluating', 'active', 'archived', 'failed'); exception when duplicate_object then null; end; $$;
do $$ begin create type public.training_status as enum ('queued', 'running', 'succeeded', 'failed', 'cancelled'); exception when duplicate_object then null; end; $$;

create table if not exists public.companies (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  legal_name text,
  tax_code text unique,
  industry text,
  email text,
  phone text,
  address text,
  status public.company_status not null default 'pending_review',
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  company_id uuid references public.companies(id) on delete set null,
  role public.app_role not null default 'marketing',
  full_name text not null,
  email text not null unique,
  phone text,
  avatar_url text,
  is_active boolean not null default true,
  last_login_at timestamptz,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.brands (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  name text not null,
  industry text,
  tone text,
  primary_color text,
  secondary_color text,
  avoid_keywords text[] not null default '{}',
  brand_rules jsonb not null default '{}'::jsonb,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.company_legal_documents (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  document_type text not null,
  file_url text not null,
  status public.document_status not null default 'pending',
  reviewed_by uuid references public.profiles(id) on delete set null,
  reviewed_at timestamptz,
  review_note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.invitations (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  email text not null,
  full_name text,
  role public.app_role not null,
  invite_code text not null unique default upper(substr(encode(gen_random_bytes(6), 'hex'), 1, 8)),
  invited_by uuid references public.profiles(id) on delete set null,
  accepted_by uuid references public.profiles(id) on delete set null,
  accepted_at timestamptz,
  revoked_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.rule_configs (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null unique references public.companies(id) on delete cascade,
  high_approval_threshold_million numeric(12,2) not null default 45,
  payment_approval_threshold_million numeric(12,2) not null default 10,
  approval_sla_days integer not null default 2 check (approval_sla_days >= 1),
  budget_warning_percent integer not null default 90 check (budget_warning_percent between 1 and 200),
  contract_warning_days integer not null default 7 check (contract_warning_days >= 1),
  content_warning_days integer not null default 2 check (content_warning_days >= 1),
  condition_due_days integer not null default 7 check (condition_due_days >= 1),
  report_export_enabled boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.koc_profiles (
  id uuid primary key default gen_random_uuid(),
  display_name text not null,
  platform text not null default 'TikTok',
  handle text,
  profile_url text,
  categories text[] not null default '{}',
  region text,
  follower_count integer not null default 0 check (follower_count >= 0),
  engagement_rate numeric(6,3) check (engagement_rate >= 0),
  avg_fee_million numeric(12,2) check (avg_fee_million >= 0),
  audience jsonb not null default '{}'::jsonb,
  content_stats jsonb not null default '{}'::jsonb,
  risk_summary jsonb not null default '{}'::jsonb,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.company_koc_relationships (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  koc_id uuid not null references public.koc_profiles(id) on delete cascade,
  owner_id uuid references public.profiles(id) on delete set null,
  stage text not null default 'new',
  last_contact_at timestamptz,
  next_contact_at timestamptz,
  notes text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (company_id, koc_id)
);

create table if not exists public.campaigns (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  brand_id uuid references public.brands(id) on delete set null,
  owner_id uuid references public.profiles(id) on delete set null,
  name text not null,
  objective text not null,
  goal_type text,
  tone text,
  total_budget_million numeric(12,2) not null default 0 check (total_budget_million >= 0),
  reserve_budget_million numeric(12,2) not null default 0 check (reserve_budget_million >= 0),
  target_revenue_million numeric(12,2) check (target_revenue_million >= 0),
  actual_revenue_million numeric(12,2) check (actual_revenue_million >= 0),
  start_date date,
  end_date date,
  status public.campaign_status not null default 'draft',
  brief text,
  kpi jsonb not null default '{}'::jsonb,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.campaign_milestones (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  title text not null,
  due_date date,
  completed_at timestamptz,
  sort_order integer not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.campaign_scenarios (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  name text not null,
  description text,
  estimated_cost_million numeric(12,2) not null default 0,
  predicted_views_min integer,
  predicted_views_max integer,
  predicted_engagement_min numeric(6,3),
  predicted_engagement_max numeric(6,3),
  risk_level public.risk_level not null default 'medium',
  confidence_score integer check (confidence_score between 0 and 100),
  explanation jsonb not null default '{}'::jsonb,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.campaign_kocs (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  koc_id uuid not null references public.koc_profiles(id) on delete restrict,
  group_type public.campaign_koc_group not null default 'main',
  fit_score integer check (fit_score between 0 and 100),
  quoted_fee_million numeric(12,2) check (quoted_fee_million >= 0),
  offered_fee_million numeric(12,2) check (offered_fee_million >= 0),
  final_fee_million numeric(12,2) check (final_fee_million >= 0),
  negotiation_status public.negotiation_status not null default 'quoted',
  contract_status public.contract_status not null default 'draft',
  content_rights jsonb not null default '{}'::jsonb,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (campaign_id, koc_id)
);

create table if not exists public.negotiation_offers (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_koc_id uuid not null references public.campaign_kocs(id) on delete cascade,
  from_party text not null check (from_party in ('company', 'koc')),
  amount_million numeric(12,2) not null check (amount_million >= 0),
  deliverables text,
  deadline date,
  note text,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now()
);

create table if not exists public.koc_contracts (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_koc_id uuid not null references public.campaign_kocs(id) on delete cascade,
  status public.contract_status not null default 'draft',
  deliverables text,
  usage_channels text[] not null default '{}',
  usage_months integer not null default 3 check (usage_months > 0),
  exclusive_industry boolean not null default false,
  signed_at timestamptz,
  file_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.content_items (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  campaign_koc_id uuid references public.campaign_kocs(id) on delete cascade,
  title text not null,
  platform text not null,
  brief text,
  caption text,
  file_url text,
  publish_date date,
  publish_time time,
  published_url text,
  status public.content_status not null default 'not_assigned',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.content_compliance_checks (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  content_item_id uuid not null references public.content_items(id) on delete cascade,
  status public.compliance_status not null default 'pending',
  checklist jsonb not null default '[]'::jsonb,
  issues jsonb not null default '[]'::jsonb,
  checked_by uuid references public.profiles(id) on delete set null,
  checked_at timestamptz,
  override_reason text,
  created_at timestamptz not null default now()
);

create table if not exists public.approval_packets (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  packet_no integer not null default 1,
  snapshot jsonb not null,
  status public.approval_status not null default 'waiting',
  current_level public.approval_level not null default 'level_1',
  submitted_by uuid references public.profiles(id) on delete set null,
  submitted_at timestamptz not null default now(),
  resolved_at timestamptz,
  created_at timestamptz not null default now(),
  unique (campaign_id, packet_no)
);

create table if not exists public.approval_decisions (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  packet_id uuid not null references public.approval_packets(id) on delete cascade,
  level public.approval_level not null,
  decision public.decision_type not null,
  reason text,
  decided_by uuid references public.profiles(id) on delete set null,
  delegated_from uuid references public.profiles(id) on delete set null,
  decided_at timestamptz not null default now(),
  metadata jsonb not null default '{}'::jsonb
);

create table if not exists public.approval_koc_decisions (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  packet_id uuid not null references public.approval_packets(id) on delete cascade,
  campaign_koc_id uuid not null references public.campaign_kocs(id) on delete cascade,
  decision public.koc_decision_type not null,
  reason text,
  decided_by uuid references public.profiles(id) on delete set null,
  decided_at timestamptz not null default now(),
  unique (packet_id, campaign_koc_id)
);

create table if not exists public.approval_questions (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  packet_id uuid not null references public.approval_packets(id) on delete cascade,
  asked_by uuid references public.profiles(id) on delete set null,
  question text not null,
  answered_by uuid references public.profiles(id) on delete set null,
  answer text,
  answered_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.approval_conditions (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  packet_id uuid references public.approval_packets(id) on delete set null,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  content text not null,
  assigned_to uuid references public.profiles(id) on delete set null,
  due_date date not null,
  status public.condition_status not null default 'open',
  report_note text,
  reported_at timestamptz,
  confirmed_by uuid references public.profiles(id) on delete set null,
  confirmed_at timestamptz,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.sla_records (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  packet_id uuid not null unique references public.approval_packets(id) on delete cascade,
  started_at timestamptz not null default now(),
  due_at timestamptz not null,
  reminder_count integer not null default 0 check (reminder_count >= 0),
  closed_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.delegations (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  level public.approval_level not null,
  delegator_id uuid not null references public.profiles(id) on delete cascade,
  delegate_id uuid not null references public.profiles(id) on delete cascade,
  active_until date not null,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.budget_requests (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  request_type public.budget_request_type not null,
  amount_million numeric(12,2) not null check (amount_million > 0),
  reason text not null,
  status public.request_status not null default 'waiting',
  requested_by uuid references public.profiles(id) on delete set null,
  decided_by uuid references public.profiles(id) on delete set null,
  decision_reason text,
  decided_at timestamptz,
  seen_by_requester boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.payments (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_koc_id uuid not null references public.campaign_kocs(id) on delete cascade,
  label text not null,
  amount_million numeric(12,2) not null check (amount_million >= 0),
  due_date date,
  is_final boolean not null default false,
  status public.payment_status not null default 'planned',
  approval_required boolean not null default false,
  decided_by uuid references public.profiles(id) on delete set null,
  decision_reason text,
  paid_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.brand_safety_flags (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid references public.campaigns(id) on delete cascade,
  koc_id uuid references public.koc_profiles(id) on delete set null,
  content_item_id uuid references public.content_items(id) on delete set null,
  level public.risk_level not null default 'medium',
  title text not null,
  description text not null,
  evidence jsonb not null default '{}'::jsonb,
  status public.risk_status not null default 'open',
  override_reason text,
  resolved_by uuid references public.profiles(id) on delete set null,
  resolved_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.risk_assignments (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  risk_id uuid not null references public.brand_safety_flags(id) on delete cascade,
  assigned_to uuid not null references public.profiles(id) on delete cascade,
  assigned_by uuid references public.profiles(id) on delete set null,
  due_date date not null,
  status public.condition_status not null default 'open',
  report_note text,
  reported_at timestamptz,
  confirmed_by uuid references public.profiles(id) on delete set null,
  confirmed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.alert_dismissals (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  alert_key text not null,
  hidden_until timestamptz not null,
  created_at timestamptz not null default now(),
  unique (user_id, alert_key)
);

create table if not exists public.notifications (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  user_id uuid references public.profiles(id) on delete cascade,
  role public.app_role,
  title text not null,
  body text,
  link_path text,
  severity public.risk_level not null default 'low',
  read_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.industry_memory (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  industry text not null,
  is_enabled boolean not null default true,
  campaign_count integer not null default 0 check (campaign_count >= 0),
  avg_roas numeric(12,4),
  avg_fee_million numeric(12,2),
  effective_kocs jsonb not null default '[]'::jsonb,
  content_insights jsonb not null default '{}'::jsonb,
  last_refreshed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (company_id, industry)
);

create table if not exists public.campaign_actual_results (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_id uuid not null references public.campaigns(id) on delete cascade,
  views integer not null default 0 check (views >= 0),
  engagements integer not null default 0 check (engagements >= 0),
  clicks integer not null default 0 check (clicks >= 0),
  revenue_million numeric(12,2) check (revenue_million >= 0),
  cost_million numeric(12,2) check (cost_million >= 0),
  source text,
  measured_from date,
  measured_to date,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now()
);

create table if not exists public.koc_performance_results (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  campaign_koc_id uuid not null references public.campaign_kocs(id) on delete cascade,
  views integer not null default 0 check (views >= 0),
  engagements integer not null default 0 check (engagements >= 0),
  clicks integer not null default 0 check (clicks >= 0),
  revenue_million numeric(12,2) check (revenue_million >= 0),
  quality_score integer check (quality_score between 0 and 100),
  note text,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now()
);

create table if not exists public.ai_model_versions (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  task text not null,
  algorithm text,
  version text not null,
  status public.model_status not null default 'draft',
  artifact_uri text,
  metrics jsonb not null default '{}'::jsonb,
  trained_at timestamptz,
  activated_at timestamptz,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now(),
  unique (name, version)
);

create table if not exists public.ai_datasets (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  name text not null,
  version text not null,
  source_uri text,
  row_count integer check (row_count >= 0),
  quality_report jsonb not null default '{}'::jsonb,
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now(),
  unique (company_id, name, version)
);

create table if not exists public.ai_training_runs (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  dataset_id uuid references public.ai_datasets(id) on delete set null,
  model_version_id uuid references public.ai_model_versions(id) on delete set null,
  status public.training_status not null default 'queued',
  parameters jsonb not null default '{}'::jsonb,
  metrics jsonb not null default '{}'::jsonb,
  error_message text,
  started_at timestamptz,
  finished_at timestamptz,
  requested_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now()
);

create table if not exists public.ai_predictions (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  model_version_id uuid references public.ai_model_versions(id) on delete set null,
  prediction_type text not null,
  target_table text not null,
  target_id uuid not null,
  input_snapshot jsonb not null default '{}'::jsonb,
  output jsonb not null,
  confidence_score integer check (confidence_score between 0 and 100),
  explanation jsonb not null default '{}'::jsonb,
  data_as_of timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.prediction_deviations (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  prediction_id uuid not null references public.ai_predictions(id) on delete cascade,
  actual_result_id uuid references public.campaign_actual_results(id) on delete set null,
  metric text not null,
  predicted_value numeric,
  actual_value numeric,
  deviation_percent numeric,
  created_at timestamptz not null default now()
);

create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  actor_id uuid references public.profiles(id) on delete set null,
  entity_table text not null,
  entity_id uuid,
  action text not null,
  before_data jsonb,
  after_data jsonb,
  reason text,
  created_at timestamptz not null default now()
);

create table if not exists public.system_announcements (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  body text not null,
  created_by uuid references public.profiles(id) on delete set null,
  active_from timestamptz not null default now(),
  active_until timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.company_registration_applications (
  id uuid primary key default gen_random_uuid(),
  company_name text not null,
  legal_name text,
  tax_code text,
  industry text,
  email text not null,
  phone text,
  address text,
  representative_name text,
  representative_position text,
  documents jsonb not null default '{}'::jsonb,
  status public.company_status not null default 'pending_review',
  reviewed_by uuid references public.profiles(id) on delete set null,
  review_note text,
  reviewed_at timestamptz,
  created_company_id uuid references public.companies(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

do $$
declare
  t text;
begin
  foreach t in array array[
    'companies','profiles','brands','company_legal_documents','rule_configs','koc_profiles',
    'company_koc_relationships','campaigns','campaign_milestones','campaign_scenarios',
    'campaign_kocs','koc_contracts','content_items','approval_conditions','delegations',
    'budget_requests','payments','brand_safety_flags','risk_assignments','industry_memory',
    'company_registration_applications'
  ]
  loop
    execute format('drop trigger if exists set_updated_at on public.%I', t);
    execute format('create trigger set_updated_at before update on public.%I for each row execute function public.set_updated_at()', t);
  end loop;
end; $$;

create or replace function public.create_default_rule_config()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.rule_configs(company_id)
  values (new.id)
  on conflict (company_id) do nothing;
  return new;
end;
$$;

drop trigger if exists create_default_rule_config on public.companies;
create trigger create_default_rule_config
after insert on public.companies
for each row execute function public.create_default_rule_config();

create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles(id, email, full_name, role, company_id)
  values (
    new.id,
    coalesce(new.email, ''),
    coalesce(new.raw_user_meta_data ->> 'full_name', split_part(coalesce(new.email, 'user'), '@', 1)),
    'marketing'::public.app_role,
    null
  )
  on conflict (id) do nothing;

  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row execute function public.handle_new_auth_user();

create or replace function public.current_role()
returns public.app_role
language sql
stable
security definer
set search_path = public
as $$
  select role
  from public.profiles
  where id = auth.uid()
    and is_active = true
  limit 1
$$;

create or replace function public.current_company_id()
returns uuid
language sql
stable
security definer
set search_path = public
as $$
  select company_id
  from public.profiles
  where id = auth.uid()
    and is_active = true
  limit 1
$$;

create or replace function public.is_system_admin()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select coalesce(public.current_role() = 'system_admin'::public.app_role, false)
$$;

create or replace function public.can_access_company(target_company_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select public.is_system_admin()
      or (target_company_id is not null and target_company_id = public.current_company_id())
$$;

create or replace function public.protect_profile_admin_fields()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  jwt_role text;
  actor_role public.app_role;
  actor_company uuid;
begin
  jwt_role := current_setting('request.jwt.claim.role', true);
  if jwt_role = 'service_role' or auth.uid() is null then
    return new;
  end if;

  actor_role := public.current_role();
  actor_company := public.current_company_id();

  if actor_role = 'system_admin' then
    return new;
  end if;

  if auth.uid() = old.id then
    if new.role is distinct from old.role
       or new.company_id is distinct from old.company_id
       or new.is_active is distinct from old.is_active then
      raise exception 'Users cannot change their own role, company, or active status';
    end if;
    return new;
  end if;

  if actor_role = 'business_admin'
     and old.company_id = actor_company
     and new.company_id = old.company_id
     and new.role in ('marketing'::public.app_role, 'marketing_manager'::public.app_role) then
    return new;
  end if;

  raise exception 'Only authorized admins can change another profile';
end;
$$;

drop trigger if exists protect_profile_admin_fields on public.profiles;
create trigger protect_profile_admin_fields
before update on public.profiles
for each row execute function public.protect_profile_admin_fields();

alter table public.companies enable row level security;
drop policy if exists companies_read on public.companies;
create policy companies_read on public.companies
for select using (public.is_system_admin() or id = public.current_company_id());

drop policy if exists companies_update_business_admin on public.companies;
create policy companies_update_business_admin on public.companies
for update using (public.is_system_admin() or (id = public.current_company_id() and public.current_role() = 'business_admin'))
with check (public.is_system_admin() or (id = public.current_company_id() and public.current_role() = 'business_admin'));

alter table public.profiles enable row level security;
drop policy if exists profiles_read on public.profiles;
create policy profiles_read on public.profiles
for select using (public.is_system_admin() or id = auth.uid() or company_id = public.current_company_id());

drop policy if exists profiles_update_self_or_admin on public.profiles;
create policy profiles_update_self_or_admin on public.profiles
for update using (
  public.is_system_admin()
  or id = auth.uid()
  or (company_id = public.current_company_id() and public.current_role() = 'business_admin')
)
with check (
  public.is_system_admin()
  or id = auth.uid()
  or (company_id = public.current_company_id() and public.current_role() = 'business_admin')
);

alter table public.koc_profiles enable row level security;
drop policy if exists koc_profiles_read_authenticated on public.koc_profiles;
create policy koc_profiles_read_authenticated on public.koc_profiles
for select using (auth.uid() is not null);

drop policy if exists koc_profiles_write_admin on public.koc_profiles;
create policy koc_profiles_write_admin on public.koc_profiles
for all using (public.is_system_admin())
with check (public.is_system_admin());

alter table public.ai_model_versions enable row level security;
drop policy if exists ai_model_versions_read_authenticated on public.ai_model_versions;
create policy ai_model_versions_read_authenticated on public.ai_model_versions
for select using (auth.uid() is not null);

drop policy if exists ai_model_versions_write_system_admin on public.ai_model_versions;
create policy ai_model_versions_write_system_admin on public.ai_model_versions
for all using (public.is_system_admin())
with check (public.is_system_admin());

alter table public.system_announcements enable row level security;
drop policy if exists system_announcements_read on public.system_announcements;
create policy system_announcements_read on public.system_announcements
for select using (auth.uid() is not null);

drop policy if exists system_announcements_write_system_admin on public.system_announcements;
create policy system_announcements_write_system_admin on public.system_announcements
for all using (public.is_system_admin())
with check (public.is_system_admin());

alter table public.company_registration_applications enable row level security;
drop policy if exists registration_insert_authenticated on public.company_registration_applications;
create policy registration_insert_authenticated on public.company_registration_applications
for insert with check (auth.uid() is not null);

drop policy if exists registration_read_admin on public.company_registration_applications;
create policy registration_read_admin on public.company_registration_applications
for select using (public.is_system_admin());

drop policy if exists registration_update_admin on public.company_registration_applications;
create policy registration_update_admin on public.company_registration_applications
for update using (public.is_system_admin())
with check (public.is_system_admin());

do $$
declare
  t text;
begin
  foreach t in array array[
    'brands','company_legal_documents','invitations','rule_configs','company_koc_relationships',
    'campaigns','campaign_milestones','campaign_scenarios','campaign_kocs','negotiation_offers',
    'koc_contracts','content_items','content_compliance_checks','approval_packets',
    'approval_decisions','approval_koc_decisions','approval_questions','approval_conditions',
    'sla_records','delegations','budget_requests','payments','brand_safety_flags',
    'risk_assignments','alert_dismissals','notifications','industry_memory',
    'campaign_actual_results','koc_performance_results','ai_datasets','ai_training_runs',
    'ai_predictions','prediction_deviations','audit_logs'
  ]
  loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists company_scope on public.%I', t);
    execute format(
      'create policy company_scope on public.%I for all using (public.can_access_company(company_id)) with check (public.can_access_company(company_id))',
      t
    );
  end loop;
end; $$;

create index if not exists idx_profiles_company_role on public.profiles(company_id, role);
create index if not exists idx_brands_company on public.brands(company_id);
create index if not exists idx_koc_profiles_platform on public.koc_profiles(platform);
create index if not exists idx_koc_profiles_categories on public.koc_profiles using gin(categories);
create index if not exists idx_campaigns_company_status on public.campaigns(company_id, status);
create index if not exists idx_campaigns_owner on public.campaigns(owner_id);
create index if not exists idx_campaign_kocs_campaign on public.campaign_kocs(campaign_id);
create index if not exists idx_campaign_kocs_koc on public.campaign_kocs(koc_id);
create index if not exists idx_content_items_campaign_status on public.content_items(campaign_id, status);
create index if not exists idx_approval_packets_company_status on public.approval_packets(company_id, status);
create index if not exists idx_approval_packets_campaign on public.approval_packets(campaign_id);
create index if not exists idx_approval_conditions_assigned on public.approval_conditions(assigned_to, status);
create index if not exists idx_budget_requests_company_status on public.budget_requests(company_id, status);
create index if not exists idx_payments_company_status on public.payments(company_id, status);
create index if not exists idx_risks_company_status on public.brand_safety_flags(company_id, status);
create index if not exists idx_notifications_user_read on public.notifications(user_id, read_at);
create index if not exists idx_ai_predictions_target on public.ai_predictions(target_table, target_id);
create index if not exists idx_audit_logs_company_created on public.audit_logs(company_id, created_at desc);

grant usage on schema public to anon, authenticated;
grant select, insert, update, delete on all tables in schema public to authenticated;
grant execute on function public.current_role() to authenticated;
grant execute on function public.current_company_id() to authenticated;
grant execute on function public.is_system_admin() to authenticated;
grant execute on function public.can_access_company(uuid) to authenticated;

commit;

