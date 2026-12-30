"""UI permissions mirror the existing RPCs; the server remains authoritative."""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

REVIEW_ACTIONS = frozenset(
    {
        "packet_submit",
        "packet_withdraw",
        "packet_decide",
        "budget_request",
        "budget_cancel",
        "budget_decide",
        "payment_save",
        "payment_submit",
        "payment_decide",
        "payment_paid",
    }
)
ACTION_LABELS = {
    "packet_submit": "Gửi hồ sơ duyệt",
    "packet_withdraw": "Rút hồ sơ",
    "packet_decide": "Xác nhận quyết định hồ sơ",
    "budget_request": "Gửi đề nghị ngân sách",
    "budget_cancel": "Rút đề nghị ngân sách",
    "budget_decide": "Xác nhận quyết định ngân sách",
    "payment_save": "Thêm đợt thanh toán",
    "payment_submit": "Gửi duyệt thanh toán",
    "payment_decide": "Xác nhận quyết định thanh toán",
    "payment_paid": "Xác nhận đã thanh toán",
}
PENDING = ("waiting", "waiting_high_approval")
EDITABLE = (
    "draft",
    "planning",
    "koc_search",
    "shortlisted",
    "negotiating",
    "revision_required",
    "rejected",
    "approved",
)
RECORD_LISTS = {
    "packet_decide": "approvals",
    "packet_withdraw": "approvals",
    "budget_decide": "budgets",
    "budget_cancel": "budgets",
    "payment_submit": "payments",
    "payment_decide": "payments",
    "payment_paid": "payments",
}


def latest_packet(data):
    return max(
        data.get("approvals", []), key=lambda row: row.get("packet_no", 0), default=None
    )


def current_record(data, action, record):
    return next(
        (
            r
            for r in data.get(RECORD_LISTS.get(action, ""), [])
            if r.get("id") == (record or {}).get("id")
        ),
        None,
    )


def submission_issues(data):
    snap = data.get("preview") or {}
    issues = []
    if not snap.get("campaign"):
        issues.append("Chưa tải được bản xem trước hồ sơ.")
    main = [k for k in snap.get("kocs", []) if k.get("group_type") == "main"]
    if not main:
        issues.append("Cần có KOC chính trước khi gửi duyệt.")
    if any(
        k.get("final_fee_million") is None or k.get("negotiation_status") != "finalized"
        for k in main
    ):
        issues.append("Cần chốt phí cho tất cả KOC chính.")
    if any(
        k.get("group_type") == "risky" and not (k.get("notes") or "").strip()
        for k in snap.get("kocs", [])
    ):
        issues.append("Cần ghi giải trình cho KOC thuộc nhóm rủi ro.")
    if any(
        c.get("key") == "budget" and not c.get("ok")
        for c in data.get("finance", {}).get("checks", [])
    ):
        issues.append("Cam kết và chi phí đang vượt ngân sách khả dụng.")
    if not any(m.get("role") == "marketing_manager" for m in data.get("members", [])):
        issues.append("Doanh nghiệp chưa có Quản lý Marketing đang hoạt động để duyệt.")
    return issues


def payment_issues(data, payment, action):
    koc = next(
        (k for k in data.get("kocs", []) if k["id"] == payment.get("campaign_koc_id")),
        {},
    )
    issues = []
    if koc.get("contract_status") != "signed":
        issues.append("Hợp đồng của KOC phải được ký trước khi xử lý thanh toán.")
    if action == "payment_paid" and payment.get("is_final"):
        items = [
            r
            for r in data.get("content", [])
            if r.get("campaign_koc_id") == payment.get("campaign_koc_id")
        ]
        if not items or any(r.get("status") != "published" for r in items):
            issues.append(
                "Đợt cuối chỉ được xác nhận khi tất cả nội dung của KOC đã đăng."
            )
        for item in items:
            checks = [
                r
                for r in data.get("compliance", [])
                if r.get("content_item_id") == item["id"]
            ]
            latest = max(
                checks,
                key=lambda row: (row.get("created_at") or "", row.get("id") or ""),
                default={},
            )
            if latest.get("status") not in ("passed", "overridden"):
                issues.append(
                    "Nội dung phải có kết quả kiểm tra tuân thủ gần nhất đạt hoặc được chấp nhận."
                )
                break
    return issues


def _delegated(profile, data):
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date().isoformat()
    managers = {
        r["id"] for r in data.get("members", []) if r.get("role") == "marketing_manager"
    }
    return any(
        d.get("delegate_id") == profile["id"]
        and d.get("delegator_id") in managers
        and d.get("level") == "level_1"
        and d.get("is_active")
        and (d.get("active_until") or "") >= today
        for d in data.get("delegations", [])
    )


def action_allowed(profile, data, action, record=None):
    c = data.get("campaign") or {}
    if not (
        profile
        and profile.get("is_active")
        and profile.get("company_id")
        and profile.get("role") in ("marketing", "marketing_manager", "business_admin")
        and c.get("status") != "closed"
        and c.get("id")
    ):
        return False
    if c.get("company_id") and c["company_id"] != profile["company_id"]:
        return False
    owner = (
        profile["role"] == "marketing"
        and c.get("owner_id") == profile["id"]
        and bool(data.get("can_manage"))
    )
    reviewer = profile["role"] in ("marketing_manager", "business_admin")
    latest = latest_packet(data)
    if action == "packet_submit":
        return bool(
            owner
            and c.get("status") in EDITABLE
            and (not latest or latest.get("status") not in PENDING)
            and not submission_issues(data)
        )
    if action == "budget_request":
        return owner
    if action == "payment_save":
        return bool(owner and data.get("kocs"))
    row = current_record(data, action, record)
    if not row:
        return False
    if action in ("packet_withdraw", "packet_decide"):
        if not latest or row["id"] != latest["id"] or row.get("status") not in PENDING:
            return False
        if action == "packet_withdraw":
            return owner
        if not reviewer or profile["id"] == c.get("owner_id"):
            return False
        if not (row.get("snapshot") or {}).get("campaign") or row.get(
            "snapshot"
        ) != data.get("preview"):
            return False
        if row.get("current_level") == "high_level":
            return profile["role"] == "business_admin"
        return row.get("current_level") == "level_1" and (
            profile["role"] == "marketing_manager" or _delegated(profile, data)
        )
    if action == "budget_cancel":
        return (
            owner
            and row.get("requested_by") == profile["id"]
            and row.get("status") == "waiting"
        )
    if action == "budget_decide":
        return (
            reviewer
            and row.get("requested_by") != profile["id"]
            and row.get("status") == "waiting"
        )
    if action in ("payment_submit", "payment_decide", "payment_paid"):
        if payment_issues(data, row, action):
            return False
        if action == "payment_decide":
            return (
                reviewer
                and c.get("owner_id") != profile["id"]
                and row.get("status") == "waiting_approval"
            )
        return owner and row.get("status") in (
            ("planned", "rejected") if action == "payment_submit" else ("approved",)
        )
    return False


def validate_review(action, result, context):
    if not result.pop("_confirmed", False):
        raise ValueError("Vui lòng xác nhận đã kiểm tra thông tin trước khi gửi.")
    if (
        action.endswith("_decide")
        and result.get("decision") in ("reject", "request_revision")
        and len(result.get("reason", "").strip()) < 3
    ):
        raise ValueError(
            "Vui lòng nhập lý do từ chối hoặc yêu cầu chỉnh sửa (ít nhất 3 ký tự)."
        )
    if (
        action == "budget_request"
        and result["request_type"] == "move_from_reserve"
        and Decimal(result["amount_million"])
        > Decimal(str(context["campaign"].get("reserve_budget_million") or 0))
    ):
        raise ValueError("Số tiền đề nghị vượt khoản dự phòng hiện còn.")
    if action == "payment_save":
        koc = next(
            k for k in context.get("kocs", []) if k["id"] == result["campaign_koc_id"]
        )
        used = sum(
            Decimal(str(p["amount_million"]))
            for p in context.get("payments", [])
            if p.get("campaign_koc_id") == koc["id"] and p.get("status") != "rejected"
        )
        if Decimal(result["amount_million"]) + used > Decimal(
            str(koc.get("final_fee_million") or 0)
        ):
            raise ValueError("Tổng các đợt thanh toán vượt phí KOC đã chốt.")
    return result
