"""Public-source import tests. All data is synthetic and stays in mocks/RAM."""

import json
import subprocess
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import ROOT
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.koc_imports import (
    MAX_IMPORT_BYTES,
    ImportOptions,
    ImportQuery,
    KocImportService,
    PublicVideoImport,
    normalize_apify,
)
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414
from apps.backend.tests.test_auth import headers, login
from apps.backend.tests.test_campaign_workflows import Gateway, identity


def raw_post(**changes):
    return {
        "id": "720000000000000001",
        "authorMeta": {
            "id": "710000000000000001",
            "name": "test.only",
            "nickName": "KOC chỉ trong kiểm thử",
            "signature": "Bio thật trong fixture RAM",
            "fans": 12345,
        },
        "text": "Caption <img src=x onerror=alert(1)>",
        "createTimeISO": (datetime.now(UTC) - timedelta(days=5)).isoformat(),
        "webVideoUrl": "https://www.tiktok.com/@test.only/video/720000000000000001",
        "playCount": 10000,
        "diggCount": 600,
        "commentCount": 120,
        "shareCount": 40,
        "collectCount": None,
        **changes,
    }


def options(**changes):
    return ImportOptions(
        observed_at=datetime.now(UTC) - timedelta(hours=1),
        category="Kiểm thử",
        request_id=uuid4(),
        **changes,
    )


def parse(rows=None, opt=None):
    return normalize_apify(
        json.dumps(rows if rows is not None else [raw_post()]).encode(),
        "source.json",
        opt or options(),
    )


def test_nested_export_preserves_unknown_and_stable_ids():
    result = parse()
    assert result["can_prepare"]
    payload = result["payload"]
    assert payload["profiles"][0]["platform_user_id"] == "710000000000000001"
    assert payload["posts"][0]["saves"] is None
    assert payload["posts"][0]["views"] == 10000
    assert len(payload["file_sha256"]) == 64 and payload["warnings"]
    assert "fit_score" not in payload["profiles"][0]


def test_flattened_export_and_numeric_ids():
    row = raw_post()
    author = row.pop("authorMeta")
    row.update({"authorMeta." + key: value for key, value in author.items()})
    row["authorMeta.id"] = 710000000000000001
    row["id"] = 720000000000000001
    assert (
        parse([row])["payload"]["profiles"][0]["platform_user_id"]
        == "710000000000000001"
    )


def test_missing_counts_are_not_zero_and_rounded_counts_not_guessed():
    row = raw_post()
    del row["authorMeta"]["fans"]
    del row["collectCount"]
    row["playCount"] = "1.2K"
    result = parse([row])
    assert result["can_prepare"]
    assert result["payload"]["profiles"][0]["follower_count"] is None
    assert result["payload"]["posts"][0]["views"] is None
    row["playCount"] = 0
    assert parse([row])["payload"]["posts"][0]["views"] == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"playCount": -1},
        {"diggCount": True},
        {"commentCount": 1.1},
        {"shareCount": "unknown"},
        {"id": "bad-id"},
        {"webVideoUrl": "https://evil.invalid/video/720000000000000001"},
        {"webVideoUrl": "https://www.tiktok.com/@test.only/video/999999"},
        {"createTimeISO": "2020-01-01T00:00:00"},
        {"createTimeISO": "2099-01-01T00:00:00Z"},
        {"text": "\x00"},
        {"error": "provider failed"},
        {"is_demo": True},
        {
            "authorMeta": {
                "id": "710000000000000001",
                "name": "test.only",
                "privateAccount": True,
            }
        },
    ],
)
def test_bad_source_rows_block_entire_batch(changes):
    result = parse([raw_post(), raw_post(**changes)])
    assert not result["can_prepare"] and result["payload"] is None and result["errors"]


def test_duplicate_snapshots_conflict_and_old_posts():
    row = raw_post()
    result = parse([row, row])
    assert result["post_count"] == 1 and result["warnings"]
    assert not parse([row, {**row, "playCount": 10001}])["can_prepare"]
    result = parse(
        [
            row,
            raw_post(
                id="720000000000000002",
                webVideoUrl="https://www.tiktok.com/@test.only/video/720000000000000002",
                createTimeISO="2007-01-01T00:00:00Z",
            ),
        ]
    )
    assert result["can_prepare"] and result["post_count"] == 1
    assert not parse([raw_post(createTimeISO="2007-01-01T00:00:00Z")])["can_prepare"]


def test_no_private_fields_or_ai_outputs_enter_canonical_payload():
    row = raw_post(
        email="private@example.org",
        fit_score=99,
        aiVideoSummary="Untrusted generated content",
        cookie="SECRET",
    )
    row["authorMeta"].update(email="private@example.org", audienceGender={"female": 80})
    result = json.dumps(parse([row])["payload"])
    assert "SECRET" not in result and "private@example.org" not in result
    assert "fit_score" not in result and "audienceGender" not in result


@pytest.mark.parametrize(
    "content",
    [b"{}", b"[]", b'[{"id":1,"id":2}]', b"[NaN]", b"[Infinity]", b"not json", b"\xff"],
)
def test_invalid_json_is_rejected(content):
    with pytest.raises(AppError):
        normalize_apify(content, "data.json", options())


def test_import_limits_and_trusted_source_fields():
    for data, name in [
        (b"x" * (MAX_IMPORT_BYTES + 1), "data.json"),
        (b"[]", "data.xlsx"),
    ]:
        with pytest.raises(AppError):
            normalize_apify(data, name, options())
    with pytest.raises(AppError):
        parse([raw_post()] * 501)
    for url in [
        "http://console.apify.com/actors/runs/x",
        "https://evil.invalid/",
        "https://console.apify.com/actors/runs/x?token=SECRET",
    ]:
        with pytest.raises(ValidationError):
            options(source_url=url)
    with pytest.raises(ValidationError):
        ImportOptions(
            observed_at="2099-01-01T00:00:00Z", category="QA", request_id=uuid4()
        )


def test_role_and_caller_jwt_and_no_rpc_for_invalid_preview():
    gateway = Gateway()
    service = KocImportService(gateway)
    for role in ["marketing", "marketing_manager", "business_admin"]:
        with pytest.raises(AppError) as error:
            service.list(identity(role), ImportQuery())
        assert error.value.status_code == 403
    result = service.prepare(
        identity("system_admin"), b'[{"id":"bad"}]', "source.json", options()
    )
    assert not result["can_prepare"] and not gateway.scopes
    service.prepare(
        identity("system_admin"),
        json.dumps([raw_post()]).encode(),
        "source.json",
        options(),
    )
    assert gateway.client_mock.rpc.call_args.args[0] == "koc_import_prepare"
    assert gateway.scopes == [(False, "caller-jwt")]


def test_missing_migration_has_specific_actionable_message():
    error = RuntimeError("private provider error")
    error.code = "PGRST202"
    with pytest.raises(AppError) as caught:
        KocImportService(Gateway(error)).list(identity("system_admin"), ImportQuery())
    assert (
        caught.value.status_code == 503
        and "015_koc_data_import.sql" in caught.value.message
    )
    assert "private provider" not in caught.value.message


@pytest.mark.parametrize('url',['http://127.0.0.1/private','https://www.tiktok.com.evil.invalid/@test/video/12345',
                              'https://www.tiktok.com/@test/video/12345?token=private','https://www.tiktok.com@evil.invalid/@test/video/12345'])
def test_free_collection_rejects_noncanonical_urls_before_network(url):
    with pytest.raises(ValidationError):PublicVideoImport(url=url,category='Giày dép',request_id=uuid4())


def test_public_preview_preserves_source_clock_and_uses_normal_import_review(monkeypatch):
    observed=datetime.now(UTC)-timedelta(minutes=1);row=raw_post();closed=[]
    class Collector:
        def __init__(self,*args,**kwargs):assert kwargs['cache_max_age_seconds']==600
        def fetch_discovered(self,url):return {'row':row,'observed_at':observed.isoformat(),'source_html_sha256':'a'*64}
        def close(self):closed.append(True)
    monkeypatch.setattr('packages.ai_core.public_sources.PublicVideoCollector',Collector)
    monkeypatch.setattr('time.sleep',lambda seconds:None)
    gateway=Gateway();service=KocImportService(gateway)
    result=service.prepare_public(identity('system_admin'),PublicVideoImport(url=row['webVideoUrl'],category='Giày dép',request_id=uuid4()))
    assert result['can_prepare'] and result['public_collection']['observed_at']==observed.isoformat()
    assert result['public_collection']['paid_provider_used'] is False and not result['public_collection']['training_labels_approved']
    assert closed==[True] and gateway.scopes==[(False,'caller-jwt')]
    name,params=gateway.client_mock.rpc.call_args.args
    assert name=='koc_import_prepare' and params['p_data']['provider']=='tiktok/public-web'


@pytest.mark.parametrize('status,age,expected_calls',[(422,0,2),(422,60,1),(403,0,1)])
def test_fresh_public_preview_retries_once_without_changing_time_or_payload(monkeypatch,status,age,expected_calls):
    observed=datetime.now(UTC)-timedelta(seconds=age);row=raw_post();sleeps=[]
    class Collector:
        def __init__(self,*args,**kwargs):pass
        def fetch_discovered(self,url):return {'row':row,'observed_at':observed.isoformat(),'source_html_sha256':'a'*64}
        def close(self):pass
    monkeypatch.setattr('packages.ai_core.public_sources.PublicVideoCollector',Collector)
    monkeypatch.setattr('time.sleep',sleeps.append)
    service=KocImportService(Gateway())
    service.prepare=Mock(side_effect=[AppError('Database validation rejected',status),{'can_prepare':True,'batch':{}}])
    call=lambda:service.prepare_public(identity('system_admin'),PublicVideoImport(url=row['webVideoUrl'],category='Giày dép',request_id=uuid4()))
    if expected_calls==2:
        result=call();assert result['public_collection']['bounded_persist_retry']
        assert result['public_collection']['observed_at']==observed.isoformat()
        assert service.prepare.call_args_list[0]==service.prepare.call_args_list[1]
        assert sleeps==[1.,5.]
    else:
        with pytest.raises(AppError):call()
        assert sleeps==[1.]
    assert service.prepare.call_count==expected_calls


def test_free_collection_http_requires_admin_and_csrf(client):
    endpoint='/api/v1/operations/koc-imports/public-video/preview'
    body={'url':raw_post()['webVideoUrl'],'category':'Giày dép','request_id':str(uuid4())}
    assert client.post(endpoint,json=body).status_code in (401,403)
    login(client)
    assert client.post(endpoint,json=body,headers=headers(client)).status_code==403
    client.app.state.auth.profile.update(role='system_admin',company_id=None)
    assert client.post(endpoint,json=body).status_code==403


@pytest.mark.parametrize(
    "total,page,size",
    [
        (0, 1, 10),
        (16, 1, 10),
        (16, 2, 10),
        (16, 99, 10),
        (20, 2, 10),
        (21, 3, 10),
        (37, 4, 10),
        (37, 99, 10),
        (41, 5, 10),
        (16, 1, 20),
        (41, 3, 20),
        (41, 99, 20),
    ],
)
def test_catalog_pages_cover_source_blocks_without_gaps_or_sql_changes(
    total, page, size
):
    rows = [{"id": str(index)} for index in range(total)]
    source_requested = (page - 1) * size // 20 + 1
    source_page = min(source_requested, max(1, (total + 19) // 20))
    source = {
        "total": total,
        "page": source_page,
        "page_size": 20,
        "items": rows[(source_page - 1) * 20 : source_page * 20],
        "batches": [],
    }
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(
        data=source
    )
    result = KocImportService(gateway).list(
        identity("system_admin"),
        ImportQuery(page=page, page_size=size, search="Mỹ phẩm"),
    )
    expected_page = min(page, max(1, (total + size - 1) // size))
    assert result["page"] == expected_page and result["page_size"] == size
    assert result["items"] == rows[(expected_page - 1) * size : expected_page * size]
    assert result["total"] == total and source["page_size"] == 20
    assert gateway.client_mock.rpc.call_args.args == (
        "koc_import_catalog",
        {"p_query": {"page": source_requested, "search": "Mỹ phẩm"}},
    )
    assert gateway.scopes == [(False, "caller-jwt")]


@pytest.mark.parametrize("size", [0, 1, 15, 50, 100])
def test_catalog_rejects_unsupported_page_sizes(size):
    with pytest.raises(ValidationError):
        ImportQuery(page_size=size)


def test_catalog_http_accepts_browser_page_size_and_returns_second_half(client):
    login(client)
    client.app.state.auth.profile.update(role="system_admin", company_id=None)
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(
        data={
            "page": 1,
            "page_size": 20,
            "total": 16,
            "items": [{"id": str(index)} for index in range(16)],
            "batches": [],
        }
    )
    client.app.state.koc_imports = KocImportService(gateway)
    result = client.get("/api/v1/operations/koc-imports?page=2&page_size=10&search=")
    assert result.status_code == 200
    assert result.json()["page"] == 2 and result.json()["page_size"] == 10
    assert [row["id"] for row in result.json()["items"]] == [
        str(index) for index in range(10, 16)
    ]
    assert client.get("/api/v1/operations/koc-imports?page_size=15").status_code == 422


def test_routes_auth_csrf_admin_and_nullable_source(client):
    endpoint = "/api/v1/operations/koc-imports"
    assert client.get(endpoint).status_code == 401
    login(client)
    assert client.get(endpoint).status_code == 403
    assert (
        client.post(endpoint + "/preview", headers=headers(client)).status_code == 403
    )
    client.app.state.auth.profile.update(role="system_admin", company_id=None)
    service = Mock()
    client.app.state.koc_imports = service
    service.prepare.return_value = {
        "can_prepare": False,
        "errors": [{"row": 1, "message": "Bad"}],
    }
    assert client.post(endpoint + "/preview").status_code == 403
    response = client.post(
        endpoint + "/preview",
        headers=headers(client),
        data=options().model_dump(mode="json"),
        files={
            "file": ("data.json", json.dumps([raw_post()]).encode(), "application/json")
        },
    )
    assert response.status_code == 200 and not response.json()["can_prepare"]
    assert service.prepare.call_count == 1
    page = client.get("/app").text
    assert "Kho dữ liệu KOC" in page and "koc-imports.css" in page


@pytest.mark.skipif(
    not (ROOT / ".local/frontend-tools/node_modules/@electric-sql/pglite").exists(),
    reason="PGlite unavailable",
)
def test_import_transactions_in_disposable_postgres():
    result = subprocess.run(
        ["node", "apps/backend/tests/koc_import_postgres.mjs"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
        check=False,
    )
    assert result.returncode == 0, (result.stdout + result.stderr)[-12000:]
