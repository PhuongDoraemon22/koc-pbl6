"""Local, offline inference; model activation remains an authenticated operation."""

import hashlib
import json
import os
import threading
from zipfile import BadZipFile
from functools import lru_cache
from pathlib import Path

import numpy as np

from .portable import ArtifactError, EMBEDDING_SCHEMA, SAFE_ID, json_bytes, load_pipeline
from .vietnamese import chunks, normalize_text


class ModelStore:
    def __init__(self, root, encoder=None):
        self.root = Path(root).resolve()
        self.lock = threading.RLock()
        self._cache = {}
        self.encoder = encoder

    def install(self, artifact, digest):
        model = load_pipeline(artifact)
        if artifact['schema']=='koc-ai-transformer-reference-v1':
            model.bind(self.root)
        run_id = artifact["metadata"]["run_id"]
        task = artifact["metadata"]["task"]
        directory = self.root / "deployed" / task
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / (run_id + ".json")
        with self.lock:
            if path.exists():
                old = json.loads(path.read_text(encoding="utf-8"))
                if old != artifact:
                    raise ArtifactError("Mã model đã có với nội dung khác.")
            else:
                # Hash is the original bundle payload; preserve it in a separate sidecar.
                temporary = path.with_suffix(".tmp")
                temporary.write_bytes(json_bytes(artifact))
                os.replace(temporary, path)
            self._cache[(task, run_id)] = (artifact, model)
        return {**artifact["metadata"], "artifact_sha256": digest}

    def get(self, task, run_id):
        if task not in ("content_category", "sentiment", "er_forecast", "viral_momentum") or not SAFE_ID.fullmatch(str(run_id)):
            raise ArtifactError("Mã model không hợp lệ.")
        with self.lock:
            key = (task, run_id)
            if key not in self._cache:
                path = self.root / "deployed" / task / (run_id + ".json")
                if not path.is_file():
                    raise ArtifactError("Chưa có tệp model trên máy chủ này. Hãy nhập lại gói Colab.")
                artifact = json.loads(path.read_text(encoding="utf-8"))
                model=load_pipeline(artifact)
                if artifact['schema']=='koc-ai-transformer-reference-v1':model.bind(self.root)
                self._cache[key] = (artifact, model)
            artifact, model = self._cache[key]
            if artifact['schema']=='koc-ai-transformer-reference-v1':model.ensure_ready()
            if artifact['schema'] == EMBEDDING_SCHEMA and artifact['metadata'].get('encoder_fingerprint'):
                if self.encoder is None or self.encoder.status().get('fingerprint') != artifact['metadata']['encoder_fingerprint']:
                    raise ArtifactError('Encoder trên máy chủ khác phiên bản đã dùng huấn luyện. Chuẩn bị đúng encoder trước khi kích hoạt.')
            return artifact, model

    def predict(self, task, run_id, texts):
        artifact, model = self.get(task, run_id)
        texts = list(texts)
        if not texts:
            return []
        if artifact["schema"] == EMBEDDING_SCHEMA:
            if self.encoder is None:
                raise ArtifactError("Model này cần encoder tiếng Việt trên máy chủ.")
            probabilities = model.predict_proba(self.encoder.embeddings(texts))
            classes = model.classes_
        elif artifact['schema']=='koc-ai-transformer-reference-v1':
            probabilities=model.predict_proba(texts)
            classes=model.classes_
        else:
            probabilities = model.predict_proba(texts)
            classes = model.named_steps["classifier"].classes_
        return [{"label": str(classes[int(row.argmax())]), "probability": float(row.max()),
                 "probabilities": {str(label): float(value) for label, value in zip(classes, row)},
                 "model_version": run_id, "calibrated": False} for row in probabilities]

    def forecast(self, run_id, features):
        artifact, model = self.get("er_forecast", run_id)
        value = float(model.predict([features])[0])
        return {"predicted_er_percent": value, "lower_er_percent": max(0, value - model.residual_radius),
                "upper_er_percent": min(1000, value + model.residual_radius), "horizon_days": 7,
                "model_version": run_id, "calibrated_interval": False, "method": "ridge_log_er_temporal"}


class SemanticEncoder:
    """E5 ONNX, explicitly provisioned by CLI; requests never trigger downloads."""

    model_name = "intfloat/multilingual-e5-small"

    def __init__(self, cache_dir, enabled=False):
        self.cache_dir = Path(cache_dir)
        self.enabled = enabled
        self._model = None
        self._lock = threading.RLock()
        self._passages = None

    def _public_passages(self):
        """Optional precomputed public captions. Access to candidate rows stays in the RPC."""
        with self._lock:
            if self._passages is None:
                self._passages = {}
                path = self.cache_dir / "discovery-passages.npz"
                if path.exists() and self.enabled:
                    try:
                        with np.load(path, allow_pickle=False) as data:
                            keys, vectors = data["keys"], data["vectors"]
                            if (str(data["fingerprint"]) == self.status().get("fingerprint")
                                    and vectors.shape == (len(keys), 384) and np.isfinite(vectors).all()):
                                self._passages = dict(zip(keys.tolist(), vectors))
                    except (OSError, ValueError, KeyError, EOFError, BadZipFile):
                        pass
            return self._passages

    def _load(self):
        if not self.enabled or not (self.cache_dir / "ready.json").is_file():
            raise ArtifactError("Chưa chuẩn bị model tìm kiếm ngữ nghĩa. Chạy lệnh prepare-encoder trên máy chủ.")
        if self._model is None:
            from fastembed import TextEmbedding
            from fastembed.common.model_description import ModelSource, PoolingType

            with self._lock:
                if self._model is None:
                    supported = {x["model"] for x in TextEmbedding.list_supported_models()}
                    if self.model_name not in supported:
                        TextEmbedding.add_custom_model(model=self.model_name, pooling=PoolingType.MEAN, normalization=True,
                            sources=ModelSource(hf=self.model_name), dim=384, model_file="onnx/model.onnx")
                    ready = json.loads((self.cache_dir / 'ready.json').read_text(encoding='utf-8'))
                    options = {}
                    if ready.get('model_path'):
                        path = (self.cache_dir / ready['model_path']).resolve()
                        if not path.is_relative_to(self.cache_dir.resolve()) or not path.is_dir():
                            raise ArtifactError('Đường dẫn cache encoder không hợp lệ.')
                        options['specific_model_path'] = str(path)
                    self._model = TextEmbedding(model_name=self.model_name, cache_dir=str(self.cache_dir),
                        local_files_only=True, threads=2, **options)
        return self._model

    @lru_cache(maxsize=2048)
    def _vector(self, text, prefix):
        model = self._load()
        pieces = chunks(text, limit=8) or [""]
        vectors = list(model.embed([prefix + piece for piece in pieces], batch_size=8))
        vector = np.mean(vectors, axis=0)
        return vector / max(float(np.linalg.norm(vector)), 1e-9)

    def similarities(self, query, documents):
        q = self._vector(query, "query: ")
        cached = self._public_passages()
        scores = []
        for doc in documents:
            vector = cached.get(hashlib.sha256(doc.encode("utf8")).hexdigest())
            if vector is None:
                vector = self._vector(doc, "passage: ")
            scores.append(float(np.clip(np.dot(q, vector), -1, 1)))
        return scores

    def embeddings(self, texts):
        # E5's documented query prefix for non-retrieval classification tasks.
        return np.asarray([self._vector(normalize_text(text), "query: ") for text in texts])

    def status(self):
        ready = self.enabled and (self.cache_dir / "ready.json").is_file()
        try:
            metadata = json.loads((self.cache_dir / 'ready.json').read_text(encoding='utf-8')) if ready else {}
        except (OSError, ValueError):
            ready, metadata = False, {}
        return {"model": self.model_name, "ready": ready, "method": "pretrained_embedding", "languages": ["vi"],
                "score_kind": "cosine_similarity", "calibrated": False, 'fingerprint': metadata.get('fingerprint')}
