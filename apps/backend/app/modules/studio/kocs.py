"""Manual KOC tools, independent of AI scoring and training."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field, StrictBool, model_validator

from ...core.errors import AppError
from ..metrics import koc_metric_workspace
from .operations import OperationsService, Payload
from .schemas import KocQuery


class DirectoryQuery(KocQuery):
    page_size: Literal[12, 100] = 12
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )
    platforms: list[Literal["TikTok", "Instagram", "YouTube", "Facebook"]] = Field(
        default_factory=list, max_length=4
    )
    categories: list[str] = Field(default_factory=list, max_length=20)
    tiers: list[Literal["large", "medium", "micro"]] = Field(
        default_factory=list, max_length=3
    )
    tone: str = Field(default="", max_length=100)
    cooperated: StrictBool = False
    no_open_risks: StrictBool = False
    audience_gender: Literal["", "female", "male"] = ""
    audience_age: Literal["", "13-17", "18-24", "25-34", "35+"] = ""
    mode: Literal["discover", "followed", "hidden"] = "discover"
    sort: Literal["followers", "engagement", "fee", "name"] = "followers"

    @model_validator(mode="after")
    def categories_valid(self):
        if any(not x.strip() or len(x) > 100 for x in self.categories):
            raise ValueError("Ngành hàng không hợp lệ.")
        return self


class Bulk(Payload):
    ids: list[UUID] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_ids(self):
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("Không chọn trùng KOC.")
        return self


class Preferences(Bulk):
    operation: Literal["watch", "unwatch", "hide", "restore"]


class ShortlistBulk(Bulk):
    group_type: Literal["main", "backup", "risky"]
    notes: str = Field(default="", max_length=3000)

    @model_validator(mode="after")
    def risky_reason(self):
        if self.group_type == "risky" and len(self.notes) < 3:
            raise ValueError("Cần lý do giữ KOC trong nhóm rủi ro.")
        return self


class Swap(Payload):
    main_id: UUID
    backup_id: UUID

    @model_validator(mode="after")
    def different(self):
        if self.main_id == self.backup_id:
            raise ValueError("Hai KOC thay thế phải khác nhau.")
        return self


class CRM(Payload):
    koc_id: UUID
    owner_id: UUID | None = None
    health: int | None = Field(default=None, ge=1, le=5)
    stage: Literal[
        "new",
        "contacted",
        "interested",
        "negotiating",
        "collaborating",
        "completed",
        "partner",
        "inactive",
    ] = "new"
    notes: str = Field(default="", max_length=3000)
    next_contact_at: AwareDatetime | None = None
    record_version: AwareDatetime | None = None


class Contact(Payload):
    koc_id: UUID
    note: str = Field(min_length=1, max_length=3000)
    next_contact_at: AwareDatetime | None = None
    record_version: AwareDatetime


ACTIONS = {
    "preferences_bulk": Preferences,
    "shortlist_bulk": ShortlistBulk,
    "shortlist_swap": Swap,
    "shortlist_contact": Payload,
    "crm_save": CRM,
    "crm_contact": Contact,
}


class KocCommand(Payload):
    action: Literal[
        "preferences_bulk",
        "shortlist_bulk",
        "shortlist_swap",
        "shortlist_contact",
        "crm_save",
        "crm_contact",
    ]
    request_id: UUID
    expected_updated_at: AwareDatetime
    campaign_id: UUID | None = None
    payload: dict

    @model_validator(mode="after")
    def action_payload(self):
        if self.action.startswith("shortlist_") != (self.campaign_id is not None):
            raise ValueError("Phạm vi thao tác chưa hợp lệ.")
        self.payload = (
            ACTIONS[self.action].model_validate(self.payload).model_dump(mode="json")
        )
        return self


def readable_categories(profile):
    """Suppress broken import aliases only when a readable label exists."""
    labels = profile.get("categories") or []
    readable = [label for label in labels if "?" not in label and "�" not in label]
    if readable:
        profile["categories"] = list(dict.fromkeys(readable))


class KocService(OperationsService):
    def hub(self, identity):
        return self.rpc(identity, "koc_hub", {})

    def profile(self, identity, koc_id, campaign_id=None):
        result = self.rpc(
            identity,
            "koc_profile_workspace",
            {
                "p_koc": str(koc_id),
                "p_campaign": str(campaign_id) if campaign_id else None,
            },
        )
        readable_categories(result["profile"])
        try:
            result["metrics"] = self.metrics(identity, koc_id, campaign_id)
        except AppError as error:
            if error.status_code != 503:
                raise
            result["metrics"] = {"state": "unavailable", "message": error.message}
        try:
            result["collection"] = self.rpc(identity, "koc_collection_summary", {"p_koc": str(koc_id)})
        except AppError as error:
            if error.status_code != 503:
                raise
            result["collection"] = None
        return result

    def metrics(self, identity, koc_id, campaign_id=None):
        inputs = self.rpc(identity, "koc_metric_inputs", {
            "p_koc": str(koc_id),
            "p_campaign": str(campaign_id) if campaign_id else None,
        })
        if not isinstance(inputs, dict) or inputs.get("schema_version") != 1:
            raise AppError("Cần chạy 013_koc_metrics.sql sau 012 trong Supabase SQL Editor.", 503)
        try:
            return koc_metric_workspace(inputs)
        except (KeyError, ValueError, TypeError):
            raise AppError("Dữ liệu nguồn chỉ số chưa hợp lệ. Hãy kiểm tra lần nhập dữ liệu KOC.", 503) from None

    def directory(self, identity, query):
        result = self.rpc(
            identity, "manual_koc_directory", {"p_query": query.model_dump(
                mode="json", exclude={"page_size"} if query.page_size == 12 else set()
            )}
        )
        if not isinstance(result, dict) or result.get("schema_version") != 2:
            raise AppError(
                "Cần chạy 012_koc_workspace.sql sau 011 trong Supabase SQL Editor.", 503
            )
        for item in result.get("items", []):
            readable_categories(item)
        readable_categories(result.get("facets") or {})
        return result

    def command(self, identity, data):
        return self.rpc(
            identity,
            "koc_command",
            {
                "p_action": data.action,
                "p_request": str(data.request_id),
                "p_version": data.expected_updated_at.isoformat(),
                "p_campaign": str(data.campaign_id) if data.campaign_id else None,
                "p_data": data.payload,
            },
        )
