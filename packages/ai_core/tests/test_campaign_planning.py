from packages.ai_core.campaign_planning import campaign_teams

def row(identifier,followers,fee=None,utility=80,category='Mỹ phẩm'):
    return {'id':identifier,'display_name':identifier,'fee_million':fee,'utility':utility,
        'follower_count':followers,'categories':[category],'platform':'TikTok'}

def test_unquoted_creators_can_be_suggested_without_inventing_cost_or_forecast():
    data=[row('large',500000,utility=95),row('medium',150000,utility=90),row('micro',10000,utility=85),row('tiny',3000,utility=80)]
    result=campaign_teams(data,50,max_count=2)
    assert len(result['alternatives'])>=2
    for plan in result['alternatives']:
        assert plan['quote_required'] and not plan['feasible']
        assert plan['cost_million'] is plan['remaining_million'] is plan['known_cost_million'] is None
        assert plan['missing_quotes']==2 and not plan['is_performance_forecast']
        assert not plan['automatically_persisted'] and not plan['is_unique_reach']
        assert all(row['fee_million'] is None for row in plan['team'])

def test_recorded_zero_and_partial_prices_remain_distinct():
    result=campaign_teams([row('free',1000,0,95),row('unknown',50000,None,90)],10,max_count=2)
    plan=result['alternatives'][0]
    assert plan['known_cost_million']==0 and plan['known_quotes']==1
    assert plan['cost_million'] is None and plan['missing_quotes']==1

def test_known_costs_respect_budget_share_and_required_categories():
    data=[row('too-expensive',10000,9),row('valid-a',20000,3),row('valid-b',25000,4),row('invalid',20000,-1)]
    result=campaign_teams(data,10,max_count=3,max_fee_share=.4,required_categories=['Mỹ phẩm'])
    assert result['alternatives']
    for plan in result['alternatives']:
        assert plan['feasible'] and plan['cost_million']<=10
        assert {r['id'] for r in plan['team']}=={'valid-a','valid-b'}
    assert not campaign_teams(data,10,required_categories=['Thể thao'])['alternatives']

def test_duplicate_teams_are_not_faked_as_three_different_options():
    assert len(campaign_teams([row('only',5000)],10)['alternatives'])==1
