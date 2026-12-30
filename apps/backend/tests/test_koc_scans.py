"""Mocked provider only. Tests never invoke Apify or write Supabase."""

import json
import ssl
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock, patch
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import Settings
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.koc_scans import (
    KocScanService,
    ScanRequest,
    collection_report,
)
from apps.backend.app.services.apify import ApifyHTTPError, ApifyProvider
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414
from apps.backend.tests.test_auth import headers, login
from apps.backend.tests.test_campaign_workflows import Gateway, identity
from apps.backend.tests.test_koc_imports import parse, raw_post


def data(**changes):
    return {
        "request_id": str(uuid4()),
        "username": "@test.only",
        "category": "Kiểm thử",
        "max_posts": 200,
        "max_charge_usd": 0.5,
        "acknowledge_cost": True,
        **changes,
    }


def settings(**changes):
    return Settings(apify_enabled=True, apify_token="fake-token-never-sent", **changes)


@pytest.mark.parametrize(
    "target",
    [
        "test.only",
        "@test.only",
        "https://www.tiktok.com/@test.only",
        "https://tiktok.com/@test.only/",
    ],
)
def test_exact_account_input(target):
    assert ScanRequest(**data(username=target)).username == "test.only"


@pytest.mark.parametrize(
    "changes",
    [
        {"username": "Tên hiển thị"},
        {"username": "https://evil.invalid/@test"},
        {"username": "https://www.tiktok.com/@test/video/123"},
        {"username": "https://www.tiktok.com/@test?token=secret"},
        {"username": "http://www.tiktok.com/@test"},
        {"max_posts": 501},
        {"max_posts": 20.5},
        {"acknowledge_cost": False},
        {"max_charge_usd": 5.01},
        {"max_charge_usd": 0},
    ],
)
def test_bad_or_unconfirmed_input(changes):
    with pytest.raises(ValidationError):
        ScanRequest(**data(**changes))


def test_provider_bounded_start_auth_no_download_and_date_window():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(201, json={"data": {"id": "RunForRam123"}})

    provider = ApifyProvider(settings(), httpx.MockTransport(handler))
    assert provider.start(ScanRequest(**data()).payload()) == "RunForRam123"
    call = calls[0]
    assert call.url.host == "api.apify.com" and "token" not in str(call.url)
    assert call.headers["Authorization"] == "Bearer fake-token-never-sent"
    assert call.url.params["maxTotalChargeUsd"] == "0.5"
    payload = json.loads(call.content)
    assert (
        payload["profiles"] == ["test.only"]
        and payload["oldestPostDateUnified"] == "90 days"
    )
    assert payload["resultsPerPage"] == 200 and not payload["shouldDownloadVideos"]
    assert len(calls) == 1
    with pytest.raises(AppError):
        provider.start({**ScanRequest(**data()).payload(), "max_charge_usd": 2})
    assert len(calls) == 1


def test_provider_uses_system_certificates_with_tls_verification_enabled():
    provider = ApifyProvider(
        settings(),
        httpx.MockTransport(
            lambda request: httpx.Response(200, json={"data": {"id": "RunForRam123"}})
        ),
    )
    with (
        patch(
            "apps.backend.app.services.apify.ssl.create_default_context",
            wraps=ssl.create_default_context,
        ) as system_context,
        patch(
            "apps.backend.app.services.apify.httpx.Client", wraps=httpx.Client
        ) as client,
    ):
        provider.run("RunForRam123")
    system_context.assert_called_once_with()
    context = client.call_args.kwargs["verify"]
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert context.cert_store_stats()["x509_ca"] > 0
    assert client.call_args.kwargs["trust_env"] is False
    assert client.call_args.kwargs["follow_redirects"] is False


def test_provider_connection_failure_is_explained_without_retry_or_secrets():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ConnectError(
            "CERTIFICATE_VERIFY_FAILED private-connection-detail", request=request
        ) from ssl.SSLCertVerificationError(1, "private-certificate-detail")

    provider = ApifyProvider(settings(), httpx.MockTransport(handler))
    with pytest.raises(AppError) as error:
        provider.start(ScanRequest(**data()).payload())
    assert error.value.status_code == 502 and "chứng chỉ" in error.value.message
    assert "private-" not in error.value.message and len(calls) == 1


def test_provider_does_not_retry_paid_post_or_leak_credentials():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("private token was here", request=request)

    provider = ApifyProvider(settings(), httpx.MockTransport(handler))
    with pytest.raises(AppError) as error:
        provider.start(ScanRequest(**data()).payload())
    assert len(calls) == 1 and "private token" not in error.value.message
    for status in (302, 401, 429, 500):
        provider = ApifyProvider(
            settings(),
            httpx.MockTransport(
                lambda request, status=status: httpx.Response(status, text="SECRET")
            ),
        )
        with pytest.raises(AppError) as error:
            provider.run("RunForRam123")
        assert "SECRET" not in error.value.message


@pytest.mark.parametrize(
    "code,reason",
    [
        ("invalid-input", "đầu vào"),
        ("max-total-charge-usd-below-minimum", "tối thiểu"),
        ("invalid-token", "token"),
        ("insufficient-permissions", "quyền"),
        ("concurrent-runs-limit-exceeded", "đồng thời"),
    ],
)
def test_provider_explains_rejection_without_reflecting_response_secrets(code, reason):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            400,
            json={
                "error": {
                    "type": code,
                    "message": "Field input.oldestPostDateUnified PRIVATE "
                    "fake-token-never-sent https://private.invalid/?token=SECRET",
                }
            },
        )

    provider = ApifyProvider(settings(), httpx.MockTransport(handler))
    with pytest.raises(ApifyHTTPError) as caught:
        provider.start(ScanRequest(**data()).payload())
    error = caught.value
    assert "HTTP 400" in error.message and code in error.message
    assert "tạo lượt quét" in error.message and reason in error.message
    assert error.request_rejected and len(calls) == 1
    if code == "invalid-input":
        assert "oldestPostDateUnified" in error.message
    assert not any(
        secret in error.message
        for secret in ("PRIVATE", "SECRET", "fake-token", "https://")
    )


@pytest.mark.parametrize(
    "body", [b"not JSON SECRET", b"[]", b'{"error": []}', b"x" * 20000]
)
def test_malformed_provider_error_is_bounded_and_safe(body):
    provider = ApifyProvider(
        settings(),
        httpx.MockTransport(lambda request: httpx.Response(500, content=body)),
    )
    with pytest.raises(ApifyHTTPError) as caught:
        provider.run("RunForRam123")
    assert "HTTP 500" in caught.value.message and "đọc tiến độ" in caught.value.message
    assert "SECRET" not in caught.value.message and not caught.value.request_rejected


def test_provider_dataset_limit_and_observation_time():
    observed = datetime.now(UTC).isoformat()
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=[raw_post()])

    provider = ApifyProvider(settings(), httpx.MockTransport(handler))
    rows, stamp = provider.posts(
        {"defaultDatasetId": "DataForRam123", "finishedAt": observed}, 200
    )
    assert len(rows) == 1 and stamp.isoformat() == observed
    assert (
        calls[0].url.params["limit"] == "201"
        and "authorMeta" in calls[0].url.params["fields"]
    )
    with pytest.raises(AppError):
        provider.posts(
            {"defaultDatasetId": "https://evil.invalid", "finishedAt": observed}, 200
        )
    with pytest.raises(AppError):
        provider.posts(
            {"defaultDatasetId": "DataForRam123", "finishedAt": "2099-01-01T00:00:00Z"},
            200,
        )


def test_report_explains_missing_ai_without_invented_scores():
    payload = parse([raw_post(collectCount=20)])["payload"]
    report = collection_report(payload, 200)
    assert report["sample"]["er_percent"] == pytest.approx(7.8)
    assert report["sample"]["af_raw"] > 0 and report["exclude_from_ai_training"]
    assert not report["coverage_verified"] and not report["at_limit"]
    assert len(report["missing"]) == 4 and "fit" not in report


def service_job():
    provider = Mock()
    provider.enabled = True
    provider.settings = settings()
    provider.start.return_value = "RunForRam123"
    job = {
        "id": str(uuid4()),
        "status": "created",
        "input": ScanRequest(**data()).payload(),
    }
    service = KocScanService(Gateway(), provider)
    calls = []

    def rpc(who, name, params):
        calls.append((name, params))
        if name == "koc_scan_list":
            return job.copy()
        if name == "koc_scan_claim":
            return {"acquired": True, "job": job.copy()}
        if name == "koc_scan_update":
            return {**job, **params["p_data"]}
        if name == "koc_import_prepare":
            return {"id": str(uuid4())}
        if name == "koc_scan_create":
            return job.copy()
        raise AssertionError(name)

    service.call = rpc
    return service, provider, job, calls


def test_scan_start_and_uncertain_start_never_retries_provider():
    service, provider, job, calls = service_job()
    assert (
        service.create(identity("system_admin"), ScanRequest(**data()))["status"]
        == "running"
    )
    assert provider.start.call_count == 1
    provider.start.side_effect = AppError("Lost response", 502)
    assert service.advance(identity("system_admin"), uuid4())["status"] == "uncertain"
    assert (
        provider.start.call_count == 2
    )  # Separate test job claim, no retry inside a dispatch.
    job["status"] = "uncertain"
    service.advance(identity("system_admin"), uuid4())
    assert provider.start.call_count == 2
    assert calls[-1][0] == "koc_scan_list"


@pytest.mark.parametrize("rejected,expected", [(True, "failed"), (False, "uncertain")])
def test_start_rejection_is_distinguished_from_unknown_dispatch(rejected, expected):
    service, provider, _, calls = service_job()
    provider.start.side_effect = ApifyHTTPError("Provider diagnostic", rejected)
    result = service.advance(identity("system_admin"), uuid4())
    assert result["status"] == expected and result["message"] == "Provider diagnostic"
    provider.start.assert_called_once()
    assert not any(name == "koc_import_prepare" for name, _ in calls)


def test_completed_run_stages_and_reports_but_does_not_commit():
    service, provider, job, calls = service_job()
    job.update(status="running", run_id="RunForRam123")
    provider.run.return_value = {"status": "SUCCEEDED"}
    provider.posts.return_value = ([raw_post(collectCount=20)], datetime.now(UTC))
    result = service.advance(identity("system_admin"), uuid4())
    assert (
        result["status"] == "preview" and result["report"]["sample"]["er_percent"] > 0
    )
    assert any(name == "koc_import_prepare" for name, _ in calls)
    assert not any(name == "koc_import_decide" for name, _ in calls)
    provider.start.assert_not_called()


def test_wrong_account_and_failed_run_not_imported():
    service, provider, job, calls = service_job()
    job.update(status="running", run_id="RunForRam123")
    provider.run.return_value = {"status": "FAILED"}
    assert service.advance(identity("system_admin"), uuid4())["status"] == "failed"
    provider.run.return_value = {"status": "SUCCEEDED"}
    row = raw_post()
    row["authorMeta"]["name"] = "another.account"
    provider.posts.return_value = ([row], datetime.now(UTC))
    assert service.advance(identity("system_admin"), uuid4())["status"] == "failed"
    assert not any(name == "koc_import_prepare" for name, _ in calls)


def test_running_read_error_is_retryable_without_another_start():
    service, provider, job, _ = service_job()
    job.update(status="running", run_id="RunForRam123")
    provider.run.side_effect = AppError("temporary provider failure", 502)
    assert service.advance(identity("system_admin"), uuid4())["status"] == "running"
    provider.start.assert_not_called()
    provider.run.side_effect = None
    assert (
        service.advance(identity("system_admin"), uuid4(), stop=True)["status"]
        == "running"
    )
    provider.stop.assert_called_once_with("RunForRam123")


def test_authorization_and_config_guard_before_any_paid_request():
    service, provider, _, _ = service_job()
    for role in ("marketing", "marketing_manager", "business_admin"):
        with pytest.raises(AppError) as error:
            service.create(identity(role), ScanRequest(**data()))
        assert error.value.status_code == 403
    provider.start.assert_not_called()
    service = KocScanService(Gateway(), ApifyProvider(Settings()))
    with pytest.raises(AppError) as error:
        service.create(identity("system_admin"), ScanRequest(**data()))
    assert error.value.status_code == 503
    with pytest.raises(ValueError):
        settings(apify_max_charge_usd=Decimal("NaN"))


def test_scan_routes_require_auth_csrf_and_admin(client):
    endpoint = "/api/v1/operations/koc-scans"
    assert client.get(endpoint).status_code == 401
    login(client)
    assert client.get(endpoint).status_code == 403
    assert (
        client.post(endpoint, headers=headers(client), json=data()).status_code == 403
    )
    client.app.state.auth.profile.update(role="system_admin", company_id=None)
    service = Mock()
    service.create.return_value = {"status": "running"}
    service.advance.return_value = {"status": "running"}
    client.app.state.koc_scans = service
    assert client.post(endpoint, json=data()).status_code == 403
    assert (
        client.post(endpoint, headers=headers(client), json=data()).status_code == 200
    )
    scan = str(uuid4())
    assert (
        client.post(endpoint + f"/{scan}/refresh", headers=headers(client)).status_code
        == 200
    )
    assert client.post(endpoint + f"/{scan}/stop").status_code == 403
