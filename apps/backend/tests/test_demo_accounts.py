import json
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest

from apps.backend.app.core.config import Settings
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.auth.schemas import strong_password
from apps.backend.scripts.create_demo_accounts import create_accounts, verify_accounts
from apps.backend.tests.test_auth_service import Gateway


def gateway_fixture():
    gateway = Gateway()
    gateway.settings = Settings(supabase_url="https://test.example.org")
    ids = [str(uuid4()) for _ in range(4)]
    gateway.upstream.auth.admin.create_user.side_effect = [SimpleNamespace(user=SimpleNamespace(id=id)) for id in ids]
    gateway.upstream.table.return_value.update.return_value.eq.return_value.execute.return_value.data = [{"id": "created-profile"}]
    return gateway, ids


def test_demo_creates_only_one_company_and_four_auth_profiles(tmp_path):
    gateway, ids = gateway_fixture()
    path = tmp_path / "accounts.json"
    record = create_accounts(gateway, path)
    assert record["complete"] and len(record["accounts"]) == 4
    assert json.loads(path.read_text(encoding="utf-8")) == record
    tables = [call.args[0] for call in gateway.upstream.table.call_args_list]
    assert tables == ["companies", "profiles", "profiles", "profiles", "profiles"]
    updates = gateway.upstream.table.return_value.update.call_args_list
    assert [call.args[0]["role"] for call in updates] == ["marketing", "marketing_manager", "business_admin", "system_admin"]
    assert updates[-1].args[0]["company_id"] is None
    assert all(call.args[0]["company_id"] == record["company_id"] for call in updates[:-1])
    assert [call.args for call in gateway.upstream.table.return_value.update.return_value.eq.call_args_list] == [("id", id) for id in ids]
    for call in gateway.upstream.auth.admin.create_user.call_args_list:
        payload = call.args[0]
        assert payload["email_confirm"] is True
        assert strong_password(payload["password"]) == payload["password"]
        assert "role" not in payload["user_metadata"] and "company_id" not in payload["user_metadata"]
        assert payload["app_metadata"]["is_demo"]
    gateway.upstream.auth.admin.invite_user_by_email.assert_not_called()
    gateway.upstream.auth.admin.update_user_by_id.assert_not_called()
    gateway.upstream.rpc.assert_not_called()


def test_demo_never_overwrites_existing_credentials_or_remote_accounts(tmp_path):
    gateway, _ = gateway_fixture()
    path = tmp_path / "accounts.json"
    path.write_text('{"existing":true}', encoding="utf-8")
    with pytest.raises(AppError):
        create_accounts(gateway, path)
    assert path.read_text(encoding="utf-8") == '{"existing":true}'
    assert not gateway.scopes


def test_partial_failure_preserves_new_ids_without_deleting_anything(tmp_path):
    gateway, ids = gateway_fixture()
    gateway.upstream.table.return_value.update.return_value.eq.return_value.execute.side_effect = RuntimeError("offline")
    path = tmp_path / "accounts.json"
    with pytest.raises(RuntimeError):
        create_accounts(gateway, path)
    record = json.loads(path.read_text(encoding="utf-8"))
    assert not record["complete"] and record["accounts"][0]["id"] == ids[0]
    gateway.upstream.auth.admin.delete_user.assert_not_called()
    gateway.upstream.table.return_value.delete.assert_not_called()


def test_verification_rejects_different_project_before_login():
    gateway, _ = gateway_fixture()
    with patch("apps.backend.scripts.create_demo_accounts.AuthService") as service:
        with pytest.raises(AppError):
            verify_accounts(gateway, {"supabase_url": "https://other.example.org"})
        service.assert_not_called()


def test_verification_checks_stored_roles_against_authenticated_profiles(tmp_path):
    gateway, _ = gateway_fixture()
    record = create_accounts(gateway, tmp_path / "accounts.json")
    with patch("apps.backend.scripts.create_demo_accounts.AuthService") as service:
        service.return_value.authenticate.side_effect = [{"profile": row.copy()} for row in record["accounts"]]
        verify_accounts(gateway, record)
        assert service.return_value.login.call_count == 4
        service.return_value.authenticate.side_effect = None
        service.return_value.authenticate.return_value = {"profile": {**record["accounts"][0], "role": "system_admin"}}
        with pytest.raises(AppError):
            verify_accounts(gateway, record)
