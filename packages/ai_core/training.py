"""Train on train only, select on validation, and evaluate test once."""

import hashlib
import importlib.metadata
import json
import platform
import warnings
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import joblib
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.pipeline import Pipeline

from .datasets import DatasetError, preprocess_caption

CANDIDATES = (0.5, 1.0, 2.0, 4.0)


def build_model(c, seed):
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    preprocessor=preprocess_caption,
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    max_features=50000,
                    sublinear_tf=True,
                ),
            ),
            (
                "classifier",
                LogisticRegression(
                    C=c, class_weight="balanced", max_iter=1000, random_state=seed
                ),
            ),
        ]
    )


def evaluate(labels, truth, predicted):
    precision, recall, f1, support = precision_recall_fscore_support(
        truth, predicted, labels=labels, zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(truth, predicted)),
        "macro_f1": float(
            f1_score(truth, predicted, labels=labels, average="macro", zero_division=0)
        ),
        "weighted_f1": float(
            f1_score(
                truth, predicted, labels=labels, average="weighted", zero_division=0
            )
        ),
        "per_class": {
            label: {
                "precision": float(p),
                "recall": float(r),
                "f1-score": float(f),
                "support": int(n),
            }
            for label, p, r, f, n in zip(labels, precision, recall, f1, support)
        },
        "confusion_matrix": {
            "labels": labels,
            "rows_true_columns_predicted": confusion_matrix(
                truth, predicted, labels=labels
            ).tolist(),
        },
    }


def fit_and_evaluate(dataset, *, seed=42):
    train, validation, test = (
        dataset.subset(split) for split in ("train", "validation", "test")
    )
    x_train = [row.text for row in train]
    y_train = [row.label for row in train]
    x_validation = [row.text for row in validation]
    y_validation = [row.label for row in validation]
    # Fix selection labels before looking at test. Missing test-only classes cannot influence C.
    selection_labels = sorted(set(y_train) | set(y_validation))
    candidates, best, best_score = [], None, -1.0
    for c in CANDIDATES:
        model = build_model(c, seed)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", ConvergenceWarning)
                model.fit(x_train, y_train)
        except (ValueError, ConvergenceWarning):
            raise DatasetError(
                "Không huấn luyện được baseline: kiểm tra caption và độ hội tụ của dữ liệu."
            ) from None
        score = float(
            f1_score(
                y_validation,
                model.predict(x_validation),
                labels=selection_labels,
                average="macro",
                zero_division=0,
            )
        )
        candidates.append({"C": c, "validation_macro_f1": score})
        if score > best_score:
            best, best_score = model, score
    # The chosen model is NOT refit on validation or test.
    result = {
        "selection": {
            "metric": "validation_macro_f1",
            "labels": selection_labels,
            "candidates": candidates,
            "chosen_C": float(best.named_steps["classifier"].C),
            "refit_on_validation": False,
        }
    }
    dummy = DummyClassifier(strategy="most_frequent").fit(x_train, y_train)
    errors = []
    for split, rows in (("validation", validation), ("test", test)):
        texts, truth = (
            [row.text for row in rows],
            [row.label for row in rows],
        )
        predicted = best.predict(texts)
        result[split] = evaluate(dataset.labels, truth, predicted)
        result[split]["majority_baseline"] = evaluate(
            dataset.labels, truth, dummy.predict(texts)
        )
        for row, prediction in zip(rows, predicted):
            if row.label != prediction:
                # IDs let the Admin find errors in the source; keep captions out of reports.
                errors.append(
                    {
                        "id": row.id,
                        "split": split,
                        "expected": row.label,
                        "predicted": str(prediction),
                    }
                )
    result["errors"] = errors
    return best, result


def _json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def markdown_report(report):
    # JSON quotes keep newlines/pipes in user-owned labels from breaking tables.
    def cell(value):
        return json.dumps(str(value), ensure_ascii=False).replace("|", "\\|")

    lines = [
        "# Đánh giá phân loại ngành caption",
        "",
        f"Lượt chạy: `{report['run_id']}`",
        "",
        f"Dataset: {cell(report['dataset']['name'])}, {report['dataset']['version']}",
        "",
        f"Nguồn: **{report['data_kind']}**. Model chỉ ở trạng thái thử nghiệm, chưa kích hoạt.",
        "",
        "Chọn C bằng Macro-F1 trên validation. TF-IDF và classifier chỉ học từ train; test chỉ dùng đánh giá cuối.",
        "",
        "| Tập | Caption | KOC | Accuracy | Macro-F1 | Macro-F1 đoán ngành phổ biến nhất |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for split in ("validation", "test"):
        metrics, counts = report["metrics"][split], report["quality"]["splits"][split]
        lines.append(
            f"| {split} | {counts['samples']} | {counts['kocs']} | {metrics['accuracy']:.4f} | {metrics['macro_f1']:.4f} | {metrics['majority_baseline']['macro_f1']:.4f} |"
        )
    lines += [
        "",
        "## Phân bố dữ liệu",
        "",
        "| Ngành | Train | Validation | Test |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label in report["quality"]["labels"]:
        counts = [
            report["quality"]["splits"][split]["labels"].get(label, 0)
            for split in ("train", "validation", "test")
        ]
        lines.append(f"| {cell(label)} | {counts[0]} | {counts[1]} | {counts[2]} |")
    for split in ("validation", "test"):
        lines += [
            "",
            f"## Kết quả từng ngành — {split}",
            "",
            "| Ngành | Precision | Recall | F1 | Số mẫu |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for label in report["quality"]["labels"]:
            m = report["metrics"][split]["per_class"][label]
            lines.append(
                f"| {cell(label)} | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1-score']:.4f} | {int(m['support'])} |"
            )
    lines += ["", "## Giới hạn", ""] + [
        f"- {message}" for message in report["quality"]["warnings"]
    ]
    lines += [
        "",
        "Ma trận nhầm lẫn, lựa chọn C và ID các mẫu dự đoán sai nằm trong `report.json`.",
        "",
        "Xác suất của Logistic Regression chưa được hiệu chỉnh; chưa diễn giải thành độ tin cậy đã kiểm chứng.",
        "",
    ]
    return "\n".join(lines)


def train(dataset, verify, *, model_root, report_root, seed=42, synthetic=False):
    """verify must re-export the exact approved snapshot, before fitting and saving."""
    before = verify()
    model, metrics = fit_and_evaluate(dataset, seed=seed)
    after = verify()
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    model_dir, report_dir = Path(model_root) / run_id, Path(report_root) / run_id
    if model_dir.resolve() == report_dir.resolve():
        raise DatasetError("Thư mục model và báo cáo phải khác nhau.")
    versions = {
        name: importlib.metadata.version(name)
        for name in ("scikit-learn", "numpy", "scipy", "joblib")
    }
    report = {
        "schema_version": 1,
        "run_id": run_id,
        "task": "content_category",
        "status": "experimental",
        "data_kind": "synthetic_smoke_test" if synthetic else "approved_snapshot",
        "created_at": datetime.now(UTC).isoformat(),
        "dataset": {
            "id": before.get("dataset_id"),
            **{
                key: dataset.manifest[key]
                for key in ("name", "version", "task", "snapshot_digest")
            },
        },
        "file_sha256": dataset.file_sha256,
        "content_sha256": dataset.content_sha256,
        "verification": {"before_training": before, "before_save": after},
        "quality": dataset.summary(),
        "metrics": metrics,
        "environment": {"python": platform.python_version(), **versions},
        "parameters": {
            "seed": seed,
            "algorithm": "tfidf_char_wb_logistic_regression",
            "ngram_range": [3, 5],
            "max_features": 50000,
            "class_weight": "balanced",
            "preprocessing": "unicode_nfc_whitespace_lowercase",
            "candidate_C": list(CANDIDATES),
            "chosen_C": metrics["selection"]["chosen_C"],
        },
    }
    model_dir.mkdir(parents=True, exist_ok=False)
    report_dir.mkdir(parents=True, exist_ok=False)
    artifact = model_dir / "model.joblib"
    joblib.dump(
        {
            "schema_version": 1,
            "pipeline": model,
            "metadata": {
                key: report[key]
                for key in (
                    "run_id",
                    "task",
                    "status",
                    "data_kind",
                    "dataset",
                    "verification",
                    "environment",
                    "parameters",
                )
            },
        },
        artifact,
        compress=3,
    )
    report["artifact_sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
    _json(
        model_dir / "metadata.json",
        {key: value for key, value in report.items() if key != "metrics"},
    )
    _json(report_dir / "report.json", report)
    (report_dir / "report.md").write_text(markdown_report(report), encoding="utf-8")
    return {
        "run_id": run_id,
        "model_dir": str(model_dir),
        "report_dir": str(report_dir),
        "test_macro_f1": metrics["test"]["macro_f1"],
        "data_kind": report["data_kind"],
    }
