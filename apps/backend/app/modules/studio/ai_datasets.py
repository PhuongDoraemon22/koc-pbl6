"""Admin-owned dataset snapshots and human review; no model or training calls."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool, field_validator, model_validator

from ...core.errors import AppError
from .operations import OperationsService, Payload


class DatasetQuery(Payload):
    days: Literal["90", "180", "365"] = "365"
    search: str = Field(default="", max_length=100)
    page: int = Field(default=1, ge=1, le=100000)
    page_size: int = Field(default=20, ge=10, le=20, multiple_of=10)


class DatasetCreate(Payload):
    request_id: UUID
    name: str = Field(min_length=2, max_length=100)
    version: str = Field(pattern=r"^v[1-9][0-9]{0,5}$")
    days: Literal[90, 180, 365] = 365
    koc_ids: list[UUID] = Field(min_length=1, max_length=50)
    labels: list[str] | None = Field(default=None, min_length=1, max_length=20)

    @field_validator("koc_ids")
    @classmethod
    def distinct_kocs(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Danh sách KOC bị trùng.")
        return value

    @field_validator("labels")
    @classmethod
    def valid_labels(cls, value):
        if value is None:
            return value
        value = [label.strip() for label in value]
        if any(not 2 <= len(label) <= 100 for label in value) or len(
            {label.casefold() for label in value}
        ) != len(value):
            raise ValueError("Cần 1–20 nhãn khác nhau, mỗi nhãn 2–100 ký tự.")
        return value


class DatasetLabel(Payload):
    id: UUID
    label: str | None = Field(default=None, min_length=2, max_length=100)
    excluded: StrictBool = False


class ReviewedSource(Payload):
    koc_id: UUID
    post_key: str = Field(pattern=r'^[0-9]{5,40}$')
    label: str = Field(min_length=2, max_length=100)
    split: Literal['train', 'validation', 'test']


class ReviewedDatasetCreate(Payload):
    request_id: UUID
    name: str = Field(min_length=2, max_length=100)
    version: str = Field(pattern=r'^v[1-9][0-9]{0,5}$')
    days: Literal[90, 180, 365] = 365
    labels: list[str] = Field(min_length=2, max_length=30)
    items: list[ReviewedSource] = Field(min_length=1, max_length=10000)
    annotation_note: str = Field(min_length=20, max_length=2000)

    @model_validator(mode='after')
    def source_groups(self):
        self.labels = DatasetCreate.valid_labels(self.labels)
        groups, posts = {}, set()
        for row in self.items:
            if row.label not in self.labels or (row.koc_id, row.post_key) in posts:
                raise ValueError('Nhãn ngoài bộ ngành hoặc trùng bài nguồn.')
            if row.koc_id in groups and groups[row.koc_id] != row.split:
                raise ValueError('Mỗi KOC phải nằm trọn trong một tập.')
            groups[row.koc_id] = row.split
            posts.add((row.koc_id, row.post_key))
        if len(groups) > 500:
            raise ValueError('Tối đa 500 KOC mỗi phiên bản nhiều ngành.')
        return self


class DatasetLabels(Payload):
    items: list[DatasetLabel] = Field(min_length=1, max_length=100)

    @field_validator("items")
    @classmethod
    def distinct_items(cls, value):
        if len({item.id for item in value}) != len(value):
            raise ValueError("Mỗi mẫu chỉ được gán nhãn một lần trong thao tác.")
        return value


class DatasetApproval(Payload):
    acknowledge_rights: StrictBool
    acknowledge_labels: StrictBool
    rights_note: str = Field(min_length=20, max_length=2000)
    rights_reference: str = Field(min_length=5, max_length=500)

    @model_validator(mode="after")
    def acknowledgements(self):
        if not self.acknowledge_rights or not self.acknowledge_labels:
            raise ValueError("Cần xác nhận quyền sử dụng và nhãn đã được kiểm tra.")
        return self


class DatasetRevocation(Payload):
    reason: str = Field(min_length=10, max_length=1000)


class DatasetCommand(Payload):
    request_id: UUID
    expected_updated_at: AwareDatetime
    action: Literal["label", "approve", "revoke"]
    payload: dict

    @model_validator(mode="after")
    def action_payload(self):
        schema = {
            "label": DatasetLabels,
            "approve": DatasetApproval,
            "revoke": DatasetRevocation,
        }[self.action]
        self.payload = schema.model_validate(self.payload).model_dump(mode="json")
        return self


class AIDatasetService(OperationsService):
    def call(self, identity, name, params=None):
        profile = identity["profile"]
        if profile.get("role") != "system_admin" or not profile.get("is_active"):
            raise AppError("Chỉ Admin hệ thống được quản lý dataset AI.", 403)
        return self.rpc(identity, name, params or {})

    def audit(self, identity, query):
        # Read 20-row blocks from the existing RPC; smaller pages require no SQL
        # migration and never change source data or the approved dataset split.
        params = {
            "p_days": int(query.days),
            "p_search": query.search,
            "p_page": (query.page - 1) * query.page_size // 20 + 1,
        }
        result = self.call(identity, "ai_dataset_audit", params)
        pages = max(1, (result["total"] + query.page_size - 1) // query.page_size)
        page = min(query.page, pages)
        source_page = (page - 1) * query.page_size // 20 + 1
        if source_page != params["p_page"]:
            # The RPC does not clamp pages when a search or source change makes
            # a previously valid page disappear. Fetch the last valid block.
            result = self.call(
                identity, "ai_dataset_audit", {**params, "p_page": source_page}
            )
        start = (page - 1) * query.page_size - (source_page - 1) * 20
        return {
            **result,
            "page": page,
            "page_size": query.page_size,
            "items": result["items"][start : start + query.page_size],
        }

    def create(self, identity, data):
        return self.call(
            identity,
            "ai_dataset_create",
            {
                "p_request": str(data.request_id),
                "p_input": data.model_dump(mode="json", exclude={"request_id"}),
            },
        )

    def create_reviewed(self, identity, data):
        return self.call(identity, 'ai_dataset_create_reviewed', {
            'p_request': str(data.request_id),
            'p_input': data.model_dump(mode='json', exclude={'request_id'}),
        })

    def detail(self, identity, dataset_id, page=1):
        return self.call(
            identity,
            "ai_dataset_detail",
            {"p_dataset": str(dataset_id), "p_page": page},
        )

    def command(self, identity, dataset_id, data):
        return self.call(
            identity,
            "ai_dataset_command",
            {
                "p_dataset": str(dataset_id),
                "p_request": str(data.request_id),
                "p_version": data.expected_updated_at.isoformat(),
                "p_action": data.action,
                "p_payload": data.payload,
            },
        )
