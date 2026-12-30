import assert from 'node:assert/strict';
import { reportVisuals } from '../../web/static/js/marketing/report-visuals.js';

const stamp = {
  source: 'Bản đo thử',
  measured_from: '2020-01-01',
  measured_to: '2020-01-02',
};
const zero = reportVisuals(
  {
    actuals: [{ ...stamp, views: 0, clicks: null, orders: 0 }],
    performance: [],
  },
  () => '',
);
assert.match(zero, /data-measure="views"><div><span>Lượt xem<\/span><b>0<\/b>/);
assert.match(
  zero,
  /data-measure="clicks"><div><span>Lượt nhấp<\/span><b>Chưa có<\/b>/,
);
assert.doesNotMatch(zero, /NaN|Infinity|width:-/);
const html = reportVisuals(
  {
    actuals: [
      { ...stamp, views: 1000, clicks: 100, orders: 5 },
      { ...stamp, source: '', views: 999999 },
    ],
    performance: [
      {
        ...stamp,
        campaign_koc_id: 'a',
        cost_million: 2,
        revenue_million: 3,
        created_at: '2020-01-03',
      },
      {
        ...stamp,
        campaign_koc_id: 'a',
        cost_million: 8,
        revenue_million: 99,
        created_at: '2020-01-02',
      },
      {
        ...stamp,
        campaign_koc_id: 'b',
        cost_million: null,
        revenue_million: 0,
      },
    ],
  },
  (id) => (id === 'a' ? '<img src=x onerror=alert(1)>' : 'KOC B'),
);
assert.match(html, /width:10%/);
assert.match(html, /width:0.5%/);
assert.match(html, /3 triệu/);
assert.doesNotMatch(html, /99 triệu|999.999|<img/);
assert.match(html, /&lt;img/);
assert.match(html, /<b>Chưa có<\/b>/);
const unknown = reportVisuals({ actuals: [], performance: [] }, () => '');
assert.doesNotMatch(unknown, /class="report-funnel"/);
assert.match(unknown, /Chưa có bản đo/);
console.log(
  'Report visuals passed: sourced/latest observations, null vs zero, proportional funnel, no double-counting, escaping and empty state.',
);
