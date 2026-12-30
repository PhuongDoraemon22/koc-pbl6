"""Manual business workflows; no model calls or fabricated KOC facts."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    model_validator,
)

from ...core.errors import AppError, supabase_error

Text = Annotated[str, Field(max_length=6000)]
Money = Annotated[Decimal, Field(ge=0, le=100000000, decimal_places=2)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Id(Payload):
    id: UUID


class Company(Payload):
    name: str = Field(min_length=2, max_length=160)
    industry: str = Field(default="", max_length=100)
    email: str = Field(default="", max_length=254)
    phone: str = Field(default="", max_length=30)
    address: str = Field(default="", max_length=500)


class Brand(Payload):
    id: UUID | None = None
    name: str = Field(min_length=2, max_length=160)
    industry: str = Field(default="", max_length=100)
    tone: str = Field(default="", max_length=1000)
    primary_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    secondary_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    avoid_keywords: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(
        default_factory=list, max_length=100
    )
    disclosure: str = Field(default="#QuangCao", max_length=200)
    competitors: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(default_factory=list, max_length=100)


class Member(Id):
    role: Literal["marketing", "marketing_manager"]
    is_active: StrictBool


class BudgetLimit(Payload):
    id: UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    limit_million: Money


class Rules(Payload):
    high_approval_threshold_million: Money
    payment_approval_threshold_million: Money
    approval_sla_days: int = Field(ge=1, le=365)
    budget_warning_percent: int = Field(ge=1, le=200)
    contract_warning_days: int = Field(ge=1, le=365)
    content_warning_days: int = Field(ge=1, le=365)
    condition_due_days: int = Field(ge=1, le=365)
    report_export_enabled: StrictBool


class Delegation(Payload):
    delegate_id: UUID | None = None
    level: Literal["level_1", "high_level"]
    active_until: date | None = None
    is_active: StrictBool

    @model_validator(mode="after")
    def active_target(self):
        if self.is_active and (not self.delegate_id or not self.active_until):
            raise ValueError("Cần người được ủy quyền và ngày kết thúc.")
        return self


class TenantStatus(Id):
    status: Literal["active", "suspended"]
    reason: str = Field(min_length=3, max_length=2000)


class UserStatus(Id):
    is_active: StrictBool
    reason: str = Field(min_length=3, max_length=2000)


class Policies(Payload):
    require_rejection_reason: StrictBool
    require_disclosure: StrictBool
    allow_exports: StrictBool


class Broadcast(Payload):
    title: str = Field(min_length=2, max_length=160)
    body: str = Field(min_length=2, max_length=6000)
    active_from: AwareDatetime
    active_until: AwareDatetime | None = None

    @model_validator(mode="after")
    def interval(self):
        if self.active_until and self.active_until <= self.active_from:
            raise ValueError("Ngày kết thúc phải sau ngày bắt đầu.")
        return self


class Read(Id):
    kind: Literal["notification", "announcement"]


class LegalReview(Id):
    status: Literal["valid", "rejected"]
    reason: str = Field(min_length=3, max_length=3000)


class Alert(Payload):
    key: str = Field(min_length=1, max_length=200)


class Preference(Payload):
    koc_id: UUID
    watching: StrictBool
    hidden: StrictBool
    notes: str = Field(default="", max_length=3000)


class RelationshipData(Payload):
    koc_id: UUID
    stage: Literal[
        "new",
        "contacted",
        "interested",
        "negotiating",
        "collaborating",
        "completed",
        "partner",
        "inactive",
    ]
    notes: str = Field(default="", max_length=3000)
    last_contact_at: AwareDatetime | None = None
    next_contact_at: AwareDatetime | None = None


class Search(Payload):
    name: str = Field(min_length=1, max_length=100)
    filters: dict = Field(default_factory=dict)


class AuditQuery(Payload):
    search: str = Field(default='', max_length=100)
    from_date: date | None = None
    to_date: date | None = None
    actor_id: UUID | None = None
    page: int = Field(default=1, ge=1, le=100000)


WORKSPACE_ACTIONS = {
    "crm_save": RelationshipData,
    "budget_limit_save": BudgetLimit,
    "budget_limit_delete": Id,
    "legal_review": LegalReview,
    "company_save": Company,
    "brand_save": Brand,
    "brand_delete": Id,
    "member_update": Member,
    "rules_save": Rules,
    "delegation_save": Delegation,
    "company_status": TenantStatus,
    "system_user_update": UserStatus,
    "policies_save": Policies,
    "broadcast_save": Broadcast,
    "broadcast_end": Id,
    "notification_read": Read,
    "alerts_hide": Alert,
    "alerts_restore": Payload,
    "preference_save": Preference,
    "search_save": Search,
    "search_delete": Id,
}


class WorkspaceCommand(Payload):
    action: str
    request_id: UUID
    expected_updated_at: AwareDatetime
    payload: dict

    @model_validator(mode="after")
    def action_payload(self):
        if self.action not in WORKSPACE_ACTIONS:
            raise ValueError("Thao tác không hợp lệ.")
        self.payload = (
            WORKSPACE_ACTIONS[self.action]
            .model_validate(self.payload)
            .model_dump(mode="json")
        )
        return self


class OperationsService:
    def __init__(self, gateway):
        self.gateway = gateway

    def rpc(self, identity, name, params):
        if not identity["profile"].get("is_active"):
            raise AppError("Bạn không có quyền thực hiện thao tác này.", 403)
        try:
            with self.gateway.client(access_token=identity["access_token"]) as client:
                return client.rpc(name, params).execute().data
        except AppError:
            raise
        except Exception as error:
            if str(getattr(error, "code", "")) == "23503":
                raise AppError("Bản ghi đang được chiến dịch sử dụng, không thể xóa.", 409) from None
            if str(getattr(error, "code", "")) == "23505":
                raise AppError(
                    "Tên hoặc bản ghi này đã tồn tại trong phạm vi của bạn.", 409
                ) from None
            text = str(getattr(error, "message", error))
            errors = {
                'ai_retrain_pending':('Đã có yêu cầu đang xử lý cho chức năng và chiến dịch này. Hãy theo dõi yêu cầu hiện có.',409),
                'ai_retrain_state':('Yêu cầu không cho phép chuyển sang trạng thái đã chọn.',409),
                'ai_retrain_model':('Cần model cùng tác vụ được train trên Colab sau lúc tạo yêu cầu, có nguồn phù hợp. Không dùng phiên bản cũ để báo đã retrain.',409),
                "ai_dataset_size": ("Dataset cần 1–1.000 caption hợp lệ sau loại trùng. Hãy thu hẹp lựa chọn hoặc bổ sung dữ liệu.", 422),
                "ai_dataset_labels": ("Không lấy được bộ nhãn 1–20 ngành từ hồ sơ. Hãy bổ sung ngành cho KOC hoặc mở Bộ nhãn tùy chỉnh để nhập.", 422),
                "ai_dataset_not_ready": ("Dataset chưa đủ điều kiện: cần duyệt toàn bộ nhãn, ít nhất 3 KOC, 2 lớp trong tập train và đủ ba tập train/validation/test.", 409),
                "workspace_forbidden": (
                    "Bạn không có quyền thực hiện thao tác này.",
                    403,
                ),
                "workspace_record": (
                    "Không tìm thấy bản ghi trong phạm vi của bạn.",
                    404,
                ),
                "workspace_stale": (
                    "Dữ liệu vừa thay đổi. Hãy tải lại trước khi lưu; nội dung đang nhập vẫn được giữ.",
                    409,
                ),
                "workspace_duplicate": ("Mã thao tác đã dùng cho nội dung khác.", 409),
                "workspace_import_collision": ("ID hoặc username trùng hồ sơ khác/chưa được quản lý qua nguồn nhập đã duyệt. Chưa nhập thay đổi nào; hãy đối chiếu hồ sơ trước.", 409),
                "workspace_import_conflict": ("Cùng bài hoặc hồ sơ tại một thời điểm có dữ liệu mâu thuẫn. Chưa nhập thay đổi nào.", 409),
                "workspace_import_state": ("Lô đã xử lý hoặc hết hạn. Hãy xem lại lịch sử hoặc tải tệp để tạo lô mới.", 409),
                "workspace_import_stale": ("Hồ sơ đã thay đổi sau lúc xem trước. Chưa nhập thay đổi nào; hãy hủy lô và tạo lô mới từ tệp.", 409),
                "workspace_in_use": (
                    "Thương hiệu đang được sử dụng trong chiến dịch, không thể xóa.",
                    409,
                ),
                "workspace_last_admin": (
                    "Không được khóa Admin hệ thống cuối cùng.",
                    409,
                ),
                "workspace_invalid": (
                    "Thông tin chưa hợp lệ. Hãy kiểm tra các trường đã nhập.",
                    422,
                ),
                "workspace_limit": ("Đã đạt giới hạn lưu. Hãy xóa bản cũ trước.", 409),
                "workspace_collection_limit": ("Đã đạt giới hạn thu thập sâu: tối đa 5 tác vụ/ngày, 2 tác vụ đang chờ/chạy; không quét trùng tài khoản đang xử lý.", 409),
                "workspace_budget_used": ("Hạn mức mới thấp hơn ngân sách các chiến dịch đang được giữ chỗ.", 409),
                "campaign_group_budget": ("Ngân sách vượt hạn mức nhóm.", 409),
                "workspace_risk_immutable": ("Cảnh báo gốc không thể sửa hoặc xóa.", 409),
            }
            for key, (message, status) in errors.items():
                if key in text:
                    raise AppError(message, status) from None
            if str(getattr(error, "code", "")) in (
                "PGRST202",
                "42P01",
                "42883",
                "42703",
            ):
                if name.startswith('ai_monitoring_'):
                    raise AppError('Cần chạy 027_ai_monitoring.sql sau 026 trong Supabase SQL Editor.',503) from None
                if name.startswith('ai_retraining_'):
                    raise AppError('Cần chạy 026_ai_retraining_queue.sql sau 025 trong Supabase SQL Editor.',503) from None
                if name.startswith(('ai_runtime_', 'ai_koc_', 'ai_memory_', 'ai_assistance_')):
                    raise AppError('Cần chạy 021_ai_runtime.sql sau 020 trong Supabase SQL Editor.', 503) from None
                if name.startswith('ai_dataset_'):
                    raise AppError('Cần chạy 019_ai_dataset_workspace.sql rồi 020_ai_dataset_profile_labels.sql sau 018 trong Supabase SQL Editor.', 503) from None
                if name.startswith('koc_collection_'):
                    raise AppError('Cần chạy 018_koc_collections.sql sau 017 trong Supabase SQL Editor.', 503) from None
                if name.startswith('koc_discovery_') or name == 'koc_candidate_command':
                    raise AppError('Cần chạy 017_koc_discovery.sql sau 016 trong Supabase SQL Editor.', 503) from None
                if name.startswith('koc_scan_'):
                    raise AppError('Cần chạy 016_koc_scans.sql sau 015 trong Supabase SQL Editor.', 503) from None
                if name in ('koc_import_prepare','koc_import_detail','koc_import_decide','koc_import_catalog'):
                    raise AppError('Cần chạy 015_koc_data_import.sql sau 014 trong Supabase SQL Editor.', 503) from None
                if name in ('brand_command', 'audit_search', 'audit_record'):
                    raise AppError('Cần chạy 014_business_completion.sql sau 013 trong Supabase SQL Editor.', 503) from None
                if name == 'koc_metric_inputs':
                    raise AppError('Cần chạy 013_koc_metrics.sql sau 012 trong Supabase SQL Editor.', 503) from None
                if name in ('koc_hub','koc_profile_workspace','koc_command'):
                    raise AppError('Cần chạy 012_koc_workspace.sql sau 011 trong Supabase SQL Editor.', 503) from None
                raise AppError(
                    "Cần chạy 009_marketing_home.sql sau 007 và 008 trong Supabase SQL Editor."
                    if name == "marketing_home"
                    else "Cần chạy 007_role_workspaces.sql trong Supabase SQL Editor.",
                    503,
                ) from None
            if str(getattr(error, "code", "")) in ("22P02", "22007", "23514", "22003"):
                raise AppError(
                    "Thông tin chưa hợp lệ. Hãy kiểm tra các trường đã nhập.", 422
                ) from None
            raise supabase_error(error, migration=None) from None

    def load(self, identity):
        return self.rpc(identity, "role_workspace", {})

    def command(self, identity, data):
        if data.action == 'brand_save':
            return self.rpc(identity, 'brand_command', {'p_request': str(data.request_id), 'p_version': data.expected_updated_at.isoformat(), 'p_data': data.payload})
        return self.rpc(
            identity,
            "workspace_command",
            {
                "p_action": data.action,
                "p_request": str(data.request_id),
                "p_version": data.expected_updated_at.isoformat(),
                "p_data": data.payload,
            },
        )
