"""Deep collection uses mocked providers and disposable PostgreSQL, never live paid runs."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Event
from unittest.mock import Mock, patch
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.koc_collections import (
    CollectionRequest,
    KocCollectionService,
    comment_evidence,
    history_evidence,
    readiness,
)
from apps.backend.app.services.apify import ApifyHTTPError, ApifyProvider
from apps.backend.app.workers.koc_collections import (
    CollectionWorker,
    CollectionWorkerRunner,
)
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414
from apps.backend.tests.test_auth import headers, login
from apps.backend.tests.test_campaign_workflows import Gateway, identity
from apps.backend.tests.test_koc_imports import parse, raw_post
from apps.backend.tests.test_koc_scans import settings


def data(**changes):
    return CollectionRequest(
        **{
            "request_id": uuid4(),
            "username": "@test.only",
            "category": "Kiểm thử",
            "history_max_charge_usd": 0.5,
            "comments_max_charge_usd": 0.5,
            "acknowledge_cost": True,
            **changes,
        }
    )


def job(**changes):
    return {
        "id": str(uuid4()),
        "input": data().payload(),
        "stage": "history_starting",
        "cancel_requested": False,
        "pinned_platform_user_id": None,
        **changes,
    }


def evidence():
    recent = raw_post(collectCount=20)
    old = raw_post(
        id="720000000000000002",
        createTimeISO=(datetime.now(UTC) - timedelta(days=200)).isoformat(),
        webVideoUrl="https://www.tiktok.com/@test.only/video/720000000000000002",
    )
    return history_evidence([recent, old], datetime.now(UTC), job())


def test_deep_request_is_bounded_and_has_explicit_combined_budget():
    request = data()
    assert request.username == "test.only" and len(request.payload()) == 9
    for changes in (
        {"acknowledge_cost": False},
        {"max_history_posts": 501},
        {"comments_per_post": 51},
        {"comment_posts": 11},
        {"max_posts": 20},
        {"username": "Tên hiển thị"},
        {"history_max_charge_usd": 0.1},
        {"comments_max_charge_usd": 5},
        {"history_max_charge_usd": float("nan")},
    ):
        with pytest.raises(ValidationError):
            data(**changes)


def test_history_does_not_leak_old_posts_into_90_day_metrics():
    result = evidence()
    assert len(result["history"]) == 2 and len(result["recent_payload"]["posts"]) == 1
    assert not parse(
        [raw_post(createTimeISO=(datetime.now(UTC) - timedelta(days=200)).isoformat())]
    )["can_prepare"]
    report = readiness(result, data().payload())
    assert (
        report["counts"]["history_posts"] == 2 and report["sample"]["sample_count"] == 1
    )
    assert report["sample"]["er_percent"] == pytest.approx(7.8)
    assert report["coverage_verified"] is False and report["exclude_from_ai_training"]
    assert all(
        m["state"] == "pending"
        for m in report["metrics"]
        if m["key"] not in ("er", "af_raw")
    )
    with pytest.raises(AppError):
        history_evidence(
            [raw_post()],
            datetime.now(UTC),
            job(input=data(expected_platform_user_id="9999999999999").payload()),
        )


def test_comments_are_linked_deduplicated_and_personal_metadata_is_removed():
    result = evidence()
    row = {
        "cid": "730000000000000001",
        "text": "<img src=x onerror=alert(1)>",
        "createTimeISO": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        "videoWebUrl": result["comment_urls"][0],
        "diggCount": 3,
        "uid": "PRIVATE",
        "uniqueId": "PRIVATE",
        "email": "SECRET",
    }
    normalized = comment_evidence(
        [row, row], datetime.now(UTC), result, data().payload()
    )
    assert len(normalized["comments"]) == 1 and "PRIVATE" not in json.dumps(normalized)
    assert "SECRET" not in json.dumps(normalized)
    assert (
        comment_evidence(
            [{**row, "videoWebUrl": "http://localhost/private"}],
            datetime.now(UTC),
            result,
            data().payload(),
        )["comments"]
        == []
    )
    with pytest.raises(AppError):
        comment_evidence(
            [row, {**row, "text": "conflict"}],
            datetime.now(UTC),
            result,
            data().payload(),
        )


def test_two_provider_dispatches_use_separate_explicit_caps_and_fixed_actors():
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(201, json={"data": {"id": "RunForDeepRam"}})

    provider = ApifyProvider(settings(), httpx.MockTransport(handle))
    provider.collect_history(data().payload())
    provider.collect_comments(evidence()["comment_urls"], data().payload())
    assert calls[0].url.path == "/v2/actors/clockworks~tiktok-scraper/runs"
    assert calls[1].url.path == "/v2/actors/clockworks~tiktok-comments-scraper/runs"
    assert json.loads(calls[0].content)["oldestPostDateUnified"] == "365 days"
    assert all(call.url.params["maxTotalChargeUsd"] == "0.5" for call in calls)
    assert json.loads(calls[1].content)["maxRepliesPerComment"] == 0


def test_api_create_only_enqueues_and_enforces_role_and_total_cap():
    provider = Mock()
    provider.settings = settings()
    service = KocCollectionService(Gateway(), provider)
    service.call = Mock(return_value={"status": "queued"})
    assert service.create(identity("system_admin"), data())["status"] == "queued"
    provider.collect_history.assert_not_called()
    for role in ("marketing", "marketing_manager", "business_admin"):
        with pytest.raises(AppError):
            service.create(identity(role), data())
    with pytest.raises(AppError):
        service.create(identity("system_admin"), data(history_max_charge_usd=1))


def worker_for(current):
    provider = Mock()
    provider.settings = settings()
    provider.collect_history.return_value = "HistoryRam123"
    worker = CollectionWorker(Mock(), provider)
    calls = []

    def rpc(name, params):
        calls.append((name, params))
        return current if name == "koc_collection_claim" else None

    worker.rpc = rpc
    return worker, provider, calls


def test_worker_claims_before_paid_dispatch_and_never_starts_during_reads():
    worker, provider, calls = worker_for(job())
    assert worker.tick()
    assert (
        calls[0][0] == "koc_collection_claim" and calls[-1][1]["p_action"] == "started"
    )
    provider.collect_history.assert_called_once()
    current = job(stage="history_poll", history_run_id="HistoryRam123")
    worker, provider, calls = worker_for(current)
    provider.run.return_value = {"status": "RUNNING"}
    worker.tick()
    assert calls[-1][1]["p_action"] == "poll"
    provider.collect_history.assert_not_called()


def test_worker_compares_the_combined_budget_in_decimal_usd():
    current = job(input=data(comments_max_charge_usd=0.6).payload())
    worker, provider, calls = worker_for(current)
    provider.settings = settings(apify_max_charge_usd=Decimal("1.10"))
    worker.tick()
    provider.collect_history.assert_called_once()
    assert calls[-1][1]["p_action"] == "started"
    worker, provider, calls = worker_for(current)
    provider.settings = settings(apify_max_charge_usd=Decimal("1.09"))
    worker.tick()
    provider.collect_history.assert_not_called()
    assert calls[-1][1]["p_data"]["status"] == "failed"


@pytest.mark.parametrize(
    "error,status",
    [
        (ApifyHTTPError("Bad input", True), "failed"),
        (AppError("Lost response", 502), "uncertain"),
    ],
)
def test_worker_does_not_retry_unknown_dispatch(error, status):
    worker, provider, calls = worker_for(job())
    provider.collect_history.side_effect = error
    worker.tick()
    assert (
        provider.collect_history.call_count == 1
        and calls[-1][1]["p_data"]["status"] == status
    )


def test_comment_failure_keeps_observed_history_without_fake_comments():
    worker, provider, calls = worker_for(
        job(
            stage="comments_poll", evidence=evidence(), comments_run_id="CommentsRam123"
        )
    )
    provider.run.return_value = {"status": "FAILED"}
    worker.tick()
    assert calls[-1][1]["p_action"] == "partial"
    provider.collect_comments.assert_not_called()


def test_cancel_only_targets_the_existing_run():
    worker, provider, _calls = worker_for(
        job(stage="history_poll", history_run_id="HistoryRam123", cancel_requested=True)
    )
    provider.run.return_value = {"status": "RUNNING"}
    worker.tick()
    provider.stop.assert_called_once_with("HistoryRam123")
    provider.collect_history.assert_not_called()


def test_collection_routes_require_admin_and_csrf(client):
    endpoint = "/api/v1/operations/koc-collections"
    assert client.get(endpoint).status_code == 401
    login(client)
    assert client.get(endpoint).status_code == 403
    client.app.state.auth.profile.update(role="system_admin", company_id=None)
    service = Mock()
    service.create.return_value = {"status": "queued"}
    client.app.state.koc_collections = service
    payload = data().model_dump(mode="json")
    assert client.post(endpoint, json=payload).status_code == 403
    assert (
        client.post(endpoint, json=payload, headers=headers(client)).status_code == 200
    )
    assert (
        client.post(endpoint + "/" + str(uuid4()) + "/commands", json={}).status_code
        == 403
    )


def test_backend_lifespan_processes_the_queue_without_a_separate_terminal():
    processed = Event()
    app = create_app(
        settings(
            supabase_url="https://unused.invalid",
            publishable_key="fake-key",
            secret_key="fake-secret",
            session_secret="worker-lifespan-test",
        )
    )
    with patch.object(
        CollectionWorker, "tick", side_effect=lambda: processed.set()
    ) as tick:
        with TestClient(app):
            assert processed.wait(2), "Backend must consume the queue on startup"
            runner = app.state.koc_collection_runner
            assert runner.snapshot()["status"] in ("starting", "running")
        assert runner.snapshot()["status"] == "stopped"
        assert not runner._thread.is_alive()
        assert tick.call_count == 1


@pytest.mark.parametrize(
    "config",
    [
        settings(),  # No Supabase configuration: never touch a real database in tests.
        settings(
            supabase_url="https://unused.invalid",
            publishable_key="fake",
            secret_key="fake",
            apify_collection_worker_enabled=False,
        ),
    ],
)
def test_unconfigured_or_external_worker_mode_never_starts_background_calls(config):
    with (
        patch.object(CollectionWorker, "tick") as tick,
        TestClient(create_app(config)) as client,
    ):
        assert client.app.state.koc_collection_runner is None
        tick.assert_not_called()


def test_worker_reports_safe_database_errors_and_recovers_on_the_next_check(caplog):
    worker = Mock()
    error = RuntimeError("PRIVATE_TOKEN must never appear in logs or API responses")
    error.code = "PGRST202"
    worker.tick.side_effect = [error, False]
    runner = CollectionWorkerRunner(worker)
    assert not runner.process_once()
    state = runner.snapshot()
    assert state["status"] == "error" and "018" in state["message"]
    assert state["last_tick_at"]
    assert "PRIVATE_TOKEN" not in json.dumps(state) + caplog.text
    assert runner.process_once()
    assert runner.snapshot()["status"] == "running"


def test_worker_health_warns_when_a_step_stops_responding():
    runner = CollectionWorkerRunner(Mock())
    runner.process_once()
    with patch(
        "apps.backend.app.workers.koc_collections.time.monotonic",
        return_value=runner._last_tick_clock + 91,
    ):
        assert runner.snapshot()["status"] == "stalled"


def test_admin_can_see_worker_health_without_running_provider_requests(client):
    login(client)
    client.app.state.auth.profile.update(role="system_admin", company_id=None)
    runner = CollectionWorkerRunner(Mock())
    runner.process_once()
    client.app.state.koc_collection_runner = runner
    service = Mock()
    service.list.return_value = {"enabled": True, "items": [], "max_charge_usd": 1}
    client.app.state.koc_collections = service
    response = client.get("/api/v1/operations/koc-collections")
    assert response.status_code == 200
    assert response.json()["worker"]["status"] == "running"
    assert response.json()["items"] == []
