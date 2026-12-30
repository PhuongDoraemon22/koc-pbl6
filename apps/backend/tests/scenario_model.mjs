import assert from 'node:assert/strict';
import {
  scenarioDraft,
  scenarioCosts,
  scenarioPool,
  scenarioWarnings,
  scenarioWhatIf,
} from '../../web/static/js/marketing/scenario-model.js';

const campaign = {
  total_budget_million: 40,
  metadata: { planning: { platform: 'Instagram' } },
};
const draft = scenarioDraft(null, campaign);
assert.equal(draft.platform, 'Instagram');
assert.equal(scenarioCosts(draft).total, null);
assert.equal(scenarioCosts(draft).fees, 0);
const d = {
  ...draft,
  micro_count: 3,
  micro_fee_million: 2.25,
  production_cost_million: 0,
};
assert.equal(scenarioCosts(d).total, 12.75);
assert.equal(scenarioCosts(d).balance, 27.25);
assert.equal(scenarioCosts({ ...d, micro_fee_million: null }).total, null);
assert.equal(scenarioCosts({ ...d, micro_count: null }).total, null);
assert.equal(scenarioCosts({ ...d, estimated_cost_million: null }).total, null);
assert.equal(scenarioCosts({ ...d, micro_fee_million: 0 }).fees, 0);
assert.equal(
  scenarioCosts({ ...d, estimated_cost_million: 0.5, ads_percent: 1 }).ads,
  0.01,
);
const rows = [300000, 299999, 100000, 99999, 0, null].map((followers, i) => ({
  id: `profile-${i}`,
  display_name: `Creator ${i}`,
  follower_count: followers,
}));
const pool = scenarioPool({
  kocs: [
    ...rows.map((p, i) => ({
      id: `link-${i}`,
      koc_id: p.id,
      group_type: i % 2 ? 'backup' : 'main',
    })),
    { id: 'not-in-pool', koc_id: rows[0].id, group_type: 'risky' },
  ],
  koc_profiles: rows,
});
assert.deepEqual(
  pool.tiers.map((t) => t.people.length),
  [1, 2, 2],
);
assert.equal(pool.unknown.length, 1);
assert.equal(
  pool.tiers[2].people.some((p) => p.koc_id === 'profile-5'),
  false,
);
const warnings = scenarioWarnings(
  { ...d, micro_fee_million: 20 },
  campaign,
  pool,
);
assert.ok(
  warnings.some(
    ([level, text]) => level === 'high' && text.includes('vượt ngân sách'),
  ),
);
assert.ok(warnings.some(([, text]) => text.includes('thiếu 1 hồ sơ')));
const changes = scenarioWhatIf(d);
assert.equal(changes.find((x) => x.plan.micro_count === 4).delta, 2.25);
assert.equal(changes.find((x) => x.plan.ads_percent === 25).delta, 4);
assert.equal(changes.find((x) => x.plan.format === 'Livestream').total, null);
assert.equal(changes.find((x) => x.plan.large_count === 1).delta, null);
assert.equal(
  scenarioWhatIf({ ...d, large_count: null }).some(
    (x) => x.plan.large_count === 1,
  ),
  false,
);
assert.equal(
  scenarioWhatIf({ ...d, large_count: 1000 }).some(
    (x) => x.plan.large_count === 1001,
  ),
  false,
);
assert.equal(
  scenarioWhatIf({ ...d, ads_percent: 30 }).some(
    (x) => x.plan.ads_percent === 40,
  ),
  false,
);
assert.deepEqual(d, {
  ...scenarioDraft(null, campaign),
  micro_count: 3,
  micro_fee_million: 2.25,
  production_cost_million: 0,
});
assert.equal('predicted_views' in d, false);
console.log(
  'Scenario planning math, unknown values, shortlist tiers and non-AI what-if passed',
);
