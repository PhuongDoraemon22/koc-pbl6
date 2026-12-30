// Disposable database fixtures only. Never exported as training data.
import { randomUUID as uuid } from 'node:crypto';
export async function seedAIRuntime(db, admin) {
  const creators = (await db.query("select id from koc_profiles where handle like 'qa.dataset.%' order by id")).rows;
  for (const [index, { id }] of creators.entries()) {
    await db.query('update koc_profiles set follower_count=$2,avg_fee_million=$3 where id=$1',[id,20000+index*1000,1+index/4]);
    const collection=uuid();
    await db.query("insert into koc_collections(id,request_id,created_by,input,status,stage,koc_id) values($1,$2,$3,'{}','committed','done',$4)",[collection,uuid(),admin,id]);
    for(let j=0;j<12;j++) {
      const key=String(760000000000000000n+BigInt(index*100+j));
      await db.query("insert into koc_post_observations(koc_id,post_key,published_at,observed_at,views,likes,comments,shares,saves,source,source_url) values($1,$2,now()-($3||' days')::interval,now(),10000,500,30,20,10,'Disposable AI QA fixture',$4)",[id,key,j+1,`https://www.tiktok.com/@qa.dataset.${index}/video/${key}`]);
      await db.query("insert into koc_comment_observations(koc_id,comment_key,post_key,published_at,observed_at,data,collection_id) values($1,$2,$3,now()-interval '1 day',now(),$4,$5)",[id,'comment-'+key,key,{text:['Sản phẩm rất tốt, mình thích lắm','Mình muốn biết thêm thông tin','Chất lượng tệ quá, không thích'][j%3],source_url:`https://www.tiktok.com/@qa.dataset.${index}/video/${key}`},collection]);
    }
  }
  return {koc_ids:creators.map(row=>row.id)};
}
