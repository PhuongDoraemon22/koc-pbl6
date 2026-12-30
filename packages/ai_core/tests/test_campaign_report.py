from copy import deepcopy
from datetime import date
import pytest
from packages.ai_core.campaign_report import summarize_campaign


def workspace():
    return {'campaign':{'id':'campaign-a','name':'Chiến dịch thử','status':'completed','metadata':{}},
            'actuals':[{'id':'measure-a','campaign_id':'campaign-a','views':120,'engagements':0,'cost_million':None,
                        'source':'Dashboard đối tác','measured_from':'2026-01-01','measured_to':'2026-01-07'}],
            'approvals':[{'id':'approval-a','packet_no':1,'status':'approved','snapshot':{
                'campaign':{'start_date':'2026-01-01','end_date':'2026-01-07'},
                'scenario':{'id':'frozen-a','predicted_views_min':80,'predicted_views_max':100}}}],
            'scenarios':[{'id':'draft-b','predicted_views_min':1000,'predicted_views_max':2000}]}


def test_summary_preserves_missing_and_zero_and_cites_every_measurement():
    data=workspace();before=deepcopy(data);result=summarize_campaign(data,today=date(2026,2,1))
    row=result['evidence'][0]
    assert row['values']['engagements']==0 and row['values']['cost_million'] is None
    assert '[measure-a]' in result['text'] and 'Dashboard đối tác' in result['text']
    assert not result['used_llm'] and not row['independently_verified'] and data==before


def test_deviation_uses_frozen_approved_scenario_never_the_current_draft():
    result=summarize_campaign(workspace(),today=date(2026,2,1))
    deviation=result['evidence'][0]['deviations'][0]
    assert deviation['upper']==100 and deviation['position']=='above'
    assert deviation['scenario_id']=='frozen-a' and deviation['approval_id']=='approval-a'
    assert not deviation['is_ai_forecast']


def test_partial_period_does_not_compare_against_whole_campaign():
    data=workspace();data['actuals'][0]['measured_to']='2026-01-06'
    assert not summarize_campaign(data,today=date(2026,2,1))['evidence'][0]['deviations']


@pytest.mark.parametrize('update',[{'source':''},{'measured_to':'2027-01-07'},{'measured_from':None},{'campaign_id':'foreign'}])
def test_invalid_or_foreign_measurements_never_become_report_facts(update):
    data=workspace();data['actuals'][0].update(update)
    result=summarize_campaign(data,today=date(2026,2,1))
    assert not result['evidence'] and result['excluded_measurements']==1
    assert 'Chưa đủ số liệu' in result['text']


def test_overlapping_or_duplicate_rows_are_not_added_and_demo_is_visible():
    data=workspace();data['campaign']['metadata']['is_demo']=True
    data['actuals'] += [dict(data['actuals'][0]),{**data['actuals'][0],'id':'measure-b'}]
    result=summarize_campaign(data,today=date(2026,2,1))
    assert len(result['evidence'])==2 and result['excluded_measurements']==1
    assert '240' not in result['text'] and 'Dữ liệu minh họa' in result['text']


def test_rejected_approval_cannot_supply_a_comparison_baseline():
    data=workspace();data['approvals'][0]['status']='rejected'
    result=summarize_campaign(data,today=date(2026,2,1))
    assert result['baseline'] is None and not result['evidence'][0]['deviations']
