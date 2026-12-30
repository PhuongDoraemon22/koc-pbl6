from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from apps.backend.tests.test_auth import client as client, headers, login, session


def test_operations_routes_require_authentication_and_csrf(client):
    service = Mock()
    service.load.return_value = {"version": "2026-10-19T00:00:00Z"}
    service.command.return_value = {"message": "Đã lưu."}
    client.app.state.operations = service
    assert client.get("/api/v1/operations").status_code == 401
    login(client)
    assert client.get("/api/v1/operations").status_code == 200
    data = {
        "action": "company_save",
        "payload": {"name": "Company"},
        "request_id": str(uuid4()),
        "expected_updated_at": "2026-10-19T00:00:00Z",
    }
    assert client.post("/api/v1/operations/commands", json=data).status_code == 403
    assert (
        client.post(
            "/api/v1/operations/commands", headers=headers(client), json=data
        ).status_code
        == 200
    )
    actor, command = service.command.call_args.args
    assert (
        actor["access_token"] == "private-test-token"
        and command.action == "company_save"
    )


def test_account_security_rotates_cookie_and_never_returns_password(client):
    login(client)
    client.app.state.auth.secure_account = Mock(
        return_value=SimpleNamespace(session=session())
    )
    data = {"current_password": "Old@Password123", "new_password": "New@Password123"}
    assert client.post("/api/v1/auth/account/password", json=data).status_code == 403
    response = client.post(
        "/api/v1/auth/account/password", json=data, headers=headers(client)
    )
    assert response.status_code == 200
    assert "Password" not in response.text
    assert client.cookies.get("koc_session")


def test_export_is_server_authorized_and_neutralizes_formulas(client):
    login(client)
    workflow = Mock()
    client.app.state.campaign_workflows = workflow
    workflow.manual.return_value = {"export_allowed": False}
    campaign = str(uuid4())
    assert client.get(f"/api/v1/studio/campaigns/{campaign}/export").status_code == 403
    workflow.manual.return_value = {
        "export_allowed": True,
        "campaign": {"name": "=COMMAND()"},
        "kocs": [],
        "actuals": [
            {
                "created_at": "2026-10-19",
                "measured_from": "2026-10-01",
                "measured_to": "2026-10-07",
                "views": 1,
                "engagements": 0,
                "clicks": 0,
                "revenue_million": 1,
                "cost_million": 0,
                "source": "@SUM(1)",
            }
        ],
    }
    response = client.get(f"/api/v1/studio/campaigns/{campaign}/export")
    assert (
        response.status_code == 200
        and "'=COMMAND()" in response.text
        and "'@SUM(1)" in response.text
    )
    assert (
        client.get(f"/api/v1/studio/campaigns/{campaign}/export?kind=users").status_code
        == 422
    )


def test_file_upload_requires_csrf_and_rejects_invalid_bytes(client):
    login(client)
    campaign = str(uuid4())
    path = f"/api/v1/studio/campaigns/{campaign}/files"
    assert (
        client.post(
            path, files={"file": ("x.pdf", b"not pdf", "application/pdf")}
        ).status_code
        == 403
    )
    assert (
        client.post(
            path,
            headers=headers(client),
            files={"file": ("x.pdf", b"not pdf", "application/pdf")},
        ).status_code
        == 400
    )
