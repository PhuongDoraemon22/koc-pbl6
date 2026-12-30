"""Synthetic captions for an isolated pipeline check, never a business seed."""

import hashlib
from uuid import NAMESPACE_URL, uuid5

from .datasets import from_export


def synthetic_dataset():
    items = []
    for split in ("train", "validation", "test"):
        for label, text in (
            ("Làm đẹp", "Chăm sóc da với kem dưỡng và mỹ phẩm dịu nhẹ"),
            ("Ẩm thực", "Nấu món ngon với rau củ và gia vị trong căn bếp"),
        ):
            for creator in range(2):
                koc = str(
                    uuid5(NAMESPACE_URL, f"synthetic-koc:{split}:{label}:{creator}")
                )
                for index in range(3):
                    identifier = str(
                        uuid5(NAMESPACE_URL, f"synthetic-post:{koc}:{index}")
                    )
                    items.append(
                        {
                            "id": identifier,
                            "koc_id": koc,
                            "split": split,
                            "label": label,
                            "text": f"{text}. Ví dụ tổng hợp {split} {creator} {index}.",
                            "source": {
                                "table": "koc_posts",
                                "id": identifier,
                                "synthetic": True,
                                "raw_excluded_from_training": True,
                            },
                        }
                    )
    return from_export(
        {
            "name": "Kiểm thử tổng hợp pipeline",
            "version": "v1",
            "task": "content_category",
            "snapshot_digest": hashlib.sha256(b"synthetic-ai-pipeline-v1").hexdigest(),
            "items": items,
        }
    )
