from copy import deepcopy
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.schemas import CampaignUpdate
from apps.backend.app.modules.studio.workbench import WorkbenchService
from apps.backend.tests.test_auth import client, login
from apps.backend.tests.test_marketing_workbench import draft
from apps.backend.tests.test_studio import CAMPAIGN, COMPANY, IDENTITY, StudioGateway, rows

VERSION = '2026-10-17T01:00:00.123456+00:00'


@pytest.mark.parametrize('preserve,expected', [(True, 4), (False, 0)])
def test_explicit_reallocation_resets_reserve_adjustment_but_preserve_keeps_it(preserve, expected):
    record = campaign(total_budget_million=30, reserve_budget_million=6)
    record['metadata']['budget_adjustments'] = {'reserve_released_million': 4, 'custom': True}
    gateway = StudioGateway({'campaigns': [rows([record]), rows([record])]})
    WorkbenchService(gateway).update_campaign(IDENTITY, CAMPAIGN, CampaignUpdate(**changes(total_budget_million=30, preserve_allocation=preserve)))
    update = [q for table, q in gateway.queries if table == 'campaigns'][-1].update.call_args.args[0]
    assert update['metadata']['budget_adjustments'] == {'reserve_released_million': expected, 'custom': True}


def changes(**extra):
    values = draft(**{'expected_updated_at': VERSION, **extra})
    values.pop('request_id')
    return values


def campaign(**extra):
    return {'id': CAMPAIGN, 'owner_id': IDENTITY['profile']['id'], 'status': 'draft',
            'updated_at': VERSION,
            'metadata': {'is_demo': True, 'exclude_from_ai_training': True, 'seed_tag': 'original',
                         'planning': {'custom_setting': 'preserve me'}},
            'kpi': {'custom_metric': 123, 'target_views': 1}, **extra}


def call(service, method, identity=IDENTITY, data=None):
    return getattr(service, method)(identity, CAMPAIGN, *( (data or CampaignUpdate(**changes()),) if method == 'update_campaign' else () ))


@pytest.mark.parametrize('method', ['draft', 'update_campaign'])
@pytest.mark.parametrize('role,company,active', [
    ('marketing_manager', COMPANY, True), ('business_admin', COMPANY, True),
    ('system_admin', None, True), ('marketing', None, True), ('marketing', COMPANY, False),
])
def test_edit_requires_active_assigned_marketing(method, role, company, active):
    gateway = StudioGateway()
    identity = deepcopy(IDENTITY)
    identity['profile'].update(role=role, company_id=company, is_active=active)
    with pytest.raises(AppError) as error:
        call(WorkbenchService(gateway), method, identity)
    assert error.value.status_code == 403 and not gateway.scopes


@pytest.mark.parametrize('method', ['draft', 'update_campaign'])
@pytest.mark.parametrize('record,status', [
    (None, 404), (campaign(owner_id=str(uuid4())), 403), (campaign(owner_id=None), 403),
])
def test_edit_checks_tenant_and_owner_before_writing(method, record, status):
    gateway = StudioGateway({'campaigns': [rows([record] if record else [])]})
    with pytest.raises(AppError) as error:
        call(WorkbenchService(gateway), method)
    assert error.value.status_code == status
    for table, query in gateway.queries:
        assert table in ('companies', 'campaigns')
        query.update.assert_not_called()
        if table == 'campaigns':
            query.eq.assert_any_call('company_id', COMPANY)
            query.eq.assert_any_call('id', CAMPAIGN)


@pytest.mark.parametrize('method', ['draft', 'update_campaign'])
@pytest.mark.parametrize('status', ['planning', 'koc_search', 'shortlisted', 'negotiating',
    'waiting_approval', 'waiting_high_approval', 'approved', 'running', 'completed',
    'analyzed', 'closed', 'revision_required', 'rejected'])
def test_edit_never_changes_non_draft_campaigns(method, status):
    gateway = StudioGateway({'campaigns': [rows([campaign(status=status)])]})
    with pytest.raises(AppError) as error:
        call(WorkbenchService(gateway), method)
    assert error.value.status_code == 409
    assert not any(query.update.called for _, query in gateway.queries)


@pytest.mark.parametrize('method', ['draft', 'update_campaign'])
def test_edit_checks_company_is_still_active(method):
    gateway = StudioGateway({'companies': [rows([{'id': COMPANY, 'status': 'suspended'}])]})
    with pytest.raises(AppError) as error:
        call(WorkbenchService(gateway), method)
    assert error.value.status_code == 403
    assert [table for table, _ in gateway.queries] == ['companies']


def test_editor_returns_only_scoped_campaign_and_brand_choices():
    gateway = StudioGateway({'campaigns': [rows([campaign()])]})
    result = WorkbenchService(gateway).draft(IDENTITY, CAMPAIGN)
    assert result['campaign']['updated_at'] == VERSION
    assert gateway.scopes == [(False, 'caller-jwt')]
    assert set(result) == {'campaign', 'brands'}
    next(query for table, query in gateway.queries if table == 'brands').eq.assert_any_call('company_id', COMPANY)


@pytest.mark.parametrize('version', ['2026-10-16T00:00:00+00:00', None])
def test_stale_or_missing_version_fails_without_attempting_update(version):
    gateway = StudioGateway({'campaigns': [rows([campaign(updated_at=version)])]})
    with pytest.raises(AppError) as error:
        WorkbenchService(gateway).update_campaign(IDENTITY, CAMPAIGN, CampaignUpdate(**changes()))
    assert error.value.status_code == 409
    assert not any(query.update.called for _, query in gateway.queries)


def test_update_is_atomic_scoped_and_preserves_metadata_and_other_kpi():
    gateway = StudioGateway({'campaigns': [rows([campaign()]), rows([campaign(updated_at='2026-10-17T02:00:00+00:00')])]})
    result = WorkbenchService(gateway).update_campaign(IDENTITY, CAMPAIGN, CampaignUpdate(**changes(target_views=0)))
    query = [query for table, query in gateway.queries if table == 'campaigns'][-1]
    assert [item.args for item in query.eq.call_args_list] == [
        ('company_id', COMPANY), ('id', CAMPAIGN), ('owner_id', IDENTITY['profile']['id']),
        ('status', 'draft'), ('updated_at', VERSION)]
    values = query.update.call_args.args[0]
    assert not set(values) & {'id', 'owner_id', 'company_id', 'status', 'updated_at', 'expected_updated_at', 'request_id', 'created_at'}
    assert values['metadata']['is_demo'] is True
    assert values['metadata']['exclude_from_ai_training'] is True
    assert values['metadata']['seed_tag'] == 'original'
    assert values['metadata']['planning']['custom_setting'] == 'preserve me'
    assert values['kpi']['custom_metric'] == 123 and values['kpi']['target_views'] == 0
    assert values['reserve_budget_million'] == '7.58'
    assert result['campaign']['updated_at'] != VERSION
    assert gateway.scopes == [(False, 'caller-jwt')]
    assert {table for table, _ in gateway.queries} == {'companies', 'campaigns'}


def test_concurrent_state_or_owner_change_between_read_and_update_is_a_conflict():
    gateway = StudioGateway({'campaigns': [rows([campaign()]), rows([])]})
    with pytest.raises(AppError) as error:
        WorkbenchService(gateway).update_campaign(IDENTITY, CAMPAIGN, CampaignUpdate(**changes()))
    assert error.value.status_code == 409
    assert len([query for _, query in gateway.queries if query.update.called]) == 1


def test_legacy_draft_reserve_and_unknown_allocation_are_preserved_when_requested():
    original = campaign(total_budget_million=30, reserve_budget_million=6)
    gateway = StudioGateway({'campaigns': [rows([original]), rows([original])]})
    WorkbenchService(gateway).update_campaign(IDENTITY, CAMPAIGN, CampaignUpdate(**changes(total_budget_million=30, preserve_allocation=True)))
    query = [query for table, query in gateway.queries if table == 'campaigns'][-1]
    values = query.update.call_args.args[0]
    assert values['reserve_budget_million'] == 6
    assert not set(values['metadata']['planning']) & {'koc_percent', 'content_percent'}
    assert values['metadata']['planning']['custom_setting'] == 'preserve me'


def test_budget_change_cannot_silently_preserve_an_old_allocation():
    original = campaign(total_budget_million=30, reserve_budget_million=6)
    gateway = StudioGateway({'campaigns': [rows([original])]})
    with pytest.raises(AppError) as error:
        WorkbenchService(gateway).update_campaign(IDENTITY, CAMPAIGN, CampaignUpdate(**changes(preserve_allocation=True)))
    assert error.value.status_code == 422
    assert not any(query.update.called for _, query in gateway.queries)


def test_update_rejects_brand_from_other_tenant():
    gateway = StudioGateway({'campaigns': [rows([campaign()])]})
    with pytest.raises(AppError) as error:
        WorkbenchService(gateway).update_campaign(IDENTITY, CAMPAIGN, CampaignUpdate(**changes(brand_id=str(uuid4()))))
    assert error.value.status_code == 422
    assert not any(query.update.called for _, query in gateway.queries)


@pytest.mark.parametrize('extra', [
    {'status':'approved'}, {'company_id':str(uuid4())}, {'owner_id':str(uuid4())},
    {'id':str(uuid4())}, {'metadata':{}}, {'kpi':{}}, {'updated_at':VERSION},
    {'expected_updated_at':'2026-10-17T01:00:00'}, {'expected_updated_at':None},
    {'end_date':'2026-01-01'}, {'koc_percent':90, 'content_percent':20},
])
def test_update_validates_all_fields_and_does_not_accept_privileged_fields(extra):
    with pytest.raises(ValidationError):
        CampaignUpdate(**changes(**extra))


def test_update_api_requires_session_csrf_and_validates_payload(client):
    path = f'/api/v1/studio/campaigns/{CAMPAIGN}'
    assert client.get(path+'/draft').status_code == 401
    login(client)
    client.app.state.auth.profile['company_id'] = COMPANY
    gateway = StudioGateway({'campaigns':[rows([campaign()]), rows([campaign()]), rows([campaign()])]})
    client.app.state.workbench = WorkbenchService(gateway)
    assert client.get(path+'/draft').status_code == 200
    assert client.put(path, json=changes()).status_code == 403
    csrf = {'X-CSRF-Token':client.cookies['koc_csrf']}
    assert client.put(path, json=changes(status='approved'), headers=csrf).status_code == 422
    assert client.put(path, json=changes(), headers=csrf).status_code == 200
    client.app.state.auth.profile['role'] = 'business_admin'
    assert client.get(path+'/draft').status_code == 403
    assert client.put(path, json=changes(), headers=csrf).status_code == 403
