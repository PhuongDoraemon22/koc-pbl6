import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import ROOT
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.kocs import DirectoryQuery, KocCommand, KocService
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414 - Export the pytest fixture.
from apps.backend.tests.test_auth import headers, login
from apps.backend.tests.test_campaign_workflows import Gateway, identity


def command(action="preferences_bulk", payload=None, **changes):
    return {
        "action": action,
        "payload": payload or {"ids": [str(uuid4())], "operation": "watch"},
        "request_id": str(uuid4()),
        "expected_updated_at": "2026-10-19T00:00:00Z",
        **changes,
    }


@pytest.mark.parametrize(
    "change",
    [
        {"platforms": ["Unknown"]},
        {"tiers": ["macro"]},
        {"audience_gender": "unknown"},
        {"audience_age": "18-35"},
        {"max_fee": -1},
        {"fit_score": 80},
        {"cooperated": "yes"},
        {"categories": [""]},
        {"min_er": 101},
        {"sort": "ai_fit"},
    ],
)
def test_directory_validates_manual_filters(change):
    with pytest.raises(ValidationError):
        DirectoryQuery.model_validate(change)


@pytest.mark.parametrize(
    "action,payload,campaign",
    [
        ("preferences_bulk", {"ids": [], "operation": "watch"}, None),
        ("preferences_bulk", {"ids": [str(uuid4())] * 2, "operation": "watch"}, None),
        (
            "shortlist_bulk",
            {"ids": [str(uuid4())], "group_type": "risky", "notes": ""},
            str(uuid4()),
        ),
        ("shortlist_contact", {}, None),
        ("crm_save", {"koc_id": str(uuid4()), "health": 6}, None),
        ("crm_save", {"koc_id": str(uuid4()), "fit_score": 95}, None),
        ("crm_contact", {"koc_id": str(uuid4()), "note": ""}, None),
    ],
)
def test_koc_commands_validate_scope_and_content(action, payload, campaign):
    with pytest.raises(ValidationError):
        KocCommand.model_validate(command(action, payload, campaign_id=campaign))


def test_rpc_uses_caller_jwt_and_zero_fee_stays_zero():
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value.data = {
        "schema_version": 2
    }
    KocService(gateway).directory(
        identity(), DirectoryQuery(max_fee=0, platforms=["TikTok", "Instagram"])
    )
    name, args = gateway.client_mock.rpc.call_args.args
    assert name == "manual_koc_directory" and args["p_query"]["max_fee"] == 0
    assert args["p_query"]["platforms"] == ["TikTok", "Instagram"]
    assert gateway.scopes == [(False, "caller-jwt")]


def test_old_directory_cannot_silently_ignore_advanced_filters():
    with pytest.raises(AppError) as caught:
        KocService(Gateway()).directory(identity(), DirectoryQuery(tiers=["large"]))
    assert (
        caught.value.status_code == 503
        and "012_koc_workspace.sql" in caught.value.message
    )


@pytest.mark.parametrize("code", ["PGRST202", "42P01", "42883", "42703"])
def test_missing_koc_migration_actionable(code):
    error = RuntimeError("private upstream detail")
    error.code = code
    with pytest.raises(AppError) as caught:
        KocService(Gateway(error)).hub(identity())
    assert (
        caught.value.status_code == 503
        and "012_koc_workspace.sql" in caught.value.message
    )
    assert "private" not in caught.value.message


def test_routes_require_auth_csrf_and_typed_filters(client):
    from unittest.mock import Mock

    service = Mock()
    service.hub.return_value = {"schema_version": 2}
    service.directory.return_value = {"total": 0}
    service.command.return_value = {"count": 1}
    client.app.state.kocs = service
    assert client.get("/api/v1/studio/kocs").status_code == 401
    login(client)
    assert client.post("/api/v1/studio/kocs/search", json={}).status_code == 403
    assert (
        client.post(
            "/api/v1/studio/kocs/search",
            headers=headers(client),
            json={"fit_score": 80},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/studio/kocs/search",
            headers=headers(client),
            json={"platforms": ["TikTok"]},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/studio/kocs/commands", headers=headers(client), json=command()
        ).status_code
        == 200
    )
    assert client.get("/api/v1/studio/kocs").json()["schema_version"] == 2


def test_koc_browser_models():
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("koc_model.mjs"))],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr
