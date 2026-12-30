"""Colab-compatible Vietnamese AI training and portable deployment bundles."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import ssl
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline

from .datasets import DatasetError
from .portable import export_embedding_head, export_pipeline, write_bundle
from .training import evaluate, fit_and_evaluate
from .vietnamese import PREPROCESSING_VERSION, normalize_text, redact_contact

ROOT = Path(__file__).resolve().parents[2]
VSFC_SOURCE = "https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback"
# URLs published by UIT's HF dataset loader. Download data only, never execute remote scripts.
VSFC_FILES = {
    "train": ("1nzak5OkrheRV1ltOGCXkT671bmjODLhP", "1ye-gOZIBqXdKOoi_YxvpT6FeRNmViPPv"),
    "validation": ("1sMJSR3oRfPc3fe1gK-V3W5F24tov_517", "1GiY1AOp41dLXIIkgES4422AuDwmbUseL"),
    "test": ("1aNMOeZZbNwSRkjyCWAGtNCMa3YrshR-n", "1vkQS5gI0is4ACU58-AbWusnemw7KZNfO"),
}


def _write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.' + uuid4().hex + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def prepare_vsfc(destination):
    """Keep original splits, remove normalized duplicates across all splits.

    Test takes priority, then validation, then train, without examining labels.
    License is recorded as unknown; this is an academic, out-of-domain baseline.
    """
    downloaded, hashes = {}, {}
    with httpx.Client(verify=ssl.create_default_context(), timeout=60, follow_redirects=True) as client:
        for split, ids in VSFC_FILES.items():
            pieces = []
            for file_id in ids:
                response = client.get("https://drive.google.com/uc", params={"id": file_id, "export": "download"})
                response.raise_for_status()
                if len(response.content) > 8 * 1024 * 1024 or "<html" in response.text[:500].lower() or "<!doctype" in response.text[:500].lower():
                    raise DatasetError("Nguồn UIT-VSFC chưa trả về tệp dữ liệu. Hãy thử lại hoặc tải dữ liệu được cấp phép của bạn.")
                hashes[file_id] = hashlib.sha256(response.content).hexdigest()
                pieces.append(response.text.splitlines())
            if len(pieces[0]) != len(pieces[1]) or not pieces[0]:
                raise DatasetError("Số câu và nhãn UIT-VSFC không khớp.")
            downloaded[split] = list(zip(*pieces))
    seen, rows, removed = set(), [], Counter()
    labels = {"0": "negative", "1": "neutral", "2": "positive"}
    for split in ("test", "validation", "train"):
        for index, (text, label) in enumerate(downloaded[split]):
            if label.strip() not in labels:
                raise DatasetError("Nhãn cảm xúc UIT-VSFC chưa được hỗ trợ.")
            text = redact_contact(text.strip())
            digest = hashlib.sha256(normalize_text(text).encode()).hexdigest()
            if digest in seen or not normalize_text(text):
                removed[split] += 1
                continue
            seen.add(digest)
            rows.append({"id": f"vsfc-{split}-{index}", "text": text, "label": labels[label.strip()], "split": split,
                         "source": VSFC_SOURCE, "group_id": digest})
    manifest = {"task": "sentiment", "data_kind": "public_research_dataset", "language": "vi",
                "source_url": VSFC_SOURCE, "source_files_sha256": hashes,
                "license_note": "License unknown in the original UIT dataset card. Academic experiment; not a commercial license grant.",
                "domain": "student_feedback", "target_domain": "koc_social_comments",
                "annotation": "original_author_sentiment_labels", "removed_duplicates": dict(removed),
                "limitations": ["Phản hồi sinh viên khác miền bình luận KOC; cần đánh giá trên bình luận KOC Việt Nam có nhãn độc lập.",
                                "Không dùng kết quả này để suy diễn cảm xúc toàn bộ khán giả."], "rows": rows}
    _write(destination, manifest)
    return {"path": str(destination), "counts": dict(Counter(row["split"] for row in rows)), "removed": dict(removed)}


def _metadata(task, evaluation, datasets, *, data_kind, quality, warnings=()):
    return {"runtime": "koc-ai-v1", "task": task,
            "run_id": datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8],
            "trained_at": datetime.now(UTC).isoformat(), "algorithm": "tfidf_char_logistic_regression",
            "artifact_schema": "koc-ai-text-v1", "training_environment": "google_colab" if "google.colab" in sys.modules else "local",
            "data_kind": data_kind, "language": "vi", "datasets": datasets,
            "evaluation": evaluation, "quality_tier": quality, "limitations": list(warnings),
            "probabilities_calibrated": False,
            "libraries": {name: importlib.metadata.version(name) for name in ("scikit-learn", "numpy", "scipy")}}


def train_category(dataset, verify, *, encoder=None):
    """Same reviewed snapshot check before AND after fitting as the original CLI."""
    before = verify()
    model, metrics = fit_and_evaluate(dataset)
    embedding_head = None
    if encoder is not None:
        parts = {s: dataset.subset(s) for s in ("train", "validation", "test")}
        vectors = {s: encoder.embeddings([r.text for r in parts[s]]) for s in ("train", "validation")}
        targets = {s: [r.label for r in parts[s]] for s in parts}
        selection_labels = sorted(set(targets["train"]) | set(targets["validation"]))
        best_score, candidates = -1.0, []
        for c in (0.5, 1, 2, 4, 8, 16):
            head = LogisticRegression(C=c, class_weight="balanced", max_iter=1000, random_state=42)
            head.fit(vectors["train"], targets["train"])
            score = float(f1_score(targets["validation"], head.predict(vectors["validation"]), labels=selection_labels, average="macro", zero_division=0))
            candidates.append({"C": c, "validation_macro_f1": score})
            if score > best_score:
                embedding_head, best_score = head, score
        baseline_score = max(c["validation_macro_f1"] for c in metrics["selection"]["candidates"])
        comparison = {"tfidf_validation_macro_f1": baseline_score, "e5_validation_macro_f1": best_score,
                      "selection_used_test": False, "embedding_candidates": candidates}
        if best_score > baseline_score:
            metrics = {"selection": {"chosen_C": embedding_head.C, "refit_on_validation": False, "comparison": comparison,
                                     "algorithm": "frozen_multilingual_e5_logistic_head"}}
            dummy = DummyClassifier(strategy="most_frequent").fit(vectors["train"], targets["train"])
            for split in ("validation", "test"):
                values = vectors[split] if split in vectors else encoder.embeddings([r.text for r in parts[split]])
                metrics[split] = evaluate(dataset.labels, targets[split], embedding_head.predict(values))
                metrics[split]["majority_baseline"] = evaluate(dataset.labels, targets[split], dummy.predict(values))
        else:
            embedding_head = None
            metrics["selection"]["comparison"] = comparison
    after = verify()
    quality = dataset.summary()
    source = {"kind": "approved_snapshot", "id": before["dataset_id"],
              "snapshot_digest": before["snapshot_digest"], "content_sha256": dataset.content_sha256}
    metadata = _metadata("content_category", {**metrics, "quality": quality}, [source],
                         data_kind="approved_snapshot", quality="pilot", warnings=quality["warnings"])
    metadata["verification"] = {"before": before, "after": after}
    metadata["limitations"].append("Bộ phân loại ngành đang ở mức thử nghiệm; xác suất chưa hiệu chỉnh, không phải điểm Fit.")
    if embedding_head is not None:
        metadata["algorithm"] = "frozen_multilingual_e5_logistic_head"
        metadata["artifact_schema"] = "koc-ai-embedding-head-v1"
        metadata["encoder"] = encoder.model_name
        metadata["encoder_fingerprint"] = encoder.status().get("fingerprint")
        return export_embedding_head(embedding_head, metadata)
    return export_pipeline(model, metadata, preprocessing="caption-nfc-v1")


def train_sentiment(dataset_path):
    data = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    if data.get("task") != "sentiment" or data.get("data_kind") != "public_research_dataset":
        raise DatasetError("Cần dataset cảm xúc có nguồn và nhãn riêng.")
    rows = data["rows"]
    if not 30 <= len(rows) <= 100000:
        raise DatasetError("Dataset cảm xúc cần từ 30 đến 100.000 mẫu.")
    seen, groups = set(), {}
    for row in rows:
        digest = normalize_text(row["text"])
        if row["label"] not in {"negative", "neutral", "positive"} or row["split"] not in {"train", "validation", "test"} or not digest or digest in seen:
            raise DatasetError("Dataset cảm xúc trùng câu, thiếu nhãn hoặc có tập không hợp lệ.")
        seen.add(digest)
        group = row.get("group_id", row["id"])
        if group in groups and groups[group] != row["split"]:
            raise DatasetError("Cùng nhóm bình luận xuất hiện ở nhiều tập.")
        groups[group] = row["split"]
    parts = {s: [r for r in rows if r["split"] == s] for s in ("train", "validation", "test")}
    labels = ["negative", "neutral", "positive"]
    if any(set(r["label"] for r in part) != set(labels) for part in parts.values()):
        raise DatasetError("Cả ba tập cảm xúc phải có đủ ba lớp.")
    x = {s: [r["text"] for r in part] for s, part in parts.items()}
    y = {s: [r["label"] for r in part] for s, part in parts.items()}
    best, score, candidates = None, -1, []
    for c in (0.5, 1, 2, 4):
        model = Pipeline([("tfidf", TfidfVectorizer(preprocessor=normalize_text, analyzer="char_wb", ngram_range=(3, 5),
                          max_features=50000, sublinear_tf=True)),
                          ("classifier", LogisticRegression(C=c, class_weight="balanced", max_iter=1000, random_state=42))])
        model.fit(x["train"], y["train"])
        current = f1_score(y["validation"], model.predict(x["validation"]), average="macro", labels=labels, zero_division=0)
        candidates.append({"C": c, "validation_macro_f1": float(current)})
        if current > score:
            best, score = model, current
    dummy = DummyClassifier(strategy="most_frequent").fit(x["train"], y["train"])
    evaluation = {"selection": {"candidates": candidates, "chosen_C": best.named_steps["classifier"].C,
                                "refit_on_validation": False}, "splits": {s: dict(Counter(y[s])) for s in parts}}
    for split in ("validation", "test"):
        evaluation[split] = evaluate(labels, y[split], best.predict(x[split]))
        evaluation[split]["majority_baseline"] = evaluate(labels, y[split], dummy.predict(x[split]))
    source = {"kind": "public_research_dataset", "source_url": data["source_url"], "license_note": data["license_note"],
              "sha256": hashlib.sha256(Path(dataset_path).read_bytes()).hexdigest(), "domain": data.get("domain")}
    metadata = _metadata("sentiment", evaluation, [source], data_kind=data["data_kind"], quality="pilot", warnings=data.get("limitations", []))
    return export_pipeline(best, metadata)


def configure_hub_tls(hub):
    """Use OS roots with both the requests (0.x) and httpx (1.x) Hub API."""
    if hasattr(hub,'set_client_factory'):
        hub.set_client_factory(lambda: httpx.Client(verify=ssl.create_default_context(),follow_redirects=True,timeout=60))
    else:
        import requests
        from requests.adapters import HTTPAdapter
        class OSRootsAdapter(HTTPAdapter):
            def init_poolmanager(self,*args,**kwargs):
                kwargs['ssl_context']=ssl.create_default_context()
                return super().init_poolmanager(*args,**kwargs)
        def backend():
            session=requests.Session();session.mount('https://',OSRootsAdapter());return session
        hub.configure_http_backend(backend_factory=backend)


def prepare_encoder(destination):
    """Explicit provisioning, no network downloads in a web request."""
    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType
    import huggingface_hub

    # Use the Windows/OS trust store, as the backend does. Keep TLS verification.
    configure_hub_tls(huggingface_hub)
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

    name = "intfloat/multilingual-e5-small"
    if name not in {r["model"] for r in TextEmbedding.list_supported_models()}:
        TextEmbedding.add_custom_model(model=name, pooling=PoolingType.MEAN, normalization=True,
            sources=ModelSource(hf=name), dim=384, model_file="onnx/model.onnx")
    destination = Path(destination).resolve()
    model = TextEmbedding(model_name=name, cache_dir=str(destination), threads=2)
    vector = next(model.embed(["query: Tìm KOC Việt Nam đánh giá mỹ phẩm cho da nhạy cảm"]))
    if len(vector) != 384:
        raise DatasetError("Model embedding trả về sai số chiều.")
    model_dir = Path(model.model._model_dir).resolve()
    relative_model_dir = model_dir.relative_to(destination)
    files = {}
    for filename in ("onnx/model.onnx", "config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "sentencepiece.bpe.model"):
        file = model_dir / filename
        if file.is_file():
            digest = hashlib.sha256()
            with file.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            files[filename] = digest.hexdigest()
    if "onnx/model.onnx" not in files or "tokenizer.json" not in files:
        raise DatasetError("Thiếu trọng số/tokenizer để chốt phiên bản encoder.")
    fingerprint = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    _write(destination / "ready.json", {"model": name, "dimensions": 384, "prepared_at": datetime.now(UTC).isoformat(),
                                       "model_path": relative_model_dir.as_posix(), "fingerprint": fingerprint, "files_sha256": files,
                                       "source": "https://huggingface.co/intfloat/multilingual-e5-small", "license": "MIT"})
    return str(destination)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chuẩn bị và huấn luyện AI tiếng Việt.")
    commands = parser.add_subparsers(dest="command", required=True)
    vsfc = commands.add_parser("prepare-sentiment")
    vsfc.add_argument("--output", type=Path, default=ROOT / "data/processed/sentiment-vsfc.json")
    sentiment = commands.add_parser("train-sentiment")
    sentiment.add_argument("dataset", type=Path)
    sentiment.add_argument("--output", type=Path, default=ROOT / "data/models/koc-ai-sentiment.zip")
    encoder = commands.add_parser("prepare-encoder")
    encoder.add_argument("--output", type=Path, default=ROOT / "data/models/embedding")
    forecast = commands.add_parser("train-forecast")
    forecast.add_argument("dataset", type=Path)
    forecast.add_argument("--output", type=Path, default=ROOT / "data/models/koc-ai-forecast.zip")
    args = parser.parse_args(argv)
    if args.command == "prepare-sentiment":
        result = prepare_vsfc(args.output)
    elif args.command == "prepare-encoder":
        result = {"encoder_dir": prepare_encoder(args.output)}
    elif args.command == "train-forecast":
        from .forecasting import train_forecast
        artifact = train_forecast(args.dataset)
        write_bundle([artifact], args.output)
        result = {"bundle": str(args.output), "evaluation": artifact["metadata"]["evaluation"]}
    else:
        artifact = train_sentiment(args.dataset)
        write_bundle([artifact], args.output)
        result = {"bundle": str(args.output), "evaluation": artifact["metadata"]["evaluation"], "limitations": artifact["metadata"]["limitations"]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
