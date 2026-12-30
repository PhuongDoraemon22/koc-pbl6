from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.auth.schemas import AccountSecurityData
from apps.backend.app.modules.auth.service import AuthService
from apps.backend.app.modules.studio.files import BusinessFiles
from apps.backend.tests.test_auth import PROFILE


class Gateway:
    def __init__(self):
        self.upstream = Mock()
        self.scopes = []
        self.settings = SimpleNamespace(storage_bucket="company-verification")

    @contextmanager
    def client(self, admin=False, access_token=None):
        self.scopes.append((admin, access_token))
        yield self.upstream


def identity(role="marketing"):
    return {
        "profile": {**PROFILE, "company_id": str(uuid4()), "role": role},
        "access_token": "caller-token",
    }


def test_account_passwords_are_redacted_and_strong():
    data = AccountSecurityData(
        current_password="Old@Password123", new_password="New@Password123"
    )
    assert "Old@" not in repr(data) and "New@" not in repr(data)
    with pytest.raises(ValidationError):
        AccountSecurityData(current_password="old", new_password="weak")


@pytest.mark.parametrize("change_password", [True, False])
def test_account_security_reauthenticates_same_user_and_revokes_other_sessions(
    change_password,
):
    gateway = Gateway()
    actor = identity()
    result = SimpleNamespace(
        user=SimpleNamespace(id=actor["profile"]["id"]),
        session=SimpleNamespace(access_token="new-session"),
    )
    gateway.upstream.auth.sign_in_with_password.return_value = result
    data = AccountSecurityData(
        current_password="Old@Password123", new_password="New@Password123"
    )
    assert AuthService(gateway).secure_account(actor, data, change_password) is result
    assert gateway.scopes == [(False, None)]
    gateway.upstream.auth.sign_out.assert_called_once_with({"scope": "others"})
    assert gateway.upstream.auth.update_user.call_count == int(change_password)


def test_reauth_subject_mismatch_never_updates_or_revokes():
    gateway = Gateway()
    gateway.upstream.auth.sign_in_with_password.return_value = SimpleNamespace(
        user=SimpleNamespace(id=str(uuid4())), session=object()
    )
    with pytest.raises(AppError):
        AuthService(gateway).secure_account(
            identity(),
            AccountSecurityData(
                current_password="Old@Password123", new_password="New@Password123"
            ),
            True,
        )
    gateway.upstream.auth.update_user.assert_not_called()
    gateway.upstream.auth.sign_out.assert_not_called()


def test_wrong_current_password_does_not_expire_existing_session():
    gateway = Gateway()
    error = RuntimeError("Private credential error")
    error.code = "invalid_credentials"
    gateway.upstream.auth.sign_in_with_password.side_effect = error
    with pytest.raises(AppError) as caught:
        AuthService(gateway).secure_account(
            identity(), AccountSecurityData(current_password="Wrong@123")
        )
    assert caught.value.status_code == 400 and "Private" not in caught.value.message


def test_file_upload_authorizes_caller_before_using_private_storage():
    gateway = Gateway()
    actor = identity()
    campaign = str(uuid4())
    gateway.upstream.rpc.return_value.execute.return_value = SimpleNamespace(
        data={"can_manage": True, "campaign": {"status": "draft"}}
    )
    result = BusinessFiles(gateway).upload(
        actor,
        b"%PDF-fixture",
        "signed.pdf",
        "pdf",
        "application/pdf",
        campaign_id=campaign,
    )
    assert result["reference"].startswith("attachment:")
    assert gateway.scopes == [(False, "caller-token"), (True, None)]
    storage = gateway.upstream.storage.from_.return_value
    path = storage.upload.call_args.args[0]
    assert path.startswith(actor["profile"]["company_id"] + "/" + campaign + "/")
    assert ".." not in path and "signed.pdf" not in path
    gateway.upstream.storage.from_.assert_called_with("business-private")


def test_failed_file_metadata_removes_uploaded_object():
    gateway = Gateway()
    actor = identity()
    calls = 0

    def execute():
        nonlocal calls
        calls += 1
        if calls == 1:
            return SimpleNamespace(
                data={"can_manage": True, "campaign": {"status": "draft"}}
            )
        raise RuntimeError("Failed metadata insert")

    gateway.upstream.rpc.return_value.execute.side_effect = execute
    with pytest.raises(AppError):
        BusinessFiles(gateway).upload(
            actor,
            b"%PDF-fixture",
            "signed.pdf",
            "pdf",
            "application/pdf",
            campaign_id=str(uuid4()),
        )
    gateway.upstream.storage.from_.return_value.remove.assert_called_once()


def test_non_owner_upload_is_rejected_before_admin_storage():
    gateway = Gateway()
    gateway.upstream.rpc.return_value.execute.return_value = SimpleNamespace(
        data={"can_manage": False, "campaign": {"status": "draft"}}
    )
    with pytest.raises(AppError) as caught:
        BusinessFiles(gateway).upload(
            identity(),
            b"%PDF-fixture",
            "file.pdf",
            "pdf",
            "application/pdf",
            campaign_id=str(uuid4()),
        )
    assert caught.value.status_code == 403
    assert all(not scope[0] for scope in gateway.scopes)
    gateway.upstream.storage.from_.assert_not_called()


def test_legal_signed_url_requires_document_in_current_role_workspace():
    gateway = Gateway()
    gateway.upstream.rpc.return_value.execute.return_value = SimpleNamespace(
        data={"legal": []}
    )
    with pytest.raises(AppError) as caught:
        BusinessFiles(gateway).signed(identity("business_admin"), str(uuid4()), "legal")
    assert caught.value.status_code == 403
    gateway.upstream.storage.from_.assert_not_called()
