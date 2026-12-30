import assert from 'node:assert/strict';
import {
  numeric,
  contentPosts,
  percent,
  tier,
  https,
  audienceRows,
  averageAudience,
  shortlistHealth,
  relationshipStats,
  cleanQuery,
  localDay,
  isDue,
} from '../../web/static/js/marketing/koc-model.js';
assert.equal(numeric(null), null);
assert.equal(localDay('2026-10-18T18:00:00Z'), '2026-10-19');
assert.equal(
  isDue(
    { stage: 'new', next_contact_at: '2026-10-18T18:00:00Z' },
    '2026-10-18',
  ),
  false,
);
assert.equal(numeric(0), 0);
assert.equal(percent('70'), null);
assert.equal(percent(70), 70);
assert.equal(percent(101), null);
assert.equal(tier({ follower_count: 300000 }), 'large');
assert.equal(tier({ follower_count: 100000 }), 'medium');
assert.equal(tier({ follower_count: 99999 }), 'micro');
assert.equal(tier(undefined), null);
assert.equal(https('javascript:alert(1)'), '');
assert.equal(https('https://user:password@example.org'), '');
assert.equal(https('https://example.org/'), 'https://example.org/');
assert.deepEqual(
  audienceRows({ gender: { female: 80, male: null, other: '20' } }, 'gender'),
  [['female', 80]],
);
assert.deepEqual(
  averageAudience(
    [{ gender: { female: 80 } }, { gender: { female: 60 } }, {}],
    'gender',
  ),
  [['female', 70, 2]],
);
const data = {
  kocs: [
    {
      id: 'link',
      koc_id: 'koc',
      group_type: 'main',
      final_fee_million: null,
      notes: '',
    },
  ],
  finance: { koc_cap_million: 20 },
  risks: [],
};
let health = shortlistHealth(data, new Map());
assert.equal(health.cost, null);
assert.equal(health.unknownFees, 1);
assert.equal(health.checks[2][0], false);
health = shortlistHealth(
  data,
  new Map([['koc', { avg_fee_million: 0, follower_count: 50000 }]]),
);
assert.equal(health.cost, 0);
const stats = relationshipStats(
  [
    { stage: 'new', next_contact_at: '2026-10-19T00:00:00Z', health: 4 },
    { stage: 'inactive', next_contact_at: '2026-10-01T00:00:00Z', health: 5 },
    { stage: 'partner', health: null },
  ],
  '2026-10-19',
);
assert.equal(stats.total, 3);
assert.equal(stats.due, 1);
assert.equal(stats.warm, 1);
assert.equal(stats.funnel[0][1], 2);
assert.equal(stats.funnel[6][1], 1);
assert.equal('fit_score' in cleanQuery({ fit_score: 99 }), false);
console.log(
  'KOC manual data, tiers, unknown values, URL safety, shortlist and CRM passed',
);
assert.deepEqual(
  contentPosts({
    posts: [
      null,
      'bad',
      { published_at: 12, views: 'unknown', engagements: 0 },
    ],
  }),
  [
    {
      title: '',
      url: '',
      thumbnail_url: '',
      published_at: '',
      views: null,
      engagements: 0,
    },
  ],
);
