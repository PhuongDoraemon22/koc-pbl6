// All history here is synthetic and confined to a disposable RAM database.
import assert from 'node:assert/strict';
import {readFile,readdir} from 'node:fs/promises';
import {randomUUID as uuid} from 'node:crypto';
import {PGlite} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import {pgcrypto} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
process.on('uncaughtException',e=>{console.error(JSON.stringify({error:e.message,where:e.where,query:e.query,actual:e.actual,expected:e.expected},null,2));process.exit(1);});
const db=new PGlite({extensions:{pgcrypto}});
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const dir=new URL('../../../database/supabase/',import.meta.url);
for(const name of (await readdir(dir)).filter(n=>/^\d{3}.*\.sql$/.test(n)&&+n.slice(0,3)<=27&&![2,5].includes(+n.slice(0,3))).sort())await db.exec(await readFile(new URL(name,dir),'utf8'));
await db.exec(await readFile(new URL('027_ai_monitoring.sql',dir),'utf8'));
const admin=uuid(),owner=uuid(),peer=uuid(),foreign=uuid(),companies={};
for(const name of ['mape','coverage','missing','small','zero','foreign']){
 const id=companies[name]=uuid();await db.query("insert into companies(id,name,status) values($1,$2,'active')",[id,'Monitoring fixture '+name]);
}
for(const [id,role,company] of [[admin,'system_admin',null],[owner,'marketing',companies.mape],[peer,'marketing',companies.mape],[foreign,'marketing',companies.foreign]]){
 await db.query('insert into auth.users(id,email) values($1,$2)',[id,id+'@monitoring.invalid']);
 await db.query('update profiles set role=$2::app_role,company_id=$3,is_active=true where id=$1',[id,role,company]);
}
const model=uuid(),version='monitoring-fixture-v1';
await db.query("insert into ai_model_versions(id,name,version,task,status,manifest,trained_at) values($1,'Fixture only',$2,'er_forecast','active',$3,now()-interval '90 days')",[model,version,{runtime:'koc-ai-v1',training_environment:'google_colab'}]);
async function rpc(actor,name,args={}){
 await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actor]);await db.exec('set role authenticated');
 try{return(await db.query(`select ${name}(${Object.keys(args).map((k,i)=>`${k}=>$${i+1}`).join(',')}) value`,Object.values(args))).rows[0].value;}
 finally{await db.exec('reset role');}
}
async function privateRpc(name,args={}){
 await db.exec('set role service_role');
 try{return(await db.query(`select ${name}(${Object.keys(args).map((k,i)=>`${k}=>$${i+1}`).join(',')}) value`,Object.values(args))).rows[0].value;}
 finally{await db.exec('reset role');}
}
const fail=(fn,marker)=>assert.rejects(fn,e=>e.message.includes(marker));
const kocs=[];
for(let i=0;i<5;i++){const id=uuid();kocs.push(id);await db.query("insert into koc_profiles(id,display_name,platform,handle,follower_count) values($1,'Fixture KOC','TikTok',$2,5000)",[id,'fixture'+i]);}
const campaigns={},members={};
for(const [kind,cid] of Object.entries(companies)){
 const c=campaigns[kind]=uuid();members[kind]=[];
 await db.query("insert into campaigns(id,company_id,owner_id,name,objective,metadata) values($1,$2,$3,'RAM fixture','Synthetic history for SQL tests only','{}')",[c,cid,kind==='foreign'?foreign:owner]);
 for(const koc of kocs){const id=uuid();members[kind].push(id);await db.query('insert into campaign_kocs(id,campaign_id,koc_id,company_id) values($1,$2,$3,$4)',[id,c,koc,cid]);}
}
const epoch=(await db.query("select date_trunc('week',now() at time zone 'Asia/Ho_Chi_Minh')::date-7 w")).rows[0].w;
function day(value,offset){return new Date(new Date(value).valueOf()+offset*86400000).toISOString().slice(0,10);}
async function seed(kind,weeks,n,prediction=10,actual=20){
 for(const index of weeks)for(let i=0;i<n;i++){
  const from=day(epoch,-7*index),to=day(from,6),created=day(from,-1)+'T00:00:00Z',pid=uuid(),event=uuid();
  await db.query("insert into ai_assistance_events(id,company_id,actor_id,campaign_id,task,model_versions,created_at) values($1,$2,$3,$4,'forecast',$5,$6)",[event,companies[kind],owner,campaigns[kind],{er_forecast:version},created]);
  await db.query("insert into ai_forecast_snapshots(id,company_id,campaign_id,campaign_koc_id,model_id,event_id,metric,prediction,lower_bound,upper_bound,measured_from,measured_to,features_as_of,features,created_at) values($1,$2,$3,$4,$5,$6,'er_percent',$7,$8,$9,$10,$11,$12,'{}',$12)",[pid,companies[kind],campaigns[kind],members[kind][i],model,event,prediction,prediction===10?9:20.1,prediction===10?11:20.2,from,to,created]);
  await db.query("insert into koc_performance_results(company_id,campaign_koc_id,views,likes,comments,shares,saves,source,measured_from,measured_to,created_at,created_by) values($1,$2,100,$3,0,0,0,'RAM fixture source',$4,$5,$6,$7)",[companies[kind],members[kind][i],actual,from,to,day(to,1)+'T00:00:00Z',owner]);
 }
}
await seed('mape',[0,1,2],5);
await seed('coverage',[0,1,2,3],5,20.1,20);
await seed('missing',[0,2,3],5);
await seed('small',[0,1,2,3],4);
await seed('zero',[0,1,2],5,10,0);
await fail(()=>rpc(owner,'ai_monitoring_tick'),'permission denied');
await fail(()=>rpc(admin,'ai_monitoring_record',{p_actor:owner,p_event:uuid(),p_rows:[]}), 'permission denied');
const tick=await privateRpc('ai_monitoring_tick');
assert.equal(tick.new_alerts,2);assert.equal(tick.new_requests,2);assert.equal(tick.automatic_training,false);
const requests=(await db.query('select * from ai_retraining_requests order by company_id')).rows;
assert(requests.every(r=>r.source==='automatic'&&r.threshold_verified===true&&r.status==='requested'&&r.base_model_id===model));
assert.deepEqual(new Set(requests.map(r=>r.company_id)),new Set([companies.mape,companies.coverage]));
const again=await privateRpc('ai_monitoring_tick');assert.deepEqual(again,{paired_outcomes:0,new_alerts:0,new_requests:0,automatic_training:false});
const adminData=await rpc(admin,'ai_monitoring_list',{p_company:companies.mape});
assert.equal(adminData.weeks.length,3);assert(adminData.weeks.every(w=>w.mape===.5&&w.bias===1&&w.coverage===0));
assert.equal(adminData.alerts.length,1);assert.equal(adminData.items.length,15);assert(!('features' in adminData.items[0]));
assert.equal((await rpc(peer,'ai_monitoring_list')).items.length,0);
assert.equal((await rpc(peer,'ai_monitoring_list')).weeks.length,0);
assert.equal((await rpc(foreign,'ai_monitoring_list')).items.length,0);
await fail(()=>rpc(owner,'ai_monitoring_list',{p_company:companies.coverage}),'workspace_forbidden');
assert.equal((await rpc(admin,'ai_retraining_list')).automatic_requests_enabled,true);
const policy={deviation_threshold:.09,mape_threshold:.10,coverage_threshold:.70,min_weekly_samples:5};
const command=uuid();const saved=await rpc(admin,'ai_monitoring_policy_save',{p_request:command,p_company:companies.mape,p_version:null,p_data:policy});
assert.deepEqual(await rpc(admin,'ai_monitoring_policy_save',{p_request:command,p_company:companies.mape,p_version:null,p_data:policy}),saved);
await fail(()=>rpc(admin,'ai_monitoring_policy_save',{p_request:uuid(),p_company:companies.mape,p_version:null,p_data:policy}),'workspace_stale');
await fail(()=>rpc(owner,'ai_monitoring_policy_save',{p_request:uuid(),p_company:companies.mape,p_version:saved.updated_at,p_data:policy}),'workspace_forbidden');
await db.exec('set role authenticated');
await fail(()=>db.query('select * from ai_forecast_snapshots'),'permission denied');
await fail(()=>db.query("update ai_forecast_outcomes set actual_value=1"),'permission denied');await db.exec('reset role');
// Real-time capture only accepts future seven-day non-demo campaigns and only
// through the server role. A repeated request cannot replace a frozen forecast.
const future=uuid(),futureMember=uuid(),event=uuid();
await db.query("insert into campaigns(id,company_id,owner_id,name,objective,start_date,end_date,metadata) values($1,$2,$3,'Future fixture','Fixture',current_date+2,current_date+8,'{}')",[future,companies.mape,owner]);
await db.query('insert into campaign_kocs(id,campaign_id,koc_id,company_id) values($1,$2,$3,$4)',[futureMember,future,kocs[0],companies.mape]);
await db.query("insert into ai_assistance_events(id,company_id,actor_id,campaign_id,task,model_versions) values($1,$2,$3,$4,'forecast',$5)",[event,companies.mape,owner,future,{er_forecast:version}]);
const data={koc_id:kocs[0],model_id:model,prediction:10,lower:5,upper:15,features_as_of:new Date().toISOString(),features:{historical_post_count:10}};
assert.equal((await privateRpc('ai_monitoring_record',{p_actor:owner,p_event:event,p_rows:[data]})).recorded,1);
assert.equal((await privateRpc('ai_monitoring_record',{p_actor:owner,p_event:event,p_rows:[{...data,prediction:11}]})).recorded,0);
await db.query("update campaigns set metadata='{"+'"is_demo":true'+"}' where id=$1",[future]);
await fail(()=>privateRpc('ai_monitoring_record',{p_actor:owner,p_event:event,p_rows:[data]}),'ai_monitoring_demo');
assert.equal((await db.query('select status from ai_model_versions where id=$1',[model])).rows[0].status,'active');
console.log('Monitoring SQL passed: exact frozen periods, zero-safe metrics, 3/4 consecutive weeks, minimum support, replay, tenant scope, private capture, policy audit, no training/activation.');
await db.close();
