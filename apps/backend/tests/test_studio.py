from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.schemas import CampaignQuery
from apps.backend.app.modules.studio.service import StudioService
from apps.backend.tests.test_auth import PROFILE, client, login
from apps.backend.tests.test_auth_service import UpstreamError

COMPANY = str(uuid4())
CAMPAIGN = str(uuid4())
IDENTITY = {"profile": {**PROFILE, "company_id": COMPANY}, "access_token": "caller-jwt"}


class StudioGateway:
    def __init__(self, responses=None):
        self.responses = responses or {}
        self.scopes = []
        self.queries = []
        self.upstream = Mock()
        self.upstream.table.side_effect = self.query

    def query(self, table):
        query = Mock()
        for method in ("select", "eq", "limit", "order", "in_", "range", "ilike", "contains", "lte", "gte", "insert", "update", "delete"):
            getattr(query, method).return_value = query
        if table == "companies":
            default = SimpleNamespace(data=[{"id": COMPANY, "name": "Test Company", "status": "active"}], count=1)
        else:
            default = SimpleNamespace(data=[], count=0)
        queue = self.responses.get(table, [])
        response = queue.pop(0) if queue else default
        if isinstance(response, Exception):
            query.execute.side_effect = response
        else:
            query.execute.return_value = response
        self.queries.append((table, query))
        return query

    @contextmanager
    def client(self, admin=False, access_token=None):
        self.scopes.append((admin, access_token))
        yield self.upstream


def rows(data, count=None):
    return SimpleNamespace(data=data, count=len(data) if count is None else count)


@pytest.mark.parametrize("role,company,active", [
    ("marketing_manager", COMPANY, True), ("business_admin", COMPANY, True),
    ("system_admin", None, True), ("marketing", None, True), ("marketing", COMPANY, False),
])
@pytest.mark.parametrize("method", ["snapshot", "campaigns", "campaign_detail"])
def test_studio_requires_active_assigned_marketing_before_opening_client(role, company, active, method):
    gateway = StudioGateway()
    identity = {"profile": {**PROFILE, "role": role, "company_id": company, "is_active": active}}
    args = (CampaignQuery(),) if method == "campaigns" else (CAMPAIGN,) if method == "campaign_detail" else ()
    with pytest.raises(AppError) as caught:
        getattr(StudioService(gateway), method)(identity, *args)
    assert caught.value.status_code == 403 and not gateway.scopes


def test_snapshot_uses_caller_jwt_and_only_active_owned_campaigns_for_tasks():
    archived = str(uuid4())
    campaign = {"id": CAMPAIGN, "name": "Campaign", "status": "running"}
    gateway = StudioGateway({
        "campaigns": [rows([campaign]), rows([campaign, {"id": archived, "name": "Closed", "status": "closed"}])],
        "approval_conditions": [rows([{"id": str(uuid4()), "campaign_id": CAMPAIGN, "content": "Check brief", "status": "open", "due_date": "2026-10-15"}])],
        "content_items": [rows([{"id": str(uuid4()), "campaign_id": CAMPAIGN, "title": "Video", "publish_date": "2026-10-17", "status": "needs_revision"}])],
    })
    result = StudioService(gateway).snapshot(IDENTITY)
    assert gateway.scopes == [(False, "caller-jwt")]
    assert [task["kind"] for task in result["tasks"]] == ["condition", "content"]
    assert {task["campaign_id"] for task in result["tasks"]} == {CAMPAIGN}
    for table, query in gateway.queries:
        expected = ("id", COMPANY) if table == "companies" else ("company_id", COMPANY)
        assert expected in [call.args for call in query.eq.call_args_list], table
        query.insert.assert_not_called()
        query.update.assert_not_called()
        query.delete.assert_not_called()
        if table in {"approval_conditions", "content_items"}:
            assert ("campaign_id", [CAMPAIGN]) in [call.args for call in query.in_.call_args_list]
        if table == "approval_conditions":
            query.eq.assert_any_call("assigned_to", PROFILE["id"])


def test_snapshot_without_active_campaigns_does_not_query_tasks():
    gateway = StudioGateway()
    assert StudioService(gateway).snapshot(IDENTITY)["tasks"] == []
    assert not any(table in {"approval_conditions", "content_items"} for table, _ in gateway.queries)


@pytest.mark.parametrize("method", ["snapshot", "campaigns", "campaign_detail"])
def test_suspended_company_is_checked_before_business_queries(method):
    gateway = StudioGateway({"companies": [rows([{"id": COMPANY, "status": "suspended"}])]})
    args = (CampaignQuery(),) if method == "campaigns" else (CAMPAIGN,) if method == "campaign_detail" else ()
    with pytest.raises(AppError) as caught:
        getattr(StudioService(gateway), method)(IDENTITY, *args)
    assert caught.value.status_code == 403
    assert [table for table, _ in gateway.queries] == ["companies"]


def test_campaign_list_filters_company_ownership_status_and_literal_search():
    gateway = StudioGateway({"campaigns": [rows([{"id": CAMPAIGN}], 18)]})
    result = StudioService(gateway).campaigns(IDENTITY, CampaignQuery(search="  50%_test  ", status="running", owned=True, page=2))
    query = next(query for table, query in gateway.queries if table == "campaigns")
    query.eq.assert_any_call("company_id", COMPANY)
    query.eq.assert_any_call("owner_id", PROFILE["id"])
    query.eq.assert_any_call("status", "running")
    query.ilike.assert_called_once_with("name", "%50\\%\\_test%")
    query.range.assert_called_once_with(12, 23)
    assert result["total"] == 18 and result["page"] == 2


def test_campaign_detail_does_not_return_cross_company_records_or_query_children():
    gateway = StudioGateway()
    with pytest.raises(AppError) as caught:
        StudioService(gateway).campaign_detail(IDENTITY, CAMPAIGN)
    assert caught.value.status_code == 404
    assert [table for table, _ in gateway.queries] == ["companies", "campaigns"]
    gateway.queries[-1][1].eq.assert_any_call("company_id", COMPANY)
    gateway.queries[-1][1].eq.assert_any_call("id", CAMPAIGN)


def test_campaign_page_clamps_postgrest_out_of_range_response():
    gateway = StudioGateway({"campaigns": [UpstreamError("PGRST103"), rows([], 14), rows([{"id": CAMPAIGN}], 14)]})
    result = StudioService(gateway).campaigns(IDENTITY, CampaignQuery(page=999))
    assert result["page"] == 2 and result["total"] == 14
    queries = [query for table, query in gateway.queries if table == "campaigns"]
    queries[-1].range.assert_called_once_with(12, 23)


def test_detail_children_are_scoped_and_koc_source_is_read_only():
    koc = str(uuid4())
    gateway = StudioGateway({"campaigns": [rows([{"id": CAMPAIGN}])],
                             "campaign_kocs": [rows([{"id": "link", "koc_id": koc}])]})
    result = StudioService(gateway).campaign_detail(IDENTITY, CAMPAIGN)
    assert result["kocs"][0]["koc_id"] == koc
    assert gateway.scopes == [(False, "caller-jwt")]
    for table, query in gateway.queries:
        if table not in {"companies", "koc_profiles"}:
            query.eq.assert_any_call("company_id", COMPANY)
        if table not in {"companies", "campaigns", "koc_profiles"}:
            query.eq.assert_any_call("campaign_id", CAMPAIGN)
        if table == "koc_profiles":
            query.in_.assert_called_once_with("id", [koc])
        query.insert.assert_not_called()
        query.update.assert_not_called()
        query.delete.assert_not_called()


def test_network_failure_is_sanitized():
    gateway = StudioGateway({"companies": [UpstreamError("offline-with-private-detail")]})
    with pytest.raises(AppError) as caught:
        StudioService(gateway).snapshot(IDENTITY)
    assert caught.value.status_code == 503 and "private-detail" not in caught.value.message


def test_api_and_template_are_role_specific_without_changing_admin(client):
    for path in ("/api/v1/studio", "/api/v1/studio/campaigns", f"/api/v1/studio/campaigns/{CAMPAIGN}"):
        assert client.get(path).status_code == 401
    login(client)
    client.app.state.studio = StudioService(StudioGateway())
    assert client.get('/api/v1/studio').status_code == 403
    assert 'marketing.js' not in client.get('/app').text
    client.app.state.auth.profile['company_id'] = COMPANY
    response = client.get('/app')
    assert 'marketing.js' in response.text and 'id="sidebar"' not in response.text
    assert client.get('/api/v1/studio').status_code == 200
    assert client.get('/api/v1/studio/campaigns').status_code == 200
    for query in ('page=0', 'page_size=25', 'status=unexpected', 'owned=incorrect'):
        assert client.get('/api/v1/studio/campaigns?' + query).status_code == 422
    assert client.get('/api/v1/studio/campaigns/not-a-uuid').status_code == 422
    for role in ('marketing_manager', 'business_admin', 'system_admin'):
        client.app.state.auth.profile['role'] = role
        assert client.get('/api/v1/studio').status_code == 403
        response = client.get('/app')
        assert 'id="sidebar"' in response.text and 'marketing.js' not in response.text
