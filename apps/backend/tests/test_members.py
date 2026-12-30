from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import Settings
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.members.schemas import InvitationData, PeopleQuery
from apps.backend.app.modules.members.service import MembersService
from apps.backend.app.services.invitation_email import InvitationEmail, invitation_link
from apps.backend.tests.test_auth import PROFILE, client, headers, login
from apps.backend.tests.test_auth_service import Gateway, UpstreamError

COMPANY = str(uuid4())
INVITE = str(uuid4())
ROW = {"id": INVITE, "email": "member@example.org", "full_name": "Test Member",
       "role": "marketing", "invite_code": "A" * 36, "expires_at": "2030-01-01T00:00:00Z"}
IDENTITY = {"profile": {**PROFILE, "company_id": COMPANY, "role": "business_admin"}}


def setup_service(mode="manual"):
    gateway = Gateway()
    gateway.settings = Settings(public_url="https://app.example.org")
    mailer = Mock(mode=mode)
    gateway.upstream.rpc.return_value.execute.return_value = SimpleNamespace(
        data={"invitation": ROW.copy(), "company_name": "Test Company"})
    return MembersService(gateway, mailer), gateway, mailer


@pytest.mark.parametrize("role,company,active", [
    ("marketing", COMPANY, True), ("marketing_manager", COMPANY, True),
    ("system_admin", None, True), ("business_admin", None, True), ("business_admin", COMPANY, False),
])
@pytest.mark.parametrize("action", ["list", "create", "resend", "revoke"])
def test_all_operations_require_active_business_admin_before_service_key(role, company, active, action):
    service, gateway, _ = setup_service()
    identity = {"profile": {**PROFILE, "role": role, "company_id": company, "is_active": active}}
    argument = PeopleQuery() if action == "list" else InvitationData(email=ROW["email"], role="marketing") if action == "create" else INVITE
    with pytest.raises(AppError) as caught:
        getattr(service, action)(identity, argument)
    assert caught.value.status_code == 403
    assert not gateway.scopes


def test_create_uses_verified_actor_and_manual_mode_never_sends_email():
    service, gateway, mailer = setup_service()
    response = service.create(IDENTITY, InvitationData(email=" Member@Example.org ", role="marketing"))
    name, params = gateway.upstream.rpc.call_args.args
    assert name == "manage_company_invitation"
    assert params["p_actor_id"] == PROFILE["id"] and "p_company_id" not in params
    assert params["p_email"] == ROW["email"] and params["p_role"] == "marketing"
    assert response["invitation"]["delivery_status"] == "manual"
    assert "chưa được gửi" in response["message"]
    mailer.send.assert_not_called()
    parts = urlsplit(response["invitation"]["activation_url"])
    assert not parts.query and parse_qs(parts.fragment)["code"] == [ROW["invite_code"]]


@pytest.mark.parametrize("failed", [False, True])
def test_smtp_success_or_failure_does_not_lose_saved_invitation(failed):
    service, gateway, mailer = setup_service("smtp")
    gateway.upstream.rpc.return_value.execute.side_effect = [
        SimpleNamespace(data={"invitation": ROW.copy(), "company_name": "Test"}), SimpleNamespace(data=True)]
    if failed:
        mailer.send.side_effect = OSError("private-provider-secret")
    response = service.resend(IDENTITY, INVITE)
    assert response["invitation"]["delivery_status"] == ("failed" if failed else "sent")
    assert "private-provider-secret" not in str(response)
    name, params = gateway.upstream.rpc.call_args.args
    assert name == "record_invitation_delivery" and params["p_invite_code"] == ROW["invite_code"]


def test_racing_resend_does_not_expose_stale_link():
    service, gateway, _ = setup_service("smtp")
    gateway.upstream.rpc.return_value.execute.side_effect = [
        SimpleNamespace(data={"invitation": ROW.copy(), "company_name": "Test"}), SimpleNamespace(data=False)]
    row = service.resend(IDENTITY, INVITE)["invitation"]
    assert row["delivery_status"] == "superseded" and not row["activation_url"] and not row.get("invite_code")


def test_list_forwards_typed_filters_without_building_postgrest_search_strings():
    service, gateway, _ = setup_service()
    gateway.upstream.rpc.return_value.execute.return_value.data = {"items": [], "total": 0}
    service.list(IDENTITY, PeopleQuery(view="invitations", page=2, search="%,id.eq.secret"))
    params = gateway.upstream.rpc.call_args.args[1]
    assert params["p_search"] == "%,id.eq.secret" and params["p_page"] == 2


def test_missing_migration_has_actionable_message():
    service, gateway, _ = setup_service()
    gateway.upstream.rpc.return_value.execute.side_effect = UpstreamError("PGRST202")
    with pytest.raises(AppError, match="004_member_invitations.sql"):
        service.list(IDENTITY, PeopleQuery())


@pytest.mark.parametrize("extra", [{"company_id": COMPANY}, {"role": "system_admin"}, {"role": "business_admin"}])
def test_invitation_schema_rejects_tenant_spoofing_and_admin_roles(extra):
    with pytest.raises(ValidationError):
        InvitationData.model_validate({"email": ROW["email"], "role": "marketing", **extra})


def test_members_api_auth_csrf_validation_and_template_access(client):
    assert client.get("/api/v1/members").status_code == 401
    login(client)
    service, gateway, _ = setup_service()
    client.app.state.members = service
    assert client.get("/api/v1/members").status_code == 403
    assert "members-template" not in client.get("/app").text
    client.app.state.auth.profile.update(role="business_admin", company_id=COMPANY)
    assert "members-template" in client.get("/app").text
    for query in ("page=0", "page_size=51", "role=system_admin", "view=other"):
        assert client.get("/api/v1/members?" + query).status_code == 422
    body = {"email": ROW["email"], "role": "marketing"}
    path = "/api/v1/members/invitations"
    assert client.post(path, json=body).status_code == 403
    assert client.post(path, json=body, headers={**headers(client), "Origin": "https://evil.example"}).status_code == 403
    assert client.post(path, json={**body, "company_id": COMPANY}, headers=headers(client)).status_code == 422
    assert client.post(path, json=body, headers=headers(client)).status_code == 200
    assert client.post(path + "/invalid/resend", headers=headers(client)).status_code == 422
    assert all(gateway.scopes)


@pytest.mark.parametrize("missing", [False, True])
def test_health_checks_invitation_migration_with_read_only_queries(client, missing):
    gateway = Gateway()
    query = Mock()
    query.select.return_value = query
    query.limit.return_value = query
    if missing:
        query.execute.side_effect = UpstreamError("42703")
    gateway.upstream.table.side_effect = lambda table: query if table == "invitations" else Mock()
    client.app.state.gateway = gateway
    response = client.get('/api/v1/health')
    if missing:
        assert response.status_code == 503 and '004_member_invitations.sql' in response.json()['message']
    else:
        assert response.status_code == 200 and response.json()['members'] == 'ready'
    query.insert.assert_not_called()
    query.update.assert_not_called()
    query.delete.assert_not_called()


@pytest.mark.parametrize("security", ["starttls", "ssl"])
def test_email_uses_verified_tls_and_vietnamese_content_without_network(security):
    settings = replace(Settings(), invitation_email_mode="smtp", smtp_host="smtp.example.org", smtp_from="KOC.AI <invite@example.org>", smtp_username="user", smtp_password="private", smtp_security=security)
    with patch("apps.backend.app.services.invitation_email.smtplib.SMTP") as plain, patch("apps.backend.app.services.invitation_email.smtplib.SMTP_SSL") as secured:
        transport = secured if security == "ssl" else plain
        smtp = transport.return_value.__enter__.return_value
        smtp.send_message.return_value = {}
        InvitationEmail(settings).send(ROW, "Test Company")
        message = smtp.send_message.call_args.args[0]
        assert message["To"] == ROW["email"] and "Lời mời" in message["Subject"]
        assert invitation_link(settings, ROW) in message.get_content()
        smtp.login.assert_called_once_with("user", "private")
        if security == "starttls":
            context = smtp.starttls.call_args.kwargs["context"]
        else:
            context = secured.call_args.kwargs["context"]
        assert context.check_hostname


def test_email_rejects_unencrypted_transport_and_header_injection():
    for settings, row in [
        (replace(Settings(), invitation_email_mode="smtp", smtp_security="none"), ROW),
        (replace(Settings(), invitation_email_mode="smtp", smtp_host="host", smtp_from="test@example.org"), {**ROW, "email": "test@example.org\nBcc: other@example.org"}),
    ]:
        with patch("apps.backend.app.services.invitation_email.smtplib.SMTP") as smtp:
            with pytest.raises(ValueError):
                InvitationEmail(settings).send(row, "Test")
            smtp.assert_not_called()
