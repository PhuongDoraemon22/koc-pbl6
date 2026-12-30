import assert from 'node:assert/strict';
import { cooperationDossier } from '../../web/static/js/marketing/cooperation-dossiers.js';

const data = {
  campaign: { id: 'campaign' },
  kocs: [
    {
      id: 'link',
      display_name: '<img src=x>',
      negotiation_status: 'finalized',
      final_fee_million: 0,
    },
  ],
  content: [
    {
      id: 'post',
      campaign_koc_id: 'link',
      brief: 'Brief',
      brief_sent_at: '2020-01-01',
      status: 'published',
    },
  ],
  contracts: [{ campaign_koc_id: 'link', status: 'signed' }],
  compliance: [{ content_item_id: 'post', status: 'passed' }],
  payments: [{ campaign_koc_id: 'link', status: 'paid', amount_million: 0 }],
  performance: [
    {
      campaign_koc_id: 'link',
      source: 'Source',
      measured_from: '2020-01-01',
      measured_to: '2020-01-02',
      views: 0,
    },
  ],
  offers: [
    {
      campaign_koc_id: 'link',
      from_party: 'koc',
      amount_million: 0,
      note: '<script>bad</script>',
    },
  ],
};
const complete = cooperationDossier(data);
assert.match(complete, /7\/7 chặng/);
assert.equal((complete.match(/data-complete="true"/g) || []).length, 7);
assert.match(complete, /results\/reviews\?campaign=campaign/);
assert.doesNotMatch(complete, /<img|<script/);
assert.match(complete, /&lt;img/);
assert.match(complete, /0 triệu/);
assert.doesNotMatch(complete, /studio-table-scroll card/);
const pending = cooperationDossier({
  ...data,
  kocs: [{ id: 'link', display_name: 'KOC', final_fee_million: null }],
  content: [],
  contracts: [],
  compliance: [],
  payments: [],
  performance: [],
});
assert.match(pending, /0\/7 chặng/);
assert.match(pending, /collaboration\/negotiation\?campaign=campaign/);
assert.match(pending, /Chưa có/);
assert.match(cooperationDossier({ ...data, kocs: [] }), /Mở Shortlist/);
console.log(
  'Cooperation dossiers passed: seven derived stages, zero vs missing, sourced observations, next action, escaping and empty state.',
);
