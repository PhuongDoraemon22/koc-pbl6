from copy import deepcopy
import pytest
from packages.ai_core.decision_summary import summarize_decision


def fixture():
    return {'campaign':{'id':'campaign','name':'Kiểm thử','total_budget_million':999,'status':'draft'},
            'kocs':[{'id':'member','campaign_id':'campaign','display_name':'KOC','final_fee_million':0}],
            'offers':[{'id':'offer2','campaign_koc_id':'member','created_at':'2026-01-02','amount_million':3,'from_party':'koc'},
                      {'id':'offer1','campaign_koc_id':'member','created_at':'2026-01-01','amount_million':5,'from_party':'brand'},
                      {'id':'foreign','campaign_koc_id':'elsewhere','amount_million':999}],
            'approvals':[{'id':'packet','packet_no':1,'status':'pending','snapshot':{
                'campaign':{'total_budget_million':10},'scenario':{'name':'A','estimated_cost_million':8},'kocs':[{}]}}],
            'questions':[{'id':'question','packet_id':'packet','question':'Chưa trả lời','answer':None},
                         {'id':'foreign-question','packet_id':'elsewhere','question':'Bí mật khác'}],
            'conditions':[{'id':'condition','packet_id':'packet','status':'confirmed','content':'Điều kiện đã xác nhận'}],
            'risks':[{'id':'risk','campaign_id':'campaign','status':'open','title':'Nguồn cần xem lại'}]}


def test_negotiation_never_adds_offers_or_turns_missing_prices_into_zero():
    data=fixture();original=deepcopy(data);result=summarize_decision(data,'negotiation')
    offers=[r for r in result['evidence'] if r['kind']=='negotiation_offer']
    assert [r['id'] for r in offers]==['offer1','offer2']
    assert result['excluded_records']==1 and 'foreign' not in str(result['evidence'])
    member=result['evidence'][-1]['facts']
    assert member['quoted_fee_million'] is None and member['final_fee_million']==0
    assert 'không cộng' in result['text'] and not result['used_llm']
    assert data==original


def test_approval_uses_frozen_budget_and_separates_current_risks():
    result=summarize_decision(fixture(),'approval')
    packet=next(r for r in result['evidence'] if r['kind']=='approval_packet')
    assert packet['frozen_snapshot'] and packet['facts']['total_budget_million']==10
    assert '999' not in result['text'] and 'Bí mật khác' not in str(result)
    assert next(r for r in result['evidence'] if r['kind']=='current_risk')['frozen_snapshot'] is False
    assert 'Điều kiện đã lưu (confirmed)' in result['text'] and result['requires_review']


def test_missing_packet_and_unlinked_records_cannot_become_approval_evidence():
    data=fixture();data['approvals']=[];data['risks'][0]['campaign_id']='foreign'
    result=summarize_decision(data,'approval')
    assert not result['evidence'] and result['excluded_records']==1
    assert 'Chưa có snapshot' in result['text']


def test_redacts_contacts_and_keeps_unsafe_numbers_missing():
    data=fixture();data['offers'][0].update(note='Email: person@example.invalid',amount_million=True)
    result=summarize_decision(data,'negotiation')
    assert 'person@example.invalid' not in str(result)
    offer=next(r for r in result['evidence'] if r['id']=='offer2')
    assert offer['facts']['amount_million'] is None


def test_unknown_section_rejected():
    with pytest.raises(ValueError):summarize_decision(fixture(),'arbitrary')
