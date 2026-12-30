from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

CAMPAIGN_GROUPS = {
    'active': ['draft', 'planning', 'koc_search', 'shortlisted', 'negotiating', 'approved', 'running', 'revision_required'],
    'pending': ['waiting_approval', 'waiting_high_approval'],
    'finished': ['completed', 'analyzed', 'closed'],
}

class CampaignQuery(BaseModel):
    search: str = Field(default="", max_length=100)
    status: Literal["", "draft", "planning", "koc_search", "shortlisted", "negotiating",
                    "waiting_approval", "waiting_high_approval", "approved", "running",
                    "completed", "analyzed", "closed", "revision_required", "rejected"] = ""
    owned: bool = False
    group: Literal['', 'active', 'pending', 'finished'] = ''
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=12, ge=1, le=24)


class CampaignPlan(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)
    brand_id: UUID | None = None
    name: str = Field(min_length=2, max_length=160)
    product: str = Field(min_length=1, max_length=300)
    industry: str = Field(min_length=1, max_length=100)
    platform: Literal['TikTok', 'Instagram', 'YouTube', 'Facebook'] = 'TikTok'
    objective: str = Field(min_length=3, max_length=2000)
    goal_type: str = Field(min_length=2, max_length=100)
    audience_age: str = Field(default='18-25', max_length=100)
    audience_gender: str = Field(default='Tất cả', max_length=50)
    region: str = Field(default='Việt Nam', max_length=150)
    total_budget_million: Decimal = Field(gt=0, le=100000000, decimal_places=2)
    koc_percent: int = Field(default=70, ge=0, le=100)
    content_percent: int = Field(default=15, ge=0, le=100)
    content_control: int = Field(default=50, ge=0, le=100)
    target_views: int | None = Field(default=None, ge=0, le=2147483647)
    target_engagements: int | None = Field(default=None, ge=0, le=2147483647)
    target_orders: int | None = Field(default=None, ge=0, le=2147483647)
    target_er: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=3)
    desired_koc_count: int | None = Field(default=None, ge=1, le=1000)
    target_content_count: int = Field(default=3, ge=1, le=10000)
    target_revenue_million: Decimal | None = Field(default=None, ge=0, le=100000000, decimal_places=2)
    topic: str = Field(default='', max_length=500)
    styles: list[str] = Field(default_factory=list, max_length=8)
    brief: str = Field(default='', max_length=12000)
    start_date: date
    end_date: date

    @model_validator(mode='after')
    def validate_plan(self):
        if self.end_date < self.start_date:
            raise ValueError('Ngày kết thúc không được trước ngày bắt đầu.')
        if self.koc_percent + self.content_percent > 100:
            raise ValueError('Tổng tỷ lệ ngân sách không được vượt 100%.')
        if any(not value.strip() or len(value) > 80 for value in self.styles):
            raise ValueError('Phong cách nội dung chưa hợp lệ.')
        return self


class CampaignDraft(CampaignPlan):
    request_id: UUID


class CampaignUpdate(CampaignPlan):
    expected_updated_at: AwareDatetime
    preserve_allocation: bool = False


class KocQuery(BaseModel):
    search: str = Field(default='', max_length=100)
    platform: Literal['', 'TikTok', 'Instagram', 'YouTube', 'Facebook'] = ''
    category: str = Field(default='', max_length=100)
    region: str = Field(default='', max_length=100)
    max_fee: float | None = Field(default=None, ge=0, le=100000000, allow_inf_nan=False)
    min_er: float = Field(default=0, ge=0, le=100, allow_inf_nan=False)
    sort: Literal['followers', 'engagement', 'fee'] = 'followers'
    page: int = Field(default=1, ge=1, le=10000)
