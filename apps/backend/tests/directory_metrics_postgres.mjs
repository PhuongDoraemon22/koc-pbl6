// Synthetic observations stay in a disposable RAM database, never Supabase.
import assert from 'node:assert/strict';
import {readFile,readdir} from 'node:fs/promises';
import {randomUUID as uuid} from 'node:crypto';
import {PGlite} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import {pgcrypto} from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
process.on('uncaughtException',error=>{console.error(JSON.stringify({message:error.message,where:error.where,actual:error.actual,expected:error.expected}));process.exit(1);});
const db=new PGlite({extensions:{pgcrypto}});
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const dir=new URL('../../../database/supabase/',import.meta.url);
for(const name of (await readdir(dir)).filter(n=>/^\d{3}.*\.sql$/.test(n)&&+n.slice(0,3)<=28&&![2,5].includes(+n.slice(0,3))).sort())await db.exec(await readFile(new URL(name,dir),'utf8'));
await db.exec(await readFile(new URL('028_koc_source_directory.sql',dir),'utf8'));
for(const name of ['029_ai_profile_analytics.sql','030_koc_metrics_history_fallback.sql','031_koc_discovery_requires_measured_posts.sql']){
 try{await db.exec(await readFile(new URL(name,dir),'utf8'));}
 catch(error){console.error(JSON.stringify({migration:name,message:error.message,where:error.where,position:error.position,query:error.query,detail:error.detail,code:error.code}));throw error;}
}
const company=uuid(),actor=uuid(),foreign=uuid(),koc=uuid(),empty=uuid(),outlier=uuid();
await db.query("insert into companies(id,name,status) values($1,'Source metric fixture','active')",[company]);
for(const id of [actor,foreign]){
 await db.query('insert into auth.users(id,email) values($1,$2)',[id,id+'@fixture.invalid']);
 await db.query("update profiles set role='marketing',company_id=$2,is_active=true where id=$1",[id,company]);
}
for(const [id,name] of [[koc,'KOC measured fixture'],[empty,'KOC no history fixture'],[outlier,'KOC outlier fixture']])await db.query("insert into koc_profiles(id,display_name,platform,follower_count,engagement_rate) values($1,$2,'TikTok',10000,99)",[id,name]);
async function observe(id,key,age,offset,views,likes,comments,shares,saves,isDemo=false){
 await db.query(`insert into koc_post_observations(koc_id,post_key,published_at,observed_at,views,likes,comments,shares,saves,source,source_url,is_demo)
 values($1,$2,now()-($3||' days')::interval,now()-($4||' hours')::interval,$5,$6,$7,$8,$9,'Primary fixture only','https://www.tiktok.com/@fixture/video/'||$2,$10)`,[id,key,String(age),String(offset),views,likes,comments,shares,saves,isDemo]);
}
await observe(koc,'post-a',3,2,100,5,3,2,null);
await observe(koc,'post-a',3,1,100,15,3,2,null); // latest = 20%; missing saves remains unknown
await observe(koc,'post-b',5,1,100,35,3,2,5); // 40%, full SRS ER 45%
await observe(koc,'zero',4,1,0,10,3,2,1);
await observe(koc,'incomplete',6,1,100,10,null,2,1);
await observe(koc,'old',91,1,100,99,0,0,0);
await observe(koc,'demo',3,1,100,99,0,0,0,true);
await observe(outlier,'outlier',3,1,1,10000,0,0,0);
await db.query("select set_config('request.jwt.claim.sub',$1,false)",[actor]);await db.exec('set role authenticated');
await assert.rejects(()=>db.query('select * from koc_directory_source_profiles()'),error=>error.message.includes('permission denied'));
const list=(await db.query("select manual_koc_directory('{\"sort\":\"engagement\"}'::jsonb) value")).rows[0].value;
const measured=list.items.find(k=>k.id===koc),noHistory=list.items.find(k=>k.id===empty);
assert.equal(measured.engagement_rate,40);assert.equal(noHistory,undefined);
assert.equal(measured.metadata.source_metrics.sample_count,5);
assert.equal(measured.metadata.source_metrics.er_sample_count,3);
assert.equal(measured.metadata.source_metrics.er_with_saves_percent,72);
assert.equal(measured.metadata.source_metrics.saves_known_posts,4);
assert.equal(list.summary.er_count,1);
assert.equal(list.total,1);
const filtered=(await db.query("select manual_koc_directory('{\"min_er\":45}'::jsonb) value")).rows[0].value;assert.equal(filtered.total,0);
assert.equal(list.items.some(k=>k.id===outlier),false);
const unusual=(await db.query('select koc_profile_workspace($1,null) value',[outlier])).rows[0].value;assert.equal(unusual.profile.engagement_rate,null);assert(unusual.profile.metadata.source_metrics.er_out_of_range);
const profile=(await db.query('select koc_profile_workspace($1,null) value',[koc])).rows[0].value;assert.equal(profile.profile.engagement_rate,40);
const corpus=(await db.query('select ai_koc_corpus(null,$1::uuid[],100) value',[[koc]])).rows[0].value;
assert.equal(corpus.profiles[0].engagement_rate,40);assert.equal(corpus.profiles[0].source_metrics.er_sample_count,3);
const emptyCorpus=(await db.query('select ai_koc_corpus(null,$1::uuid[],100) value',[[empty,outlier]])).rows[0].value;assert.deepEqual(emptyCorpus.profiles,[]);
await db.exec('reset role');
const stored=(await db.query('select engagement_rate from koc_profiles where id=$1',[koc])).rows[0];assert.equal(Number(stored.engagement_rate),99);
await db.close();console.log('Source directory: median/latest/zero/null/window/demo/RLS/idempotency and profile/corpus consistency passed.');
