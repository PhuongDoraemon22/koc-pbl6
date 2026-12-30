"""Safely evaluate the fixed CatBoost JSON model for early TikTok view momentum.

The artifact is a research pilot. Its value is suitable for ranking posts inside
one comparison set; it is not a calibrated probability or a revenue forecast.
"""

import math
import re

from .portable import ArtifactError, SAFE_ID

SCHEMA = "koc-ai-viral-momentum-v1"
TASK = "viral_momentum"
ALGORITHM = "catboost_gpu_log_view_growth_regression"
FEATURES = (
    "log_views",
    "log_likes",
    "log_comments",
    "log_shares",
    "log_saves",
    "log_followers",
    "er_rate",
    "views_per_follower",
    "age_days",
    "caption_chars",
    "caption_words",
    "hashtag_count",
    "post_hour_sin",
    "post_hour_cos",
    "post_weekday",
    "topic_beauty",
    "topic_fashion",
    "topic_food",
    "topic_health",
    "topic_mom_baby",
    "topic_tech_household",
)
MAX_TREES = 3000
MAX_DEPTH = 12
TOPIC_TERMS = {
    "topic_beauty": ("beauty", "lam dep", "my pham", "skincare", "makeup", "cham soc da"),
    "topic_fashion": ("fashion", "thoi trang", "quan ao", "outfit", "phu kien"),
    "topic_food": ("food", "am thuc", "do an", "nau an", "mon an", "review quan"),
    "topic_health": ("health", "suc khoe", "y te", "duoc pham", "wellness"),
    "topic_mom_baby": ("mom_and_baby", "mom baby", "me be", "me va be", "tre em", "bim sua"),
    "topic_tech_household": (
        "tech_and_household", "cong nghe", "dien tu", "do gia dung", "gia dung", "household", "smart home"
    ),
}
HASHTAG = re.compile(r"#[\w]+", re.UNICODE)


def _finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ArtifactError(f"{label} không hợp lệ.")
    value = float(value)
    if not math.isfinite(value) or abs(value) > 1e12:
        raise ArtifactError(f"{label} không hữu hạn hoặc vượt giới hạn.")
    return value


class ViralMomentumModel:
    """A tiny, non-executable evaluator for CatBoost oblivious float trees."""

    def __init__(self, artifact):
        try:
            metadata = artifact["metadata"]
            model = artifact["model"]
            features = artifact["features"]
            if artifact.get("schema") != SCHEMA or metadata.get("task") != TASK:
                raise ArtifactError("Tác vụ model viral chưa đúng.")
            if not SAFE_ID.fullmatch(str(metadata.get("run_id", ""))):
                raise ArtifactError("Mã phiên bản model viral không hợp lệ.")
            if metadata.get("algorithm") != ALGORITHM or tuple(features) != FEATURES:
                raise ArtifactError("Thuật toán hoặc thứ tự đặc trưng model viral không khớp.")
            info = model["features_info"]
            float_features = info["float_features"]
            if info.get("categorical_features") or len(float_features) != len(FEATURES):
                raise ArtifactError("Model viral chỉ hỗ trợ đúng 21 đặc trưng số đã duyệt.")
            self._feature_index = {}
            for item in float_features:
                index = int(item["feature_index"])
                flat = int(item["flat_feature_index"])
                name = item["feature_id"]
                if not 0 <= index < len(FEATURES) or flat != index or name != FEATURES[index]:
                    raise ArtifactError("Thứ tự đặc trưng trong cây model viral không hợp lệ.")
                if index in self._feature_index:
                    raise ArtifactError("Đặc trưng model viral bị lặp.")
                self._feature_index[index] = name
            trees = model["oblivious_trees"]
            if not isinstance(trees, list) or not 1 <= len(trees) <= MAX_TREES:
                raise ArtifactError("Số cây model viral vượt giới hạn.")
            self._trees = []
            for tree in trees:
                splits = tree["splits"]
                if not isinstance(splits, list) or len(splits) > MAX_DEPTH:
                    raise ArtifactError("Độ sâu cây model viral vượt giới hạn.")
                indices = []
                borders = []
                for split in splits:
                    if split.get("split_type") != "FloatFeature":
                        raise ArtifactError("Model viral chứa kiểu nhánh chưa được hỗ trợ.")
                    index = int(split["float_feature_index"])
                    if index not in self._feature_index:
                        raise ArtifactError("Cây model viral tham chiếu đặc trưng ngoài danh sách.")
                    indices.append(index)
                    borders.append(_finite(split["border"], "Ngưỡng cây"))
                leaves = tree["leaf_values"]
                if not isinstance(leaves, list) or len(leaves) != (1 << len(splits)):
                    raise ArtifactError("Số lá cây model viral không khớp độ sâu.")
                self._trees.append((tuple(indices), tuple(borders), tuple(_finite(x, "Giá trị lá") for x in leaves)))
            scale_bias = model.get("scale_and_bias", [1.0, [0.0]])
            self._scale = _finite(scale_bias[0], "Hệ số scale")
            bias = scale_bias[1]
            self._bias = _finite(bias[0] if isinstance(bias, list) else bias, "Bias")
            self.metadata = metadata
        except ArtifactError:
            raise
        except (KeyError, TypeError, ValueError, IndexError, RecursionError):
            raise ArtifactError("Gói cây model viral thiếu trường hoặc sai cấu trúc.") from None

    def predict(self, features):
        if not isinstance(features, dict) or set(features) != set(FEATURES):
            raise ArtifactError("Đầu vào model viral phải có đủ 21 đặc trưng đã huấn luyện.")
        values = [_finite(features[name], f"Đặc trưng {name}") for name in FEATURES]
        total = self._bias
        for indices, borders, leaves in self._trees:
            leaf = 0
            for level, (index, border) in enumerate(zip(indices, borders)):
                if values[index] > border:
                    leaf |= 1 << level
            total += leaves[leaf]
        result = total * self._scale
        if not math.isfinite(result):
            raise ArtifactError("Model viral trả về điểm không hữu hạn.")
        return float(result)


def features_for_post(post, caption="", categories=(), fallback_followers=None):
    """Build training-compatible features from one source-backed latest snapshot."""
    try:
        if post.get("is_demo") is True or not str(post.get("source") or "").strip():
            return None
        source_url = str(post.get("source_url") or "")
        if not source_url.startswith("https://"):
            return None
        published = _timestamp(post.get("published_at"))
        observed = _timestamp(post.get("observed_at"))
        age = (observed - published).total_seconds() / 86400
        if observed < published or not 0 <= age <= 30:
            return None
        values = [post.get(key) for key in ("views", "likes", "comments", "shares", "saves")]
        values = [_count(value, key) for key, value in zip(("views", "likes", "comments", "shares", "saves"), values)]
        views, likes, comments, shares, saves = values
        if views <= 0:
            return None
        followers = post.get("followers_at_post")
        if followers is None:
            followers = fallback_followers
        followers = _count(followers, "followers")
        caption = caption if isinstance(caption, str) else ""
        topic_text = " ".join(str(value) for value in (categories or ())).lower()
        from .vietnamese import fold
        normalized = fold(topic_text)
        flags = {
            feature: float(any(term in normalized for term in terms))
            for feature, terms in TOPIC_TERMS.items()
        }
        hour = published.hour + published.minute / 60
        features = {
            "log_views": math.log1p(views),
            "log_likes": math.log1p(likes),
            "log_comments": math.log1p(comments),
            "log_shares": math.log1p(shares),
            "log_saves": math.log1p(saves),
            "log_followers": math.log1p(followers),
            "er_rate": min((likes + comments + shares + saves) / views, 10),
            "views_per_follower": views / max(1, followers),
            "age_days": age,
            "caption_chars": len(caption),
            "caption_words": len(caption.split()),
            "hashtag_count": len(HASHTAG.findall(caption)),
            "post_hour_sin": math.sin(hour * 2 * math.pi / 24),
            "post_hour_cos": math.cos(hour * 2 * math.pi / 24),
            "post_weekday": published.weekday(),
            **flags,
        }
        return features if set(features) == set(FEATURES) else None
    except (TypeError, ValueError, OverflowError, KeyError):
        return None


def _count(value, label):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{label} thiếu.")
    number = float(value)
    if not math.isfinite(number) or number < 0 or not number.is_integer():
        raise ValueError(f"{label} không hợp lệ.")
    return int(number)


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Thời điểm thiếu.")
    result = __import__("datetime").datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Thời điểm cần múi giờ.")
    return result.astimezone(__import__("datetime").timezone.utc)
