// Synthetic fixture only; no network or persistent business data.
import assert from 'node:assert/strict';
import { lifecycleSteps, campaignLifecycle } from '../../web/static/js/marketing/lifecycle.js';
import { calendarMarkup, weekOffset } from '../../web/static/js/marketing/content-calendar.js';
import { invitationMarkup, invitationText } from '../../web/static/js/marketing/collaboration-tools.js';
const measured = { source: 'Fixture measurement', measured_from: '2025-01-01', measured_to: '2025-01-07', views: 0 };
const data = {
  campaign: {id:'fixture',name:'<script>unsafe</script>',status:'closed',brief:'Brief tiếng Việt',metadata:{selected_scenario_id:'scenario'}},
  kocs:[{id:'ck',koc_id:'k',display_name:'<img onerror=alert(1)>',group_type:'main',negotiation_status:'finalized',final_fee_million:2}],
  content:[{id:'post',title:'Caption fixture',campaign_koc_id:'ck',status:'published',brief:'Brief',brief_sent_at:'2025-01-01',publish_date:'2025-01-07'}],
  contracts:[{id:'contract',campaign_koc_id:'ck',status:'signed',created_at:'2025-01-01'}],
  compliance:[{id:'check',content_item_id:'post',status:'passed',created_at:'2025-01-02'}],
  payments:[{campaign_koc_id:'ck',status:'paid',amount_million:2}],
  actuals:[measured],performance:[{...measured,campaign_koc_id:'ck'}],reviews:[{campaign_koc_id:'ck'}],
  conditions:[],budgets:[],milestones:[],finance:{checks:[]},can_manage:true,
};
assert.ok(lifecycleSteps(data).every(step=>step.done));
const missing=structuredClone(data);
missing.actuals[0].source='';missing.performance[0].measured_to='2099-01-01';missing.reviews=[];
assert.equal(lifecycleSteps(missing)[5].done,false,'Missing or future observations cannot complete analysis');
missing.payments.push({campaign_koc_id:'ck',status:'waiting_approval'});
assert.equal(lifecycleSteps(missing)[6].done,false,'Unapproved payments keep settlement incomplete');
missing.contracts.push({id:'cancelled',campaign_koc_id:'ck',status:'cancelled',created_at:'2025-02-01'});
assert.equal(lifecycleSteps(missing)[3].done,false,'A newer cancellation must supersede an old signed contract');
assert.ok(campaignLifecycle(data).includes('results/memory?campaign=fixture'));
assert.equal(weekOffset('2026-12-29',1),'2027-01-05');
const week=calendarMarkup(data,'2025-01','','week','2025-01-07');
assert.equal((week.match(/data-calendar-day=/g)||[]).length,7);
assert.ok(week.includes('data-calendar-day="2025-01-06"')&&week.includes('data-calendar-day="2025-01-12"'));
assert.ok(week.includes('Caption fixture'));
assert.ok(!calendarMarkup(data,'2025-01','','week','2025-01-14').includes('Caption fixture'));
const invitation=invitationMarkup(data);
assert.ok(invitation.includes('&lt;img')&&!invitation.includes('<img onerror='));
assert.ok(invitationText(data,data.kocs[0]).includes('báo giá'));
assert.ok(invitation.includes('readonly')&&invitation.includes('Sao chép lời mời'));
console.log('Marketing lifecycle, valid observations, week boundaries and invitation escaping passed');
