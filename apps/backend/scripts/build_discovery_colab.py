"""Package approved E5 features for the Colab experiment without raw captions or creator identifiers."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from dotenv import dotenv_values

from packages.ai_core.datasets import load_dataset
from packages.ai_core.remote import ApprovedDatasetClient
from packages.ai_core.runtime import SemanticEncoder
from packages.ai_core.train_similar_creators import groups

ROOT = Path(__file__).resolve().parents[3]


def build(dataset, encoder, client, output):
    dataset_id = dataset.manifest["dataset_id"]
    proof = client.verify(dataset, dataset_id)
    classes = sorted({sample.label for sample in dataset.subset("train")})
    if len(classes) != 19:
        raise ValueError("Cần snapshot 19 ngành.")
    arrays = {"dataset_digest": proof["snapshot_digest"], "fingerprint": encoder.status()["fingerprint"],
              "classes": np.asarray(classes)}
    for split, key in (("train", "gallery"), ("validation", "validation"), ("test", "test")):
        samples = dataset.subset(split)
        vectors = encoder.embeddings([s.text for s in samples])
        if split == "train":
            arrays["x_train"] = vectors
            arrays["y_train"] = np.array([classes.index(s.label) for s in samples])
        matrix, labels = groups(samples, vectors)
        arrays[key] = matrix
        arrays[key + "_labels"] = np.array([[label in group for label in classes] for group in labels])
    client.verify(dataset, dataset_id)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "discovery-features.npz"
    np.savez_compressed(path, **arrays)
    payload = path.read_bytes()
    notebook = json.loads((ROOT / "docs/notebooks/koc_discovery_gpu.ipynb").read_text(encoding="utf8"))
    # A single Colab upload avoids requiring a second browser file chooser.
    notebook["cells"].insert(1, {
        "cell_type": "code", "id": "approved-features", "metadata": {"cellView": "form"},
        "execution_count": None, "outputs": [], "source": [
            "#@title Đặc trưng từ snapshot đã duyệt\n", "import base64, hashlib\n",
            "feature_payload = base64.b64decode(" + repr(base64.b64encode(payload).decode()) + ")\n",
            "assert hashlib.sha256(feature_payload).hexdigest() == " + repr(hashlib.sha256(payload).hexdigest())]})
    path = output / "koc_discovery_gpu.ipynb"
    path.write_text(json.dumps(notebook, ensure_ascii=False), encoding="utf8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "test-results/discovery-colab")
    args = parser.parse_args()
    config = {**dotenv_values(ROOT / ".env"), **os.environ}
    with ApprovedDatasetClient(config["SUPABASE_URL"], config.get("SUPABASE_PUBLISHABLE_KEY") or config["SUPABASE_ANON_KEY"]) as client:
        client.authenticate(access_token=config.get("AI_TRAINING_ACCESS_TOKEN"),
                            email=config.get("AI_TRAINING_EMAIL"), password=config.get("AI_TRAINING_PASSWORD"))
        encoder = SemanticEncoder(ROOT / config.get("AI_ENCODER_DIR", "data/models/embedding"), enabled=True)
        print(build(load_dataset(args.dataset), encoder, client, args.output))
