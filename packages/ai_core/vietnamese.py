"""Shared training/inference normalization for Vietnamese social text."""

import re
import unicodedata

PREPROCESSING_VERSION = "vi-social-nfc-v1"


def normalize_text(value):
    text = unicodedata.normalize("NFC", str(value or ""))
    text = re.sub(r"https?://\S+", " URL ", text)
    text = re.sub(r"(?<!\w)@[\w.]+", " USER ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def fold(value):
    text = normalize_text(value).replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def redact_contact(value):
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b", "[email]", str(value or ""))
    text = re.sub(r"(?<!\w)(?:\+84|0)[\d .-]{8,13}\d(?!\w)", "[điện thoại]", text)
    return re.sub(r"(?<!\w)@[\w.]+", "[tài khoản]", text)


def chunks(value, *, size=650, limit=12):
    words = str(value or "").split()
    result, current, length = [], [], 0
    for word in words:
        if current and length + len(word) + 1 > size:
            result.append(" ".join(current))
            current, length = [], 0
            if len(result) >= limit:
                return result
        current.append(word)
        length += len(word) + 1
    if current and len(result) < limit:
        result.append(" ".join(current))
    return result
