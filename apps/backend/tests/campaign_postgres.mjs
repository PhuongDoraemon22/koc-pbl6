// JSON-line bridge used only by isolated browser QA. No network or persistent database.
import { createInterface } from 'node:readline';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
const db = new PGlite({ extensions: { pgcrypto } });
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;
 create schema auth;create schema storage;create schema extensions;
 create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
 create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
 grant usage on schema auth to authenticated;
 create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
for (const file of [
  '001_init_schema.sql',
  '003_auth_onboarding.sql',
  '004_member_invitations.sql',
  '006_campaign_workflows.sql',
  '007_role_workspaces.sql',
  '008_manual_business_workflows.sql',
  '009_marketing_home.sql',
  '010_campaign_parity.sql',
  '011_scenario_workbench.sql',
  '012_koc_workspace.sql',
  '013_koc_metrics.sql',
  '014_business_completion.sql',
  '015_koc_data_import.sql',
  '016_koc_scans.sql',
  '017_koc_discovery.sql',
  '018_koc_collections.sql',
  '019_ai_dataset_workspace.sql',
  '020_ai_dataset_profile_labels.sql',
  '021_ai_runtime.sql',
])
  await db.exec(
    await readFile(
      new URL(`../../../database/supabase/${file}`, import.meta.url),
      'utf8',
    ),
  );
const lines = createInterface({ input: process.stdin });
console.log(JSON.stringify({ ready: true }));
for await (const line of lines) {
  try {
    const message = JSON.parse(line);
    let result;
    if (message.prepare_ai_runtime) {
      const { seedAIRuntime } = await import('./ai_runtime_fixture.mjs');
      result = await seedAIRuntime(db, message.prepare_ai_runtime);
    } else if (message.prepare_ai_dataset) {
      const { seedAIDatasetSources } = await import('./ai_dataset_fixture.mjs');
      result = await seedAIDatasetSources(db, message.prepare_ai_dataset);
    } else if (message.init) {
      const { profile, campaigns } = message.init;
      await db.query(
        "insert into companies(id,name,status) values($1,'Browser SQL QA','active')",
        [profile.company_id],
      );
      const actors = [
        { ...profile, role: 'marketing' },
        ...['marketing_manager', 'business_admin'].map((role) => ({
          id: randomUUID(),
          email: `${role}@qa.test`,
          full_name: role,
          role,
        })),
      ];
      for (const actor of actors) {
        await db.query(
          'insert into auth.users(id,email,email_confirmed_at) values($1,$2,now())',
          [actor.id, actor.email],
        );
        await db.query(
          'update profiles set company_id=$2,role=$3::app_role,full_name=$4 where id=$1',
          [actor.id, profile.company_id, actor.role, actor.full_name],
        );
      }
      for (const c of campaigns)
        await db.query(
          'insert into campaigns(id,company_id,owner_id,name,objective,brief,status,total_budget_million,reserve_budget_million,start_date,end_date,kpi,metadata) values($1,$2,$3,$4,$5,$6,$7::campaign_status,$8,$9,$10,$11,$12,$13)',
          [
            c.id,
            profile.company_id,
            profile.id,
            c.name,
            c.objective,
            c.brief,
            c.status,
            c.total_budget_million,
            c.reserve_budget_million,
            c.start_date,
            c.end_date,
            c.kpi,
            c.metadata,
          ],
        );
      await db.query(
        'insert into rule_configs(company_id) values($1) on conflict (company_id) do nothing',
        [profile.company_id],
      );
      result = { actors };
    } else if (message.prepare_kocs) {
      await db.query("select set_config('request.jwt.claim.sub','',false)");
      const rows = [];
      for (let i = 1; i <= 14; i++) {
        const id = randomUUID();
        await db.query(
          'insert into koc_profiles(id,display_name,handle,profile_url,platform,categories,region,follower_count,avg_fee_million,engagement_rate,audience,content_stats,metadata) values($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)',
          [
            id,
            `KOC QA ${i}`,
            `@qa_${i}`,
            i === 14 ? 'javascript:alert(1)' : 'https://example.org/profile',
            i % 2 ? 'TikTok' : 'Instagram',
            ['KOC kiểm thử'],
            'Đà Nẵng',
            i * 60000,
            i === 1 ? null : i,
            i,
            i === 1
              ? {}
              : {
                  gender: { female: 80, male: 20 },
                  age: { '18-24': 50, '25-34': 30 },
                  regions: { 'Đà Nẵng': 60 },
                  interests: { 'Sáng tạo': 80 },
                  activity: { '20h': 90 },
                },
            {
              posts: [
                {
                  title: 'Nội dung chỉ trong QA',
                  url: 'https://example.org/post',
                  views: 123,
                  engagements: 12,
                },
              ],
            },
            {
              test_only: true,
              exclude_from_ai_training: true,
              tone: 'Tự nhiên',
              source: 'PostgreSQL trong RAM',
            },
          ],
        );
        rows.push(
          (await db.query('select * from koc_profiles where id=$1', [id]))
            .rows[0],
        );
        if (i <= 3)
          await db.query(
            "insert into koc_post_observations(koc_id,post_key,published_at,observed_at,views,likes,comments,shares,saves,source) values($1,'qa-post',now()-interval '7 days',now(),10000,600,120,40,20,'Disposable browser QA')",
            [id],
          );
      }
      result = rows;
    } else if (message.prepare_manual) {
      await db.query("select set_config('request.jwt.claim.sub','',false)");
      const system = {
        id: randomUUID(),
        company_id: null,
        role: 'system_admin',
        full_name: 'Admin QA',
        email: 'system@qa.test',
        is_active: true,
      };
      await db.query('insert into auth.users(id,email) values($1,$2)', [
        system.id,
        system.email,
      ]);
      await db.query(
        "update profiles set role='system_admin',company_id=null,full_name=$2 where id=$1",
        [system.id, system.full_name],
      );
      const koc = randomUUID();
      await db.query(
        'insert into koc_profiles(id,display_name,metadata) values($1,\'KOC chỉ trong PostgreSQL tạm\',\'{"test_only":true,"exclude_from_ai_training":true}\')',
        [koc],
      );
      result = { system, koc };
    } else if (message.collection_due) {
      await db.exec(
        "update koc_collections set next_poll_at=now()-interval '1 second'",
      );
      result = true;
    } else {
      await db.query("select set_config('request.jwt.claim.sub',$1,false)", [
        message.actor,
      ]);
      await db.exec(
        message.worker ? 'set role service_role' : 'set role authenticated',
      );
      try {
        const allowed = [
          'campaign_workspace',
          'campaign_command',
          'campaign_portfolio',
          'role_workspace',
          'workspace_command',
          'manual_workspace',
          'manual_koc_directory',
          'weekly_report',
          'marketing_home',
          'campaign_strategy_command',
          'campaign_scenario_command',
          'koc_hub',
          'koc_profile_workspace',
          'koc_metric_inputs',
          'campaign_extra_command',
          'campaign_strategy_v2',
          'brand_command',
          'audit_search',
          'audit_record',
          'koc_command',
          'koc_import_prepare',
          'koc_import_detail',
          'koc_import_decide',
          'koc_import_catalog',
          'koc_scan_list',
          'koc_scan_create',
          'koc_scan_claim',
          'koc_scan_update',
          'koc_discovery_create',
          'koc_discovery_list',
          'koc_discovery_finish',
          'koc_candidate_command',
          'koc_collection_list',
          'koc_collection_create',
          'koc_collection_decide',
          'koc_collection_summary',
          'koc_collection_claim',
          'koc_collection_step',
          'ai_dataset_audit',
          'ai_dataset_list',
          'ai_dataset_create',
          'ai_dataset_detail',
          'ai_dataset_command',
          'ai_dataset_export',
          'ai_runtime_models',
          'ai_runtime_register',
          'ai_runtime_activate',
          'ai_koc_corpus',
          'ai_memory_documents',
          'ai_assistance_log',
        ];
        if (!allowed.includes(message.name))
          throw new Error('Unsupported test RPC');
        const params = message.params || {},
          keys = Object.keys(params);
        // Names are fixed by production service; values remain SQL parameters.
        if (keys.some((key) => !/^p_[a-z_][a-z0-9_]*$/.test(key)))
          throw new Error('Invalid argument');
        result = (
          await db.query(
            `select ${message.name}(${keys.map((k, i) => `${k} => $${i + 1}`).join(',')}) as data`,
            Object.values(params),
          )
        ).rows[0].data;
      } finally {
        await db.exec('reset role');
      }
    }
    console.log(JSON.stringify({ data: result }));
  } catch (error) {
    console.log(
      JSON.stringify({ error: error.message, code: error.code || '' }),
    );
  }
}
await db.close();
