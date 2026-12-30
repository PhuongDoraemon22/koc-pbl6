// Isolated retraining workflow checks. Synthetic rows stay in disposable RAM.
import assert from 'node:assert/strict';
import {readFile,readdir} from 'node:fs/promises';
import {randomUUID as uuid} from 'node:crypto';
import {PGlite} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import {pgcrypto} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
process.on('uncaughtException',error=>{console.error(JSON.stringify({error:error.message,where:error.where,query:error.query,actual:error.actual,expected:error.expected},null,2));process.exit(1);});
const db=new PGlite({extensions:{pgcrypto}});
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const dir=new URL('../../../database/supabase/',import.meta.url);
for(const n of (await readdir(dir)).filter(n=>/^\d{3}.*\.sql$/.test(n)&&+n.slice(0,3)<=26&&![2,5].includes(+n.slice(0,3))).sort())await db.exec(await readFile(new URL(n,dir),'utf8'));
await db.exec(await readFile(new URL('026_ai_retraining_queue.sql',dir),'utf8'));
const company=uuid(),other=uuid(),actors={};
for(const id of [company,other])await db.query("insert into companies(id,name,status) values($1,'Retrain QA','active')",[id]);
for(const [key,role,cid] of [['admin','system_admin',null],['owner','marketing',company],['peer','marketing',company],['manager','marketing_manager',company],['business','business_admin',company],['foreign','marketing',other]]){
 const id=actors[key]=uuid();await db.query('insert into auth.users(id,email) values($1,$2)',[id,key+'@retrain-qa.invalid']);
 await db.query('update profiles set role=$2::app_role,company_id=$3,is_active=true where id=$1',[id,role,cid]);
}
const campaign=uuid(),foreignCampaign=uuid();
for(const [id,cid,owner] of [[campaign,company,actors.owner],[foreignCampaign,other,actors.foreign]])await db.query("insert into campaigns(id,company_id,owner_id,name,objective) values($1,$2,$3,'Fixture campaign','Fixture objective')",[id,cid,owner]);
async function rpc(actor,name,args={}){
 await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actors[actor]]);await db.exec('set role authenticated');
 try{return(await db.query(`select ${name}(${Object.keys(args).map((k,i)=>`${k}=>$${i+1}`).join(',')}) value`,Object.values(args))).rows[0].value;}
 finally{await db.exec('reset role');}
}
const fail=(fn,marker)=>assert.rejects(fn,e=>e.message.includes(marker));
const input={task:'content_category',campaign_id:campaign,reason:'Caption phân ngành cần được rà lại sau khi bổ sung dữ liệu.'};
for(const actor of ['admin','business'])await fail(()=>rpc(actor,'ai_retraining_create',{p_request:uuid(),p_data:input}),'workspace_forbidden');
for(const actor of ['foreign','peer'])await fail(()=>rpc(actor,'ai_retraining_create',{p_request:uuid(),p_data:input}),'workspace_record');
await fail(()=>rpc('owner','ai_retraining_create',{p_request:uuid(),p_data:{...input,source:'automatic'}}),'workspace_invalid');
await fail(()=>rpc('owner','ai_retraining_create',{p_request:uuid(),p_data:{...input,actual_id:uuid()}}),'workspace_invalid');
const key=uuid();let row=await rpc('owner','ai_retraining_create',{p_request:key,p_data:input});
assert.equal(row.source,'manual');assert.equal(row.threshold_verified,false);
assert.equal((await rpc('owner','ai_retraining_create',{p_request:key,p_data:input})).id,row.id);
await fail(()=>rpc('owner','ai_retraining_create',{p_request:key,p_data:{...input,reason:'Different request with reused command ID.'}}),'workspace_duplicate');
await fail(()=>rpc('owner','ai_retraining_create',{p_request:uuid(),p_data:input}),'ai_retrain_pending');
assert.equal((await rpc('foreign','ai_retraining_list')).total,0);
assert.equal((await rpc('peer','ai_retraining_list')).total,0);
assert.equal((await rpc('business','ai_retraining_list')).total,1);
assert.equal((await rpc('admin','ai_retraining_list')).total,1);
async function change(status,data={},actor='admin',version=row.updated_at,command=uuid()){
 return rpc(actor,'ai_retraining_command',{p_record:row.id,p_request:command,p_version:version,p_data:{status,...data}});
}
await fail(()=>change('in_review',{},'owner'),'workspace_forbidden');
await fail(()=>change('completed',{new_model_id:uuid(),note:'No training has occurred.'}),'ai_retrain_state');
await fail(()=>change('rejected',{note:'short'}),'workspace_invalid');
const before=row.updated_at;row=await change('in_review',{note:'Rà chất lượng nguồn và nhãn.'});
await fail(()=>change('training',{},'admin',before),'workspace_stale');
await fail(()=>change('cancelled',{},'owner'),'workspace_forbidden');
await fail(()=>change('training'),'ai_dataset_not_ready');
const dataset=uuid();
await db.query("insert into ai_datasets(id,name,version,created_by) values($1,'Fixture dataset','v1',$2)",[dataset,actors.admin]);
await db.query("insert into ai_dataset_snapshots(id,created_by,request_id,name,version,input,snapshot_digest,status) values($1,$2,$3,'Fixture dataset','v1','{}',$4,'ready')",[dataset,actors.admin,uuid(),'a'.repeat(64)]);
row=await change('training',{dataset_id:dataset,note:'Dataset fixture in disposable database only.'});
const old=uuid(),fresh=uuid();
const manifest={runtime:'koc-ai-v1',training_environment:'google_colab',datasets:[{kind:'approved_snapshot',id:dataset,snapshot_digest:'a'.repeat(64)}]};
for(const [id,date] of [[old,'2000-01-01'],[fresh,new Date().toISOString()]])await db.query("insert into ai_model_versions(id,name,version,task,status,manifest,trained_at) values($1,'Fixture model',$4,'content_category','evaluating',$2,$3)",[id,manifest,date,id]);
await fail(()=>change('completed',{new_model_id:old,note:'This model predates the request.'}),'ai_retrain_model');
await db.query("update ai_dataset_snapshots set status='revoked' where id=$1",[dataset]);
await fail(()=>change('completed',{new_model_id:fresh,note:'Dataset permission was revoked.'}),'ai_dataset_not_ready');
await db.query("update ai_dataset_snapshots set status='ready' where id=$1",[dataset]);
const finishCommand=uuid(),finishVersion=row.updated_at,finishData={new_model_id:fresh,note:'Kiểm fixture model và ghi nhận kết quả; không kích hoạt tự động.'};
row=await change('completed',finishData,'admin',finishVersion,finishCommand);
assert.equal((await change('completed',finishData,'admin',finishVersion,finishCommand)).id,row.id);
assert.equal(row.new_model_id,fresh);
assert.equal((await db.query('select status from ai_model_versions where id=$1',[fresh])).rows[0].status,'evaluating');
await fail(()=>change('training'),'ai_retrain_state');
const history=(await rpc('owner','ai_retraining_list')).items[0].history;assert.equal(history.length,4);
let cancelled=await rpc('owner','ai_retraining_create',{p_request:uuid(),p_data:{...input,task:'er_forecast'}});
cancelled=await rpc('owner','ai_retraining_command',{p_record:cancelled.id,p_request:uuid(),p_version:cancelled.updated_at,p_data:{status:'cancelled'}});
assert.equal(cancelled.status,'cancelled');
await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actors.owner]);await db.exec('set role authenticated');
await fail(()=>db.query('select * from ai_retraining_requests'),'permission denied');
await fail(()=>db.query("update ai_retraining_requests set status='completed'"),'permission denied');
await db.exec('reset role');await db.exec("set role service_role");
await fail(()=>db.query("select ai_retraining_list('{}')"),'permission denied');await db.exec('reset role');
await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actors.admin]);
await db.query('update profiles set is_active=false where id=$1',[actors.owner]);
await fail(()=>rpc('owner','ai_retraining_create',{p_request:key,p_data:input}),'workspace_forbidden');
console.log('Retraining SQL passed: tenant/owner scope, replay, stale versions, manual review, source revocation, fresh model completion, no activation and no direct writes.');
await db.close();
