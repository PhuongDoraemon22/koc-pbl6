import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import ROOT
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.ai_datasets import (
    AIDatasetService,
    DatasetCommand,
    DatasetCreate,
    DatasetQuery,
)
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414
from apps.backend.tests.test_auth import headers, login
from apps.backend.tests.test_campaign_workflows import Gateway, identity


def draft(**changes):
    return {
        "request_id": str(uuid4()),
        "name": "Nhãn nội dung",
        "version": "v1",
        "days": 365,
        "koc_ids": [str(uuid4())],
        "labels": ["Làm đẹp", "Thời trang"],
        **changes,
    }


@pytest.mark.parametrize(
    "change",
    [
        {"labels": ["A"]},
        {"labels": ["Làm đẹp", " làm đẹp "]},
        {"version": "latest"},
        {"days": 1000},
        {"koc_ids": []},
        {"status": "ready"},
        {"acknowledge_rights": True},
    ],
)
def test_dataset_input_cannot_skip_review_or_expand_scope(change):
    with pytest.raises(ValidationError):
        DatasetCreate.model_validate(draft(**change))


@pytest.mark.parametrize("role", ["marketing", "marketing_manager", "business_admin"])
def test_dataset_service_is_admin_only(role):
    gateway = Gateway()
    with pytest.raises(AppError) as caught:
        AIDatasetService(gateway).audit(identity(role), DatasetQuery())
    assert caught.value.status_code == 403 and not gateway.scopes


def test_dataset_calls_use_user_jwt_and_server_snapshots():
    gateway = Gateway()
    data = DatasetCreate.model_validate(draft())
    AIDatasetService(gateway).create(identity("system_admin"), data)
    assert gateway.scopes == [(False, "caller-jwt")]
    name, params = gateway.client_mock.rpc.call_args.args
    assert name == "ai_dataset_create" and "created_by" not in params["p_input"]
    assert "caption" not in params["p_input"] and params["p_request"] == str(
        data.request_id
    )


@pytest.mark.parametrize("code", ["PGRST202", "42P01", "42883", "42703"])
def test_missing_dataset_migration_has_specific_action(code):
    error = RuntimeError("Private database information")
    error.code = code
    with pytest.raises(AppError) as caught:
        AIDatasetService(Gateway(error)).audit(identity("system_admin"), DatasetQuery())
    assert (
        caught.value.status_code == 503
        and "019_ai_dataset_workspace.sql" in caught.value.message
    )
    assert "Private" not in caught.value.message


def test_dataset_http_requires_auth_csrf_and_does_not_show_admin_link_to_marketing(
    client,
):
    assert client.get("/api/v1/operations/ai-datasets/audit").status_code == 401
    login(client)
    assert client.get("/api/v1/operations/ai-datasets/audit").status_code == 403
    assert 'data-view="ai-data"' not in client.get("/app").text
    client.app.state.auth.profile["role"] = "system_admin"
    assert 'data-view="ai-data"' in client.get("/app").text
    assert (
        client.post("/api/v1/operations/ai-datasets", json=draft()).status_code == 403
    )
    assert (
        client.post(
            "/api/v1/operations/ai-datasets",
            headers=headers(client),
            json=draft(labels=[]),
        ).status_code
        == 422
    )


def test_dataset_export_is_unicode_jsonl_without_injected_filename(client):
    login(client)
    client.app.state.auth.profile["role"] = "system_admin"
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(
        data={
            "name": "Tên dữ liệu <script>",
            "version": "v1",
            "task": "content_category",
            "snapshot_digest": "a" * 64,
            "items": [
                {
                    "id": str(uuid4()),
                    "text": "Nội dung có dấu\n=1+1",
                    "label": "Làm đẹp",
                    "split": "train",
                }
            ],
        }
    )
    client.app.state.ai_datasets = AIDatasetService(gateway)
    dataset = uuid4()
    result = client.get(f"/api/v1/operations/ai-datasets/{dataset}/export")
    assert result.status_code == 200 and result.headers["content-type"].startswith(
        "application/x-ndjson"
    )
    assert (
        result.headers["content-disposition"]
        == f'attachment; filename="dataset-{dataset}-v1.jsonl"'
    )
    rows = [json.loads(line) for line in result.text.splitlines()]
    assert (
        len(rows) == 2
        and rows[0]["record_type"] == "manifest"
        and rows[0]["dataset_id"] == str(dataset)
        and rows[1]["text"].endswith("=1+1")
    )


def test_dataset_audit_accepts_browser_query_parameters(client):
    login(client)
    client.app.state.auth.profile["role"] = "system_admin"
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(
        data={
            "total": 0,
            "page": 1,
            "page_size": 20,
            "items": [],
            "counts": {},
        }
    )
    client.app.state.ai_datasets = AIDatasetService(gateway)
    result = client.get("/api/v1/operations/ai-datasets/audit?days=365&search=&page=1")
    assert result.status_code == 200
    assert gateway.client_mock.rpc.call_args.args[1]["p_days"] == 365
    assert (
        client.get("/api/v1/operations/ai-datasets/audit?days=366").status_code == 422
    )


@pytest.mark.parametrize(
    "total,page,size",
    [
        (0, 1, 10),
        (0, 99, 10),
        (16, 1, 10),
        (16, 2, 10),
        (16, 99, 10),
        (20, 2, 10),
        (23, 3, 10),
        (37, 4, 10),
        (41, 5, 10),
        (16, 1, 20),
        (41, 3, 20),
        (41, 99, 20),
    ],
)
def test_audit_pages_preserve_source_counts_and_clamp_to_existing_kocs(
    total, page, size
):
    rows = [{"id": str(index)} for index in range(total)]
    counts = {"profiles": total + 1, "usable_posts": 528}
    gateway = Gateway()

    def rpc(name, params):
        assert name == "ai_dataset_audit" and params["p_days"] == 365
        assert params["p_search"] == "KOC cần tìm"
        source = params["p_page"]
        return SimpleNamespace(
            execute=lambda: SimpleNamespace(
                data={
                    "total": total,
                    "page": source,
                    "page_size": 20,
                    "counts": counts,
                    "items": rows[(source - 1) * 20 : source * 20],
                }
            )
        )

    gateway.client_mock.rpc.side_effect = rpc
    result = AIDatasetService(gateway).audit(
        identity("system_admin"),
        DatasetQuery(page=page, page_size=size, search="KOC cần tìm"),
    )
    expected_page = min(page, max(1, (total + size - 1) // size))
    assert result["page"] == expected_page and result["page_size"] == size
    assert result["items"] == rows[(expected_page - 1) * size : expected_page * size]
    assert result["counts"] == counts and result["total"] == total
    assert all(scope == (False, "caller-jwt") for scope in gateway.scopes)
    assert gateway.client_mock.rpc.call_count <= 2


def test_audit_http_accepts_page_size_from_browser_and_keeps_rpc_contract(client):
    login(client)
    client.app.state.auth.profile["role"] = "system_admin"
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(
        data={
            "total": 16,
            "page": 1,
            "page_size": 20,
            "items": [{"id": str(index)} for index in range(16)],
            "counts": {},
        }
    )
    client.app.state.ai_datasets = AIDatasetService(gateway)
    response = client.get(
        "/api/v1/operations/ai-datasets/audit?days=365&page=2&page_size=10"
    )
    assert response.status_code == 200
    assert response.json()["page"] == 2 and response.json()["page_size"] == 10
    assert len(response.json()["items"]) == 6
    assert gateway.client_mock.rpc.call_args.args[1] == {
        "p_days": 365,
        "p_search": "",
        "p_page": 1,
    }
    assert (
        client.get("/api/v1/operations/ai-datasets/audit?page_size=15").status_code
        == 422
    )


def test_dataset_can_derive_labels_from_profiles_or_save_single_industry_draft():
    automatic = draft()
    automatic.pop("labels")
    data = DatasetCreate.model_validate(automatic)
    assert data.labels is None
    gateway = Gateway()
    AIDatasetService(gateway).create(identity("system_admin"), data)
    assert gateway.client_mock.rpc.call_args.args[1]["p_input"]["labels"] is None
    assert DatasetCreate.model_validate(draft(labels=["Làm đẹp"])).labels == ["Làm đẹp"]


def test_dataset_approval_rejects_unreviewed_labels_and_nonboolean_acknowledgements():
    for payload in [
        {
            "acknowledge_rights": False,
            "acknowledge_labels": True,
            "rights_note": "Nguồn chưa được xác nhận đủ điều kiện.",
            "rights_reference": "QA-001",
        },
        {
            "acknowledge_rights": "true",
            "acknowledge_labels": True,
            "rights_note": "Nguồn chưa được xác nhận đủ điều kiện.",
            "rights_reference": "QA-001",
        },
    ]:
        with pytest.raises(ValidationError):
            DatasetCommand.model_validate(
                {
                    "request_id": uuid4(),
                    "expected_updated_at": "2026-10-28T01:00:00Z",
                    "action": "approve",
                    "payload": payload,
                }
            )


def test_ai_dataset_sql_contract_in_disposable_postgres():
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("ai_dataset_postgres.mjs"))],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    assert result.returncode == 0, result.stdout + result.stderr
