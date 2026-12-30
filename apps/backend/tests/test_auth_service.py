import time
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.auth.schemas import ActivationData, RegistrationData, RegistrationStart
from apps.backend.app.modules.auth.service import AuthService
from apps.backend.tests.test_auth import APP_ID, PROFILE, USER_ID, details, session


class Gateway:
    def __init__(self):
        self.upstream = Mock()
        self.settings = SimpleNamespace(storage_bucket="company-verification")
        self.scopes = []

    @contextmanager
    def client(self, admin=False):
        self.scopes.append(admin)
        yield self.upstream


class UpstreamError(Exception):
    def __init__(self, code):
        super().__init__("upstream failure")
        self.code = code


def test_signup_sends_only_name_metadata_and_uses_public_client():
    gateway = Gateway()
    gateway.upstream.auth.sign_up.return_value = SimpleNamespace(user=SimpleNamespace(identities=["identity"]), session=None)
    data = RegistrationStart(email=PROFILE["email"], password="Valid@123", full_name=PROFILE["full_name"])
    AuthService(gateway).start_registration(data)
    payload = gateway.upstream.auth.sign_up.call_args.args[0]
    assert payload["options"]["data"] == {"full_name": PROFILE["full_name"]}
    assert gateway.scopes == [False]


def test_authentication_uses_database_role_instead_of_user_metadata():
    gateway = Gateway()
    gateway.upstream.auth.get_user.return_value = SimpleNamespace(user=SimpleNamespace(id=USER_ID, user_metadata={"role": "system_admin"}))
    query = gateway.upstream.table.return_value.select.return_value.eq.return_value.limit.return_value
    query.execute.return_value = SimpleNamespace(data=[PROFILE.copy()])
    identity = AuthService(gateway).authenticate({"access_token": "access", "refresh_token": "refresh", "expires_at": time.time() + 3600})
    assert identity["profile"]["role"] == "marketing"
    gateway.upstream.auth.get_user.assert_called_once_with("access")
    gateway.upstream.postgrest.auth.assert_called_once_with("access")


def test_expired_session_is_refreshed_before_reading_profile():
    gateway = Gateway()
    refreshed = session()
    gateway.upstream.auth.refresh_session.return_value = SimpleNamespace(session=refreshed, user=SimpleNamespace(id=USER_ID))
    gateway.upstream.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[PROFILE.copy()])
    identity = AuthService(gateway).authenticate({"access_token": "old", "refresh_token": "refresh", "expires_at": time.time() - 1})
    assert identity["refreshed_session"] is refreshed
    gateway.upstream.auth.get_user.assert_not_called()
    gateway.upstream.postgrest.auth.assert_called_once_with(refreshed.access_token)


@pytest.mark.parametrize("error,status", [(UpstreamError("bad_jwt"), 401), (httpx.ConnectError("offline"), 503)], ids=["invalid-session", "network-outage"])
def test_authentication_distinguishes_invalid_session_from_network_failure(error, status):
    gateway = Gateway()
    gateway.upstream.auth.get_user.side_effect = error
    with pytest.raises(AppError) as caught:
        AuthService(gateway).authenticate({"access_token": "access", "refresh_token": "refresh", "expires_at": time.time() + 3600})
    assert caught.value.status_code == status


def document_fixture():
    return {key: {"name": key + ".pdf", "content": b"%PDF-1.7", "extension": "pdf", "content_type": "application/pdf"} for key in ("dkkd", "cccd")}


def test_submission_uses_private_paths_and_excludes_full_identity_number():
    gateway = Gateway()
    gateway.upstream.rpc.return_value.execute.return_value = SimpleNamespace(data=APP_ID)
    result = AuthService(gateway).submit_registration({"profile": PROFILE.copy()}, RegistrationData.model_validate(details()), document_fixture())
    assert result == APP_ID
    payload = gateway.upstream.rpc.call_args.args[1]
    assert payload["p_details"]["identity_last4"] == "8901"
    assert "identity_number" not in payload["p_details"]
    assert "password" not in payload["p_details"]
    assert all(document["path"].startswith(USER_ID + "/") for document in payload["p_documents"].values())
    assert all(document["bucket"] == "company-verification" for document in payload["p_documents"].values())
    gateway.upstream.storage.from_.return_value.remove.assert_not_called()


def test_failed_submission_removes_uploaded_files():
    gateway = Gateway()
    gateway.upstream.rpc.return_value.execute.side_effect = UpstreamError("23505")
    with pytest.raises(AppError) as caught:
        AuthService(gateway).submit_registration({"profile": PROFILE.copy()}, RegistrationData.model_validate(details()), document_fixture())
    assert caught.value.status_code == 409
    removed = gateway.upstream.storage.from_.return_value.remove.call_args.args[0]
    assert len(removed) == 2
    assert all(path.startswith(USER_ID + "/") for path in removed)


def activation_fixture():
    gateway = Gateway()
    tables = {}
    for name in ("invitations", "companies", "profiles"):
        query = Mock()
        for method in ("select", "eq", "is_", "limit"):
            getattr(query, method).return_value = query
        tables[name] = query
    gateway.upstream.table.side_effect = tables.__getitem__
    invitation = {"id": APP_ID, "company_id": APP_ID, "role": "marketing_manager", "expires_at": "2030-01-01T00:00:00Z"}
    tables["invitations"].execute.return_value = SimpleNamespace(data=[invitation])
    tables["companies"].execute.return_value = SimpleNamespace(data=[{"id": APP_ID}])
    tables["profiles"].execute.return_value = SimpleNamespace(data=[PROFILE.copy()])
    gateway.upstream.auth.admin.create_user.return_value = SimpleNamespace(user=SimpleNamespace(id=USER_ID))
    service = AuthService(gateway)
    service.login = Mock(return_value=SimpleNamespace(session=session()))
    service.authenticate = Mock(return_value={"profile": PROFILE.copy()})
    data = ActivationData(email=PROFILE["email"], password="Valid@123", full_name="Test Member", invite_code="a" * 36)
    return service, gateway, tables, invitation, data


def test_activation_passes_expected_code_to_atomic_transaction():
    service, gateway, _, _, data = activation_fixture()
    service.activate(data)
    params = gateway.upstream.rpc.call_args.args[1]
    assert params == {"p_invitation_id": APP_ID, "p_user_id": USER_ID, "p_invite_code": "A" * 36}
    gateway.upstream.auth.admin.delete_user.assert_not_called()


@pytest.mark.parametrize("reason", ["expired", "admin-role", "inactive-company", "missing-migration"])
def test_invalid_invitation_prevents_creating_auth_account(reason):
    service, gateway, tables, invitation, data = activation_fixture()
    if reason == "expired":
        invitation["expires_at"] = "2020-01-01T00:00:00Z"
    elif reason == "admin-role":
        invitation["role"] = "business_admin"
    elif reason == "inactive-company":
        tables["companies"].execute.return_value.data = []
    else:
        invitation.pop("expires_at")
    with pytest.raises(AppError):
        service.activate(data)
    gateway.upstream.auth.admin.create_user.assert_not_called()


@pytest.mark.parametrize("code", ["email_exists", "user_already_exists"])
def test_existing_account_requires_current_password_and_never_resets_or_deletes_it(code):
    service, gateway, _, _, data = activation_fixture()
    gateway.upstream.auth.admin.create_user.side_effect = UpstreamError(code)
    service.activate(data)
    assert service.login.call_args.args[0].password == data.password
    service.authenticate.assert_called_once()
    gateway.upstream.auth.admin.update_user_by_id.assert_not_called()
    gateway.upstream.auth.admin.delete_user.assert_not_called()


def test_wrong_existing_password_cannot_accept_invitation():
    service, gateway, _, _, data = activation_fixture()
    gateway.upstream.auth.admin.create_user.side_effect = UpstreamError("email_exists")
    service.login.side_effect = AppError("Sai mật khẩu", 401)
    with pytest.raises(AppError):
        service.activate(data)
    gateway.upstream.rpc.assert_not_called()
    gateway.upstream.auth.admin.delete_user.assert_not_called()


@pytest.mark.parametrize("committed", [False, True])
def test_failed_activation_only_cleans_up_new_unassigned_account(committed):
    service, gateway, tables, _, data = activation_fixture()
    gateway.upstream.rpc.return_value.execute.side_effect = UpstreamError("P0001")
    tables["profiles"].execute.return_value.data = [{"company_id": APP_ID if committed else None}]
    with pytest.raises(AppError):
        service.activate(data)
    if committed:
        gateway.upstream.auth.admin.delete_user.assert_not_called()
    else:
        gateway.upstream.auth.admin.delete_user.assert_called_once_with(USER_ID)
