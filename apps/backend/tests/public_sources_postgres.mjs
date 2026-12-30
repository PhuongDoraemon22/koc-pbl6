// Public source provenance, permissions and the unchanged reviewed commit path.
import assert from 'node:assert/strict';
import {readFile,readdir} from 'node:fs/promises';
import {randomUUID as uuid} from 'node:crypto';
import {PGlite} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import {pgcrypto} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
const db=new PGlite({extensions:{pgcrypto}});
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;
create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const dir=new URL('../../../database/supabase/',import.meta.url);
for(const name of (await readdir(dir)).filter(n=>/^\d{3}.*\.sql$/.test(n)&&+n.slice(0,3)<=25&&![2,5].includes(+n.slice(0,3))).sort())await db.exec(await readFile(new URL(name,dir),'utf8'));
await db.exec(await readFile(new URL('022_public_tiktok_sources.sql',dir),'utf8'));
await db.exec(await readFile(new URL('023_multisector_training.sql',dir),'utf8'));
await db.exec(await readFile(new URL('024_public_source_refresh.sql',dir),'utf8'));
await db.exec(await readFile(new URL('025_ai_source_coverage.sql',dir),'utf8'));
const admin=uuid(),marketing=uuid(),company=uuid();
await db.query("insert into companies(id,name,status) values($1,'Free source QA','active')",[company]);
for(const [id,role] of [[admin,'system_admin'],[marketing,'marketing']]){
 await db.query('insert into auth.users(id,email) values($1,$2)',[id,role+'@free-qa.invalid']);
 await db.query('update profiles set role=$2::app_role,company_id=$3,is_active=true where id=$1',[id,role,role==='system_admin'?null:company]);
}
async function rpc(name,args={},actor=admin){
 await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actor]);await db.exec('set role authenticated');
 try{return(await db.query(`select ${name}(${Object.keys(args).map((k,i)=>`${k}=>$${i+1}`).join(',')}) result`,Object.values(args))).rows[0].result;}
 finally{await db.exec('reset role');}
}
const observed=new Date(Date.now()-60000).toISOString(),published=new Date(Date.now()-86400000).toISOString();
function payload(provider='tiktok/public-web',suffix='1'){
 const post='75000000000000000'+suffix,handle='public.qa.'+suffix,id='70000000000000000'+suffix;
 return{schema_version:1,provider,file_name:'public-videos.json',file_sha256:'a'.repeat(64),observed_at:observed,category:'Nhà bếp',
  source_url:provider==='tiktok/public-web'?'https://www.tiktok.com':'https://console.apify.com/actors/runs/QA12345',input_rows:1,warnings:[],
  profiles:[{platform_user_id:id,handle,display_name:'Kênh công khai QA '+suffix,bio:'Review đồ dùng tiếng Việt',profile_url:'https://www.tiktok.com/@'+handle,follower_count:20000}],
  posts:[{platform_user_id:id,post_key:post,published_at:published,source_url:'https://www.tiktok.com/@'+handle+'/video/'+post,caption:'Trải nghiệm dụng cụ nhà bếp tiện lợi.',views:1000,likes:30,comments:3,shares:2,saves:1}]};
}
const fail=(fn,marker)=>assert.rejects(fn,e=>e.message.includes(marker));
await fail(()=>rpc('koc_import_prepare',{p_request:uuid(),p_data:payload()},marketing),'workspace_forbidden');
await fail(()=>rpc('koc_import_prepare',{p_request:uuid(),p_data:{...payload(),source_url:'https://evil.invalid'}}),'workspace_invalid');
await fail(()=>rpc('koc_import_prepare',{p_request:uuid(),p_data:{...payload(),source_url:'https://www.tiktok.com/?token=private'}}),'workspace_invalid');
for(const [provider,suffix] of [['tiktok/public-web','1'],['apify/clockworks-tiktok','2']]){
 const prepared=await rpc('koc_import_prepare',{p_request:uuid(),p_data:payload(provider,suffix)});
 assert.equal(prepared.provider,provider);assert.equal(prepared.status,'pending');
 await fail(()=>rpc('koc_import_decide',{p_batch:prepared.id,p_request:uuid(),p_version:prepared.updated_at,p_action:'commit',p_acknowledge:false}),'workspace_invalid');
 const committed=await rpc('koc_import_decide',{p_batch:prepared.id,p_request:uuid(),p_version:prepared.updated_at,p_action:'commit',p_acknowledge:true});
 assert.equal(committed.status,'committed');assert.equal(committed.observations_inserted,1);
 const koc=(await db.query('select * from koc_profiles where platform_user_id=$1',['70000000000000000'+suffix])).rows[0];
 assert.equal(koc.metadata.ingestion_provider,provider);assert.equal(koc.metadata.exclude_from_ai_training,true);
 const obs=(await db.query('select * from koc_profile_observations where koc_id=$1',[koc.id])).rows[0];assert.equal(obs.provider,provider);
 const post=(await db.query('select * from koc_post_observations where koc_id=$1',[koc.id])).rows[0];
 assert.ok(post.source.startsWith(provider==='tiktok/public-web'?'TikTok public web':'Apify / Clockworks'));
 assert.equal(post.exclude_from_ai_training,true);
 // A separate later reviewed batch for the same immutable creator is allowed.
 const refresh=payload(provider,suffix);refresh.observed_at=new Date(Date.now()-30000).toISOString();
 const again=await rpc('koc_import_prepare',{p_request:uuid(),p_data:refresh});
 assert.equal(again.status,'pending');
 assert.ok((await rpc('koc_import_catalog',{p_query:{search:koc.handle}})).items.some(i=>i.id===koc.id));
}
const archived=payload('tiktok/public-web','3');archived.posts[0].published_at=new Date(Date.now()-180*86400000).toISOString();
assert.equal((await rpc('koc_import_prepare',{p_request:uuid(),p_data:archived})).status,'pending');
await fail(()=>rpc('koc_import_prepare',{p_request:uuid(),p_data:{...archived,provider:'apify/clockworks-tiktok',source_url:''}}),'workspace_invalid');
const items=[],labels=['Ngành thử A','Ngành thử B'];
for(let label=0;label<2;label++)for(const [split,n] of [['train',5],['validation',1],['test',1]]){
 const suffix=String(10+items.length),data=payload('tiktok/public-web',suffix);
 data.posts=Array.from({length:n},(_,i)=>({...data.posts[0],post_key:data.posts[0].post_key+i,
 source_url:data.posts[0].source_url+i,caption:`Caption dữ liệu thử ${label} ${split} ${i} chỉ dùng kiểm thử`}));
 data.input_rows=n;
 const batch=await rpc('koc_import_prepare',{p_request:uuid(),p_data:data});
 await rpc('koc_import_decide',{p_batch:batch.id,p_request:uuid(),p_version:batch.updated_at,p_action:'commit',p_acknowledge:true});
 const koc=(await db.query('select id from koc_profiles where platform_user_id=$1',[data.profiles[0].platform_user_id])).rows[0];
 items.push(...data.posts.map(p=>({koc_id:koc.id,post_key:p.post_key,label:labels[label],split})));
}
const input={name:'Multi-industry QA',version:'v1',days:365,labels,items,annotation_note:'Synthetic fixture only; not real model training data.'};
await fail(()=>rpc('ai_dataset_create_reviewed',{p_request:uuid(),p_input:input},marketing),'workspace_forbidden');
const leaked=structuredClone(input);leaked.items[0].split='test';
await fail(()=>rpc('ai_dataset_create_reviewed',{p_request:uuid(),p_input:leaked}),'workspace_invalid');
const invented=structuredClone(input);invented.items[0].post_key='99999999999999999';
await fail(()=>rpc('ai_dataset_create_reviewed',{p_request:uuid(),p_input:invented}),'ai_dataset_size');
const request=uuid();let draft=await rpc('ai_dataset_create_reviewed',{p_request:request,p_input:input});
assert.equal(draft.status,'draft');assert.equal(draft.quality.can_approve,false);
assert.equal((await rpc('ai_dataset_create_reviewed',{p_request:request,p_input:input})).id,draft.id);
const bad=structuredClone(input);bad.version='v2';
await fail(()=>rpc('ai_dataset_create_reviewed',{p_request:request,p_input:bad}),'workspace_duplicate');
draft=await rpc('ai_dataset_command',{p_dataset:draft.id,p_request:uuid(),p_version:draft.updated_at,p_action:'label',p_payload:{items:draft.items.map(i=>({id:i.id,label:i.label,excluded:false}))}});
assert.equal(draft.quality.can_approve,true);assert.equal(draft.quality.split_method,'koc_stratified_v2');
draft=await rpc('ai_dataset_command',{p_dataset:draft.id,p_request:uuid(),p_version:draft.updated_at,p_action:'approve',p_payload:{acknowledge_rights:true,acknowledge_labels:true,rights_note:'Only synthetic fixture data for isolated tests.',rights_reference:'QA-only-fixtures'}});
assert.equal((await rpc('ai_dataset_export',{p_dataset:draft.id})).items.length,14);
const thin=structuredClone(input);thin.version='v3';thin.items=thin.items.filter((r,i)=>r.split!=='train'||[0,7].includes(i));
let limited=await rpc('ai_dataset_create_reviewed',{p_request:uuid(),p_input:thin});
limited=await rpc('ai_dataset_command',{p_dataset:limited.id,p_request:uuid(),p_version:limited.updated_at,p_action:'label',p_payload:{items:limited.items.map(i=>({id:i.id,label:i.label,excluded:false}))}});
assert.equal(limited.quality.can_approve,false);
// The industry filter runs before the bounded corpus selection. A creator
// outside an earlier arbitrary UUID slice must still be discoverable.
await fail(()=>rpc('ai_koc_corpus_filtered',{p_category:'Nhà bếp'},admin),'workspace_forbidden');
const filtered=await rpc('ai_koc_corpus_filtered',{p_category:'Nhà bếp',p_limit:1},marketing);
assert.equal(filtered.filter_before_limit,true);assert.equal(filtered.profiles.length,1);assert.ok(filtered.total_eligible>1);
const emptyFilter=await rpc('ai_koc_corpus_filtered',{p_category:'Nonexistent fixture industry'},marketing);
assert.equal(emptyFilter.profiles.length,0);assert.equal(emptyFilter.total_eligible,0);
console.log(JSON.stringify({public_source_provenance:true,legacy_apify_compatible:true,review_and_role_guards:true,migration_idempotent:true,source_linked_multisector_snapshot:true,creator_split_leakage_blocked:true,all_label_coverage_guard:true}));
await db.close();
