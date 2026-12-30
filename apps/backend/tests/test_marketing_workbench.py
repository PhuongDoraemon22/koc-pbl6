from copy import deepcopy
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.schemas import CampaignDraft, KocQuery
from apps.backend.app.modules.studio.workbench import WorkbenchService
from apps.backend.tests.test_auth import client, login
from apps.backend.tests.test_studio import CAMPAIGN, COMPANY, IDENTITY, StudioGateway, rows
from apps.backend.tests.test_auth_service import UpstreamError


def draft(**changes):
    return {'request_id': str(uuid4()), 'name': 'Chiến dịch mới', 'product': 'Sản phẩm thử',
            'industry': 'Sáng tạo', 'objective': 'Kể câu chuyện thương hiệu', 'goal_type': 'Tăng nhận diện',
            'total_budget_million': '50.50', 'start_date': '2026-11-01', 'end_date': '2026-12-01', **changes}


@pytest.mark.parametrize('role,company,active', [
    ('marketing_manager', COMPANY, True), ('business_admin', COMPANY, True),
    ('system_admin', None, True), ('marketing', None, True), ('marketing', COMPANY, False),
])
@pytest.mark.parametrize('method', ['load', 'discover', 'create_campaign'])
def test_workbench_authorizes_before_opening_gateway(role, company, active, method):
    gateway = StudioGateway()
    identity = deepcopy(IDENTITY)
    identity['profile'].update(role=role, company_id=company, is_active=active)
    args = (KocQuery(),) if method == 'discover' else (CampaignDraft(**draft()),) if method == 'create_campaign' else ()
    with pytest.raises(AppError) as error:
        getattr(WorkbenchService(gateway), method)(identity, *args)
    assert error.value.status_code == 403 and gateway.scopes == []


def test_workbench_scopes_direct_and_indirect_children_to_verified_campaign():
    link, content, packet, risk, koc = [str(uuid4()) for _ in range(5)]
    campaign = {'id': CAMPAIGN, 'owner_id': IDENTITY['profile']['id']}
    gateway = StudioGateway({
        'campaigns': [rows([campaign]), rows([campaign])],
        'campaign_kocs': [rows([{'id': link, 'koc_id': koc}])],
        'content_items': [rows([{'id': content}])],
        'approval_packets': [rows([{'id': packet}])],
        'brand_safety_flags': [rows([{'id': risk}])],
        'koc_profiles': [rows([{'id': koc}])],
    })
    result = WorkbenchService(gateway).load(IDENTITY, CAMPAIGN)
    assert result['campaign']['id'] == CAMPAIGN
    assert gateway.scopes == [(False, 'caller-jwt')]
    parents = {'negotiation_offers': ('campaign_koc_id', [link]),
               'koc_contracts': ('campaign_koc_id', [link]),
               'payments': ('campaign_koc_id', [link]),
               'koc_performance_results': ('campaign_koc_id', [link]),
               'content_compliance_checks': ('content_item_id', [content]),
               'approval_questions': ('packet_id', [packet]),
               'approval_decisions': ('packet_id', [packet]),
               'approval_koc_decisions': ('packet_id', [packet]),
               'sla_records': ('packet_id', [packet]),
               'risk_assignments': ('risk_id', [risk])}
    for table, query in gateway.queries:
        if table not in ('companies', 'koc_profiles'):
            query.eq.assert_any_call('company_id', COMPANY)
        if table in parents:
            query.in_.assert_any_call(*parents[table])
        query.insert.assert_not_called()
        query.update.assert_not_called()
        query.delete.assert_not_called()
    next(query for table, query in gateway.queries if table == 'koc_profiles').in_.assert_called_once_with('id', [koc])


def test_workbench_unknown_campaign_never_fetches_its_children():
    gateway = StudioGateway()
    with pytest.raises(AppError) as error:
        WorkbenchService(gateway).load(IDENTITY, CAMPAIGN)
    assert error.value.status_code == 404
    assert not any(table in ('campaign_kocs', 'content_items', 'approval_packets') for table, _ in gateway.queries)


@pytest.mark.parametrize('table,key', [('approval_decisions','decisions'), ('approval_koc_decisions','koc_decisions')])
@pytest.mark.parametrize('populated', [False, True])
def test_decision_history_uses_its_real_timestamp_even_when_empty(table, key, populated):
    packet = str(uuid4())
    decision = {'id': str(uuid4()), 'packet_id': packet, 'decided_at': '2026-10-17T00:00:00+00:00'}
    gateway = StudioGateway({
        'campaigns': [rows([{'id': CAMPAIGN, 'owner_id': IDENTITY['profile']['id']}])],
        'approval_packets': [rows([{'id': packet}])],
        table: [rows([decision] if populated else [])],
    })
    result = WorkbenchService(gateway).load(IDENTITY)
    assert result[key] == ([decision] if populated else [])
    query = next(query for name, query in gateway.queries if name == table)
    assert [call.args for call in query.order.call_args_list] == [('decided_at',), ('id',)]
    query.order.assert_any_call('decided_at', desc=True)


def test_workbench_schema_error_never_tells_user_to_rerun_auth_migration():
    gateway = StudioGateway({
        'campaigns': [rows([{'id': CAMPAIGN, 'owner_id': IDENTITY['profile']['id']}])],
        'approval_packets': [rows([{'id': str(uuid4())}])],
        'approval_decisions': [UpstreamError('42703')],
    })
    with pytest.raises(AppError) as caught:
        WorkbenchService(gateway).load(IDENTITY)
    assert caught.value.status_code == 503
    assert '003_auth_onboarding.sql' not in caught.value.message
    assert 'cấu trúc database' in caught.value.message


def test_empty_workbench_skips_parent_dependent_queries_and_reports_limits():
    gateway = StudioGateway({'campaigns': [rows([], 250)]})
    result = WorkbenchService(gateway).load(IDENTITY)
    assert result['campaign'] is None and result['kocs'] == [] and result['payments'] == []
    assert result['truncated'] == ['campaigns']


@pytest.mark.parametrize('change', [
    {'end_date': '2026-01-01'}, {'total_budget_million': '-1'}, {'koc_percent': 90, 'content_percent': 20},
    {'target_views': -1}, {'platform': 'unknown'}, {'styles': ['x'*81]}, {'status': 'approved'},
    {'owner_id': str(uuid4())}, {'company_id': str(uuid4())}, {'metadata': {'fake_ai': True}},
])
def test_draft_rejects_invalid_values_and_privileged_fields(change):
    with pytest.raises(ValidationError):
        CampaignDraft(**draft(**change))


def test_campaign_create_forces_owner_tenant_draft_and_does_not_create_ai_data():
    data = CampaignDraft(**draft())
    gateway = StudioGateway({'campaigns': [rows([]), rows([{'id': str(data.request_id)}])]})
    result = WorkbenchService(gateway).create_campaign(IDENTITY, data)
    assert result['created']
    query = [query for table, query in gateway.queries if table == 'campaigns'][-1]
    payload = query.insert.call_args.args[0]
    assert payload['company_id'] == COMPANY
    assert payload['owner_id'] == IDENTITY['profile']['id']
    assert payload['status'] == 'draft'
    assert payload['metadata']['planning']['koc_percent'] == 70
    assert float(payload['reserve_budget_million']) == 7.58
    assert payload['kpi']['metrics_type'] == 'planning_targets_not_measurements'
    assert all(table in ('companies', 'campaigns') for table, _ in gateway.queries)


def test_campaign_create_is_idempotent_and_brand_must_belong_to_tenant():
    data = CampaignDraft(**draft(brand_id=str(uuid4())))
    gateway = StudioGateway({'campaigns': [rows([{'id': str(data.request_id)}])]})
    assert not WorkbenchService(gateway).create_campaign(IDENTITY, data)['created']
    assert not any(query.insert.called for _, query in gateway.queries)
    gateway = StudioGateway()
    with pytest.raises(AppError) as error:
        WorkbenchService(gateway).create_campaign(IDENTITY, data)
    assert error.value.status_code == 422
    assert not any(query.insert.called for _, query in gateway.queries)


def test_campaign_created_in_demo_company_is_excluded_from_training():
    data = CampaignDraft(**draft())
    gateway = StudioGateway({'companies': [rows([{'id': COMPANY, 'status': 'active'}]), rows([{'metadata': {'is_demo': True}}])],
                             'campaigns': [rows([]), rows([{'id': str(data.request_id)}])]})
    WorkbenchService(gateway).create_campaign(IDENTITY, data)
    query = [query for table, query in gateway.queries if table == 'campaigns'][-1]
    assert query.insert.call_args.args[0]['metadata']['exclude_from_ai_training'] is True


def test_discovery_filters_are_literal_and_never_write_koc_sources():
    gateway = StudioGateway()
    WorkbenchService(gateway).discover(IDENTITY, KocQuery(search='50%_name', platform='TikTok', category='Sáng tạo', region='Hồ Chí Minh', max_fee=5, min_er=3))
    query = next(query for table, query in gateway.queries if table == 'koc_profiles')
    query.ilike.assert_any_call('display_name', '%50\\%\\_name%')
    query.contains.assert_called_once_with('categories', ['Sáng tạo'])
    query.lte.assert_called_once_with('avg_fee_million', 5)
    query.gte.assert_called_once_with('engagement_rate', 3)
    query.insert.assert_not_called()
    assert gateway.scopes == [(False, 'caller-jwt')]


def test_workbench_routes_require_session_role_and_csrf(client):
    payload = draft()
    for path in ('/api/v1/studio/workbench', '/api/v1/studio/kocs'):
        assert client.get(path).status_code == 401
    login(client)
    client.app.state.auth.profile['company_id'] = COMPANY
    gateway = StudioGateway({'campaigns': [rows([]), rows([{'id': payload['request_id']}])]})
    client.app.state.workbench = WorkbenchService(gateway)
    assert client.post('/api/v1/studio/campaigns', json=payload).status_code == 403
    csrf = {'X-CSRF-Token': client.cookies['koc_csrf']}
    assert client.post('/api/v1/studio/campaigns', json=payload, headers=csrf).status_code == 200
    client.app.state.auth.profile['role'] = 'marketing_manager'
    assert client.get('/api/v1/studio/workbench').status_code == 403
    assert client.post('/api/v1/studio/campaigns', json=draft(), headers=csrf).status_code == 403


@pytest.mark.parametrize('method', ['load', 'discover', 'create_campaign'])
def test_workbench_blocks_suspended_company(method):
    gateway = StudioGateway({'companies': [rows([{'id': COMPANY, 'status': 'suspended'}])]})
    args = (KocQuery(),) if method == 'discover' else (CampaignDraft(**draft()),) if method == 'create_campaign' else ()
    with pytest.raises(AppError) as error:
        getattr(WorkbenchService(gateway), method)(IDENTITY, *args)
    assert error.value.status_code == 403
    assert [table for table, _ in gateway.queries] == ['companies']
