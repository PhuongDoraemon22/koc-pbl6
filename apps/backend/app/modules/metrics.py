"""SRS 0.1 arithmetic only. No model inference, default scores or database writes."""

from datetime import datetime, timedelta, timezone
from math import fsum, isfinite, log1p
from statistics import median

FORMULA_VERSION = "srs-0.1-2026-10-19"
FACTORS = ("af", "pp", "ces", "pf")
WEIGHTS = {
    "balanced": (0.30, 0.25, 0.25, 0.20),
    "awareness": (0.40, 0.15, 0.20, 0.25),
    "consideration": (0.15, 0.30, 0.35, 0.20),
    "conversion": (0.15, 0.20, 0.20, 0.45),
    "retention": (0.10, 0.40, 0.25, 0.25),
}
GOALS = {
    "cân bằng": "balanced",
    "nhận biết": "awareness",
    "nhận biết thương hiệu": "awareness",
    "tăng nhận diện": "awareness",
    "cân nhắc": "consideration",
    "chuyển đổi": "conversion",
    "tăng chuyển đổi": "conversion",
    "tăng doanh số": "conversion",
    "duy trì": "retention",
}


def number(value, *, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not isfinite(value) or value < 0 or (maximum is not None and value > maximum):
        return None
    return float(value)


def ratio(numerator, denominator):
    a, b = number(numerator), number(denominator)
    return a / b if a is not None and b is not None and b > 0 else None


def cohort_tier(followers):
    value = number(followers)
    if value is None or value == 0:
        return None
    if value < 10000:
        return "under_10k"
    if value < 100000:
        return "10k_100k"
    if value < 500000:
        return "100k_500k"
    return "500k_plus"


def percentile_rank(value, reference, *, min_size=2):
    """Midrank handles ties equally. Small/unknown cohorts do not imply a score."""
    value = number(value)
    known = [v for x in reference if (v := number(x)) is not None]
    if value is None or len(known) < min_size:
        return None
    return (
        100
        * (sum(x < value for x in known) + sum(x == value for x in known) / 2)
        / len(known)
    )


def _instant(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.tzinfo is not None else None
    except (ValueError, TypeError, AttributeError):
        return None


def observed_activity(selected):
    """Describe measured posts only. Keep the creator's posting times separate from viewer activity."""
    buckets = [0] * 4
    zone = timezone(timedelta(hours=7))
    rows = []
    for observed, published, post in selected:
        buckets[published.astimezone(zone).hour // 6] += 1
        counts = {key: number(post.get(key)) for key in ("views", "likes", "comments", "shares", "saves")}
        rows.append({**counts, "published_at": published.isoformat(), "observed_at": observed.isoformat(),
                     "source_url": post.get("source_url")})
    views = [row["views"] for row in rows if row["views"] is not None]
    per_thousand = {}
    for key in ("likes", "comments", "shares", "saves"):
        pairs = [(row[key], row["views"]) for row in rows if row[key] is not None and row["views"]]
        if pairs:
            per_thousand[key] = {"value": 1000 * fsum(x for x, _ in pairs) / fsum(y for _, y in pairs),
                                 "sample_count": len(pairs)}
    return {"posts": rows, "published_by_6h_vn": buckets, "per_thousand_views": per_thousand,
            "median_views": median(views) if views else None, "view_sample_count": len(views)}


def post_metrics(
    posts,
    followers,
    *,
    as_of,
    total_posts=None,
    total_recent_posts=None,
    window_days=90,
    history_fallback=False,
    include_activity=False,
):
    """Use the newest snapshot per post inside the requested measurement window."""
    if as_of.tzinfo is None:
        raise ValueError("as_of must include a timezone")
    if window_days is not None and (
        isinstance(window_days, bool)
        or not isinstance(window_days, int)
        or window_days < 1
    ):
        raise ValueError("Invalid metric window")
    latest = {}
    for post in posts:
        published = _instant(post.get("published_at"))
        observed = _instant(post.get("observed_at"))
        key = post.get("post_key")
        if (
            not key
            or not str(post.get("source") or "").strip()
            or post.get("is_demo") is True
            or published is None
            or observed is None
            or not (window_days is None or published >= as_of - timedelta(days=window_days))
            or not published <= observed <= as_of
        ):
            continue
        prior = latest.get(key)
        if prior is None or observed > prior[0]:
            latest[key] = (observed, published, post)
    selected = sorted(
        latest.values(), key=lambda x: (x[1], x[2]["post_key"]), reverse=True
    )[:20]
    rates, public_rates, amplifications, reaches = [], [], [], []
    for _, _, post in selected:
        views = number(post.get("views"))
        counts = [
            number(post.get(key)) for key in ("likes", "comments", "shares", "saves")
        ]
        if views is None or views == 0:
            continue
        if all(v is not None for v in counts[:3]):
            public_rates.append(fsum(counts[:3]) / views)
        if all(v is not None for v in counts):
            rates.append(fsum(counts) / views)
        likes, comments, shares = counts[:3]
        # A measured zero follower count is invalid, not permission to substitute another value.
        base = post.get("followers_at_post")
        base = followers if base is None else base
        reach = ratio(views, base)
        if all(v is not None for v in (likes, comments, shares)) and reach is not None:
            amplifications.append((3 * shares + 2 * comments + likes) / views)
            reaches.append(min(10, reach))
    count = len(latest)
    recent_count = sum(
        published >= as_of - timedelta(days=90)
        for _, published, _ in latest.values()
    )
    if total_posts is not None:
        if (
            isinstance(total_posts, bool)
            or not isinstance(total_posts, int)
            or total_posts < count
        ):
            raise ValueError("Invalid observed post count")
        count = total_posts
    recent_total = total_recent_posts
    if recent_total is None:
        recent_total = total_posts if total_posts is not None and window_days is not None else recent_count
    if (isinstance(recent_total, bool) or not isinstance(recent_total, int)
            or recent_total < recent_count):
        raise ValueError("Invalid recent observed post count")
    return {
        "post_count_90d": recent_total,
        "post_count_metric_window": count,
        "sample_count": len(selected),
        **({"observed_activity": observed_activity(selected)} if include_activity else {}),
        "er_sample_count": len(rates),
        "af_sample_count": len(amplifications),
        "er_percent": 100 * median(rates) if rates else None,
        "public_er_percent": 100 * median(public_rates) if public_rates else None,
        "public_er_sample_count": len(public_rates),
        "af_raw": median(amplifications) * (1 + log1p(median(reaches)))
        if amplifications
        else None,
        "activity": min(1, recent_total / 12) if latest else None,
        "low_history": len(public_rates) < 10,
        "low_srs_history": len(rates) < 10,
        "history_fallback": bool(history_fallback),
        "evidence": [
            {
                "post_key": p["post_key"],
                "observed_at": p["observed_at"],
                "source": p["source"],
            }
            for _, _, p in selected
        ],
    }


def passion_point(similarity, consistency, sentiment):
    sim = None
    if (
        isinstance(similarity, (int, float))
        and not isinstance(similarity, bool)
        and isfinite(similarity)
    ):
        sim = min(1, max(0, similarity))
    values = [sim, number(consistency, maximum=1), number(sentiment, maximum=1)]
    return (
        100 * fsum(w * x for w, x in zip((0.5, 0.3, 0.2), values))
        if all(x is not None for x in values)
        else None
    )


def content_creation_score(
    quality_percentile, positive, negative, duplicate_rate, activity
):
    q = number(quality_percentile, maximum=100)
    pos, neg, dr, act = [
        number(x, maximum=1) for x in (positive, negative, duplicate_rate, activity)
    ]
    if any(x is None for x in (q, pos, neg, dr, act)) or pos + neg > 1 + 1e-12:
        return None
    return 100 * (
        0.35 * q / 100 + 0.25 * (pos - neg + 1) / 2 + 0.20 * (1 - dr) + 0.20 * act
    )


def fit_score(scores, goal=None, means=None):
    label = str(goal or "").strip().casefold()
    selected = label if label in WEIGHTS else GOALS.get(label, "balanced")
    weights = dict(zip(FACTORS, WEIGHTS[selected]))
    values = {f: number(scores.get(f), maximum=100) for f in FACTORS}
    missing = [f for f in FACTORS if values[f] is None]
    fit = fsum(weights[f] * values[f] for f in FACTORS) if not missing else None
    contributions = {}
    if fit is not None and means is not None:
        baseline = {f: number(means.get(f), maximum=100) for f in FACTORS}
        if all(v is not None for v in baseline.values()):
            contributions = {f: weights[f] * (values[f] - baseline[f]) for f in FACTORS}
    return {
        "goal": selected,
        "weights": weights,
        "weights_calibrated": False,
        "goal_fallback": bool(label and label not in GOALS and label not in WEIGHTS),
        "fit": fit,
        "missing": missing,
        "contributions": contributions,
    }


def fit_reference_score(scores, policy, *, minimum_factors=3, minimum_weight_coverage=0.60):
    """Optional partial reference; never substitutes for the strict SRS Fit."""
    weights = policy.get("weights") or {}
    values = {factor: number(scores.get(factor), maximum=100) for factor in FACTORS}
    available = [factor for factor in FACTORS if values[factor] is not None]
    missing = [factor for factor in FACTORS if values[factor] is None]
    coverage = fsum(float(weights.get(factor, 0)) for factor in available)
    result = {
        "state": "insufficient_data",
        "score": None,
        "goal": policy.get("goal", "balanced"),
        "available_factors": available,
        "missing_factors": missing,
        "available_factor_count": len(available),
        "factor_count": len(FACTORS),
        "weight_coverage": coverage,
        "weight_coverage_percent": 100 * coverage,
        "renormalized_weights": {},
        "method": "available_srs_weights_renormalized_reference_v1",
        "comparable_to_full_fit": False,
    }
    if not missing:
        result["state"] = "full_fit_available"
        return result
    if len(available) < minimum_factors or coverage < minimum_weight_coverage:
        return result
    renormalized = {factor: float(weights[factor]) / coverage for factor in available}
    result.update(
        state="reference_only",
        score=fsum(renormalized[factor] * values[factor] for factor in available),
        renormalized_weights=renormalized,
    )
    return result


def business_metrics(
    *,
    views=None,
    likes=None,
    comments=None,
    shares=None,
    saves=None,
    clicks=None,
    orders=None,
    attributed_revenue=None,
    cost=None,
):
    """Money in one consistent currency; ratios stay ratios until presentation."""
    counts = [number(x) for x in (likes, comments, shares, saves)]
    engagements = fsum(counts) if all(x is not None for x in counts) else None
    roas = ratio(attributed_revenue, cost)
    return {
        "engagements": engagements,
        "er": ratio(engagements, views),
        "ctr": ratio(clicks, views),
        "cvr": ratio(orders, clicks),
        "cpv": ratio(cost, views),
        "cpe": ratio(cost, engagements),
        "roas": roas,
        "roi": roas - 1 if roas is not None else None,
    }


def koc_metric_workspace(inputs):
    as_of = _instant(inputs.get("as_of"))
    if as_of is None:
        raise ValueError("Missing metric reference time")
    members = inputs["members"]
    window_days = inputs.get("metric_window_days", 90)
    history_fallback = bool(inputs.get("history_fallback", False))
    calculated = {
        m["id"]: post_metrics(
            m["posts"],
            m.get("follower_count"),
            as_of=as_of,
            total_posts=m.get("post_count_metric_window", m.get("post_count_90d")),
            total_recent_posts=m.get("post_count_90d"),
            window_days=window_days,
            history_fallback=history_fallback,
            include_activity=m["id"] == inputs["koc_id"],
        )
        for m in members
    }
    target = calculated[inputs["koc_id"]]
    # Never reuse legacy fit_score/engagement_rate as new SRS factors.
    af_values = [row["af_raw"] for row in calculated.values()]
    er_values = [row["er_percent"] for row in calculated.values()]
    peers = [row["public_er_percent"] for kid, row in calculated.items()
             if kid != inputs["koc_id"] and row["public_er_percent"] is not None]
    scores = {
        "af": percentile_rank(target["af_raw"], af_values),
        "pp": None,
        "ces": None,
        "pf": None,
    }
    fit = fit_score(scores, inputs.get("goal_type"))
    fee_share = ratio(inputs.get("fee_million"), inputs.get("budget_million"))
    return {
        "state": "ready",
        "formula_version": FORMULA_VERSION,
        "as_of": inputs["as_of"],
        "window_days": window_days,
        "history_fallback": history_fallback,
        "recent_er_posts_90d": inputs.get("recent_er_posts_90d"),
        "sample_limit": 20,
        "sample": target,
        "cohort": {
            **inputs["cohort"],
            "members": len(members),
            "af_reference_count": sum(v is not None for v in af_values),
            "er_reference_count": sum(v is not None for v in er_values),
            "public_er_peer_count": len(peers),
            "public_er_peer_median": median(peers) if len(peers) >= 2 else None,
            "percentile_method": "midrank",
            "minimum_reference_count": 2,
        },
        "scores": {**scores, "fit": fit["fit"]},
        "components": {
            "quality_percentile": percentile_rank(target["er_percent"], er_values),
            "activity": target["activity"],
        },
        "fit_policy": fit,
        "budget": {
            "fee_share_percent": fee_share * 100 if fee_share is not None else None,
            "warning": fee_share > 0.25 if fee_share is not None else None,
            "exclude_from_default_recommendation": fee_share > 0.40
            if fee_share is not None
            else None,
        },
    }
