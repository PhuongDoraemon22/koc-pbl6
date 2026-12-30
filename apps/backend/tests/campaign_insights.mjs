import assert from 'node:assert/strict';
import {
  campaignDestination,
  latestActual,
  stageProgress,
  filterPortfolio,
  kocJourney,
} from '../../web/static/js/marketing/campaign-insights.js';
assert.equal(
  campaignDestination('a', 'budget'),
  '#/campaign/dashboard?campaign=a&panel=expenses',
);
assert.equal(
  campaignDestination('a', 'approval'),
  '#/campaign/packets?campaign=a',
);
assert.equal(campaignDestination('a', 'content'), '#/content/posts?campaign=a');
assert.equal(stageProgress('waiting_high_approval'), 50);
assert.equal(stageProgress('closed'), 100);
assert.equal(
  latestActual(
    [
      {
        source: '',
        views: 999,
        measured_from: '2020-01-01',
        measured_to: '2020-01-02',
      },
    ],
    '2026-10-19',
  ),
  undefined,
);
const actual = latestActual(
  [
    {
      id: 'a',
      source: 'Source',
      views: 100,
      measured_from: '2020-01-01',
      measured_to: '2020-01-02',
      created_at: '2020-01-03',
    },
    {
      id: 'b',
      source: 'Source',
      views: 0,
      measured_from: '2020-01-01',
      measured_to: '2020-01-02',
      created_at: '2020-01-04',
    },
    {
      id: 'c',
      source: 'Future',
      views: 900,
      measured_from: '2026-10-20',
      measured_to: '2026-10-21',
    },
  ],
  '2026-10-19',
);
assert.equal(actual.views, 0);
assert.equal(
  filterPortfolio(
    [
      {
        id: 'a',
        name: 'Vietnamese',
        owner_id: 'me',
        status: 'waiting_high_approval',
      },
      { id: 'b', name: 'Vietnamese', owner_id: 'other', status: 'running' },
    ],
    { search: ' viet ', group: 'pending', owned: true },
    { id: 'me' },
  ).length,
  1,
);
const data = {
  kocs: [{ id: 'link', negotiation_status: 'finalized', final_fee_million: 2 }],
  content: [
    {
      id: 'post',
      campaign_koc_id: 'link',
      brief: 'Real brief',
      brief_sent_at: '2026-10-19',
      status: 'submitted',
    },
  ],
  contracts: [
    { campaign_koc_id: 'link', status: 'signed', created_at: '2026-10-18' },
    { campaign_koc_id: 'link', status: 'cancelled', created_at: '2026-10-19' },
  ],
  compliance: [
    { content_item_id: 'post', status: 'passed', created_at: '2026-10-18' },
    { content_item_id: 'post', status: 'failed', created_at: '2026-10-19' },
  ],
  payments: [],
};
const journey = kocJourney(data)[0];
assert.equal(journey.signed, false);
assert.equal(journey.compliant, false);
assert.equal(journey.sent, true);
assert.equal(journey.next[1], 'Ký hợp đồng');
assert.equal(journey.paid, false);
console.log(
  JSON.stringify({
    ok: true,
    message:
      'Campaign routing, filters, sourced metrics and current KOC workflow tested',
  }),
);
