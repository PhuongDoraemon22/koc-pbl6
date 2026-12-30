"""Sourced measurement DTOs and deterministic report metrics, independent of AI."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from ..metrics import business_metrics, ratio
from .operations import Money, Payload

COUNT_MAX = 2147483647


class Measurement(Payload):
    views: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    engagements: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    likes: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    comments: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    shares: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    saves: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    clicks: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    orders: int | None = Field(default=None, ge=0, le=COUNT_MAX)
    revenue_million: Money | None = None
    cost_million: Money | None = None
    attribution_method: Literal["utm", "coupon", "affiliate", "unknown"] | None = None
    source: str = Field(min_length=3, max_length=2000)
    measured_from: date
    measured_to: date

    @model_validator(mode="after")
    def valid_observation(self):
        if (
            not self.measured_from
            <= self.measured_to
            <= datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
        ):
            raise ValueError("Kỳ đo không hợp lệ hoặc ở tương lai.")
        components = [self.likes, self.comments, self.shares, self.saves]
        if all(v is not None for v in components):
            total = sum(components)
            if total > COUNT_MAX or self.engagements not in (None, total):
                raise ValueError(
                    "Tổng tương tác không khớp lượt thích, bình luận, chia sẻ và lưu."
                )
            self.engagements = total
        if all(
            v is None
            for v in [
                self.views,
                self.engagements,
                *components,
                self.clicks,
                self.orders,
                self.revenue_million,
                self.cost_million,
            ]
        ):
            raise ValueError("Cần ít nhất một số liệu đã đo; để trống số chưa biết.")
        return self


class PerformanceMeasurement(Measurement):
    campaign_koc_id: UUID
    note: str = Field(default="", max_length=3000)


class ResultsImport(Payload):
    kind: Literal["actuals", "performance"]
    rows: list[dict] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_rows(self):
        model = Measurement if self.kind == "actuals" else PerformanceMeasurement
        self.rows = [
            model.model_validate(row).model_dump(mode="json") for row in self.rows
        ]
        keys = [
            (r.get("campaign_koc_id"), r["measured_from"], r["measured_to"])
            for r in self.rows
        ]
        if len(keys) != len(set(keys)):
            raise ValueError(
                "Tệp chứa nhiều bản đo cùng KOC/kỳ đo. Hãy giữ một dòng cho mỗi kỳ."
            )
        return self


def observation_metrics(row):
    def money(key):
        value = row.get(key)
        return float(value) * 1000000 if value is not None else None

    values = business_metrics(
        views=row.get("views"),
        likes=row.get("likes"),
        comments=row.get("comments"),
        shares=row.get("shares"),
        saves=row.get("saves"),
        clicks=row.get("clicks"),
        orders=row.get("orders"),
        cost=money("cost_million"),
        attributed_revenue=money("revenue_million")
        if row.get("attribution_method") in ("utm", "coupon", "affiliate")
        else None,
    )
    if values["engagements"] is None and row.get("engagements") is not None:
        values["engagements"] = row["engagements"]
        values["er"] = ratio(row["engagements"], row.get("views"))
        values["cpe"] = ratio(money("cost_million"), row["engagements"])
    return {
        **values,
        "revenue_attributed": row.get("attribution_method")
        in ("utm", "coupon", "affiliate"),
    }


def decorate_measurements(workspace):
    for key in ("actuals", "performance"):
        workspace[key] = [
            {**row, "metrics": observation_metrics(row)}
            for row in workspace.get(key, [])
        ]
    return workspace
