"""Discovery fixtures are RAM/mock only; never call a paid provider."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.koc_discovery import (
    CandidateLaunch,
    CandidateReview,
    DiscoveryRequest,
    normalize_candidates,
)
from apps.backend.app.modules.studio.koc_scans import KocDiscoveryService
from apps.backend.app.services.apify import ApifyProvider
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414
from apps.backend.tests.test_auth import headers, login
from apps.backend.tests.test_campaign_workflows import Gateway, identity
from apps.backend.tests.test_koc_imports import raw_post
from apps.backend.tests.test_koc_scans import service_job, settings


def request_data(**changes):
    return {
        "request_id": str(uuid4()),
        "queries": ["review mỹ phẩm", "skincare"],
        "category": "Làm đẹp",
        "limit_per_query": 10,
        "max_charge_usd": 0.5,
        "acknowledge_cost": True,
        **changes,
    }


def parse(rows):
    return normalize_candidates(
        rows, ["review mỹ phẩm", "skincare"], datetime.now(UTC), 20
    )


def test_discovery_keeps_only_public_identity_and_evidence_and_deduplicates():
    row = raw_post(
        email="PRIVATE", cookie="SECRET", fit_score=99, searchQuery="skincare"
    )
    row["authorMeta"]["email"] = "PRIVATE"
    result = parse([row, row])
    assert len(result["candidates"]) == 1
    candidate = result["candidates"][0]
    assert candidate["sources"] == [{"url": row["webVideoUrl"], "query": "skincare"}]
    assert "PRIVATE" not in json.dumps(result) and "SECRET" not in json.dumps(result)
    assert "fit_score" not in candidate and "engagement_rate" not in candidate


def test_missing_followers_unknown_not_zero_and_dotted_fields():
    row = raw_post()
    author = row.pop("authorMeta")
    author.pop("fans")
    row.update({"authorMeta." + k: v for k, v in author.items()})
    candidate = parse([row])["candidates"][0]
    assert (
        candidate["follower_count"] is None
        and candidate["platform_user_id"] == author["id"]
    )
    row["authorMeta.fans"] = 0
    assert parse([row])["candidates"][0]["follower_count"] == 0
    row["authorMeta.fans"] = "12.3K"
    result = parse([row])
    assert result["candidates"][0]["follower_count"] is None and result["warnings"]


def test_invalid_private_and_conflicting_candidates_are_not_published():
    private = raw_post()
    private["authorMeta"]["privateAccount"] = True
    bad = raw_post(webVideoUrl="http://localhost/private")
    conflict = raw_post()
    conflict["authorMeta"]["fans"] = 999
    result = parse([raw_post(), private, bad, conflict])
    assert result["candidates"] == [] and result["warnings"]
    assert parse([])["candidates"] == []
    with pytest.raises(AppError):
        normalize_candidates([raw_post()] * 21, ["skincare"], datetime.now(UTC), 20)


def test_same_username_different_ids_is_not_silently_merged():
    row = raw_post()
    row["authorMeta"]["id"] = "710000000000009999"
    result = parse([raw_post(), row])
    assert result["candidates"] == [] and result["warnings"]


@pytest.mark.parametrize(
    "changes",
    [
        {"queries": []},
        {"queries": ["a"]},
        {"queries": ["Test", "test"]},
        {"queries": ["aa", "bb", "cc", "dd", "ee", "ff"]},
        {"limit_per_query": 21},
        {"limit_per_query": 1.5},
        {"acknowledge_cost": False},
        {"max_charge_usd": 9},
    ],
)
def test_request_limits(changes):
    with pytest.raises(ValidationError):
        DiscoveryRequest(**request_data(**changes))


def test_discovery_provider_queries_no_profile_scrape_or_media_downloads():
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(201, json={"data": {"id": "DiscoveryForRam"}})

    provider = ApifyProvider(settings(), httpx.MockTransport(handle))
    assert (
        provider.discover(DiscoveryRequest(**request_data()).payload())
        == "DiscoveryForRam"
    )
    payload = json.loads(calls[0].content)
    assert (
        payload["searchSection"] == "/video"
        and payload["searchQueries"] == request_data()["queries"]
    )
    assert payload["resultsPerPage"] == 10 and payload["scrapeAdditionalAuthorMeta"]
    assert "profiles" not in payload and not payload["shouldDownloadVideos"]
    assert calls[0].url.params["maxTotalChargeUsd"] == "0.5"


def test_lifecycle_stages_candidates_without_import_or_metric_calls():
    service, provider, job, calls = service_job()
    job.update(kind="discovery", input=DiscoveryRequest(**request_data()).payload())
    provider.discover.return_value = "DiscoveryForRam"
    assert service.advance(identity("system_admin"), uuid4())["status"] == "running"
    provider.start.assert_not_called()
    job.update(status="running", run_id="DiscoveryForRam")
    provider.run.return_value = {"status": "SUCCEEDED"}
    provider.posts.return_value = ([raw_post()], datetime.now(UTC))
    old_call = service.call

    def call(who, name, params):
        if name == "koc_discovery_finish":
            calls.append((name, params))
            return {"status": "preview"}
        return old_call(who, name, params)

    service.call = call
    assert service.advance(identity("system_admin"), uuid4())["status"] == "preview"
    assert (
        calls[-1][0] == "koc_discovery_finish"
        and len(calls[-1][1]["p_data"]["candidates"]) == 1
    )
    assert not any(n.startswith("koc_import_") for n, _ in calls)


def test_handoff_pins_stable_id_and_rejects_reassigned_username():
    service, provider, job, calls = service_job()
    job.update(
        status="running",
        run_id="TestRunForRam",
        expected_platform_user_id="999999999999999999",
    )
    provider.run.return_value = {"status": "SUCCEEDED"}
    provider.posts.return_value = ([raw_post()], datetime.now(UTC))
    assert service.advance(identity("system_admin"), uuid4())["status"] == "failed"
    assert not any(n == "koc_import_prepare" for n, _ in calls)


def test_create_authorizes_caller_and_keeps_jwt_scope():
    gateway = Gateway()
    provider = Mock()
    provider.settings = settings()
    service = KocDiscoveryService(gateway, provider)
    for role in ("marketing", "marketing_manager", "business_admin"):
        with pytest.raises(AppError) as error:
            service.create(identity(role), DiscoveryRequest(**request_data()))
        assert error.value.status_code == 403
    assert not gateway.scopes
    job_id = str(uuid4())
    gateway.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(
        data={"id": job_id}
    )
    service.advance = Mock(return_value={"id": job_id})
    service.create(identity("system_admin"), DiscoveryRequest(**request_data()))
    assert gateway.scopes == [(False, "caller-jwt")]
    assert gateway.client_mock.rpc.call_args.args[0] == "koc_discovery_create"


def test_review_and_launch_are_separate_explicit_commands():
    gateway = Gateway()
    provider = Mock()
    provider.settings = settings()
    service = KocDiscoveryService(gateway, provider)
    service.advance = Mock(return_value={"status": "running"})
    review = CandidateReview(
        request_id=uuid4(),
        expected_updated_at=datetime.now(UTC),
        ids=[uuid4()],
        status="selected",
    )
    service.command(identity("system_admin"), uuid4(), review, "review")
    service.advance.assert_not_called()
    launch = CandidateLaunch(
        request_id=uuid4(),
        expected_updated_at=datetime.now(UTC),
        ids=review.ids,
        max_posts=20,
        total_max_charge_usd=0.5,
        acknowledge_cost=True,
    )
    gateway.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(
        data={"scan_ids": [str(uuid4())]}
    )
    assert (
        len(
            service.command(identity("system_admin"), uuid4(), launch, "launch")["jobs"]
        )
        == 1
    )
    assert service.advance.call_count == 1
    provider.start.assert_not_called()  # Only the mocked lifecycle would dispatch.


def test_launch_bounded_total_before_any_database_or_provider_call():
    service = KocDiscoveryService(Gateway(), Mock())
    service.provider.settings = settings()
    launch = {
        "request_id": uuid4(),
        "expected_updated_at": datetime.now(UTC),
        "ids": [uuid4()],
        "max_posts": 20,
        "total_max_charge_usd": 2,
        "acknowledge_cost": True,
    }
    with pytest.raises(AppError) as error:
        service.command(
            identity("system_admin"), uuid4(), CandidateLaunch(**launch), "launch"
        )
    assert error.value.status_code == 422 and not service.gateway.scopes
    with pytest.raises(ValidationError):
        CandidateLaunch(**{**launch, "ids": [uuid4(), uuid4(), uuid4()]})
    with pytest.raises(ValidationError):
        CandidateLaunch(
            **{**launch, "ids": [uuid4(), uuid4()], "total_max_charge_usd": 0.05}
        )


def test_missing_migration_message_is_specific():
    error = RuntimeError("Private detail")
    error.code = "PGRST202"
    with pytest.raises(AppError) as caught:
        KocDiscoveryService(Gateway(error), Mock()).detail(
            identity("system_admin"), uuid4()
        )
    assert "017_koc_discovery.sql" in caught.value.message


def test_routes_and_csrf(client):
    endpoint = "/api/v1/operations/koc-discovery"
    assert client.get(endpoint).status_code == 401
    login(client)
    assert client.get(endpoint).status_code == 403
    assert (
        client.post(endpoint, headers=headers(client), json=request_data()).status_code
        == 403
    )
    client.app.state.auth.profile.update(role="system_admin", company_id=None)
    service = Mock()
    service.create.return_value = {"status": "running"}
    client.app.state.koc_discovery = service
    assert client.post(endpoint, json=request_data()).status_code == 403
    assert (
        client.post(endpoint, headers=headers(client), json=request_data()).status_code
        == 200
    )
    sid = str(uuid4())
    assert client.post(endpoint + f"/{sid}/review", json={}).status_code == 403
    assert (
        client.post(
            endpoint + f"/{sid}/launch", headers=headers(client), json={}
        ).status_code
        == 422
    )
