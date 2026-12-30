"""SRS examples and data boundaries. Fixtures never touch Supabase."""

from datetime import UTC, datetime, timedelta
from math import log1p
from unittest.mock import Mock
from uuid import uuid4

import pytest

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.metrics import (
    WEIGHTS,
    business_metrics,
    cohort_tier,
    content_creation_score,
    fit_reference_score,
    fit_score,
    koc_metric_workspace,
    passion_point,
    percentile_rank,
    post_metrics,
)
from apps.backend.app.modules.studio.kocs import KocService
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414 - Export the pytest fixture.
from apps.backend.tests.test_auth import login
from apps.backend.tests.test_campaign_workflows import Gateway, identity

NOW = datetime(2026, 10, 19, 8, tzinfo=UTC)


def post(key="p1", **changes):
    return {
        "post_key": key,
        "published_at": (NOW - timedelta(days=7)).isoformat(),
        "observed_at": NOW.isoformat(),
        "source": "Ephemeral test only",
        "views": 10000,
        "likes": 600,
        "comments": 120,
        "shares": 40,
        "saves": 20,
        **changes,
    }


def inputs(**changes):
    return {
        "schema_version": 1,
        "as_of": NOW.isoformat(),
        "koc_id": "one",
        "goal_type": "Nhận biết",
        "fee_million": 14,
        "budget_million": 50,
        "cohort": {
            "industry": "Testing",
            "tier": "100k_500k",
            "platform": "TikTok",
            "eligible": True,
        },
        "members": [
            {"id": "one", "follower_count": 182000, "posts": [post()]},
            {"id": "two", "follower_count": 200000, "posts": [post(likes=500)]},
        ],
        **changes,
    }


def test_srs_hand_calculated_er_af():
    result = post_metrics([post()], 182000, as_of=NOW)
    assert result["er_percent"] == pytest.approx(7.8)
    assert result["public_er_percent"] == pytest.approx(7.6)
    assert result["public_er_sample_count"] == 1
    assert result["af_raw"] == pytest.approx(0.096 * (1 + log1p(10000 / 182000)))
    assert result["low_history"] is True


def test_er_is_median_not_aggregate_and_not_a_mean():
    rows = [
        post("a"),
        post("b", likes=100, comments=0, shares=0, saves=0),
        post("viral", views=1000000, likes=900000),
    ]
    assert post_metrics(rows, 182000, as_of=NOW)["er_percent"] == pytest.approx(7.8)


def test_one_latest_snapshot_no_double_count_and_no_future_or_demo():
    earlier = post(
        views=1000, likes=900, observed_at=(NOW - timedelta(days=1)).isoformat()
    )
    rows = [
        earlier,
        post(),
        post(views=1, observed_at=(NOW + timedelta(seconds=1)).isoformat()),
        post("stale", published_at=(NOW - timedelta(days=91)).isoformat()),
        post("demo", is_demo=True),
        post("unknown_source", source=""),
        post("no_timezone", observed_at="2026-10-19T08:00:00"),
    ]
    result = post_metrics(rows, 182000, as_of=NOW)
    assert result["sample_count"] == result["post_count_90d"] == 1
    assert result["er_percent"] == pytest.approx(7.8)


def test_twenty_posts_not_twenty_successful_measurements_and_activity_counts_all():
    rows = [
        post(str(i), published_at=(NOW - timedelta(days=i)).isoformat())
        for i in range(1, 23)
    ]
    rows[0]["saves"] = None
    result = post_metrics(rows, 182000, as_of=NOW)
    assert result["sample_count"] == 20 and result["post_count_90d"] == 22
    assert result["er_sample_count"] == 19 and result["af_sample_count"] == 20
    assert result["activity"] == 1


def test_sql_count_preserves_activity_when_only_twenty_posts_are_transferred():
    rows = [post(str(i)) for i in range(20)]
    result = post_metrics(rows, 182000, as_of=NOW, total_posts=30)
    assert result["post_count_90d"] == 30 and result["sample_count"] == 20
    assert len(result["evidence"]) == 20
    assert result["activity"] == 1
    with pytest.raises(ValueError):
        post_metrics(rows, 182000, as_of=NOW, total_posts=2)


@pytest.mark.parametrize("bad", [None, -1, "20", True, float("nan"), float("inf")])
def test_missing_or_invalid_saves_is_not_zero(bad):
    result = post_metrics([post(saves=bad)], 182000, as_of=NOW)
    assert result["er_percent"] is None
    assert result["public_er_percent"] == pytest.approx(7.6)
    assert result["af_raw"] is not None


def test_old_history_does_not_make_inactive_creator_look_active():
    old = post(published_at=(NOW - timedelta(days=120)).isoformat())
    result = post_metrics([old], 182000, as_of=NOW, window_days=None, history_fallback=True)
    assert result["public_er_percent"] == pytest.approx(7.6)
    assert result["history_fallback"] is True
    assert result["post_count_90d"] == 0
    assert result["activity"] == 0


def test_zero_views_zero_followers_zero_engagements():
    assert post_metrics([post(views=0)], 10000, as_of=NOW)["er_percent"] is None
    assert post_metrics([post()], 0, as_of=NOW)["af_raw"] is None
    assert (
        post_metrics([post(followers_at_post=0)], 182000, as_of=NOW)["af_raw"] is None
    )
    assert (
        post_metrics([post(likes=0, comments=0, shares=0, saves=0)], 10000, as_of=NOW)[
            "er_percent"
        ]
        == 0
    )


def test_reach_multiplier_cap_and_as_of_requires_timezone():
    assert post_metrics([post()], 1, as_of=NOW)["af_raw"] == pytest.approx(
        0.096 * (1 + log1p(10))
    )
    with pytest.raises(ValueError):
        post_metrics([post()], 182000, as_of=NOW.replace(tzinfo=None))


@pytest.mark.parametrize(
    "followers,band",
    [
        (0, None),
        (None, None),
        (9999, "under_10k"),
        (10000, "10k_100k"),
        (99999, "10k_100k"),
        (100000, "100k_500k"),
        (499999, "100k_500k"),
        (500000, "500k_plus"),
    ],
)
def test_four_cohort_boundaries(followers, band):
    assert cohort_tier(followers) == band


def test_percentile_ties_and_small_reference():
    assert percentile_rank(10, [10, 10]) == 50
    assert percentile_rank(20, [10, 20]) == 75
    assert percentile_rank(0, [0, 20, None]) == 25
    assert percentile_rank(10, [10, None]) is None


def test_passion_and_ces_are_pure_arithmetic_not_generated_model_features():
    assert passion_point(0.8, 0.5, 0.9) == pytest.approx(73)
    assert passion_point(-0.2, 0.5, 0.9) == pytest.approx(33)
    assert passion_point(None, 0.5, 0.9) is None
    assert content_creation_score(80, 0.7, 0.1, 0.2, 1) == pytest.approx(84)
    assert content_creation_score(80, None, 0.1, 0.2, 1) is None
    assert content_creation_score(80, 0.9, 0.2, 0.2, 1) is None


def test_srs_fit_example_and_explanation_identity():
    scores = {"af": 92, "pp": 90, "ces": 89, "pf": 84}
    means = {"af": 80, "pp": 75, "ces": 85, "pf": 80}
    result = fit_score(scores, "Cân bằng", means)
    assert result["fit"] == pytest.approx(89.15)
    assert sum(result["contributions"].values()) == pytest.approx(
        result["fit"] - fit_score(means)["fit"]
    )
    assert fit_score({**scores, "pp": None})["fit"] is None
    assert fit_score({**scores, "pp": None})["contributions"] == {}
    assert fit_score(scores, "Tăng tương tác")["goal_fallback"] is True


def test_partial_fit_reference_keeps_official_fit_missing_and_reports_weight_coverage():
    scores = {"af": 80, "pp": 60, "ces": 100, "pf": None}
    policy = fit_score(scores, "Cân bằng")
    reference = fit_reference_score(scores, policy)
    assert policy["fit"] is None
    assert reference["state"] == "reference_only"
    assert reference["score"] == pytest.approx(80)
    assert reference["available_factor_count"] == 3
    assert reference["weight_coverage_percent"] == pytest.approx(80)
    assert reference["renormalized_weights"] == pytest.approx({"af": .375, "pp": .3125, "ces": .3125})
    assert reference["comparable_to_full_fit"] is False


def test_partial_fit_reference_blocks_low_weight_coverage_and_full_fit():
    conversion = fit_reference_score(
        {"af": 80, "pp": 60, "ces": 100, "pf": None}, fit_score({}, "Chuyển đổi")
    )
    assert conversion["state"] == "insufficient_data"
    assert conversion["weight_coverage_percent"] == pytest.approx(55)
    complete = fit_reference_score(
        {"af": 80, "pp": 60, "ces": 100, "pf": 70}, fit_score({}, "Cân bằng")
    )
    assert complete["state"] == "full_fit_available" and complete["score"] is None


@pytest.mark.parametrize("goal", WEIGHTS)
def test_every_goal_weights_total_one(goal):
    result = fit_score(dict.fromkeys(("af", "pp", "ces", "pf"), 100), goal)
    assert sum(result["weights"].values()) == pytest.approx(1)
    assert result["fit"] == pytest.approx(100)
    assert result["weights_calibrated"] is False


def test_business_metrics_units_and_unknown_orders():
    result = business_metrics(
        views=10000,
        likes=600,
        comments=120,
        shares=40,
        saves=20,
        clicks=200,
        orders=10,
        cost=1000000,
        attributed_revenue=3400000,
    )
    assert result == pytest.approx(
        {
            "engagements": 780,
            "er": 0.078,
            "ctr": 0.02,
            "cvr": 0.05,
            "cpv": 100,
            "cpe": 1000000 / 780,
            "roas": 3.4,
            "roi": 2.4,
        }
    )
    assert business_metrics(views=0, clicks=0, cost=0)["cvr"] is None
    assert business_metrics(views=10000, clicks=100, cost=100)["cvr"] is None


def test_workspace_no_fabricated_ai_and_budget_separate_from_fit():
    result = koc_metric_workspace(inputs())
    assert result["scores"] == {
        "af": 75,
        "pp": None,
        "ces": None,
        "pf": None,
        "fit": None,
    }
    assert result["budget"]["warning"] is True
    assert result["budget"]["exclude_from_default_recommendation"] is False
    other = koc_metric_workspace(inputs(fee_million=21))
    assert other["scores"] == result["scores"]
    assert other["budget"]["exclude_from_default_recommendation"] is True
    assert (
        koc_metric_workspace(inputs(fee_million=20))["budget"][
            "exclude_from_default_recommendation"
        ]
        is False
    )
    assert koc_metric_workspace(inputs(fee_million=12.5))["budget"]["warning"] is False
    assert (
        koc_metric_workspace(inputs(fee_million=0))["budget"]["fee_share_percent"] == 0
    )


def test_metric_rpc_uses_jwt_campaign_context_and_never_writes():
    gateway = Gateway()
    gateway.client_mock.rpc.return_value.execute.return_value.data = inputs()
    result = KocService(gateway).metrics(identity(), "one", "campaign")
    assert result["sample"]["er_percent"] == pytest.approx(7.8)
    gateway.client_mock.rpc.assert_called_once_with(
        "koc_metric_inputs", {"p_koc": "one", "p_campaign": "campaign"}
    )
    assert gateway.scopes == [(False, "caller-jwt")]
    gateway.client_mock.table.assert_not_called()


def test_missing_metric_migration_keeps_profile_available():
    service = KocService(Gateway())
    service.rpc = Mock(
        side_effect=[
            {"profile": {"id": "one"}},
            AppError("Run 013_koc_metrics.sql", 503),
            AppError("Run 018_koc_collections.sql", 503),
        ]
    )
    assert service.profile(identity(), "one")["metrics"]["state"] == "unavailable"


@pytest.mark.parametrize("code", ["PGRST202", "42P01", "42883", "42703"])
def test_missing_metric_migration_actionable(code):
    error = RuntimeError("private detail")
    error.code = code
    with pytest.raises(AppError) as caught:
        KocService(Gateway(error)).metrics(identity(), uuid4())
    assert (
        "013_koc_metrics.sql" in caught.value.message
        and "private" not in caught.value.message
    )


def test_metrics_route_authenticated_typed_and_read_only(client):
    service = Mock()
    service.metrics.return_value = {"state": "ready"}
    client.app.state.kocs = service
    path = f"/api/v1/studio/kocs/{uuid4()}/metrics"
    assert client.get(path).status_code == 401
    login(client)
    assert client.get(path).json() == {"state": "ready"}
    assert client.get(path + "?campaign_id=invalid").status_code == 422
    assert client.post(path, json={"fit": 100}).status_code == 405
