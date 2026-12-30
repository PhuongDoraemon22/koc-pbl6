from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from .collaboration import KocFilter

ROLES = {
    "marketing": "Marketing",
    "marketing_manager": "Quản lý Marketing",
    "business_admin": "Quản trị doanh nghiệp",
    "system_admin": "Admin hệ thống",
}
STATUSES = {
    "draft": "Bản nháp",
    "planning": "Lập kế hoạch",
    "koc_search": "Tìm KOC",
    "shortlisted": "Đã chọn KOC",
    "negotiating": "Đàm phán",
    "waiting_approval": "Chờ duyệt",
    "waiting_high_approval": "Chờ cấp cao",
    "approved": "Đã duyệt",
    "running": "Đang chạy",
    "completed": "Hoàn thành",
    "analyzed": "Đã phân tích",
    "closed": "Đã đóng",
    "revision_required": "Cần bổ sung",
    "rejected": "Từ chối",
    "waiting": "Chờ duyệt",
    "cancelled": "Đã hủy",
    "open": "Cần xử lý",
    "reopened": "Mở lại",
    "reported": "Đã báo cáo",
    "confirmed": "Đã xác nhận",
    "approve": "Phê duyệt",
    "reject": "Từ chối",
    "request_revision": "Yêu cầu chỉnh sửa",
    "not_assigned": "Chưa phân công",
    "assigned": "Đã phân công",
    "submitted": "Đã nộp kiểm tra",
    "needs_revision": "Cần chỉnh sửa",
    "published": "Đã đăng",
    "planned": "Đã lập kế hoạch",
    "paid": "Đã thanh toán",
    "approve_partial": "Duyệt một phần",
    "sent": "Đã gửi",
    "signed": "Đã ký",
    "not_started": "Chưa đàm phán",
    "interested": "Quan tâm",
    "finalized": "Đã chốt giá",
}


def number(value):
    if value is None:
        return "Chưa có"
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            return "Chưa có"
        text = (
            f"{amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}".rstrip(
                "0"
            ).rstrip(".")
        )
        return text.translate(str.maketrans({",": ".", ".": ","}))
    except (ValueError, TypeError, InvalidOperation):
        return "Chưa có"


def money(value):
    return f"{number(value)} triệu" if value is not None else "Chưa có"


def display_date(value):
    if not value:
        return "Chưa đặt"
    try:
        if "T" in value:
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo:
                parsed = parsed.astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
            return parsed.strftime("%d/%m/%Y")
        return date.fromisoformat(value).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return "Chưa đặt"


def status(value):
    return STATUSES.get(value, "Chưa cập nhật")


@dataclass
class CampaignFilter:
    search: str = ""
    status: str = ""
    owned: bool = False
    page: int = 1
    page_size: int = 12


@dataclass
class AppState:
    profile: dict | None = None
    filters: CampaignFilter = field(default_factory=CampaignFilter)
    page: dict = field(default_factory=dict)
    detail: dict = field(default_factory=dict)
    notifications: list = field(default_factory=list)
    koc_filters: KocFilter = field(default_factory=KocFilter)
    koc_page: dict = field(default_factory=dict)
    koc_detail: dict = field(default_factory=dict)

    def clear(self):
        self.profile = None
        self.filters = CampaignFilter()
        self.page.clear()
        self.detail.clear()
        self.notifications.clear()
        self.koc_filters = KocFilter()
        self.koc_page.clear()
        self.koc_detail.clear()
