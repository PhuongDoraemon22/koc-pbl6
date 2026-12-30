from datetime import date, time
from typing import Literal
from uuid import UUID

from pydantic import Field, StrictBool, model_validator

from .measurements import Measurement, PerformanceMeasurement, ResultsImport
from .operations import Id, Money, Payload, RelationshipData


class Shortlist(Payload):
    koc_id: UUID
    group_type: Literal["main", "backup", "risky"]
    notes: str = Field(default="", max_length=3000)


class Fee(Payload):
    campaign_koc_id: UUID
    amount_million: Money = Field(gt=0)


class Offer(Fee):
    from_party: Literal["company", "koc"]
    deliverables: str = Field(min_length=1, max_length=3000)
    deadline: date | None = None
    note: str = Field(default="", max_length=3000)


class Contract(Payload):
    campaign_koc_id: UUID
    deliverables: str = Field(min_length=1, max_length=6000)
    usage_channels: list[str] = Field(min_length=1, max_length=10)
    usage_months: int = Field(ge=1, le=120)
    exclusive_industry: StrictBool
    file_url: str = Field(default="", max_length=2000)


class ContractStage(Id):
    status: Literal["sent", "signed", "draft", "cancelled"]


class Payment(Fee):
    label: str = Field(min_length=1, max_length=300)
    due_date: date
    is_final: StrictBool


class Decide(Id):
    decision: Literal["approve", "reject"]
    reason: str = Field(default="", max_length=3000)


class Content(Payload):
    id: UUID | None = None
    campaign_koc_id: UUID | None = None
    title: str = Field(min_length=1, max_length=300)
    platform: Literal["TikTok", "Instagram", "Facebook", "YouTube"]
    brief: str = Field(default="", max_length=6000)
    caption: str = Field(default="", max_length=6000)
    file_url: str = Field(default="", max_length=2000)
    publish_date: date | None = None
    publish_time: time | None = None


class ContentStage(Id):
    status: Literal["submitted", "published"]
    published_url: str = Field(default="", max_length=2000)
    reason: str = Field(default="", max_length=3000)


class Compliance(Id):
    disclosure: StrictBool
    rights: StrictBool
    claims: StrictBool


class ComplianceReview(Id):
    decision: Literal["passed", "failed", "overridden"]
    reason: str = Field(default="", max_length=3000)


Actual = Measurement
Performance = PerformanceMeasurement


class ContentSchedule(Id):
    publish_date: date | None = None
    publish_time: time | None = None
    draft_due_date: date | None = None
    review_due_date: date | None = None

    @model_validator(mode='after')
    def chronological(self):
        days = [v for v in (self.draft_due_date, self.review_due_date, self.publish_date) if v is not None]
        if days != sorted(days):
            raise ValueError('Hạn bản nháp, duyệt và đăng bài phải theo thứ tự.')
        return self


class ContentBulk(Payload):
    ids: list[UUID] = Field(min_length=1, max_length=50)

    @model_validator(mode='after')
    def unique_ids(self):
        if len(self.ids) != len(set(self.ids)):
            raise ValueError('Không chọn trùng nội dung.')
        return self


class BudgetGroup(Payload):
    budget_group_id: UUID | None = None


class Review(Payload):
    campaign_koc_id: UUID
    content_score: int = Field(ge=1, le=5)
    timeliness_score: int = Field(ge=1, le=5)
    communication_score: int = Field(ge=1, le=5)
    decision: Literal["repeat", "consider", "avoid"]
    note: str = Field(min_length=3, max_length=3000)


class RiskAssign(Id):
    assigned_to: UUID
    due_date: date


class RiskCreate(Payload):
    title: str = Field(min_length=3, max_length=300)
    description: str = Field(min_length=3, max_length=3000)
    level: Literal['low','medium','high']
    source: str = Field(min_length=3, max_length=2000)
    source_url: str = Field(default='', max_length=2000, pattern=r'^$|^https://\S+$')
    koc_id: UUID | None = None


class RiskReport(Id):
    text: str = Field(min_length=3, max_length=3000)


class Reason(Id):
    reason: str = Field(min_length=3, max_length=3000)


class RiskResolve(Reason):
    decision: Literal["closed", "overridden"]


class KocDecision(Id):
    campaign_koc_id: UUID
    decision: Literal["keep", "replace", "remove"]
    reason: str = Field(default="", max_length=3000)


class Drift(Payload):
    decision: Literal["request_revision"]
    reason: str = Field(min_length=3, max_length=3000)


MANUAL_ACTIONS = {
    "shortlist_save": Shortlist,
    "shortlist_remove": Id,
    "relationship_save": RelationshipData,
    "offer_add": Offer,
    "fee_finalize": Fee,
    "contract_save": Contract,
    "contract_stage": ContractStage,
    "payment_save": Payment,
    "payment_submit": Id,
    "payment_decide": Decide,
    "payment_paid": Id,
    "content_save": Content,
    "content_delete": Id,
    "content_stage": ContentStage,
    "brief_sent": Id,
    "compliance_check": Compliance,
    "compliance_review": ComplianceReview,
    "actual_save": Actual,
    "performance_add": Performance,
    "results_import": ResultsImport,
    "content_schedule": ContentSchedule,
    "content_bulk_submit": ContentBulk,
    "brief_bulk_sent": ContentBulk,
    "budget_group_set": BudgetGroup,
    "review_add": Review,
    "risk_assign": RiskAssign,
    "risk_create": RiskCreate,
    "risk_report": RiskReport,
    "risk_resolve": RiskResolve,
    "risk_reopen": Reason,
    "koc_decide": KocDecision,
    "packet_partial": Reason,
    "drift_review": Drift,
}
