"""Reviewed deep collection. Public observations are not AI scores or training approval."""

import copy
import json
from datetime import datetime, timedelta
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool, field_validator, model_validator

from ...core.errors import AppError
from ..metrics import post_metrics
from .koc_imports import (
    ImportOptions,
    KocImportService,
    _count,
    _identifier,
    _published,
    _text,
    normalize_apify,
)
from .koc_scans import ScanRequest
from .operations import Payload


class CollectionRequest(Payload):
    request_id: UUID
    username: str = Field(min_length=1, max_length=250)
    category: str = Field(min_length=2, max_length=100)
    acknowledge_cost: StrictBool
    max_history_posts: int = Field(default=50, ge=20, le=500, strict=True)
    comment_posts: int = Field(default=3, ge=1, le=10, strict=True)
    comments_per_post: int = Field(default=10, ge=1, le=50, strict=True)
    history_max_charge_usd: Decimal = Field(ge=Decimal("0.50"), le=5, decimal_places=2)
    comments_max_charge_usd: Decimal = Field(ge=Decimal("0.50"), le=5, decimal_places=2)
    expected_platform_user_id: str | None = Field(
        default=None, pattern=r"^[0-9]{5,40}$"
    )

    @field_validator("username")
    @classmethod
    def account(cls, value):
        return ScanRequest.account(value)

    @model_validator(mode="after")
    def budget(self):
        if (
            not self.acknowledge_cost
            or self.history_max_charge_usd + self.comments_max_charge_usd > 5
        ):
            raise ValueError("Tổng giới hạn chi phí tối đa là 5 USD.")
        return self

    def payload(self):
        result = self.model_dump(mode="json", exclude={"request_id"})
        for field in ("history_max_charge_usd", "comments_max_charge_usd"):
            result[field] = float(getattr(self, field))
        return result


class CollectionDecision(Payload):
    request_id: UUID
    expected_updated_at: AwareDatetime
    action: str = Field(pattern="^(commit|cancel)$")
    acknowledge_display_rights: StrictBool = False


def history_evidence(rows, observed, job):
    options = ImportOptions(
        observed_at=observed,
        category=job["input"]["category"],
        request_id=job["id"],
    )
    result = normalize_apify(
        json.dumps(rows).encode(), "collection-history.json", options, window_days=365
    )
    if not result["can_prepare"]:
        raise AppError(
            "Nguồn lịch sử chưa hợp lệ: "
            + "; ".join(x["message"] for x in result["errors"][:3]),
            422,
        )
    payload = result["payload"]
    profiles = payload["profiles"]
    expected = job["input"].get("expected_platform_user_id")
    if (
        len(profiles) != 1
        or profiles[0]["handle"].lower() != job["input"]["username"]
        or (expected is not None and profiles[0]["platform_user_id"] != expected)
    ):
        raise AppError("Lịch sử không khớp tài khoản đã chọn; chưa nhập dữ liệu.", 422)
    history = sorted(
        payload["posts"], key=lambda x: (x["published_at"], x["post_key"]), reverse=True
    )
    recent = [
        p
        for p in history
        if datetime.fromisoformat(p["published_at"]) >= observed - timedelta(days=90)
    ]
    recent_payload = copy.deepcopy(payload)
    recent_payload["posts"] = recent
    return {
        "profile": profiles[0],
        "history": history,
        "recent_payload": recent_payload,
        "history_observed_at": observed.isoformat(),
        "history_input_rows": len(rows),
        "comment_urls": [
            p["source_url"] for p in recent[: job["input"]["comment_posts"]]
        ],
        "comments": [],
        "warnings": payload["warnings"],
    }


def comment_evidence(rows, observed, evidence, data):
    limit = len(evidence["comment_urls"]) * data["comments_per_post"]
    if not isinstance(rows, list) or len(rows) > limit:
        raise AppError("Mẫu bình luận vượt giới hạn đã xác nhận.", 422)
    expected = {urlsplit(u).path.rstrip("/"): u for u in evidence["comment_urls"]}
    post_dates = {
        p["post_key"]: datetime.fromisoformat(p["published_at"])
        for p in evidence["recent_payload"]["posts"]
    }
    comments, warnings, per_post = {}, [], {}
    for index, row in enumerate(rows, 1):
        try:
            if (
                not isinstance(row, dict)
                or row.get("error")
                or row.get("is_demo") is True
            ):
                raise ValueError
            url = urlsplit(_text(row.get("videoWebUrl"), 500, required=True))
            path = url.path.rstrip("/")
            if (
                url.scheme != "https"
                or url.hostname not in ("tiktok.com", "www.tiktok.com")
                or url.username
                or url.password
                or url.port not in (None, 443)
                or path not in expected
            ):
                raise ValueError
            key = _identifier(row.get("cid"))
            published = _published(row)
            if published > observed:
                raise ValueError
            post = path.rsplit("/", 1)[-1]
            if published < post_dates[post]:
                raise ValueError
            comment = {
                "comment_key": key,
                "post_key": post,
                "text": _text(row.get("text"), 4000, required=True),
                "published_at": published.isoformat(),
                "observed_at": observed.isoformat(),
                "likes": _count(row.get("diggCount"), "likes", []),
                "source_url": expected[path],
            }
            if key in comments:
                if comments[key] != comment:
                    raise AppError(
                        "Cùng ID bình luận có dữ liệu mâu thuẫn; cần kiểm tra nguồn.",
                        422,
                    )
                continue
            per_post[post] = per_post.get(post, 0) + 1
            if per_post[post] > data["comments_per_post"]:
                raise AppError("Nguồn trả bình luận vượt giới hạn mỗi bài.", 422)
            comments[key] = comment
        except (ValueError, TypeError, OverflowError, OSError):
            warnings.append(
                {
                    "row": index,
                    "message": "Bỏ bình luận thiếu/sai ID, nội dung, ngày đăng hoặc bài nguồn.",
                }
            )
    return {
        "comments": list(comments.values()),
        "comment_warnings": warnings,
        "comments_observed_at": observed.isoformat(),
    }


def readiness(evidence, data):
    stamp = evidence["history_observed_at"]
    recent = evidence["recent_payload"]["posts"]
    sample = post_metrics(
        [{**p, "observed_at": stamp, "source": "Apify / Clockworks"} for p in recent],
        evidence["profile"]["follower_count"],
        as_of=datetime.fromisoformat(stamp),
    )
    counts = {
        "history_posts": len(evidence["history"]),
        "recent_posts": len(recent),
        "comments": len(evidence["comments"]),
        "comment_posts": len({x["post_key"] for x in evidence["comments"]}),
    }
    return {
        "schema_version": 1,
        "as_of": stamp,
        "counts": counts,
        "sample": sample,
        "history_at_limit": evidence["history_input_rows"] >= data["max_history_posts"],
        "coverage_verified": False,
        "exclude_from_ai_training": True,
        "can_commit": bool(recent),
        "metrics": [
            {
                "key": "er",
                "title": "ER trung vị",
                "state": "ready" if sample["er_percent"] is not None else "missing",
                "reason": "Tính từ các bài đủ lượt xem, thích, bình luận, chia sẻ và lưu; không điền số còn thiếu.",
            },
            {
                "key": "af_raw",
                "title": "AF thô",
                "state": "ready" if sample["af_raw"] is not None else "missing",
                "reason": "Tính từ nguồn đủ tương tác và followers; không hồi dựng lịch sử followers.",
            },
            {
                "key": "af",
                "title": "AF chuẩn hóa",
                "state": "pending",
                "reason": "Cần nhóm KOC cùng ngành, bậc followers và nền tảng sau khi duyệt nhập.",
            },
            {
                "key": "pp",
                "title": "PP",
                "state": "pending",
                "reason": "Đã lưu mẫu lịch sử; còn cần xác minh độ bao phủ, brief và mô hình tương đồng/phân loại/cảm xúc.",
            },
            {
                "key": "ces",
                "title": "CES",
                "state": "pending",
                "reason": "Cần mô hình cảm xúc bình luận, trùng lặp nội dung, nhóm đối chiếu và độ bao phủ hoạt động.",
            },
            {
                "key": "pf",
                "title": "PF",
                "state": "pending",
                "reason": "Cần brief và mô hình dự đoán đã được huấn luyện, đánh giá.",
            },
            {
                "key": "fit",
                "title": "Fit",
                "state": "pending",
                "reason": "Chỉ tính khi đủ AF, PP, CES, PF và mục tiêu chiến dịch.",
            },
        ],
    }


class KocCollectionService(KocImportService):
    def __init__(self, gateway, provider):
        super().__init__(gateway)
        self.provider = provider

    def list(self, identity):
        items = self.call(identity, "koc_collection_list", {})
        return {
            "enabled": self.provider.enabled
            and self.provider.settings.apify_max_charge_usd >= 1,
            "max_charge_usd": float(self.provider.settings.apify_max_charge_usd),
            "items": items,
        }

    def create(self, identity, data):
        self.authorize(identity)
        self.provider.require_enabled()
        if (
            data.history_max_charge_usd + data.comments_max_charge_usd
            > self.provider.settings.apify_max_charge_usd
        ):
            raise AppError(
                "Tổng giới hạn hai lượt vượt APIFY_MAX_CHARGE_USD của backend.", 422
            )
        return self.call(
            identity,
            "koc_collection_create",
            {"p_request": str(data.request_id), "p_data": data.payload()},
        )

    def detail(self, identity, job_id):
        return self.call(identity, "koc_collection_list", {"p_job": str(job_id)})

    def decide(self, identity, job_id, data):
        return self.call(
            identity,
            "koc_collection_decide",
            {
                "p_job": str(job_id),
                "p_request": str(data.request_id),
                "p_version": data.expected_updated_at.isoformat(),
                "p_action": data.action,
                "p_acknowledge": data.acknowledge_display_rights,
            },
        )
