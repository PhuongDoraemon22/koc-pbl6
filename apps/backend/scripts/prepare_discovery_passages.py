"""Build the optional Vietnamese discovery index from already imported public TikTok observations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from packages.ai_core.public_sources import PUBLIC_URL
from packages.ai_core.runtime import SemanticEncoder


def build(raw_dir, encoder):
    fingerprint = encoder.status()["fingerprint"]
    if not fingerprint:
        raise ValueError("Cần bộ mã hóa đã sẵn sàng.")
    texts = {}
    for file in raw_dir.glob("*.json"):
        record = json.loads(file.read_text(encoding="utf8"))
        row = record.get("row") or {}
        url = row.get("webVideoUrl") or ""
        match = PUBLIC_URL.fullmatch(url)
        if (not record.get("is_public_html") or not match or record.get("source_url") != url
                or match.group(3) != row.get("id") or match.group(1) != (row.get("authorMeta") or {}).get("name")):
            continue
        caption = row.get("text")
        if isinstance(caption, str) and caption.strip():
            texts[hashlib.sha256(caption.encode("utf8")).hexdigest()] = caption
    return save_passages(texts, encoder, fingerprint)


def save_passages(texts, encoder, fingerprint):
    if not texts:
        raise ValueError("Chưa có caption công khai có nguồn.")
    dest = encoder.cache_dir / "discovery-passages.npz"
    existing = encoder._public_passages()
    vectors = [existing[key] if key in existing else encoder._vector(text, "passage: ")
               for key, text in texts.items()]
    with NamedTemporaryFile(dir=dest.parent, delete=False, suffix=".npz") as stream:
        path = Path(stream.name)
    try:
        np.savez_compressed(path, keys=list(texts), vectors=np.stack(vectors), fingerprint=fingerprint)
        os.replace(path, dest)
    finally:
        path.unlink(missing_ok=True)
    return len(vectors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw/tiktok-public-videos"))
    parser.add_argument("--encoder-dir", type=Path, default=Path("data/models/embedding"))
    args = parser.parse_args()
    print(build(args.raw_dir, SemanticEncoder(args.encoder_dir, enabled=True)))
