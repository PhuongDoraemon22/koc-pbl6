"""Mobile form contracts. No backend imports, credentials or database access."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from .collaboration import (
    COLLAB_ACTIONS,
    GROUPS,
    contract_stages,
    latest_contract,
    link_record,
    validate_collaboration,
)
from .reviewing import REVIEW_ACTIONS, validate_review


def today():
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()


@dataclass(frozen=True)
class Input:
    key: str
    label: str
    kind: str = "text"
    required: bool = False
    minimum: object = None
    maximum: object = None
    choices: tuple = ()


PLATFORMS = tuple((v, v) for v in ("TikTok", "Instagram", "YouTube", "Facebook"))


def can_manage(profile, data):
    campaign = data.get("campaign") or {}
    return bool(
        profile
        and profile.get("is_active")
        and profile.get("company_id")
        and profile.get("role") == "marketing"
        and campaign.get("owner_id") == profile.get("id")
        and data.get("can_manage")
        and campaign.get("status") != "closed"
    )


def can_toggle_task(profile, data, task):
    return bool(
        profile
        and profile.get("is_active")
        and profile.get("company_id")
        and profile.get("role") == "marketing"
        and data.get("campaign", {}).get("status") != "closed"
        and (can_manage(profile, data) or task.get("assigned_to") == profile.get("id"))
    )


def specs(kind, context):
    """Steps share the existing mobile controls and backend field names."""
    brands = ((None, "Chưa chọn thương hiệu"),) + tuple(
        (r["id"], r["name"]) for r in context.get("brands", [])
    )
    kocs = ((None, "Chưa phân công KOC"),) + tuple(
        (r["id"], r["display_name"]) for r in context.get("kocs", [])
    )
    if kind in COLLAB_ACTIONS:
        fields = []
        if kind == "shortlist_save":
            fields = [
                Input("group_type", "Nhóm shortlist *", "select", True, choices=GROUPS),
                Input(
                    "notes", "Ghi chú / giải trình nhóm rủi ro", "long", maximum=3000
                ),
            ]
        elif kind in ("offer_add", "fee_finalize"):
            fields = [
                Input(
                    "amount_million",
                    "Số tiền (triệu đồng) *",
                    "money",
                    True,
                    Decimal("0.01"),
                    100000000,
                )
            ]
            if kind == "offer_add":
                fields = [
                    Input(
                        "from_party",
                        "Bên đưa giá *",
                        "select",
                        True,
                        choices=(
                            ("koc", "KOC báo giá"),
                            ("company", "Doanh nghiệp đề nghị"),
                        ),
                    ),
                    *fields,
                    Input("deliverables", "Nội dung bàn giao *", "long", True, 1, 3000),
                    Input("deadline", "Hạn bàn giao", "date"),
                    Input("note", "Ghi chú", "long", maximum=3000),
                ]
        elif kind == "contract_save":
            fields = [
                Input("deliverables", "Nội dung bàn giao *", "long", True, 1, 6000),
                Input(
                    "usage_channels",
                    "Kênh sử dụng (mỗi dòng một kênh) *",
                    "channels",
                    True,
                ),
                Input(
                    "usage_months", "Thời hạn sử dụng (tháng) *", "int", True, 1, 120
                ),
                Input("exclusive_industry", "Độc quyền ngành hàng", "bool"),
                Input("file_url", "Liên kết hợp đồng (HTTPS)", "url", maximum=2000),
            ]
        elif kind == "contract_stage":
            fields = [
                Input(
                    "status",
                    "Bước tiếp theo *",
                    "select",
                    True,
                    choices=contract_stages(context.get("_collab_record")),
                )
            ]
        fields.append(
            Input("_confirmed", "Tôi đã kiểm tra và xác nhận thông tin", "bool")
        )
        return [("Hợp tác KOC", fields)]
    if kind in REVIEW_ACTIONS:
        fields = []
        if kind.endswith("_decide"):
            decisions = (("approve", "Phê duyệt"), ("reject", "Từ chối"))
            if kind == "packet_decide":
                decisions += (("request_revision", "Yêu cầu chỉnh sửa"),)
            fields = [
                Input("decision", "Quyết định *", "select", True, choices=decisions),
                Input(
                    "reason",
                    "Ghi chú / lý do (bắt buộc khi từ chối hoặc yêu cầu sửa)",
                    "long",
                    maximum=3000,
                ),
            ]
        elif kind == "budget_request":
            fields = [
                Input(
                    "request_type",
                    "Loại đề nghị *",
                    "select",
                    True,
                    choices=(
                        ("add_budget", "Bổ sung ngân sách"),
                        ("move_from_reserve", "Chuyển từ dự phòng"),
                    ),
                ),
                Input(
                    "amount_million",
                    "Số tiền (triệu đồng) *",
                    "money",
                    True,
                    Decimal("0.01"),
                    100000000,
                ),
                Input("reason", "Lý do đề nghị *", "long", True, 3, 3000),
            ]
        elif kind == "payment_save":
            fields = [
                Input("campaign_koc_id", "KOC *", "select", True, choices=kocs[1:]),
                Input("label", "Tên đợt thanh toán *", required=True, maximum=300),
                Input(
                    "amount_million",
                    "Số tiền (triệu đồng) *",
                    "money",
                    True,
                    Decimal("0.01"),
                    100000000,
                ),
                Input("due_date", "Hạn thanh toán *", "date", True),
                Input("is_final", "Đây là đợt thanh toán cuối", "bool"),
            ]
        fields.append(
            Input(
                "_confirmed", "Tôi đã kiểm tra thông tin và xác nhận thao tác", "bool"
            )
        )
        return [("Xác nhận", fields)]
    if kind == "campaign":
        return [
            (
                "Thông tin",
                [
                    Input("brand_id", "Thương hiệu", "select", choices=brands),
                    Input(
                        "name",
                        "Tên chiến dịch *",
                        required=True,
                        minimum=2,
                        maximum=160,
                    ),
                    Input("product", "Sản phẩm *", required=True, maximum=300),
                    Input("industry", "Ngành hàng *", required=True, maximum=100),
                    Input("platform", "Nền tảng", "select", choices=PLATFORMS),
                    Input("objective", "Mục tiêu chiến dịch *", "long", True, 3, 2000),
                    Input(
                        "goal_type",
                        "Loại mục tiêu *",
                        required=True,
                        minimum=2,
                        maximum=100,
                    ),
                    Input("start_date", "Ngày bắt đầu *", "date", True),
                    Input("end_date", "Ngày kết thúc *", "date", True),
                ],
            ),
            (
                "Đối tượng & nội dung",
                [
                    Input("audience_age", "Độ tuổi khán giả", maximum=100),
                    Input("audience_gender", "Giới tính khán giả", maximum=50),
                    Input("region", "Khu vực", maximum=150),
                    Input("topic", "Chủ đề", maximum=500),
                    Input("styles", "Phong cách (mỗi dòng một phong cách)", "lines"),
                    Input(
                        "content_control",
                        "Mức kiểm soát nội dung (%)",
                        "int",
                        True,
                        0,
                        100,
                    ),
                    Input("brief", "Brief chiến dịch", "long", maximum=12000),
                ],
            ),
            (
                "Ngân sách",
                [
                    Input(
                        "total_budget_million",
                        "Tổng ngân sách (triệu đồng) *",
                        "money",
                        True,
                        Decimal("0.01"),
                        100000000,
                    ),
                    *(
                        [Input("_reallocate", "Cập nhật phân bổ ngân sách", "bool")]
                        if context.get("campaign")
                        else []
                    ),
                    Input("koc_percent", "Ngân sách KOC (%)", "int", True, 0, 100),
                    Input(
                        "content_percent", "Ngân sách nội dung (%)", "int", True, 0, 100
                    ),
                ],
            ),
            (
                "KPI kế hoạch",
                [
                    Input(
                        "target_views",
                        "Lượt xem mục tiêu",
                        "int",
                        minimum=0,
                        maximum=2147483647,
                    ),
                    Input(
                        "target_engagements",
                        "Tương tác mục tiêu",
                        "int",
                        minimum=0,
                        maximum=2147483647,
                    ),
                    Input(
                        "target_orders",
                        "Đơn hàng mục tiêu",
                        "int",
                        minimum=0,
                        maximum=2147483647,
                    ),
                    Input(
                        "target_er",
                        "ER mục tiêu (%)",
                        "decimal",
                        minimum=0,
                        maximum=100,
                    ),
                    Input(
                        "desired_koc_count",
                        "Số KOC dự kiến",
                        "int",
                        minimum=1,
                        maximum=1000,
                    ),
                    Input(
                        "target_content_count",
                        "Số nội dung dự kiến *",
                        "int",
                        True,
                        1,
                        10000,
                    ),
                    Input(
                        "target_revenue_million",
                        "Doanh thu mục tiêu (triệu đồng)",
                        "money",
                        minimum=0,
                        maximum=100000000,
                    ),
                ],
            ),
        ]
    if kind in ("task_save", "milestone_save"):
        fields = [
            Input(
                "title",
                "Tên công việc *" if kind == "task_save" else "Tên mốc *",
                required=True,
                maximum=300,
            ),
            Input("due_date", "Hạn hoàn thành", "date"),
        ]
        if kind == "task_save":
            fields.append(
                Input(
                    "assigned_to",
                    "Người phụ trách",
                    "select",
                    choices=(
                        (None, "Chủ chiến dịch"),
                        *(
                            (r["id"], r["full_name"])
                            for r in context.get("members", [])
                            if r.get("role") == "marketing"
                        ),
                    ),
                )
            )
        return [("Công việc", fields)]
    if kind in ("task_toggle", "milestone_toggle"):
        return [("Tiến độ", [Input("done", "Đã hoàn thành", "bool")])]
    if kind == "content_save":
        return [
            (
                "Nội dung & lịch đăng",
                [
                    Input("title", "Tiêu đề *", required=True, maximum=300),
                    Input("campaign_koc_id", "KOC phụ trách", "select", choices=kocs),
                    Input("platform", "Nền tảng", "select", choices=PLATFORMS),
                    Input("brief", "Brief", "long", maximum=6000),
                    Input("caption", "Caption", "long", maximum=6000),
                    Input(
                        "file_url", "Liên kết bản nội dung (HTTPS)", "url", maximum=2000
                    ),
                    Input("publish_date", "Ngày đăng", "date"),
                    Input("publish_time", "Giờ đăng (giờ Việt Nam)", "time"),
                ],
            )
        ]
    if kind == "content_stage":
        return [
            (
                "Xác nhận nội dung",
                [
                    *(
                        [
                            Input(
                                "published_url",
                                "Liên kết bài đã đăng (HTTPS) *",
                                "url",
                                True,
                                maximum=2000,
                            )
                        ]
                        if context.get("stage") == "published"
                        else []
                    ),
                ],
            )
        ]
    if kind in ("actual_save", "performance_add"):
        return [
            (
                "Kỳ đo & nguồn",
                [
                    *(
                        [
                            Input(
                                "campaign_koc_id",
                                "KOC *",
                                "select",
                                True,
                                choices=kocs[1:],
                            )
                        ]
                        if kind == "performance_add"
                        else []
                    ),
                    Input("measured_from", "Đo từ ngày *", "date", True),
                    Input("measured_to", "Đo đến ngày *", "date", True),
                    Input("source", "Nguồn số liệu *", "long", True, 3, 2000),
                ],
            ),
            (
                "Số liệu thực tế",
                [
                    *(
                        Input(key, label, "int", minimum=0, maximum=2147483647)
                        for key, label in (
                            ("views", "Lượt xem"),
                            ("engagements", "Tổng tương tác"),
                            ("likes", "Lượt thích"),
                            ("comments", "Bình luận"),
                            ("shares", "Chia sẻ"),
                            ("saves", "Lượt lưu"),
                            ("clicks", "Lượt nhấp"),
                            ("orders", "Đơn hàng"),
                        )
                    ),
                    Input(
                        "revenue_million",
                        "Doanh thu (triệu đồng)",
                        "money",
                        minimum=0,
                        maximum=100000000,
                    ),
                    Input(
                        "cost_million",
                        "Chi phí (triệu đồng)",
                        "money",
                        minimum=0,
                        maximum=100000000,
                    ),
                    Input(
                        "attribution_method",
                        "Phương pháp quy nguồn doanh thu",
                        "select",
                        choices=(
                            (None, "Chưa xác định"),
                            ("unknown", "Không xác định"),
                            ("utm", "UTM"),
                            ("coupon", "Mã giảm giá"),
                            ("affiliate", "Tiếp thị liên kết"),
                        ),
                    ),
                    *(
                        [Input("note", "Ghi chú", "long", maximum=3000)]
                        if kind == "performance_add"
                        else []
                    ),
                ],
            ),
        ]
    raise ValueError("Biểu mẫu chưa được hỗ trợ.")


def initial_values(kind, context, record=None):
    values = {
        f.key: False if f.kind == "bool" else ""
        for _, fields in specs(kind, context)
        for f in fields
    }
    if kind in COLLAB_ACTIONS:
        link = link_record(context, record, kind)
        if kind == "shortlist_save":
            values.update(
                group_type=(link or {}).get("group_type", "main"),
                notes=(link or {}).get("notes") or "",
            )
        elif kind == "offer_add":
            values["from_party"] = ""
        elif kind == "fee_finalize":
            values["amount_million"] = (link or {}).get("final_fee_million") or ""
        elif kind == "contract_save":
            contract = latest_contract(context, (link or {}).get("id")) or {}
            for key in values:
                if key in contract:
                    values[key] = deepcopy(contract[key])
            if not contract:
                values.update(
                    usage_months="", usage_channels=[], exclusive_industry=False
                )
        return values
    if kind == "campaign":
        values.update(
            platform="TikTok",
            goal_type="Tăng nhận diện",
            audience_age="18-25",
            audience_gender="Tất cả",
            region="Việt Nam",
            koc_percent=70,
            content_percent=15,
            content_control=50,
            target_content_count=3,
            start_date=today().isoformat(),
            end_date=today().isoformat(),
            styles=["Tự nhiên"],
        )
        c = context.get("campaign") or {}
        if c:
            planning, kpi = (
                c.get("metadata", {}).get("planning", {}) or {},
                c.get("kpi") or {},
            )
            for source in (c, planning, kpi):
                values.update(
                    {k: deepcopy(v) for k, v in source.items() if k in values}
                )
            values["styles"] = planning.get(
                "styles", [c["tone"]] if c.get("tone") else []
            )
            values["_reallocate"] = False
            if not values["industry"]:
                values["industry"] = next(
                    (
                        b.get("industry", "")
                        for b in context.get("brands", [])
                        if b["id"] == c.get("brand_id")
                    ),
                    "",
                )
    elif kind == "content_save":
        values["platform"] = (
            context.get("campaign", {})
            .get("metadata", {})
            .get("planning", {})
            .get("platform", "TikTok")
        )
    elif kind in ("actual_save", "performance_add"):
        values.update(
            measured_from=today().isoformat(), measured_to=today().isoformat()
        )
    if record:
        values.update({k: deepcopy(v) for k, v in record.items() if k in values})
        if kind.endswith("_toggle"):
            values["done"] = bool(record.get("completed_at"))
    if kind in REVIEW_ACTIONS:
        values["_confirmed"] = False
        if kind.endswith("_decide"):
            values.update(decision="", reason="")
        if kind == "budget_request":
            values["request_type"] = "add_budget"
    return values


def convert(field, raw):
    label = field.label.rstrip(" *")
    value = str(raw).strip() if raw is not None else ""
    if field.kind == "bool":
        return bool(raw)
    if field.kind == "select":
        if field.required and raw in (None, ""):
            raise ValueError(f"Hãy chọn {label.lower()}.")
        if raw not in [key for key, _ in field.choices] and raw not in (None, ""):
            raise ValueError(
                f"{label}: lựa chọn không còn hợp lệ. Hãy tải dữ liệu mới."
            )
        return raw or None
    if not value:
        if field.required:
            raise ValueError(f"Vui lòng nhập {label.lower()}.")
        return (
            []
            if field.kind in ("lines", "channels")
            else ""
            if field.kind in ("text", "long", "url")
            else None
        )
    if field.kind in ("date", "time"):
        try:
            if field.kind == "date":
                return (
                    datetime.strptime(value, "%d/%m/%Y").date()
                    if "/" in value
                    else date.fromisoformat(value)
                ).isoformat()
            return time.fromisoformat(value).isoformat(timespec="seconds")
        except ValueError:
            raise ValueError(
                f"{label}: dùng dd/mm/yyyy hoặc yyyy-mm-dd."
                if field.kind == "date"
                else f"{label}: dùng HH:MM."
            ) from None
    if field.kind in ("int", "money", "decimal"):
        precision = 0 if field.kind == "int" else 2 if field.kind == "money" else 3
        try:
            amount = Decimal(value.replace(",", "."))
            if not amount.is_finite() or amount != amount.quantize(
                Decimal(1).scaleb(-precision)
            ):
                raise InvalidOperation
        except (ValueError, InvalidOperation):
            raise ValueError(
                f"{label}: nhập số hợp lệ, tối đa {precision} chữ số thập phân; không phân tách hàng nghìn."
            ) from None
        if (field.minimum is not None and amount < field.minimum) or (
            field.maximum is not None and amount > field.maximum
        ):
            raise ValueError(f"{label}: phải từ {field.minimum} đến {field.maximum}.")
        return int(amount) if field.kind == "int" else str(amount)
    if field.kind in ("lines", "channels"):
        lines = [
            s.strip()
            for s in (raw if isinstance(raw, list) else value.splitlines())
            if s.strip()
        ]
        maximum = 10 if field.kind == "channels" else 8
        if len(lines) > maximum or any(len(s) > 80 for s in lines):
            raise ValueError(f"Tối đa {maximum} dòng, mỗi dòng tối đa 80 ký tự.")
        if field.kind == "channels" and (not lines or len(set(lines)) != len(lines)):
            raise ValueError("Cần ít nhất một kênh sử dụng và không nhập trùng kênh.")
        return lines
    if field.maximum is not None and len(value) > field.maximum:
        raise ValueError(f"{label}: tối đa {field.maximum} ký tự.")
    if field.minimum is not None and len(value) < field.minimum:
        raise ValueError(f"{label}: cần ít nhất {field.minimum} ký tự.")
    if field.kind == "url":
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or any(c.isspace() for c in value)
        ):
            raise ValueError(f"{label}: nhập liên kết HTTPS hợp lệ.")
    return value


def payload(kind, values, context, record=None):
    result = {
        f.key: convert(f, values.get(f.key))
        for _, fields in specs(kind, context)
        for f in fields
    }
    if kind in COLLAB_ACTIONS:
        return validate_collaboration(kind, result, context, record)
    if kind == "campaign":
        reallocate = result.pop("_reallocate", True)
        if result["end_date"] < result["start_date"]:
            raise ValueError("Ngày kết thúc không được trước ngày bắt đầu.")
        if result["koc_percent"] + result["content_percent"] > 100:
            raise ValueError(
                "Tổng tỷ lệ ngân sách KOC và nội dung không được vượt 100%."
            )
        if context.get("campaign"):
            result["preserve_allocation"] = not reallocate
            if not reallocate and Decimal(result["total_budget_million"]) != Decimal(
                str(context["campaign"]["total_budget_million"])
            ):
                raise ValueError(
                    "Bạn đã đổi tổng ngân sách. Hãy bật Cập nhật phân bổ ngân sách và kiểm tra tỷ lệ trước khi lưu."
                )
        return result
    if record and kind not in ("actual_save", "performance_add"):
        result["id"] = record["id"]
    if kind in REVIEW_ACTIONS:
        return validate_review(kind, result, context)
    if kind == "content_stage":
        result["status"] = context["stage"]
    if kind in ("actual_save", "performance_add"):
        if not result["measured_from"] <= result["measured_to"] <= today().isoformat():
            raise ValueError("Kỳ đo phải theo thứ tự và không được ở tương lai.")
        metrics = (
            "views",
            "engagements",
            "likes",
            "comments",
            "shares",
            "saves",
            "clicks",
            "orders",
            "revenue_million",
            "cost_million",
        )
        if all(result[k] is None for k in metrics):
            raise ValueError("Cần ít nhất một số liệu đã đo. Để trống số chưa biết.")
        parts = [result[k] for k in ("likes", "comments", "shares", "saves")]
        if all(v is not None for v in parts):
            total = sum(parts)
            if total > 2147483647 or result["engagements"] not in (None, total):
                raise ValueError(
                    "Tổng tương tác phải bằng lượt thích + bình luận + chia sẻ + lưu."
                )
            result["engagements"] = total
    return result
