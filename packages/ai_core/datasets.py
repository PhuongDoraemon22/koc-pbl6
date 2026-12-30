"""Read the Admin JSONL contract without changing its approved split or labels."""

import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

SPLITS = ("train", "validation", "test")
MAX_BYTES = 32 * 1024 * 1024
SAMPLE_FIELDS = {"id", "text", "label", "split", "koc_id", "source"}


class DatasetError(ValueError):
    """A dataset is malformed, mismatched, or no longer approved."""


def normalize_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def preprocess_caption(text: str) -> str:
    """Persisted with TF-IDF so inference uses the same normalization as training."""
    return normalize_text(text).lower()


def _uuid(value, field):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise DatasetError(f"{field} phải là UUID hợp lệ.") from None


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DatasetError(f"JSON chứa trường trùng: {key}.")
        result[key] = value
    return result


def _nonfinite(value):
    raise DatasetError(f"JSON không chấp nhận giá trị {value}.")


@dataclass(frozen=True)
class Sample:
    id: str
    text: str
    label: str
    split: str
    koc_id: str
    source: dict

    def export_record(self):
        return {key: getattr(self, key) for key in sorted(SAMPLE_FIELDS)}


@dataclass(frozen=True)
class Dataset:
    manifest: dict
    samples: tuple[Sample, ...]
    file_sha256: str

    @property
    def labels(self):
        return sorted({sample.label for sample in self.samples})

    def subset(self, split):
        return tuple(sample for sample in self.samples if sample.split == split)

    @property
    def content_sha256(self):
        # A reproducible comparison to a fresh server export; row order is immaterial.
        value = {
            "manifest": {
                key: self.manifest[key]
                for key in ("name", "version", "task", "snapshot_digest")
            },
            "samples": [
                sample.export_record()
                for sample in sorted(self.samples, key=lambda row: row.id)
            ],
        }
        return hashlib.sha256(
            json.dumps(
                value, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode("utf-8")
        ).hexdigest()

    def summary(self):
        counts = {
            split: {
                "samples": len(self.subset(split)),
                "kocs": len({row.koc_id for row in self.subset(split)}),
                "labels": dict(
                    sorted(Counter(row.label for row in self.subset(split)).items())
                ),
            }
            for split in SPLITS
        }
        warnings = []
        train_labels = set(counts["train"]["labels"])
        for split in SPLITS:
            missing = sorted(set(self.labels) - set(counts[split]["labels"]))
            if missing:
                warnings.append(f"Tập {split} thiếu ngành: {', '.join(missing)}.")
            if counts[split]["kocs"] < 5:
                warnings.append(
                    f"Tập {split} chỉ có {counts[split]['kocs']} KOC; kết quả có thể dao động lớn."
                )
        unseen = sorted(set(self.labels) - train_labels)
        if unseen:
            warnings.append(
                f"Model không thể học các ngành vắng trong train: {', '.join(unseen)}."
            )
        warnings.append(
            "Đây là đánh giá thử nghiệm; cần xem số KOC và số mẫu mỗi ngành trước khi sử dụng."
        )
        return {"splits": counts, "labels": self.labels, "warnings": warnings}


def parse_jsonl(content: bytes) -> Dataset:
    if len(content) > MAX_BYTES:
        raise DatasetError("Dataset vượt giới hạn 32 MB.")
    try:
        # JSONL records end at LF; U+2028/U+0085 can legitimately occur inside text.
        lines = content.decode("utf-8-sig").split("\n")
        records = [
            json.loads(line, object_pairs_hook=_object, parse_constant=_nonfinite)
            for line in lines
            if line.strip()
        ]
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise DatasetError("Dataset phải là JSONL UTF-8 hợp lệ.") from None
    if (
        not records
        or not isinstance(records[0], dict)
        or records[0].get("record_type") != "manifest"
    ):
        raise DatasetError("Dòng đầu phải là manifest của bản xuất đã duyệt.")
    manifest = records[0]
    if manifest.get("task") != "content_category":
        raise DatasetError("Pipeline chỉ nhận task content_category.")
    if (
        not isinstance(manifest.get("name"), str)
        or not 2 <= len(manifest["name"].strip()) <= 100
    ):
        raise DatasetError("Manifest thiếu tên dataset hợp lệ.")
    if not isinstance(manifest.get("version"), str) or not re.fullmatch(
        r"v[1-9][0-9]{0,5}", manifest["version"]
    ):
        raise DatasetError("Phiên bản dataset phải có dạng v1, v2…")
    if not isinstance(manifest.get("snapshot_digest"), str) or not re.fullmatch(
        r"[0-9a-f]{64}", manifest["snapshot_digest"]
    ):
        raise DatasetError("Manifest thiếu snapshot_digest SHA-256 hợp lệ.")
    if "dataset_id" in manifest:
        _uuid(manifest["dataset_id"], "dataset_id")
    if "status" in manifest and manifest["status"] != "ready":
        raise DatasetError("Dataset chưa duyệt hoặc đã thu hồi.")
    if not 1 <= len(records) - 1 <= 10000:
        raise DatasetError("Dataset cần 1–10.000 mẫu.")

    samples, ids, texts, koc_splits = [], set(), set(), {}
    for index, row in enumerate(records[1:], 2):
        if (
            not isinstance(row, dict)
            or row.get("record_type") != "sample"
            or set(row) != SAMPLE_FIELDS | {"record_type"}
        ):
            raise DatasetError(f"Dòng {index} không đúng định dạng sample đã xuất.")
        sample_id, koc_id = _uuid(row["id"], "id"), _uuid(row["koc_id"], "koc_id")
        if sample_id in ids:
            raise DatasetError(f"Trùng ID mẫu tại dòng {index}.")
        ids.add(sample_id)
        if (
            not isinstance(row["text"], str)
            or not 10 <= len(row["text"]) <= 10000
            or not normalize_text(row["text"])
        ):
            raise DatasetError(f"Caption dòng {index} cần 10–10.000 ký tự.")
        text_key = normalize_text(row["text"]).lower()
        if text_key in texts:
            raise DatasetError(f"Caption trùng sau chuẩn hóa tại dòng {index}.")
        texts.add(text_key)
        if (
            not isinstance(row["label"], str)
            or not 2 <= len(row["label"]) <= 100
            or row["label"] != row["label"].strip()
        ):
            raise DatasetError(f"Nhãn dòng {index} không hợp lệ.")
        split = row["split"]
        if not isinstance(split, str) or split not in SPLITS:
            raise DatasetError(f"Tập dữ liệu dòng {index} không hợp lệ.")
        if koc_id in koc_splits and koc_splits[koc_id] != split:
            raise DatasetError(
                "Một KOC xuất hiện ở nhiều tập; cần xuất lại dataset đúng cách chia."
            )
        koc_splits[koc_id] = split
        source = row["source"]
        if not isinstance(source, dict) or source.get("table") not in (
            "koc_posts",
            "koc_content_history",
        ):
            raise DatasetError(f"Nguồn mẫu dòng {index} không hợp lệ.")
        if source.get("is_demo") or source.get("excluded"):
            raise DatasetError("Dataset chứa mẫu demo hoặc mẫu đã loại.")
        # raw_excluded_from_training remains true: only the reviewed snapshot is usable.
        samples.append(
            Sample(sample_id, row["text"], row["label"], split, koc_id, source)
        )
    dataset = Dataset(manifest, tuple(samples), hashlib.sha256(content).hexdigest())
    if any(not dataset.subset(split) for split in SPLITS):
        raise DatasetError("Cần đủ ba tập train/validation/test không trống.")
    if len({sample.label for sample in dataset.subset("train")}) < 2:
        raise DatasetError("Tập train cần ít nhất hai ngành.")
    if len(dataset.labels) > 30 or len(koc_splits) > 500:
        raise DatasetError("Dataset vượt phạm vi 30 ngành hoặc 500 KOC.")
    return dataset


def load_dataset(path: Path) -> Dataset:
    try:
        with Path(path).open("rb") as stream:
            return parse_jsonl(stream.read(MAX_BYTES + 1))
    except OSError:
        raise DatasetError(
            "Không đọc được tệp dataset. Kiểm tra đường dẫn và quyền truy cập."
        ) from None


def from_export(value: dict) -> Dataset:
    if not isinstance(value, dict) or not isinstance(value.get("items"), list):
        raise DatasetError("Server không trả về bản xuất dataset hợp lệ.")
    records = [
        {
            **{key: val for key, val in value.items() if key != "items"},
            "record_type": "manifest",
        }
    ]
    for row in value["items"]:
        if not isinstance(row, dict):
            raise DatasetError("Server trả về mẫu không hợp lệ.")
        records.append({**row, "record_type": "sample"})
    try:
        return parse_jsonl(
            (
                "\n".join(
                    json.dumps(row, ensure_ascii=False, allow_nan=False)
                    for row in records
                )
                + "\n"
            ).encode("utf-8")
        )
    except (ValueError, TypeError) as error:
        if isinstance(error, DatasetError):
            raise
        raise DatasetError("Server trả về JSON không hợp lệ.") from None
