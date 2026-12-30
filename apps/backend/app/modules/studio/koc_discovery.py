"""Candidate discovery is staging only, never a published KOC or training dataset."""

import re
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool, model_validator

from ...core.errors import AppError
from .koc_imports import _identifier, public_creator
from .operations import Payload


class DiscoveryRequest(Payload):
    request_id: UUID
    queries: list[Annotated[str, Field(min_length=2, max_length=100)]] = Field(
        min_length=1, max_length=5
    )
    category: str = Field(min_length=2, max_length=100)
    limit_per_query: int = Field(default=10, ge=1, le=20, strict=True)
    max_charge_usd: Decimal = Field(ge=Decimal("0.05"), le=5, decimal_places=2)
    acknowledge_cost: StrictBool

    @model_validator(mode="after")
    def valid(self):
        if not self.acknowledge_cost or len(
            {q.casefold() for q in self.queries}
        ) != len(self.queries):
            raise ValueError(
                "Cần từ khóa không trùng và xác nhận chi phí/quyền thu thập."
            )
        return self

    def payload(self):
        return {
            **self.model_dump(exclude={"request_id"}, mode="json"),
            "max_charge_usd": float(self.max_charge_usd),
        }


class CandidateReview(Payload):
    request_id: UUID
    expected_updated_at: AwareDatetime
    ids: list[UUID] = Field(min_length=1, max_length=100)
    status: Literal["candidate", "selected", "dismissed"]

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("Danh sách ứng viên bị trùng.")
        return self


class CandidateLaunch(Payload):
    request_id: UUID
    expected_updated_at: AwareDatetime
    ids: list[UUID] = Field(min_length=1, max_length=2)
    max_posts: int = Field(default=200, ge=20, le=500, strict=True)
    total_max_charge_usd: Decimal = Field(ge=Decimal("0.05"), le=5, decimal_places=2)
    acknowledge_cost: StrictBool

    @model_validator(mode="after")
    def valid(self):
        if (
            not self.acknowledge_cost
            or len(set(self.ids)) != len(self.ids)
            or self.total_max_charge_usd < len(self.ids) * Decimal("0.05")
        ):
            raise ValueError(
                "Cần ứng viên không trùng và xác nhận tổng giới hạn chi phí đủ cho số tài khoản."
            )
        return self


def normalize_candidates(rows, queries, observed, limit):
    if not isinstance(rows, list) or len(rows) > limit:
        raise AppError("Kết quả tìm kiếm vượt giới hạn hoặc sai định dạng.", 422)
    candidates, warnings, blocked = {}, [], set()
    for index, row in enumerate(rows, 1):
        notes = []
        try:
            profile = public_creator(row, notes)
            kid = profile["platform_user_id"]
            post = _identifier(row.get("id"))
            url = urlsplit(str(row.get("webVideoUrl", "")))
            if (
                url.scheme != "https"
                or url.hostname not in ("tiktok.com", "www.tiktok.com")
                or url.username
                or url.password
                or url.port not in (None, 443)
                or not re.fullmatch(
                    r"/@[A-Za-z0-9._]+/(video|photo)/" + post + r"/?", url.path
                )
            ):
                raise ValueError(
                    "Thiếu link video TikTok khớp ID để đối chiếu nguồn tìm kiếm."
                )
            source = {
                "url": "https://www.tiktok.com" + url.path.rstrip("/"),
                "query": row.get("searchQuery")
                if row.get("searchQuery") in queries
                else None,
            }
            if kid in blocked:
                continue
            previous = candidates.get(kid)
            if previous:
                if any(
                    previous[k] is not None and v is not None and previous[k] != v
                    for k, v in profile.items()
                ):
                    del candidates[kid]
                    blocked.add(kid)
                    raise ValueError(
                        "Cùng ID nhưng hồ sơ mâu thuẫn; loại ứng viên này để kiểm tra lại."
                    )
                for key, value in profile.items():
                    if previous[key] is None:
                        previous[key] = value
                if source not in previous["sources"] and len(previous["sources"]) < 5:
                    previous["sources"].append(source)
            else:
                candidates[kid] = {**profile, "sources": [source]}
            warnings.extend({"row": index, "message": note} for note in notes)
        except (ValueError, TypeError, OverflowError):
            warnings.append(
                {
                    "row": index,
                    "message": "Bỏ dòng thiếu/sai dữ liệu công khai hoặc có thông tin mâu thuẫn.",
                }
            )
    handles = {}
    for kid, profile in candidates.items():
        handles.setdefault(profile["handle"].casefold(), []).append(kid)
    for ids in handles.values():
        if len(ids) > 1:
            for kid in ids:
                del candidates[kid]
            warnings.append(
                {
                    "row": 0,
                    "message": "Username trùng nhiều ID; đã loại để tránh chọn nhầm người.",
                }
            )
    return {
        "candidates": sorted(candidates.values(), key=lambda p: p["platform_user_id"]),
        "warnings": warnings[:200],
        "observed_at": observed.isoformat(),
        "rows_count": len(rows),
    }
