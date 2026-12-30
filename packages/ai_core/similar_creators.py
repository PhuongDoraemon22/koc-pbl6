"""Content neighbours. A category projection is optional and tied to its approved snapshot."""

import json
from pathlib import Path

import numpy as np

VERSION = "vi-creator-topics-v1"
MAX_POSTS = 3


def unit(matrix):
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9)


def project(vectors, head):
    return unit(unit(vectors - head["center"]) @ head["weights"])


def creator_scores(query, candidates, head=None):
    """One vector per creator, mean of normalized E5 embeddings of recent captions."""
    vectors = unit(np.vstack((query, candidates)))
    semantic = vectors[1:] @ vectors[0]
    if head is None:
        return semantic
    topics = project(vectors, head)
    return 0.7 * semantic + 0.3 * (topics[1:] @ topics[0])


def load_projection(root, encoder, active_category):
    """Fall back to E5 if the source was revoked, the model changed or validation failed."""
    if not active_category or not active_category.get("sources_ready"):
        return None
    path = Path(root) / "discovery" / (VERSION + ".json")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        datasets = active_category["manifest"]["datasets"]
        if (raw["version"] != VERSION or not raw["fingerprint"]
                or raw["fingerprint"] != encoder.status().get("fingerprint")
                or raw["dataset"] not in datasets or raw["dataset"]["kind"] != "approved_snapshot"):
            return None
        validation = raw["validation"]
        if not (validation["hybrid"]["precision_at_3"] > validation["e5"]["precision_at_3"]
                and validation["hybrid"]["hit_at_1"] >= validation["e5"]["hit_at_1"]):
            return None
        center = np.asarray(raw["center"], dtype=np.float32)
        weights = np.asarray(raw["weights"], dtype=np.float32)
        if (center.shape != (384,) or weights.shape != (384, 19)
                or not np.isfinite(center).all() or not np.isfinite(weights).all()):
            return None
        return {"center": center, "weights": weights}
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return None
