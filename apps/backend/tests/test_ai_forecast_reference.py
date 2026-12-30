from datetime import UTC, datetime, timedelta

from apps.backend.app.modules.studio.ai import AIAssistanceService


AS_OF = datetime(2026, 12, 26, 12, tzinfo=UTC)


def post(key, days_ago, *, likes=100, comments=50, shares=50, **changes):
    published = (AS_OF - timedelta(days=days_ago)).isoformat()
    return {
        "post_key": key,
        "published_at": published,
        "observed_at": AS_OF.isoformat(),
        "source": "public creator post",
        "views": 1000,
        "likes": likes,
        "comments": comments,
        "shares": shares,
        "saves": None,
        **changes,
    }


def test_historical_reference_uses_sourced_history_when_recent_sample_is_small():
    result = AIAssistanceService.historical_er_reference(
        {"posts": [post("recent", 20), post("old", 180, likes=200)]},
        AS_OF.isoformat(),
    )

    assert result["historical_er_percent"] == 25
    assert result["historical_views_median"] == 1000
    assert result["historical_engagements_median"] == 250
    assert result["historical_post_count"] == 2
    assert result["recent_er_posts_90d"] == 1
    assert result["history_fallback"] is True
    assert result["window_days"] is None


def test_historical_reference_uses_recent_window_when_ten_valid_posts_exist():
    posts = [post(str(day), day) for day in range(1, 11)]
    posts.append(post("old-outlier", 180, likes=900))
    result = AIAssistanceService.historical_er_reference(
        {"posts": posts}, AS_OF.isoformat()
    )

    assert result["historical_er_percent"] == 20
    assert result["historical_post_count"] == 10
    assert result["recent_er_posts_90d"] == 10
    assert result["history_fallback"] is False
    assert result["window_days"] == 90


def test_historical_reference_exposes_observed_range_only_with_five_posts():
    posts = [post(str(day), day, views=day * 1000, likes=day * 10,
                  comments=day * 2, shares=day) for day in range(1, 11)]
    result = AIAssistanceService.historical_er_reference({"posts": posts}, AS_OF.isoformat())

    assert result["historical_post_count"] == 10
    assert result["historical_views_p25"] == 3250
    assert result["historical_views_p75"] == 7750
    assert result["historical_engagements_p25"] == 42.25
    assert result["historical_engagements_p75"] == 100.75

    short = AIAssistanceService.historical_er_reference(
        {"posts": [post(str(day), day) for day in range(1, 5)]}, AS_OF.isoformat()
    )
    assert "historical_views_p25" not in short


def test_brand_history_scores_require_source_dates_and_same_campaign_comparison():
    memberships = [
        {"id": "m1", "campaign_id": "c1", "koc_id": "k1"},
        {"id": "m2", "campaign_id": "c1", "koc_id": "k2"},
        {"id": "m3", "campaign_id": "c2", "koc_id": "k3"},
    ]
    performance = [
        {"campaign_koc_id": "m1", "views": 1000, "engagements": 100,
         "source": "platform export", "measured_from": "2026-10-01", "measured_to": "2026-10-07"},
        {"campaign_koc_id": "m2", "views": 1000, "engagements": 50,
         "source": "platform export", "measured_from": "2026-10-01", "measured_to": "2026-10-07"},
        # Single-KOC campaigns cannot establish a relative performance rank.
        {"campaign_koc_id": "m3", "views": 1000, "engagements": 900,
         "source": "platform export", "measured_from": "2026-10-01", "measured_to": "2026-10-07"},
    ]

    scores = AIAssistanceService.brand_performance_scores(
        memberships, performance, "2026-12-26T12:00:00Z"
    )

    assert scores["k1"] == {"score": 1.0, "campaign_count": 1, "result_count": 1}
    assert scores["k2"] == {"score": 0.0, "campaign_count": 1, "result_count": 1}
    assert "k3" not in scores


def test_brand_history_scores_ignore_missing_or_future_measurements():
    memberships = [{"id": "m1", "campaign_id": "c1", "koc_id": "k1"},
                   {"id": "m2", "campaign_id": "c1", "koc_id": "k2"}]
    performance = [
        {"campaign_koc_id": "m1", "views": 1000, "engagements": 100,
         "source": "", "measured_from": "2026-10-01", "measured_to": "2026-10-07"},
        {"campaign_koc_id": "m2", "views": 1000, "engagements": 50,
         "source": "platform export", "measured_from": "2027-01-01", "measured_to": "2027-01-07"},
    ]

    assert AIAssistanceService.brand_performance_scores(
        memberships, performance, "2026-12-26T12:00:00Z"
    ) == {}


def test_historical_reference_never_treats_missing_counters_or_demo_as_zero():
    result = AIAssistanceService.historical_er_reference(
        {
            "posts": [
                post("missing-share", 10, shares=None),
                post("demo", 20, is_demo=True),
            ]
        },
        AS_OF.isoformat(),
    )

    assert result is None


def test_historical_reference_ignores_post_without_parseable_timestamps():
    result = AIAssistanceService.historical_er_reference(
        {"posts": [post("no-date", 10, observed_at=None)]},
        AS_OF.isoformat(),
    )

    assert result is None


def test_forecast_coverage_counts_historical_model_viral_and_unprocessed_separately():
    items = [
        {
            "state": "historical_baseline",
            "historical_er_percent": 3.2,
            "viral_momentum": {"state": "insufficient_history"},
        },
        {
            "state": "insufficient_history",
            "historical_er_percent": 2.4,
            "viral_momentum": {"state": "ranked_pilot"},
        },
        {
            "state": "model_forecast",
            "historical_er_percent": 4.1,
            "viral_momentum": {"state": "ranked_pilot"},
        },
    ]

    coverage = AIAssistanceService.forecast_coverage(5, items, truncated=True)

    assert coverage == {
        "shortlist_count": 5,
        "profiles_processed": 3,
        "historical_er_reference_count": 3,
        "er_model_prediction_count": 1,
        "viral_ranked_count": 2,
        "insufficient_history_count": 1,
        "not_processed_count": 2,
        "truncated": True,
    }


def test_ineligible_er_model_still_returns_sourced_historical_reference():
    service = object.__new__(AIAssistanceService)
    member = {"id": "koc-1", "posts": [post("recent-1", 10), post("recent-2", 20)]}
    inputs = {
        "members": [member],
        "koc_id": "koc-1",
        "as_of": AS_OF.isoformat(),
    }

    result = service.forecast_inputs(inputs, {"er_forecast": {"version": "pilot"}})

    assert result["state"] == "insufficient_history"
    assert result["historical_er_percent"] == 20
    assert result["historical_post_count"] == 2
    assert "predicted_er_percent" not in result
