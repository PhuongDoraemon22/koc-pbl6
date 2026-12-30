import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { randomUUID as uuid } from 'node:crypto';
import { PGlite } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js';
import { pgcrypto } from '../../../.local/frontend-tools/node_modules/@electric-sql/pglite/dist/contrib/pgcrypto.js';
import { seedAIDatasetSources } from './ai_dataset_fixture.mjs';
process.on('uncaughtException', (error) => {
  console.error(error.message, error.where || '', error.detail || '');
  process.exit(1);
});
const db = new PGlite({ extensions: { pgcrypto } });
await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;
create schema auth;create schema storage;create schema extensions;
create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb default '{}',email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);`);
const dir = new URL('../../../database/supabase/', import.meta.url);
for (const file of (await readdir(dir))
  .filter(
    (f) =>
      /^\d{3}.*\.sql$/.test(f) &&
      Number(f.slice(0, 3)) <= 19 &&
      ![2, 5].includes(Number(f.slice(0, 3))),
  )
  .sort())
  await db.exec(await readFile(new URL(file, dir), 'utf8'));
const migration = await readFile(
  new URL('019_ai_dataset_workspace.sql', dir),
  'utf8',
);
const profileMigration = await readFile(
  new URL('020_ai_dataset_profile_labels.sql', dir),
  'utf8',
);
await db.exec(migration);
const actors = {};
for (const role of [
  'system_admin',
  'marketing',
  'marketing_manager',
  'business_admin',
  'other_admin',
]) {
  const id = uuid();
  actors[role] = id;
  await db.query('insert into auth.users(id,email) values($1,$2)', [
    id,
    role + '@dataset.invalid',
  ]);
  await db.query(
    'update profiles set role=$2::app_role,is_active=true where id=$1',
    [id, role === 'other_admin' ? 'system_admin' : role],
  );
}
const fixture = await seedAIDatasetSources(db, actors.system_admin);
async function rpc(name, args = {}, actor = 'system_admin') {
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [
    actors[actor],
  ]);
  await db.exec('set role authenticated');
  try {
    return (
      await db.query(
        `select ${name}(${Object.keys(args)
          .map((key, i) => `${key}=>$${i + 1}`)
          .join(',')}) as result`,
        Object.values(args),
      )
    ).rows[0].result;
  } finally {
    await db.exec('reset role');
  }
}
const fail = (fn, marker) =>
  assert.rejects(fn, (e) => e.message.includes(marker));
const legacyInput = {
  name: 'Bản nháp trước nâng cấp',
  version: 'v1',
  days: 365,
  koc_ids: fixture.koc_ids,
  labels: ['Làm đẹp', 'Thời trang'],
};
const legacy = await rpc('ai_dataset_create', {
  p_request: uuid(),
  p_input: legacyInput,
});
assert.equal(legacy.quality.labeled, 0);
const legacyReviewed = await rpc('ai_dataset_command', {
  p_dataset: legacy.id,
  p_request: uuid(),
  p_version: legacy.updated_at,
  p_action: 'label',
  p_payload: {
    items: [{ id: legacy.items[0].id, label: 'Thời trang', excluded: false }],
  },
});
await db.exec(profileMigration);
const upgraded = await rpc('ai_dataset_detail', { p_dataset: legacy.id });
assert.deepEqual(upgraded.items, legacyReviewed.items);
assert.equal(upgraded.quality.reviewed, 1);
for (const role of ['marketing', 'marketing_manager', 'business_admin'])
  await fail(() => rpc('ai_dataset_audit', {}, role), 'workspace_forbidden');
await db.exec('set role authenticated');
await fail(
  () => db.exec('select * from ai_dataset_items'),
  'permission denied',
);
await fail(
  () => db.exec('select * from ai_dataset_sources(365)'),
  'permission denied',
);
await db.exec('reset role');
const audit = await rpc('ai_dataset_audit');
assert.equal(audit.counts.usable_posts, 33);
assert.equal(audit.counts.unique_texts, 32);
assert.equal(audit.counts.missing_caption, 1);
assert.equal(audit.counts.demo_posts, 1);
assert.equal(audit.raw_training_allowed, false);
const input = {
  name: 'Dataset kiểm thử',
  version: 'v1',
  days: 365,
  koc_ids: fixture.koc_ids,
  labels: ['Làm đẹp', 'Thời trang'],
};
const request = uuid();
let d = await rpc('ai_dataset_create', { p_request: request, p_input: input });
assert.equal(d.total, 32);
assert.equal(d.status, 'draft');
assert.equal(d.quality.labeled, 32);
assert.equal(d.quality.prefilled, 32);
assert.equal(d.quality.reviewed, 0);
assert.equal(d.quality.pending_review, 32);
assert.equal(d.quality.can_approve, false);
assert(
  d.items.every(
    (item) =>
      item.label === item.suggested_label &&
      !item.annotated_at &&
      !item.annotated_by,
  ),
);
// Automatic taxonomy is frozen with the snapshot, including retries after profile edits.
await db.query('update koc_profiles set categories=$2 where id=$1', [
  fixture.koc_ids[0],
  ['  LÀM ĐẸP  '],
]);
await db.query('update koc_profiles set categories=$2 where id=$1', [
  fixture.koc_ids[2],
  [],
]);
const autoInput = { ...input, name: 'Tự lấy ngành hồ sơ', labels: null };
const autoRequest = uuid();
const automatic = await rpc('ai_dataset_create', {
  p_request: autoRequest,
  p_input: autoInput,
});
assert.deepEqual(
  automatic.input.labels.map((label) => label.toLocaleLowerCase('vi')).sort(),
  ['làm đẹp', 'thời trang'],
);
assert.equal(automatic.quality.labeled, 24);
assert.equal(automatic.quality.reviewed, 0);
assert.equal(automatic.quality.can_approve, false);
assert.equal(
  (
    await db.query(
      'select count(*) n from ai_dataset_items where dataset_id=$1 and koc_id=$2 and label is null',
      [automatic.id, fixture.koc_ids[2]],
    )
  ).rows[0].n,
  8,
);
for (const i of [0, 2])
  await db.query('update koc_profiles set categories=$2 where id=$1', [
    fixture.koc_ids[i],
    ['Làm đẹp'],
  ]);
assert.deepEqual(
  (
    await rpc('ai_dataset_create', {
      p_request: autoRequest,
      p_input: autoInput,
    })
  ).input,
  automatic.input,
);
await fail(
  () =>
    rpc('ai_dataset_create', {
      p_request: autoRequest,
      p_input: { ...autoInput, labels: ['Làm đẹp'] },
    }),
  'workspace_duplicate',
);
const single = await rpc('ai_dataset_create', {
  p_request: uuid(),
  p_input: {
    ...autoInput,
    name: 'Bản nháp một ngành',
    koc_ids: [fixture.koc_ids[0]],
  },
});
assert.deepEqual(single.input.labels, ['Làm đẹp']);
assert.equal(single.quality.labeled, single.quality.total);
assert.equal(single.quality.can_approve, false);
const custom = await rpc('ai_dataset_create', {
  p_request: uuid(),
  p_input: { ...input, name: 'Ngành ngoài bộ nhãn', labels: ['Ẩm thực'] },
});
assert.equal(custom.quality.labeled, 0);
await db.query('update koc_profiles set categories=$2 where id=$1', [
  fixture.koc_ids[0],
  [],
]);
await fail(
  () =>
    rpc('ai_dataset_create', {
      p_request: uuid(),
      p_input: { ...autoInput, koc_ids: [fixture.koc_ids[0]] },
    }),
  'ai_dataset_labels',
);
await db.query('update koc_profiles set categories=$2 where id=$1', [
  fixture.koc_ids[0],
  Array.from({ length: 21 }, (_, i) => `Ngành ${i}`),
]);
await fail(
  () =>
    rpc('ai_dataset_create', {
      p_request: uuid(),
      p_input: { ...autoInput, koc_ids: [fixture.koc_ids[0]] },
    }),
  'ai_dataset_labels',
);
await db.query('update koc_profiles set categories=$2 where id=$1', [
  fixture.koc_ids[0],
  ['Làm đẹp'],
]);
assert.equal(
  (await rpc('ai_dataset_create', { p_request: request, p_input: input })).id,
  d.id,
);
await fail(
  () =>
    rpc('ai_dataset_create', {
      p_request: request,
      p_input: { ...input, name: 'Different' },
    }),
  'workspace_duplicate',
);
await fail(
  () => rpc('ai_dataset_detail', { p_dataset: d.id }, 'other_admin'),
  'workspace_record',
);
await fail(
  () => rpc('ai_dataset_export', { p_dataset: d.id }),
  'ai_dataset_not_ready',
);
const command = (action, payload, version = d.updated_at, request = uuid()) =>
  rpc('ai_dataset_command', {
    p_dataset: d.id,
    p_request: request,
    p_version: version,
    p_action: action,
    p_payload: payload,
  });
await fail(() => command('approve', {}), 'ai_dataset_not_ready');
const first = d.items[0],
  version = d.updated_at;
await fail(
  () =>
    command('label', {
      items: [{ id: first.id, label: 'Nhãn ngoài bộ', excluded: false }],
    }),
  'workspace_invalid',
);
for (let page = 1; page <= Math.ceil(d.total / 25); page++) {
  const current = await rpc('ai_dataset_detail', {
    p_dataset: d.id,
    p_page: page,
  });
  d = await command('label', {
    items: current.items.map((item) => ({
      id: item.id,
      label: item.caption.includes('Chăm sóc') ? 'Làm đẹp' : 'Thời trang',
      excluded: false,
    })),
  });
}
await fail(
  () =>
    command(
      'label',
      { items: [{ id: first.id, label: 'Làm đẹp', excluded: false }] },
      version,
    ),
  'workspace_stale',
);
assert.equal(d.quality.can_approve, true);
const splits = (
  await db.query(
    'select koc_id,count(distinct split) n from ai_dataset_items where dataset_id=$1 group by koc_id',
    [d.id],
  )
).rows;
assert(splits.every((row) => Number(row.n) === 1));
await fail(
  () =>
    command('approve', {
      acknowledge_rights: false,
      acknowledge_labels: true,
      rights_note: 'Đối chiếu tài liệu đủ phạm vi cho dataset thử.',
      rights_reference: 'QA-RIGHTS',
    }),
  'workspace_invalid',
);
const approval = {
  acknowledge_rights: true,
  acknowledge_labels: true,
  rights_note: 'Đối chiếu tài liệu đủ phạm vi cho dataset thử trong RAM.',
  rights_reference: 'QA-RIGHTS-ONLY',
};
const approveRequest = uuid(),
  approveVersion = d.updated_at;
d = await command('approve', approval, approveVersion, approveRequest);
assert.equal(d.status, 'ready');
assert.equal(
  (await command('approve', approval, approveVersion, approveRequest))
    .updated_at,
  d.updated_at,
);
await fail(
  () =>
    command('label', {
      items: [{ id: first.id, label: 'Thời trang', excluded: false }],
    }),
  'workspace_invalid',
);
const output = await rpc('ai_dataset_export', { p_dataset: d.id });
assert.equal(output.items.length, 32);
assert(
  output.items.every(
    (item) => item.label && item.source.raw_excluded_from_training,
  ),
);
await db.query(
  "update koc_posts set caption='Nguồn sau khi cập nhật đã thay đổi hoàn toàn' where koc_id=$1",
  [fixture.koc_ids[0]],
);
assert.deepEqual(
  (await rpc('ai_dataset_export', { p_dataset: d.id })).items,
  output.items,
);
assert.equal(
  (
    await db.query(
      'select count(*) n from koc_posts where not exclude_from_ai_training',
    )
  ).rows[0].n,
  0,
);
assert.equal(
  (await db.query('select count(*) n from ai_training_runs')).rows[0].n,
  0,
);
await db.exec(migration);
await db.exec(profileMigration);
assert.equal(
  (await rpc('ai_dataset_detail', { p_dataset: d.id })).status,
  'ready',
);
d = await command('revoke', {
  reason: 'Thu hồi quyền sử dụng cho dữ liệu kiểm thử.',
});
assert.equal(d.status, 'revoked');
assert.equal(
  (await command('approve', approval, approveVersion, approveRequest)).status,
  'revoked',
);
await fail(
  () => rpc('ai_dataset_export', { p_dataset: d.id }),
  'ai_dataset_not_ready',
);
await db.query('update profiles set is_active=false where id=$1', [
  actors.system_admin,
]);
await fail(() => rpc('ai_dataset_list'), 'workspace_forbidden');
console.log(
  'AI dataset SQL passed: profile prefill/automatic taxonomy, missing/unknown industries, human confirmation, upgrade preservation, ACLs, deduplication, grouped splits, retries, approval, immutable export and revocation. RAM only.',
);
await db.close();
