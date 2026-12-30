import subprocess

import pytest

from apps.backend.app.core.config import ROOT
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.operations import OperationsService
from apps.backend.tests.test_operations import Gateway, identity
from apps.backend.tests.test_auth import client, login
from apps.backend.tests.test_studio import StudioGateway, StudioService, COMPANY


@pytest.mark.parametrize("code,migration", [("PGRST202", True), ("", False)])
def test_home_errors_are_specific_and_sanitized(code, migration):
    error = RuntimeError("Private upstream detail")
    error.code = code
    with pytest.raises(AppError) as caught:
        OperationsService(Gateway(error)).rpc(identity(), "marketing_home", {})
    assert caught.value.status_code == 503
    assert ("009_marketing_home.sql" in caught.value.message) == migration
    assert "Private upstream detail" not in caught.value.message


def test_personal_home_route_is_marketing_only(client):
    assert client.get("/api/v1/studio/home").status_code == 401
    login(client)
    client.app.state.auth.profile["company_id"] = COMPANY
    client.app.state.studio = StudioService(StudioGateway())
    from unittest.mock import Mock

    client.app.state.operations = Mock()
    client.app.state.operations.rpc.return_value = {"counts": {"campaigns": 0}}
    assert client.get("/api/v1/studio/home").json()["counts"]["campaigns"] == 0
    for role in ["marketing_manager", "business_admin", "system_admin"]:
        client.app.state.auth.profile["role"] = role
        assert client.get("/api/v1/studio/home").status_code == 403
    assert client.app.state.operations.rpc.call_count == 1


@pytest.mark.skipif(
    not (ROOT / ".local/frontend-tools/node_modules/@electric-sql/pglite").exists(),
    reason="PGlite not installed",
)
def test_home_postgres_contract():
    result = subprocess.run(
        ["node", "apps/backend/tests/home_postgres.mjs"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    assert result.returncode == 0, (result.stdout + result.stderr)[-10000:]
