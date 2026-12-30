// End-to-end workflow in disposable PostgreSQL. Never connects to Supabase.
import assert from 'node:assert/strict';
import { readFile, readdir, mkdir, writeFile } from 'node:fs/promises';
import { randomUUID as uuid } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
import { lifecycleSteps } from '../../web/static/js/marketing/lifecycle.js';
process.on('uncaughtException', error => { console.error(JSON.stringify({error:error.message,where:error.where,query:error.query})); process.exit(1); });
const db = new PGlite({ extensions:{pgcrypto} });
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;
create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const directory = new URL('../../../database/supabase/',import.meta.url);
for (const name of (await readdir(directory)).filter(n=>/^\d{3}.*\.sql$/.test(n)&&Number(n.slice(0,3))<=21&&![2,5].includes(Number(n.slice(0,3)))).sort()) await db.exec(await readFile(new URL(name,directory),'utf8'));
const company=uuid(),foreign=uuid(),campaign=uuid(),actors={},checks=[];
await db.query("insert into companies(id,name,status) values($1,'Disposable lifecycle','active'),($2,'Other tenant','active')",[company,foreign]);
for (const role of ['marketing','marketing_manager','business_admin','foreign']) {
  actors[role]=uuid();
  await db.query('insert into auth.users(id,email) values($1,$2)',[actors[role],`${role}@lifecycle.invalid`]);
  await db.query('update profiles set role=$2::app_role,company_id=$3,is_active=true where id=$1',[actors[role],role==='foreign'?'marketing':role,role==='foreign'?foreign:company]);
}
await db.query('update rule_configs set high_approval_threshold_million=10,payment_approval_threshold_million=1 where company_id=$1',[company]);
await db.query(`insert into campaigns(id,company_id,owner_id,name,objective,brief,status,total_budget_million,reserve_budget_million,start_date,end_date,kpi,metadata)
values($1,$2,$3,'Synthetic lifecycle fixture','Kiểm thử vòng đời','Brief chỉ dùng kiểm thử trong bộ nhớ','draft',50,5,'2026-01-01','2026-01-31','{"target_content_count":3}','{"test_only":true,"exclude_from_ai_training":true,"planning":{"koc_percent":70}}')`,[campaign,company,actors.marketing]);
async function rpc(role,name,params={}) {
  await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actors[role]]);
  await db.exec('set role authenticated');
  try {return (await db.query(`select ${name}(${Object.keys(params).map((key,i)=>`${key}=>$${i+1}`).join(',')}) result`,Object.values(params))).rows[0].result;}
  finally {await db.exec('reset role');}
}
const flow = (role='marketing')=>rpc(role,'manual_workspace',{p_campaign:campaign});
async function command(action,payload={},role='marketing',extra={}) {
  const current=await flow(role);
  const name=['actual_save','performance_add','results_import','content_schedule','content_bulk_submit','brief_bulk_sent','budget_group_set','risk_create'].includes(action)?'campaign_extra_command':action.startsWith('scenario_')?'campaign_scenario_command':'campaign_command';
  try { return await rpc(role,name,{p_campaign:campaign,p_action:action,p_request:uuid(),p_version:current.campaign.updated_at,p_data:payload,...extra}); }
  catch (error) { error.message=`${action} (${role}): ${error.message}`; throw error; }
}
async function denied(fn,marker) {await assert.rejects(fn,error=>error.message.includes(marker));checks.push(marker);}
await denied(()=>flow('foreign'),'campaign_not_found');
await command('transition',{status:'planning'});
await command('scenario_save',{name:'Phương án kiểm thử',description:'Synthetic only',estimated_cost_million:50,koc_percent:70,ads_percent:15,large_count:0,medium_count:0,micro_count:3,platform:'TikTok',format:'Video ngắn',large_fee_million:null,medium_fee_million:null,micro_fee_million:2,production_cost_million:0,cost_source:'Disposable known fixture costs'});
await command('scenario_select',{id:(await flow()).scenarios[0].id});
const creators=[];
for (let i=0;i<3;i++) {
  const id=uuid();creators.push(id);
  await db.query("select set_config('request.jwt.claim.sub','',false)");
  await db.query(`insert into koc_profiles(id,display_name,handle,platform,follower_count,avg_fee_million,metadata) values($1,$2,$3,'TikTok',20000,2,'{"test_only":true,"exclude_from_ai_training":true}')`,[id,`KOC fixture ${i}`,`fixture.lifecycle.${i}`]);
}
const version=(await flow()).campaign.updated_at,request=uuid();
const batch={p_action:'shortlist_bulk',p_request:request,p_version:version,p_campaign:campaign,p_data:{ids:creators,group_type:'main',notes:'Fixture recommendation accepted by user'}};
await rpc('marketing','koc_command',batch);
await rpc('marketing','koc_command',batch);
assert.equal((await flow()).kocs.length,3,'Retry must not duplicate shortlist');
await command('transition',{status:'koc_search'});
await command('transition',{status:'shortlisted'});
await command('transition',{status:'negotiating'});
for (const row of (await flow()).kocs) {
  await command('offer_add',{campaign_koc_id:row.id,from_party:'koc',amount_million:2,deliverables:'Một video fixture',deadline:'2026-01-10',note:'Synthetic quote'});
  await command('fee_finalize',{campaign_koc_id:row.id,amount_million:2});
  await command('contract_save',{campaign_koc_id:row.id,deliverables:'Một video fixture',usage_channels:['TikTok'],usage_months:3,exclusive_industry:false,file_url:'https://example.invalid/disposable-contract.pdf'});
  const contract=(await flow()).contracts.find(item=>item.campaign_koc_id===row.id);
  await command('contract_stage',{id:contract.id,status:'sent'});
  await command('contract_stage',{id:contract.id,status:'signed'});
  await command('content_save',{campaign_koc_id:row.id,title:`Nội dung ${row.id}`,platform:'TikTok',brief:'Brief fixture cần kiểm tra',caption:'Nội dung kiểm thử #QuangCao',file_url:'',publish_date:'2026-01-15',publish_time:'09:00'});
  const item=(await flow()).content.find(item=>item.campaign_koc_id===row.id);
  await command('brief_sent',{id:item.id});
  await command('content_stage',{id:item.id,status:'submitted',published_url:'',reason:''});
  await denied(()=>command('compliance_review',{id:item.id,decision:'passed',reason:'Self approval'}),'campaign_forbidden');
  await command('compliance_check',{id:item.id,disclosure:true,rights:true,claims:true});
  await command('compliance_review',{id:item.id,decision:'passed',reason:'Fixture reviewer checked evidence'},'marketing_manager');
  await command('payment_save',{campaign_koc_id:row.id,amount_million:1,label:'Tạm ứng fixture',due_date:'2026-01-10',is_final:false});
  const payment=(await flow()).payments.find(item=>item.campaign_koc_id===row.id);
  await command('payment_submit',{id:payment.id});
  await denied(()=>command('payment_decide',{id:payment.id,decision:'approve',reason:'Self approval'}),'campaign_forbidden');
  await command('payment_decide',{id:payment.id,decision:'approve',reason:'Fixture approval'},'marketing_manager');
  await command('payment_paid',{id:payment.id});
}
for (const key of ['utm','promotion','support','stock']) await command('check',{key,done:true});
await command('packet_submit');
const packet=(await flow()).approvals[0];
await denied(()=>command('packet_decide',{id:packet.id,decision:'approve',reason:'Self approval'}),'campaign_forbidden');
await command('packet_decide',{id:packet.id,decision:'approve',reason:'Fixture level one'},'marketing_manager');
assert.equal((await flow()).campaign.status,'waiting_high_approval');
await command('packet_decide',{id:packet.id,decision:'approve',reason:'Fixture high approval'},'business_admin');
await command('transition',{status:'running'});
await denied(()=>command('transition',{status:'completed'}),'campaign_not_ready');
for (const [index,item] of (await flow()).content.entries()) await command('content_stage',{id:item.id,status:'published',published_url:`https://www.tiktok.com/@fixture/video/76000000000000000${index}`,reason:''});
await command('transition',{status:'completed'});
await denied(()=>command('transition',{status:'analyzed'}),'campaign_not_ready');
const observation={measured_from:'2026-01-15',measured_to:'2026-01-22',source:'Synthetic measurement only in disposable QA',views:1000,engagements:50,clicks:20,orders:2,revenue_million:1,cost_million:2,attribution_method:'utm'};
await command('actual_save',observation);
for (const row of (await flow()).kocs) {
  await command('performance_add',{...observation,campaign_koc_id:row.id});
  await command('review_add',{campaign_koc_id:row.id,content_score:4,timeliness_score:5,communication_score:4,decision:'repeat',note:'Fixture review recorded'});
  await command('payment_save',{campaign_koc_id:row.id,amount_million:1,label:'Quyết toán fixture',due_date:'2026-01-31',is_final:true});
}
await command('transition',{status:'analyzed'});
await denied(()=>command('transition',{status:'closed'}),'campaign_not_ready');
for (const payment of (await flow()).payments.filter(item=>item.status==='planned')) {
  await command('payment_submit',{id:payment.id});
  await command('payment_decide',{id:payment.id,decision:'approve',reason:'Fixture final payment'},'marketing_manager');
  await command('payment_paid',{id:payment.id});
}
await command('transition',{status:'closed'});
const final=await flow();
assert.ok(lifecycleSteps(final).every(step=>step.done),'All eight lifecycle steps must reflect the completed transaction history');
await denied(()=>command('content_save',{title:'Change closed campaign',platform:'TikTok',brief:'x',caption:'x'}),'campaign_state');
const memory=await rpc('marketing','ai_memory_documents');
assert.equal(memory[0].id,campaign);assert.equal(memory[0].results.length,1);
assert.ok(final.relationships.some(row=>row.stage==='partner'),'Reviews feed company CRM');
const output=new URL('../../../test-results/marketing-lifecycle/',import.meta.url);
await mkdir(output,{recursive:true});
await writeFile(new URL('report.json',output),JSON.stringify({fixture_only:true,status:final.campaign.status,kocs:final.kocs.length,content:final.content.length,paid:final.payments.filter(p=>p.status==='paid').length,lifecycle_steps:lifecycleSteps(final),guards:checks},null,2));
console.log(JSON.stringify({closed:true,lifecycle_steps:8,kocs:3,published:3,payments_paid:6,guards:checks.length,fixture_only:true}));
await db.close();
