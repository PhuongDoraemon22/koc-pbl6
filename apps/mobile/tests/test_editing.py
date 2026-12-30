"""Mobile writes must match the existing API and preserve business semantics."""

from uuid import uuid4

import httpx
import pytest

from apps.backend.app.core.config import Settings
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService
from apps.backend.app.modules.studio.schemas import CampaignDraft, CampaignUpdate
from apps.backend.app.modules.studio.workbench import WorkbenchService
from apps.backend.tests.test_auth import PROFILE, FakeAuth
from apps.backend.tests.test_campaign_workflows import Gateway
from apps.backend.tests.test_studio import StudioGateway, rows
from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient, ApiError
from apps.mobile.koc_ai_mobile.state.editing import (
    can_manage,
    can_toggle_task,
    initial_values,
    payload,
    today,
)
from apps.mobile.tests.test_api_client import FastAPITransport

VERSION = "2026-10-17T01:00:00.123456+00:00"
COMPANY, OWNER, CAMPAIGN, KOC = (str(uuid4()) for _ in range(4))
PROFILE_DATA = {
    "id": OWNER,
    "company_id": COMPANY,
    "role": "marketing",
    "is_active": True,
}


def context():
    return {
        "campaign": {
            "id": CAMPAIGN,
            "owner_id": OWNER,
            "status": "draft",
            "updated_at": VERSION,
            "name": "Chiến dịch cũ",
            "product": "",
            "objective": "Mục tiêu cũ",
            "goal_type": "Tăng nhận diện",
            "total_budget_million": "123.45",
            "reserve_budget_million": "17.65",
            "brand_id": None,
            "start_date": "2026-10-01",
            "end_date": "2026-10-31",
            "metadata": {
                "planning": {
                    "product": "Sản phẩm",
                    "industry": "Làm đẹp",
                    "styles": ["Tự nhiên", "Vui vẻ"],
                }
            },
            "kpi": {
                "target_views": 0,
                "target_orders": 20,
                "target_er": "1.125",
                "target_content_count": 6,
            },
        },
        "can_manage": True,
        "members": [{"id": OWNER, "full_name": "Marketing", "role": "marketing"}],
        "kocs": [{"id": KOC, "display_name": "KOC thực tế"}],
        "tasks": [],
        "milestones": [],
        "content": [],
    }


def test_campaign_forms_match_existing_create_update_contract_and_preserve_legacy_allocation():
    data = context()
    values = initial_values("campaign", data)
    values["name"] = "Chiến dịch chỉnh sửa"
    result = payload("campaign", values, data)
    parsed = CampaignUpdate(**result, expected_updated_at=VERSION)
    assert parsed.preserve_allocation
    assert parsed.styles == ["Tự nhiên", "Vui vẻ"]
    assert parsed.target_views == 0 and parsed.target_orders == 20
    assert str(parsed.target_er) == "1.125" and parsed.target_content_count == 6
    assert str(parsed.total_budget_million) == "123.45"
    assert (
        not {"company_id", "owner_id", "status", "reserve_budget_million", "metadata"}
        & result.keys()
    )
    fresh = initial_values("campaign", {})
    fresh.update(
        name="Chiến dịch mới",
        product="Sản phẩm",
        industry="Làm đẹp",
        objective="Tăng nhận diện",
        total_budget_million="10,25",
    )
    created = CampaignDraft(**payload("campaign", fresh, {}), request_id=str(uuid4()))
    assert str(created.total_budget_million) == "10.25" and created.target_views is None


def test_budget_change_requires_explicit_reallocation():
    data = context()
    values = initial_values("campaign", data)
    values["total_budget_million"] = "500"
    with pytest.raises(ValueError, match="bật Cập nhật phân bổ"):
        payload("campaign", values, data)
    values.update(_reallocate=True, koc_percent=90, content_percent=20)
    with pytest.raises(ValueError, match="100%"):
        payload("campaign", values, data)
    values.update(koc_percent=70)
    assert payload("campaign", values, data)["preserve_allocation"] is False


@pytest.mark.parametrize(
    "action,record,changes",
    [
        (
            "task_save",
            None,
            {"title": "Chuẩn bị brief", "assigned_to": OWNER, "due_date": "25/10/2026"},
        ),
        (
            "task_save",
            {"id": str(uuid4()), "title": "Công việc"},
            {"title": "Sửa công việc"},
        ),
        ("milestone_save", None, {"title": "Ra mắt"}),
        ("task_toggle", {"id": str(uuid4()), "completed_at": None}, {"done": True}),
        (
            "milestone_toggle",
            {"id": str(uuid4()), "completed_at": VERSION},
            {"done": False},
        ),
        (
            "content_save",
            None,
            {
                "title": "Video",
                "campaign_koc_id": KOC,
                "caption": "Tiếng Việt có dấu",
                "file_url": "https://example.org/file",
                "publish_date": "25/10/2026",
                "publish_time": "16:30",
            },
        ),
        (
            "content_save",
            {"id": str(uuid4()), "title": "Nội dung"},
            {"title": "Nội dung sửa"},
        ),
        ("content_stage", {"id": str(uuid4())}, {}),
        (
            "actual_save",
            None,
            {"views": "0", "source": "TikTok Analytics", "cost_million": "2,35"},
        ),
        (
            "performance_add",
            None,
            {"campaign_koc_id": KOC, "orders": "12", "source": "Affiliate dashboard"},
        ),
    ],
)
def test_all_write_forms_are_accepted_by_existing_command_schema(
    action, record, changes
):
    data = context()
    data["stage"] = "submitted"
    values = initial_values(action, data, record)
    values.update(changes)
    body = payload(action, values, data, record)
    parsed = CampaignCommand(
        action=action,
        payload=body,
        request_id=str(uuid4()),
        expected_updated_at=VERSION,
    )
    assert parsed.payload
    if action == "actual_save":
        assert parsed.payload["views"] == 0 and parsed.payload["orders"] is None
        assert parsed.payload["cost_million"] == "2.35"


@pytest.mark.parametrize(
    "changes,match",
    [
        ({}, "ít nhất"),
        ({"views": "NaN"}, "số hợp lệ"),
        ({"views": "abc"}, "số hợp lệ"),
        ({"views": "1.5"}, "số hợp lệ"),
        ({"views": "-1"}, "phải từ"),
        ({"views": "2147483648"}, "phải từ"),
        ({"cost_million": "2.355"}, "số hợp lệ"),
        ({"views": "1", "measured_to": "2999-01-01"}, "tương lai"),
        (
            {"views": "1", "measured_from": "2026-02-02", "measured_to": "2026-02-01"},
            "theo thứ tự",
        ),
        ({"views": "1", "source": ""}, "nguồn"),
        (
            {
                "likes": "1",
                "comments": "2",
                "shares": "3",
                "saves": "4",
                "engagements": "11",
            },
            "Tổng tương tác",
        ),
    ],
)
def test_invalid_measurements_fail_before_sending(changes, match):
    data = context()
    values = initial_values("actual_save", data)
    values["source"] = "Nguồn thực tế"
    values.update(changes)
    with pytest.raises(ValueError, match=match):
        payload("actual_save", values, data)


def test_result_components_are_added_without_filling_unknown_metrics():
    data = context()
    values = initial_values("actual_save", data)
    values.update(source="Analytics", likes="1", comments="2", shares="3", saves="4")
    result = payload("actual_save", values, data)
    assert result["engagements"] == 10 and result["views"] is None
    assert result["measured_to"] == today().isoformat()


def test_published_links_require_https_and_published_status():
    data = {**context(), "stage": "published"}
    record = {"id": str(uuid4())}
    values = initial_values("content_stage", data, record)
    for link in (
        "",
        "http://example.org/post",
        "https://user:password@example.org/post",
    ):
        values["published_url"] = link
        with pytest.raises(ValueError):
            payload("content_stage", values, data, record)
    values["published_url"] = "https://example.org/post"
    assert payload("content_stage", values, data, record)["status"] == "published"


@pytest.mark.parametrize(
    "change",
    [
        {"role": "business_admin"},
        {"role": "marketing_manager"},
        {"id": "another"},
        {"is_active": False},
        {"company_id": None},
    ],
)
def test_management_buttons_respect_active_marketing_owner(change):
    assert not can_manage({**PROFILE_DATA, **change}, context())


def test_assignee_can_update_only_task_progress_and_closed_campaign_is_read_only():
    data = context()
    profile = {**PROFILE_DATA, "id": "assignee"}
    task = {"assigned_to": "assignee"}
    assert can_toggle_task(profile, data, task) and not can_manage(profile, data)
    data["campaign"]["status"] = "closed"
    assert not can_toggle_task(profile, data, task) and not can_manage(
        PROFILE_DATA, data
    )


def test_mobile_writes_use_real_backend_validation_csrf_and_caller_service():
    app = create_app(Settings(session_secret="mobile-write-contract"))
    app.state.auth = FakeAuth()
    app.state.auth.profile.update(company_id=COMPANY, role="marketing")
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value.data = {
        "campaign": context()["campaign"]
    }
    app.state.campaign_workflows = CampaignService(gateway)
    api = ApiClient(MobileConfig(), transport=FastAPITransport(app))
    try:
        api.login(PROFILE["email"], "Valid@123")
        body = {
            "action": "task_save",
            "payload": {"title": "Công việc từ mobile"},
            "request_id": str(uuid4()),
            "expected_updated_at": VERSION,
        }
        assert api.campaign_command(CAMPAIGN, body)["campaign"]["id"] == CAMPAIGN
        assert gateway.scopes == [(False, "private-test-token")]
        assert (
            gateway.client_mock.rpc.call_args.args[1]["p_request"] == body["request_id"]
        )
        with pytest.raises(ApiError) as error:
            api.campaign_command(CAMPAIGN, {**body, "payload": {"title": ""}})
        assert error.value.status == 422
        api.http.cookies.delete("koc_csrf")
        with pytest.raises(ApiError) as error:
            api.campaign_command(CAMPAIGN, body)
        assert error.value.status == 403
    finally:
        api.close()


def test_create_edit_options_and_manual_call_the_existing_api_paths():
    seen = []

    def handler(request):
        seen.append(
            (request.method, request.url.path, request.headers.get("X-CSRF-Token"))
        )
        return httpx.Response(
            200, json={"brands": [], "campaign": context()["campaign"]}
        )

    with_client = ApiClient(MobileConfig(), transport=httpx.MockTransport(handler))
    try:
        with_client.http.cookies.set("koc_csrf", "token")
        with_client.campaign_options()
        with_client.campaign_draft(CAMPAIGN)
        with_client.create_campaign({})
        with_client.update_campaign(CAMPAIGN, {})
        with_client.manual(CAMPAIGN)
        assert seen == [
            ("GET", "/api/v1/studio/workbench", None),
            ("GET", f"/api/v1/studio/campaigns/{CAMPAIGN}/draft", None),
            ("POST", "/api/v1/studio/campaigns", "token"),
            ("PUT", f"/api/v1/studio/campaigns/{CAMPAIGN}", "token"),
            ("GET", f"/api/v1/studio/campaigns/{CAMPAIGN}/manual", None),
        ]
    finally:
        with_client.close()


def test_mobile_edit_uses_real_backend_owner_version_and_preserves_existing_reserve():
    app = create_app(Settings(session_secret="mobile-update-contract"))
    app.state.auth = FakeAuth()
    app.state.auth.profile.update(PROFILE_DATA)
    current = context()["campaign"]
    updated = {
        **current,
        "name": "Sửa từ mobile",
        "updated_at": "2026-10-18T00:00:00+00:00",
    }
    gateway = StudioGateway({"campaigns": [rows([current]), rows([updated])]})
    app.state.workbench = WorkbenchService(gateway)
    api = ApiClient(MobileConfig(), transport=FastAPITransport(app))
    try:
        api.login(PROFILE["email"], "Valid@123")
        values = initial_values("campaign", context())
        values["name"] = "Sửa từ mobile"
        body = {
            **payload("campaign", values, context()),
            "expected_updated_at": VERSION,
        }
        assert (
            api.update_campaign(CAMPAIGN, body)["campaign"]["name"] == "Sửa từ mobile"
        )
        query = next(
            query
            for table, query in gateway.queries
            if table == "campaigns" and query.update.called
        )
        stored = query.update.call_args.args[0]
        assert stored["reserve_budget_million"] == "17.65"
        assert stored["metadata"]["planning"]["styles"] == ["Tự nhiên", "Vui vẻ"]
        query.eq.assert_any_call("owner_id", OWNER)
        query.eq.assert_any_call("updated_at", VERSION)
        assert gateway.scopes == [(False, "private-test-token")]
    finally:
        api.close()
