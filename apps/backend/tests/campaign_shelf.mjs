import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import {
  campaignShelf,
  shelfPlan,
} from '../../web/static/js/marketing/campaign-shelf.js';
import {
  allocateCoverArt,
  campaignCoverArt,
  coverArt,
  visibleCoverArt,
} from '../../web/static/js/marketing/campaign-cover-art.js';

assert.deepEqual(shelfPlan(1240, false, 12).rows, [4, 5, 3]);
assert.deepEqual(shelfPlan(1240, true, 6).rows, [3, 3]);
assert.deepEqual(shelfPlan(288, false, 12).rows, [2, 2, 2, 2, 2, 2]);
for (const width of [288, 358, 728, 968, 1240]) {
  for (const count of [0, 1, 2, 5, 6, 12]) {
    const plan = shelfPlan(width, false, count);
    assert.equal(
      plan.rows.reduce((sum, row) => sum + row, 0),
      count,
    );
    for (const row of plan.rows)
      assert.ok(row * plan.bookWidth + (row - 1) * plan.gutter <= width - 32);
  }
}
const row = {
  id: 'a',
  name: '<img src=x>',
  status: 'draft',
  start_date: '2026-10-28',
};
const options = {
  badge: () => '<span>Draft</span>',
  url: (id) => `#/campaign/dashboard?campaign=${id}`,
  brand: () => '<b>Brand</b>',
};
const rendered = campaignShelf([row], options);
assert.doesNotMatch(rendered, /<img src=x>|<b>Brand<\/b>/);
assert.match(rendered, /&lt;img src=x&gt;/);
assert.match(rendered, /source=a/);
assert.equal(
  campaignShelf([row], options).match(/data-art="([^"]+)"/)[1],
  rendered.match(/data-art="([^"]+)"/)[1],
);
const campaigns = Array.from({ length: coverArt.length }, (_, i) => ({
  ...row,
  id: `campaign-${i}`,
  name: `Chiến dịch sáng tạo ${i}`,
}));
const assigned = allocateCoverArt(campaigns);
assert.equal(new Set(assigned.values()).size, campaigns.length);
assert.deepEqual(allocateCoverArt([...campaigns].reverse()), assigned);
const pinned = new Map([['first-seen', 'garden']]);
const expanded = allocateCoverArt(
  [...campaigns.slice(0, 12), { id: 'first-seen' }],
  pinned,
);
assert.equal(expanded.get('first-seen'), 'garden');
assert.equal(new Set(expanded.values()).size, expanded.size);
const updated = allocateCoverArt([{ id: 'added-later' }], expanded);
for (const [id, key] of expanded) assert.equal(updated.get(id), key);
for (const rows of [campaigns, campaigns.slice(5, 8), [...campaigns].reverse()])
  for (const [id, art] of visibleCoverArt(rows, assigned))
    assert.equal(art[0], assigned.get(id));
const many = Array.from({ length: 100 }, (_, i) => ({ id: `catalog-${i}` }));
const manyAssigned = allocateCoverArt(many);
for (let i = 0; i < many.length; i += 12) {
  const visible = visibleCoverArt(many.slice(i, i + 12), manyAssigned);
  assert.equal(
    new Set([...visible.values()].map(([key]) => key)).size,
    visible.size,
  );
}
const stored = new Map();
globalThis.localStorage = {
  getItem: (key) => stored.get(key) || null,
  setItem: (key, value) => stored.set(key, value),
};
const optionsA = { collection: 'company-a', catalog: campaigns };
const covers = campaignCoverArt(campaigns, optionsA);
const freshModule =
  await import('../../web/static/js/marketing/campaign-cover-art.js?reload');
assert.deepEqual(
  freshModule.campaignCoverArt(campaigns.slice(3, 6), optionsA),
  new Map(
    [...covers].filter(([id]) =>
      campaigns.slice(3, 6).some((row) => row.id === id),
    ),
  ),
);
assert.doesNotMatch([...stored.values()].join(''), /Chiến dịch/);
stored.set(
  'koc-campaign-cover-art:v1:company-b',
  JSON.stringify([[row.id, 'mosaic']]),
);
assert.equal(
  campaignCoverArt([row], { collection: 'company-b' }).get(row.id)[0],
  'mosaic',
);
stored.set('koc-campaign-cover-art:v1:broken', 'not valid JSON');
assert.equal(
  campaignCoverArt(campaigns.slice(0, 6), { collection: 'broken' }).size,
  6,
);
globalThis.localStorage = {
  getItem() {
    throw new Error('Blocked storage');
  },
  setItem() {
    throw new Error('Blocked storage');
  },
};
assert.equal(
  campaignCoverArt(campaigns, { collection: 'private-mode' }).size,
  campaigns.length,
);
delete globalThis.localStorage;
const gallery = campaignShelf(campaigns, {
  ...options,
  collection: 'render-test',
});
assert.equal(
  new Set([...gallery.matchAll(/data-art="([^"]+)"/g)].map((match) => match[1]))
    .size,
  campaigns.length,
);
assert.match(gallery, /class="shelf-title-accent"/);
assert.match(
  campaignShelf(
    [
      {
        ...row,
        name: 'Một tên chiến dịch rất dài nhưng vẫn phải giữ đầy đủ trong nhãn truy cập',
      },
    ],
    options,
  ),
  /data-title-size="long"/,
);
for (const [asset] of coverArt)
  assert.ok(
    existsSync(`apps/web/static/images/campaign-covers/${asset}-v1.jpg`),
  );
assert.match(campaignShelf([], options), /Kệ đang chờ/);
console.log(
  'Campaign shelf passed: responsive fit, unique/stable artwork, scoped storage and reload, 100-campaign fallback, typography, escaping, local assets and empty state.',
);
