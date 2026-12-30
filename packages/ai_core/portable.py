"""Non executable JSON artifacts for the TF-IDF/logistic baseline.

Only a fixed estimator family is reconstructed. No pickle, dynamic imports,
untrusted preprocessing function or downloaded Python code is accepted.
"""

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from .datasets import preprocess_caption
from .vietnamese import PREPROCESSING_VERSION, normalize_text

SCHEMA = "koc-ai-text-v1"
EMBEDDING_SCHEMA = "koc-ai-embedding-head-v1"
TASKS = {"content_category", "sentiment"}
MAX_ARTIFACT_BYTES = 18 * 1024 * 1024
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}\Z")


class ArtifactError(ValueError):
    pass


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def export_pipeline(model, metadata, *, preprocessing=PREPROCESSING_VERSION):
    vectorizer, classifier = model.named_steps["tfidf"], model.named_steps["classifier"]
    vocabulary = sorted(vectorizer.vocabulary_, key=vectorizer.vocabulary_.get)
    result = {
        "schema": SCHEMA,
        "metadata": metadata,
        "preprocessing": preprocessing,
        "vectorizer": {
            "analyzer": vectorizer.analyzer,
            "ngram_range": list(vectorizer.ngram_range),
            "sublinear_tf": vectorizer.sublinear_tf,
            "vocabulary": vocabulary,
            "idf": vectorizer.idf_.tolist(),
        },
        "classifier": {
            "classes": classifier.classes_.tolist(),
            "coefficients": classifier.coef_.tolist(),
            "intercept": classifier.intercept_.tolist(),
        },
    }
    load_pipeline(result)
    return result


def _finite(value, shape):
    try:
        array = np.asarray(value, dtype=np.float64)
    except (ValueError, TypeError):
        raise ArtifactError("Trọng số model không hợp lệ.") from None
    if array.shape != shape or not np.isfinite(array).all() or np.abs(array).max(initial=0) > 1e8:
        raise ArtifactError("Kích thước hoặc giá trị trọng số model không hợp lệ.")
    return array


def load_pipeline(artifact):
    try:
        if artifact["schema"] == "koc-ai-transformer-reference-v1":
            from .transformer_runtime import TransformerClassifier
            return TransformerClassifier(artifact)
        if artifact["schema"] == "koc-ai-er-v1":
            from .forecasting import ERForecastModel
            if not SAFE_ID.fullmatch(artifact["metadata"]["run_id"]):
                raise ArtifactError("Mã phiên bản dự báo không hợp lệ.")
            try:
                return ERForecastModel(artifact)
            except ValueError as error:
                raise ArtifactError(str(error)) from None
        if artifact["schema"] == "koc-ai-viral-momentum-v1":
            from .viral_momentum import ViralMomentumModel
            return ViralMomentumModel(artifact)
        if artifact["schema"] == EMBEDDING_SCHEMA:
            return load_embedding_head(artifact)
        if artifact["schema"] != SCHEMA:
            raise ArtifactError("Định dạng model chưa được hỗ trợ.")
        m, v, c = artifact["metadata"], artifact["vectorizer"], artifact["classifier"]
        if m["task"] not in TASKS or not SAFE_ID.fullmatch(m["run_id"]):
            raise ArtifactError("Tác vụ hoặc mã phiên bản model không hợp lệ.")
        if artifact["preprocessing"] not in (PREPROCESSING_VERSION, "caption-nfc-v1"):
            raise ArtifactError("Cách chuẩn hóa tiếng Việt chưa được hỗ trợ.")
        classes, vocabulary = c["classes"], v["vocabulary"]
        if not isinstance(classes, list) or not 2 <= len(classes) <= 30 or len(set(classes)) != len(classes) or any(not isinstance(x, str) or not 1 <= len(x) <= 100 for x in classes):
            raise ArtifactError("Bộ nhãn model không hợp lệ.")
        if m["task"] == "sentiment" and set(classes) != {"negative", "neutral", "positive"}:
            raise ArtifactError("Model cảm xúc phải có ba nhãn negative/neutral/positive.")
        if not isinstance(vocabulary, list) or not 1 <= len(vocabulary) <= 60000 or len(set(vocabulary)) != len(vocabulary) or any(not isinstance(x, str) or not 1 <= len(x) <= 150 for x in vocabulary):
            raise ArtifactError("Từ vựng model không hợp lệ.")
        ngrams = v["ngram_range"]
        if v["analyzer"] not in ("char_wb", "word") or ngrams not in ([3, 5], [1, 2]) or not isinstance(v["sublinear_tf"], bool):
            raise ArtifactError("Cấu hình đặc trưng chưa được hỗ trợ.")
        n, k = len(vocabulary), (1 if len(classes) == 2 else len(classes))
        idf = _finite(v["idf"], (n,))
        if (idf <= 0).any():
            raise ArtifactError("IDF không hợp lệ.")
        vectorizer = TfidfVectorizer(
            preprocessor=normalize_text if artifact["preprocessing"] == PREPROCESSING_VERSION else preprocess_caption,
            analyzer=v["analyzer"], ngram_range=tuple(ngrams), sublinear_tf=v["sublinear_tf"],
            vocabulary={word: index for index, word in enumerate(vocabulary)},
        )
        vectorizer.fit(["khởi tạo từ vựng cố định"])
        vectorizer.idf_ = idf
        classifier = LogisticRegression()
        classifier.classes_ = np.asarray(classes)
        classifier.coef_ = _finite(c["coefficients"], (k, n))
        classifier.intercept_ = _finite(c["intercept"], (k,))
        classifier.n_features_in_ = n
        classifier.n_iter_ = np.asarray([1])
        return Pipeline([("tfidf", vectorizer), ("classifier", classifier)])
    except (KeyError, TypeError, AttributeError, RecursionError):
        raise ArtifactError("Gói model thiếu thông tin hoặc sai cấu trúc.") from None


def export_embedding_head(classifier, metadata):
    artifact = {"schema": EMBEDDING_SCHEMA, "metadata": metadata,
                "encoder": "intfloat/multilingual-e5-small", "preprocessing": PREPROCESSING_VERSION,
                "classifier": {"classes": classifier.classes_.tolist(), "coefficients": classifier.coef_.tolist(),
                               "intercept": classifier.intercept_.tolist()}}
    load_embedding_head(artifact)
    return artifact


def load_embedding_head(artifact):
    try:
        m, c = artifact["metadata"], artifact["classifier"]
        classes = c["classes"]
        if artifact.get("encoder") != "intfloat/multilingual-e5-small" or artifact.get("preprocessing") != PREPROCESSING_VERSION:
            raise ArtifactError("Encoder hoặc bước chuẩn hóa không khớp.")
        if m["task"] not in TASKS or not SAFE_ID.fullmatch(m["run_id"]) or not 2 <= len(classes) <= 30 or len(set(classes)) != len(classes) or any(not isinstance(x, str) or not 1 <= len(x) <= 100 for x in classes):
            raise ArtifactError("Thông tin model embedding không hợp lệ.")
        if m["task"] == "sentiment" and set(classes) != {"negative", "neutral", "positive"}:
            raise ArtifactError("Bộ nhãn cảm xúc không hợp lệ.")
        k = 1 if len(classes) == 2 else len(classes)
        classifier = LogisticRegression()
        classifier.classes_ = np.asarray(classes)
        classifier.coef_ = _finite(c["coefficients"], (k, 384))
        classifier.intercept_ = _finite(c["intercept"], (k,))
        classifier.n_features_in_ = 384
        classifier.n_iter_ = np.asarray([1])
        return classifier
    except (KeyError, TypeError, AttributeError, RecursionError):
        raise ArtifactError("Model embedding thiếu thông tin hoặc sai cấu trúc.") from None


def write_bundle(artifacts, destination):
    files = {}
    for artifact in artifacts:
        load_pipeline(artifact)
        name = artifact["metadata"]["task"] + ".json"
        if name in files:
            raise ArtifactError("Mỗi gói chỉ chứa một model cho một tác vụ.")
        files[name] = json_bytes(artifact)
    manifest = {"schema": "koc-ai-bundle-v1", "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json_bytes(manifest))
        for name, data in files.items():
            archive.writestr(name, data)
    return destination


def read_bundle(content):
    if len(content) > MAX_ARTIFACT_BYTES:
        raise ArtifactError("Gói model quá lớn (tối đa 18 MB).")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = archive.infolist()
            names = [i.filename for i in infos]
            allowed = {"manifest.json", "content_category.json", "sentiment.json", "er_forecast.json", "viral_momentum.json"}
            if len(names) != len(set(names)) or not 2 <= len(names) <= 5 or not set(names) <= allowed or sum(i.file_size for i in infos) > MAX_ARTIFACT_BYTES:
                raise ArtifactError("Gói model chứa tệp không được hỗ trợ hoặc vượt giới hạn giải nén.")
            manifest = json.loads(archive.read("manifest.json"))
            if manifest.get("schema") != "koc-ai-bundle-v1" or set(manifest["files"]) != set(names) - {"manifest.json"}:
                raise ArtifactError("Danh mục tệp model không khớp.")
            result = []
            for name, digest in manifest["files"].items():
                data = archive.read(name)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ArtifactError("SHA-256 của model không khớp.")
                artifact = json.loads(data)
                if name != artifact["metadata"]["task"] + ".json":
                    raise ArtifactError("Tác vụ không khớp tên tệp.")
                load_pipeline(artifact)
                result.append((artifact, digest))
            return result
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnicodeError, RuntimeError, NotImplementedError, RecursionError):
        raise ArtifactError("Không đọc được gói model Colab.") from None
