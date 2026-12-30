"""KOC search and collaboration rules using the existing campaign API."""

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation

COLLAB_ACTIONS = frozenset(
    {
        "shortlist_save",
        "shortlist_remove",
        "offer_add",
        "fee_finalize",
        "contract_save",
        "contract_stage",
    }
)
COLLAB_LABELS = {
    "shortlist_save": "Lưu shortlist",
    "shortlist_remove": "Gỡ khỏi shortlist",
    "offer_add": "Lưu giá đàm phán",
    "fee_finalize": "Chốt giá",
    "contract_save": "Lưu hợp đồng",
    "contract_stage": "Xác nhận bước hợp đồng",
}
GROUPS = (("main", "Chính"), ("backup", "Dự phòng"), ("risky", "Rủi ro"))
EDITABLE = (
    "draft",
    "planning",
    "koc_search",
    "shortlisted",
    "negotiating",
    "revision_required",
    "rejected",
)
PROTECTED_PAYMENTS = ("waiting_approval", "approved", "paid")


def can_browse(profile):
    return bool(
        profile
        and profile.get("is_active")
        and profile.get("company_id")
        and profile.get("role") in ("marketing", "marketing_manager", "business_admin")
    )


@dataclass
class KocFilter:
    search: str = ""
    platform: str = ""
    category: str = ""
    region: str = ""
    max_fee: str = ""
    min_er: str = ""
    sort: str = "followers"
    page: int = 1

    def query(self):
        result = asdict(self)
        for key, label in (
            ("search", "Từ khóa"),
            ("category", "Ngành hàng"),
            ("region", "Khu vực"),
        ):
            result[key] = result[key].strip()
            if len(result[key]) > 100:
                raise ValueError(f"{label}: tối đa 100 ký tự.")
        if self.platform not in (
            "",
            "TikTok",
            "Instagram",
            "Facebook",
            "YouTube",
        ) or self.sort not in ("followers", "engagement", "fee", "name"):
            raise ValueError("Bộ lọc KOC chưa hợp lệ.")
        if not 1 <= self.page <= 10000:
            raise ValueError("Số trang KOC phải từ 1 đến 10000.")
        for key, label, maximum in (
            ("max_fee", "Giá tối đa", 100000000),
            ("min_er", "ER tối thiểu", 100),
        ):
            raw = str(result[key]).strip()
            if not raw:
                result[key] = None if key == "max_fee" else 0
                continue
            try:
                value = Decimal(raw.replace(",", "."))
                if not value.is_finite() or not 0 <= value <= maximum:
                    raise InvalidOperation
            except (ValueError, InvalidOperation):
                raise ValueError(
                    f"{label}: nhập số từ 0 đến {maximum}, không phân tách hàng nghìn."
                ) from None
            result[key] = str(value)
        return result


def link_id(record):
    return (record or {}).get("campaign_koc_id") or (record or {}).get("id")


def link_record(data, record, action):
    if action == "shortlist_save":
        koc_id = (record or {}).get("koc_id") or (record or {}).get("id")
        return next((r for r in data.get("kocs", []) if r["koc_id"] == koc_id), None)
    return next((r for r in data.get("kocs", []) if r["id"] == link_id(record)), None)


def latest_contract(data, ck_id):
    # The manual API returns contracts in descending creation order, like the RPC.
    return next(
        (r for r in data.get("contracts", []) if r["campaign_koc_id"] == ck_id), None
    )


def group_locked(data, record):
    return bool(
        record
        and (
            record.get("contract_status") in ("sent", "signed")
            or any(
                p.get("campaign_koc_id") == record["id"]
                and p.get("status") in PROTECTED_PAYMENTS
                for p in data.get("payments", [])
            )
        )
    )


def current_collab_record(data, action, record):
    if action == "contract_stage":
        return next(
            (
                r
                for r in data.get("contracts", [])
                if r["id"] == (record or {}).get("id")
            ),
            None,
        )
    link = link_record(data, record, action)
    if action == "contract_save" and link:
        return latest_contract(data, link["id"]) or link
    return link


def collab_allowed(profile, data, action, record):
    c = data.get("campaign") or {}
    if not (
        can_browse(profile)
        and profile["role"] == "marketing"
        and data.get("can_manage")
        and c.get("owner_id") == profile["id"]
        and c.get("status") != "closed"
    ):
        return False
    if c.get("company_id") and c["company_id"] != profile["company_id"]:
        return False
    if (
        action in ("shortlist_save", "shortlist_remove", "offer_add", "fee_finalize")
        and c.get("status") not in EDITABLE
    ):
        return False
    link = link_record(data, record, action)
    if action == "shortlist_save":
        return bool(record and (record.get("koc_id") or record.get("id")))
    if not link:
        return False
    if action == "shortlist_remove":
        return not any(
            r.get("campaign_koc_id") == link["id"]
            for key in ("contracts", "payments", "content")
            for r in data.get(key, [])
        )
    if action in ("offer_add", "fee_finalize"):
        return not group_locked(data, link)
    if action == "contract_save":
        contract = latest_contract(data, link["id"])
        return link.get("negotiation_status") == "finalized" and (
            not contract or contract.get("status") not in ("sent", "signed")
        )
    if action == "contract_stage":
        contract = current_collab_record(data, action, record)
        return bool(contract and contract.get("status") in ("draft", "sent"))
    return False


def contract_stages(record):
    return (
        (("sent", "Đánh dấu đã gửi"),)
        if (record or {}).get("status") == "draft"
        else (
            ("signed", "Xác nhận đã ký"),
            ("draft", "Đưa về bản nháp"),
            ("cancelled", "Hủy hợp đồng"),
        )
    )


def validate_collaboration(action, result, data, record):
    if not result.pop("_confirmed", False):
        raise ValueError("Vui lòng xác nhận đã kiểm tra thông tin trước khi lưu.")
    link = link_record(data, record, action)
    if action == "shortlist_save":
        result["koc_id"] = (record or {}).get("koc_id") or record["id"]
        if result["group_type"] == "risky" and len(result["notes"].strip()) < 3:
            raise ValueError(
                "Cần giải trình ít nhất 3 ký tự cho KOC thuộc nhóm rủi ro."
            )
        if group_locked(data, link) and result["group_type"] != link["group_type"]:
            raise ValueError(
                "Không thể đổi nhóm KOC khi hợp đồng đã gửi/ký hoặc thanh toán đang được xử lý."
            )
    elif action in ("offer_add", "fee_finalize", "contract_save"):
        if not link:
            raise ValueError("KOC không còn trong shortlist. Hãy tải lại chiến dịch.")
        result["campaign_koc_id"] = link["id"]
        if action == "fee_finalize":
            amount = Decimal(result["amount_million"])
            others = sum(
                Decimal(str(k.get("final_fee_million") or 0))
                for k in data.get("kocs", [])
                if k["id"] != link["id"] and k.get("group_type") == "main"
            )
            available = Decimal(
                str(data["campaign"]["total_budget_million"])
            ) - Decimal(str(data["campaign"].get("reserve_budget_million") or 0))
            cap = Decimal(
                str(data.get("finance", {}).get("koc_cap_million", available))
            )
            expenses = Decimal(
                str(data.get("finance", {}).get("expenses_million") or 0)
            )
            if (
                link.get("group_type") == "main" and amount + others > cap
            ) or amount + others + expenses > available:
                raise ValueError(
                    "Giá chốt vượt ngân sách KOC hoặc ngân sách khả dụng của chiến dịch."
                )
    else:
        result["id"] = record["id"]
        if action == "contract_stage":
            current = current_collab_record(data, action, record)
            if not current or result["status"] not in dict(contract_stages(current)):
                raise ValueError("Bước hợp đồng không còn hợp lệ. Hãy tải lại dữ liệu.")
            if result["status"] in ("sent", "signed") and (
                not link
                or link.get("negotiation_status") != "finalized"
                or link.get("final_fee_million") is None
            ):
                raise ValueError(
                    "Cần chốt giá KOC trước khi gửi hoặc xác nhận ký hợp đồng."
                )
            if result["status"] == "signed" and not current.get("file_url"):
                raise ValueError(
                    "Cần liên kết hợp đồng đã ký. Đưa hợp đồng về bản nháp, bổ sung liên kết rồi gửi lại."
                )
    return result
