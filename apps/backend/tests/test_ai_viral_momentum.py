import hashlib
import json

import pytest

from apps.backend.app.modules.studio.ai import AIAssistanceService
from packages.ai_core.portable import ArtifactError, read_bundle, write_bundle
from packages.ai_core.viral_momentum import FEATURES, SCHEMA, features_for_post


def artifact():
    metadata = {
        "task": "viral_momentum",
        "run_id": "20261226T061859Z-vitied24h",
        "algorithm": "catboost_gpu_log_view_growth_regression",
    }
    return {
        "schema": SCHEMA,
        "metadata": metadata,
        "features": list(FEATURES),
        "model": {
            "features_info": {
                "float_features": [
                    {"feature_id": name, "feature_index": i, "flat_feature_index": i}
                    for i, name in enumerate(FEATURES)
                ]
            },
            "oblivious_trees": [
                {
                    "splits": [{"split_type": "FloatFeature", "float_feature_index": 0, "border": 1.0}],
                    "leaf_values": [-0.2, 0.4],
                }
            ],
            "scale_and_bias": [1.0, [0.1]],
        },
    }


def test_colab_viral_artifact_imports_as_a_versioned_non_executable_bundle(tmp_path):
    model = artifact()
    bundle = write_bundle([model], tmp_path / "viral.zip")
    imported = read_bundle(bundle.read_bytes())
    assert len(imported) == 1
    loaded, digest = imported[0]
    assert loaded["metadata"]["task"] == "viral_momentum"
    assert digest == hashlib.sha256(json.dumps(model, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode() + b"\n").hexdigest()


def test_viral_predictor_applies_oblivious_float_splits_and_bias():
    from packages.ai_core.viral_momentum import ViralMomentumModel

    predictor = ViralMomentumModel(artifact())
    features = {name: 0.0 for name in FEATURES}
    assert predictor.predict(features) == pytest.approx(-0.1)
    features["log_views"] = 2.0
    assert predictor.predict(features) == pytest.approx(0.5)


def test_viral_predictor_rejects_non_float_trees_and_wrong_feature_order():
    from packages.ai_core.viral_momentum import ViralMomentumModel

    invalid_tree = artifact()
    invalid_tree["model"]["oblivious_trees"][0]["splits"][0]["split_type"] = "OneHotFeature"
    with pytest.raises(ArtifactError):
        ViralMomentumModel(invalid_tree)
    invalid_order = artifact()
    invalid_order["features"].reverse()
    with pytest.raises(ArtifactError):
        ViralMomentumModel(invalid_order)


def test_features_use_only_complete_source_backed_recent_posts():
    post = {
        "published_at": "2026-12-24T10:30:00+00:00",
        "observed_at": "2026-12-25T10:30:00+00:00",
        "views": 10000,
        "likes": 250,
        "comments": 12,
        "shares": 8,
        "saves": 14,
        "followers_at_post": 20000,
        "source": "TikTok public web",
        "source_url": "https://www.tiktok.com/@creator/video/123456789012345",
        "is_demo": False,
    }
    features = features_for_post(post, "Review nhanh #giadung", ["Đồ gia dụng"])
    assert features is not None
    assert set(features) == set(FEATURES)
    assert features["topic_tech_household"] == 1
    assert features["hashtag_count"] == 1
    assert features["log_views"] == pytest.approx(__import__("math").log1p(10000))
    assert features_for_post({**post, "saves": None}, "review", ["Đồ gia dụng"]) is None
    assert features_for_post({**post, "source": ""}, "review", ["Đồ gia dụng"]) is None
    assert features_for_post({**post, "is_demo": True}, "review", ["Đồ gia dụng"]) is None


def test_viral_input_rejects_wrong_keys_and_nonfinite_scores():
    from packages.ai_core.viral_momentum import ViralMomentumModel

    predictor = ViralMomentumModel(artifact())
    features = {name: 0.0 for name in FEATURES}
    with pytest.raises(ArtifactError):
        predictor.predict({**features, "extra": 1})
    with pytest.raises(ArtifactError):
        predictor.predict({**features, "log_views": float("nan")})


def test_profile_viral_rank_requires_source_backed_complete_recent_metrics():
    class FakeModel:
        def predict(self, features):
            return features["log_views"] / 100

    profile_id = "creator-1"
    profile = {
        "id": profile_id,
        "categories": ["Đồ gia dụng"],
        "posts": [{"post_key": "post-1", "caption": "Review nồi chiên #giadung"}],
    }
    post = {
        "post_key": "post-1",
        "published_at": "2026-12-24T10:30:00+00:00",
        "observed_at": "2026-12-25T10:30:00+00:00",
        "views": 10000,
        "likes": 250,
        "comments": 12,
        "shares": 8,
        "saves": 14,
        "followers_at_post": 20000,
        "source": "TikTok public web",
        "source_url": "https://www.tiktok.com/@creator/video/123456789012345",
        "is_demo": False,
    }
    inputs = {"members": [{"id": profile_id, "follower_count": 20000, "posts": [post]}]}
    result = AIAssistanceService.viral_momentum_profile(profile, inputs, FakeModel(), "pilot-v1")
    assert result["state"] == "ranked_pilot"
    assert result["sample_count"] == 1
    assert result["model_version"] == "pilot-v1"
    assert result["calibrated"] is False
    incomplete = {"members": [{"id": profile_id, "follower_count": 20000, "posts": [{**post, "saves": None}]}]}
    result = AIAssistanceService.viral_momentum_profile(profile, incomplete, FakeModel(), "pilot-v1")
    assert result["state"] == "insufficient_history"
    assert result["sample_count"] == 0
