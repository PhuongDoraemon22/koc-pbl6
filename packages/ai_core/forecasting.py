"""Seven-day ER forecasts with features recorded before the outcome.

No revenue/order targets are inferred. Missing future observations are a data
readiness result, never replaced by synthetic labels or by a creator Fit score.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler

SCHEMA = "koc-ai-er-v1"
FEATURES = ("historical_er_percent", "historical_views_median", "historical_post_count", "last_post_age_days")
MAX_ER = 1000.0


def instant(value):
    result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Thời điểm dự báo phải có múi giờ.")
    return result.astimezone(UTC)


def feature_vector(row):
    if any(isinstance(row[key], bool) for key in FEATURES):
        raise ValueError("Feature ER phải là số đo, không phải giá trị đúng/sai.")
    values = np.asarray([row[key] for key in FEATURES], dtype=np.float64)
    if not np.isfinite(values).all() or (values < 0).any() or values[2] < 10 or values[3] > 90:
        raise ValueError("Cần ít nhất 10 bài có nguồn trong cửa sổ 90 ngày để dự báo ER.")
    return np.log1p(values)


class ERForecastModel:
    def __init__(self, artifact):
        self.metadata = artifact["metadata"]
        if artifact.get("schema") != SCHEMA or tuple(artifact.get("features", [])) != FEATURES or self.metadata.get("task") != "er_forecast":
            raise ValueError("Model dự báo ER không đúng định dạng.")
        self.coef = np.asarray(artifact["coefficients"], dtype=float)
        self.mean = np.asarray(artifact["mean"], dtype=float)
        self.scale = np.asarray(artifact["scale"], dtype=float)
        self.intercept = float(artifact["intercept"])
        self.residual_radius = float(artifact["residual_radius"])
        if any(a.shape != (4,) or not np.isfinite(a).all() or np.abs(a).max() > 1e8 for a in (self.coef, self.mean, self.scale)) or (self.scale <= 0).any() or not np.isfinite(self.intercept) or not 0 <= self.residual_radius <= MAX_ER:
            raise ValueError("Trọng số dự báo ER không hợp lệ.")

    def predict(self, rows):
        features = np.asarray([feature_vector(row) for row in rows])
        if not len(features):
            return np.asarray([])
        log_values = (features - self.mean) / self.scale @ self.coef + self.intercept
        return np.expm1(np.clip(log_values, 0, np.log1p(MAX_ER)))


def metrics(truth, predictions):
    return {"mae": float(mean_absolute_error(truth, predictions)),
            "rmse": float(np.sqrt(mean_squared_error(truth, predictions))),
            "r2": float(r2_score(truth, predictions)) if len(truth) >= 2 else None,
            "unit": "ER percentage points"}


def train_forecast(path):
    """Research dataset contract; creator-time rows have explicit source evidence.

    Splits are chronological with a seven-day purge. Only validation chooses
    regularization. Same-creator history is allowed: this is a warm-creator
    forecast, not a claim about unseen creators or a campaign causal effect.
    """
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("task") != "er_forecast" or data.get("data_kind") != "public_research_dataset" or len(data.get("license_note", "")) < 10 or not str(data.get("source_url", "")).startswith("https://"):
        raise ValueError("Dataset ER cần tác vụ, nguồn và ghi chú quyền sử dụng rõ ràng.")
    rows = data.get("rows", [])
    if not 90 <= len(rows) <= 100000 or len({r.get("koc_id") for r in rows}) < 3:
        raise ValueError("Cần ít nhất 90 bản đo dự báo/kết quả thật từ ba KOC; chưa đủ dữ liệu để train ER.")
    seen = set()
    for row in rows:
        as_of, measured, known = instant(row["feature_as_of"]), instant(row["outcome_as_of"]), instant(row["features_observed_at"])
        horizon = (measured - as_of).total_seconds() / 86400
        value = float(row["target_er_percent"])
        key = (row["koc_id"], as_of)
        if key in seen or known > as_of or measured > datetime.now(UTC) or not 6 <= horizon <= 8 or row.get("is_demo") is not False or not row.get("source_url", "").startswith("https://") or isinstance(row['target_er_percent'], bool) or not np.isfinite(value) or not 0 <= value <= MAX_ER:
            raise ValueError("Dữ liệu ER trùng thời điểm, chứa demo, thiếu nguồn, sai kỳ đo hoặc dùng feature tương lai.")
        feature_vector(row)
        seen.add(key)
    rows = sorted(rows, key=lambda r: (instant(r["feature_as_of"]), r["koc_id"]))
    n = len(rows)
    validation_start, test_start = instant(rows[int(n * .7)]["feature_as_of"]), instant(rows[int(n * .85)]["feature_as_of"])
    train = [r for r in rows if instant(r["outcome_as_of"]) < validation_start]
    validation = [r for r in rows if instant(r["feature_as_of"]) >= validation_start and instant(r["outcome_as_of"]) < test_start]
    test = [r for r in rows if instant(r["feature_as_of"]) >= test_start]
    if min(len(train), len(validation), len(test)) < 10:
        raise ValueError("Thiếu mẫu sau khi chia theo thời gian và loại vùng chồng kỳ đo bảy ngày.")
    x = {s: np.asarray([feature_vector(r) for r in part]) for s, part in (("train", train), ("validation", validation), ("test", test))}
    y = {s: np.asarray([float(r["target_er_percent"]) for r in part]) for s, part in (("train", train), ("validation", validation), ("test", test))}
    scaler = StandardScaler().fit(x["train"])
    candidates, best, best_mae = [], None, float("inf")
    for alpha in (.1, 1, 10, 100):
        model = Ridge(alpha=alpha).fit(scaler.transform(x["train"]), np.log1p(y["train"]))
        prediction = np.expm1(np.clip(model.predict(scaler.transform(x["validation"])), 0, np.log1p(MAX_ER)))
        mae = float(mean_absolute_error(y["validation"], prediction))
        candidates.append({"alpha": alpha, "validation_mae": mae})
        if mae < best_mae:
            best, best_mae = model, mae
    evaluation = {"selection": {"candidates": candidates, "chosen_alpha": best.alpha, "refit_on_validation": False},
                  "split": {"train": len(train), "validation": len(validation), "test": len(test), "method": "chronological_purged_7d"}}
    radius = 0.0
    for split, part in (("validation", validation), ("test", test)):
        prediction = np.expm1(np.clip(best.predict(scaler.transform(x[split])), 0, np.log1p(MAX_ER)))
        evaluation[split] = metrics(y[split], prediction)
        evaluation[split]["historical_baseline"] = metrics(y[split], [r["historical_er_percent"] for r in part])
        if split == "validation": radius = float(np.quantile(np.abs(y[split] - prediction), .8))
        evaluation[split]["empirical_interval_coverage"] = float(np.mean(np.abs(y[split] - prediction) <= radius))
    metadata = {"runtime": "koc-ai-v1", "task": "er_forecast", "run_id": datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8],
                "trained_at": datetime.now(UTC).isoformat(), "data_kind": "public_research_dataset", "quality_tier": "pilot",
                "algorithm": "ridge_log_er_temporal", "artifact_schema": SCHEMA, "horizon_days": 7,
                "training_environment": "google_colab" if "google.colab" in __import__('sys').modules else "local",
                "datasets": [{"kind": "public_research_dataset", "source_url": data["source_url"], "license_note": data["license_note"],
                              "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}],
                "evaluation": evaluation, "beats_validation_baseline": evaluation["validation"]["mae"] < evaluation["validation"]["historical_baseline"]["mae"],
                "limitations": ["Dự báo ER sau bảy ngày theo lịch sử KOC; chưa đo tác động nhân quả của brief hoặc thương hiệu.",
                                "Khoảng dự báo lấy sai số validation, chưa được hiệu chỉnh xác suất.",
                                "Không dự báo doanh thu, đơn hàng hoặc ROAS từ ER."]}
    artifact = {"schema": SCHEMA, "metadata": metadata, "features": list(FEATURES), "coefficients": best.coef_.tolist(),
                "intercept": float(best.intercept_), "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(), "residual_radius": min(MAX_ER, radius)}
    ERForecastModel(artifact)
    return artifact
