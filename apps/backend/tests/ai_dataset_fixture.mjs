// Synthetic source data for disposable PostgreSQL only; never a production seed.
import { randomUUID as uuid } from 'node:crypto';
export async function seedAIDatasetSources(db, admin) {
  const batch = uuid(),
    ids = [];
  await db.query(
    "insert into koc_import_batches(id,request_id,created_by,payload,expected_profiles,status) values($1,$2,$3,'{}','{}','committed')",
    [batch, uuid(), admin],
  );
  for (let i = 0; i < 4; i++) {
    const id = uuid();
    ids.push(id);
    await db.query(
      'insert into koc_profiles(id,display_name,platform,handle,categories,metadata) values($1,$2,\'TikTok\',$3,$4,\'{"ingestion_provider":"apify/clockworks-tiktok"}\')',
      [
        id,
        `KOC dữ liệu thử ${i + 1}`,
        `qa.dataset.${i}`,
        [i % 2 ? 'Thời trang' : 'Làm đẹp'],
      ],
    );
    for (let j = 0; j < 8; j++) {
      const key = String(750000000000000000n + BigInt(i * 100 + j));
      const caption =
        j % 2 === 0
          ? `Chăm sóc da và thử mỹ phẩm cho mùa nắng. Mẫu ${i}-${j}.`
          : `Phối đồ và chọn trang phục khi đi làm. Mẫu ${i}-${j}.`;
      await db.query(
        "insert into koc_posts(koc_id,post_key,published_at,observed_at,caption,source_url,import_batch_id) values($1,$2,now()-interval '5 days',now()-interval '1 hour',$3,$4,$5)",
        [
          id,
          key,
          caption,
          `https://www.tiktok.com/@qa.dataset.${i}/video/${key}`,
          batch,
        ],
      );
    }
  }
  const duplicate = 'Chăm sóc da và thử mỹ phẩm cho mùa nắng. Mẫu 0-0.';
  await db.query(
    "insert into koc_posts(koc_id,post_key,published_at,observed_at,caption,source_url,import_batch_id) values($1,'750000000000000099',now()-interval '2 days',now()-interval '1 hour',$2,'https://www.tiktok.com/@qa.dataset.1/video/750000000000000099',$3)",
    [ids[1], duplicate, batch],
  );
  await db.query(
    "insert into koc_posts(koc_id,post_key,published_at,observed_at,caption,source_url,import_batch_id) values($1,'750000000000000098',now()-interval '2 days',now()-interval '1 hour','Ngắn','https://www.tiktok.com/@qa.dataset.0/video/750000000000000098',$2)",
    [ids[0], batch],
  );
  const demo = uuid();
  await db.query(
    "insert into koc_profiles(id,display_name,platform,categories,metadata) values($1,'Dữ liệu demo phải loại','TikTok',array['Làm đẹp'],'{\"is_demo\":true}')",
    [demo],
  );
  await db.query(
    "insert into koc_posts(koc_id,post_key,published_at,observed_at,caption,source_url,import_batch_id) values($1,'750000000000009999',now()-interval '2 days',now()-interval '1 hour','Nội dung demo đủ dài nhưng không được dùng.','https://www.tiktok.com/@qa.demo/video/750000000000009999',$2)",
    [demo, batch],
  );
  return { koc_ids: ids, batch, demo };
}
