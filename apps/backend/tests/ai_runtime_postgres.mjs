// Disposable PostgreSQL: authorization, provenance, revocation and tenant boundaries.
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { randomUUID as uuid } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
import { seedAIDatasetSources } from './ai_dataset_fixture.mjs';

const db = new PGlite({ extensions: { pgcrypto } });
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;
create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const dir = new URL('../../../database/supabase/', import.meta.url);
for (const file of (await readdir(dir)).filter(f => /^\d{3}.*\.sql$/.test(f) && Number(f.slice(0,3)) <= 21 && ![2,5].includes(Number(f.slice(0,3)))).sort()) {
  try { await db.exec(await readFile(new URL(file,dir),'utf8')); }
  catch (error) { console.error('Migration failed:',file,error.message,error.where || ''); throw error; }
}
await db.exec(await readFile(new URL('021_ai_runtime.sql',dir),'utf8'));
const company = uuid(), otherCompany = uuid();
await db.query("insert into companies(id,name,status) values($1,'AI QA','active'),($2,'Other tenant','active')",[company,otherCompany]);
const actors = {};
for (const role of ['system_admin','marketing','marketing_manager','business_admin','other_marketing']) {
  const id = uuid(); actors[role] = id;
  await db.query('insert into auth.users(id,email) values($1,$2)',[id,role+'@ai-qa.invalid']);
  await db.query('update profiles set role=$2::app_role,company_id=$3,is_active=true where id=$1',[id,role === 'other_marketing' ? 'marketing' : role,role === 'system_admin' ? null : role === 'other_marketing' ? otherCompany : company]);
}
const fixture = await seedAIDatasetSources(db,actors.system_admin);
const campaign = uuid(), foreignCampaign = uuid();
await db.query("insert into campaigns(id,company_id,owner_id,name,objective,brief,status,total_budget_million,start_date,end_date) values($1,$2,$3,'Chiến dịch mỹ phẩm','Nhận biết','Chăm sóc da nhạy cảm','draft',20,current_date,current_date+10),($4,$5,$6,'Bí mật doanh nghiệp khác','Không được đọc','SECRET TENANT BRIEF','draft',20,current_date,current_date+10)",[campaign,company,actors.marketing,foreignCampaign,otherCompany,actors.other_marketing]);
async function rpc(name,args={},actor='marketing') {
  await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actors[actor]]);
  await db.exec('set role authenticated');
  try { return (await db.query(`select ${name}(${Object.keys(args).map((k,i)=>`${k}=>$${i+1}`).join(',')}) result`,Object.values(args))).rows[0].result; }
  finally { await db.exec('reset role'); }
}
const fail = (fn,marker) => assert.rejects(fn,e => e.message.includes(marker));
await fail(()=>rpc('ai_runtime_models',{p_admin:true}),'workspace_forbidden');
await fail(()=>rpc('ai_koc_corpus',{},'system_admin'),'workspace_forbidden');
await fail(()=>rpc('ai_koc_corpus',{p_campaign:foreignCampaign}),'workspace_record');
let corpus=await rpc('ai_koc_corpus',{p_campaign:campaign});
assert.equal(corpus.profiles.length,fixture.koc_ids.length);
assert.ok(!corpus.profiles.some(p=>p.id===fixture.demo));
assert.ok(corpus.profiles.every(p=>p.posts.length>0&&p.posts.every(post=>post.source_url.startsWith('https://www.tiktok.com/'))));
await db.query('insert into koc_preferences(user_id,koc_id,hidden) values($1,$2,true)',[actors.marketing,fixture.koc_ids[0]]);
corpus=await rpc('ai_koc_corpus',{});
assert.equal(corpus.profiles.length,fixture.koc_ids.length-1);
assert.ok(!corpus.profiles.some(p=>p.id===fixture.koc_ids[0]));
assert.equal((await rpc('ai_koc_corpus',{p_ids:[]})).profiles.length,0);
const memory=await rpc('ai_memory_documents');
assert.deepEqual(memory.map(c=>c.id),[campaign]);
assert.ok(!JSON.stringify(memory).includes('SECRET TENANT BRIEF'));
// A private demo quote must not become a fact about a real public creator.
await db.query("select set_config('request.jwt.claim.sub','',false)");
await db.query('insert into campaign_kocs(company_id,campaign_id,koc_id,quoted_fee_million) values($1,$2,$3,3)',[company,campaign,fixture.koc_ids[1]]);
let quoted=await rpc('ai_koc_corpus',{p_campaign:campaign,p_ids:[fixture.koc_ids[1]]});
assert.equal(quoted.profiles[0].fee_million,3);
await db.query("update companies set metadata=metadata||'{\"is_demo\":true}' where id=$1",[company]);
quoted=await rpc('ai_koc_corpus',{p_campaign:campaign,p_ids:[fixture.koc_ids[1]]});
assert.equal(quoted.profiles[0].fee_million,null);
assert.equal((await rpc('ai_memory_documents'))[0].is_demo,true);
await fail(()=>rpc('ai_assistance_log',{p_task:'memory',p_campaign:foreignCampaign,p_models:{},p_summary:{}}),'workspace_record');
await rpc('ai_assistance_log',{p_task:'memory',p_campaign:campaign,p_models:{encoder:'E5'},p_summary:{source_count:1}});

const manifest={runtime:'koc-ai-v1',task:'sentiment',run_id:'qa-sentiment-1',algorithm:'tfidf_char_logistic_regression',
  trained_at:new Date().toISOString(),data_kind:'public_research_dataset',quality_tier:'pilot',
  datasets:[{kind:'public_research_dataset',source_url:'https://example.invalid/research',license_note:'Synthetic fixture, tests only'}],
  evaluation:{test:{macro_f1:0.8}},training_environment:'test',artifact_schema:'koc-ai-text-v1'};
await fail(()=>rpc('ai_runtime_register',{p_manifest:manifest,p_sha256:'a'.repeat(64)}),'workspace_forbidden');
await fail(()=>rpc('ai_runtime_register',{p_manifest:{...manifest,data_kind:'synthetic_smoke_test'},p_sha256:'a'.repeat(64)},'system_admin'),'workspace_invalid');
let registered=await rpc('ai_runtime_register',{p_manifest:manifest,p_sha256:'a'.repeat(64)},'system_admin');
assert.equal(registered.status,'evaluating');
assert.equal((await rpc('ai_runtime_register',{p_manifest:manifest,p_sha256:'a'.repeat(64)},'system_admin')).id,registered.id);
await fail(()=>rpc('ai_runtime_register',{p_manifest:manifest,p_sha256:'b'.repeat(64)},'system_admin'),'workspace_duplicate');
await fail(()=>rpc('ai_runtime_activate',{p_model:registered.id,p_active:true,p_allow_pilot:false},'system_admin'),'workspace_invalid');
await rpc('ai_runtime_activate',{p_model:registered.id,p_active:true,p_allow_pilot:true},'system_admin');
assert.equal((await rpc('ai_runtime_models')).length,1);
const newer=await rpc('ai_runtime_register',{p_manifest:{...manifest,run_id:'qa-sentiment-2'},p_sha256:'c'.repeat(64)},'system_admin');
await rpc('ai_runtime_activate',{p_model:newer.id,p_active:true,p_allow_pilot:true},'system_admin');
assert.deepEqual((await rpc('ai_runtime_models')).map(m=>m.id),[newer.id]);

const dataset=uuid();
await db.query("insert into ai_datasets(id,name,version,created_by) values($1,'Snapshot QA','v1',$2)",[dataset,actors.system_admin]);
await db.query("insert into ai_dataset_snapshots(id,created_by,request_id,name,version,input,snapshot_digest,status) values($1,$2,$3,'Snapshot QA','v1','{}',$4,'ready')",[dataset,actors.system_admin,uuid(),'d'.repeat(64)]);
const categoryManifest={...manifest,task:'content_category',run_id:'qa-category-1',data_kind:'approved_snapshot',datasets:[{kind:'approved_snapshot',id:dataset,snapshot_digest:'d'.repeat(64)}]};
const category=await rpc('ai_runtime_register',{p_manifest:categoryManifest,p_sha256:'e'.repeat(64)},'system_admin');
await rpc('ai_runtime_activate',{p_model:category.id,p_active:true,p_allow_pilot:true},'system_admin');
assert.equal((await rpc('ai_runtime_models')).length,2);
await db.query("update ai_dataset_snapshots set status='revoked' where id=$1",[dataset]);
assert.deepEqual((await rpc('ai_runtime_models')).map(m=>m.id),[newer.id]);
assert.equal((await rpc('ai_runtime_models',{p_admin:true},'system_admin')).find(m=>m.id===category.id).sources_ready,false);
await fail(()=>rpc('ai_runtime_activate',{p_model:category.id,p_active:true,p_allow_pilot:true},'system_admin'),'ai_dataset_not_ready');
await db.query('update profiles set is_active=false where id=$1',[actors.marketing]);
await fail(()=>rpc('ai_memory_documents'),'workspace_forbidden');
console.log('AI runtime PostgreSQL: migration, roles, sources, revocation and tenant isolation passed.');
await db.close();
