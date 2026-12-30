"""Approval, budget and payment cards using the existing mobile components."""

from ..state.models import display_date, money, number, status
from ..state.reviewing import (
    ACTION_LABELS,
    EDITABLE,
    PENDING,
    action_allowed,
    latest_packet,
    payment_issues,
    submission_issues,
)
from ..widgets.core import Action, Text, column, info_card, page
from ..widgets.theme import INK, MINT, MUTED, PAPER, YELLOW


def _people(data):
    return {r["id"]: r["full_name"] for r in data.get("members", [])}


def _button(app, parent, action, label=None, record=None, fill=PAPER):
    if action_allowed(app.state.profile, app.state.detail, action, record):
        parent.add_widget(
            Action(
                label or ACTION_LABELS[action],
                lambda: app.open_editor(action, label or ACTION_LABELS[action], record),
                fill=fill,
                ink=INK,
            )
        )


def level_title(level):
    return "Quản trị doanh nghiệp" if level == "high_level" else "Quản lý Marketing"


def request_title(kind):
    return "Bổ sung ngân sách" if kind == "add_budget" else "Chuyển từ dự phòng"


def snapshot_cards(body, snap):
    if not snap or not snap.get("campaign"):
        body.add_widget(Text("Hồ sơ chưa có bản chụp để đối chiếu.", color=MUTED))
        return
    c = snap["campaign"]
    body.add_widget(
        info_card(
            c.get("name") or "Chiến dịch",
            [
                (
                    "Ngân sách",
                    money(c.get("total_budget_million", c.get("budget_million"))),
                ),
                ("Dự phòng", money(c.get("reserve_budget_million"))),
                ("Mục tiêu", c.get("objective")),
                ("Loại mục tiêu", c.get("goal_type")),
                (
                    "Thời gian",
                    f"{display_date(c.get('start_date'))} - {display_date(c.get('end_date'))}",
                ),
                ("Doanh thu mục tiêu", money(c.get("target_revenue_million"))),
                ("Brief", c.get("brief")),
            ],
            MINT,
        )
    )
    plan, kpi = c.get("planning") or {}, c.get("kpi") or {}
    body.add_widget(
        info_card(
            "Kế hoạch & KPI trong hồ sơ",
            [
                ("Sản phẩm", plan.get("product")),
                ("Ngành hàng", plan.get("industry")),
                ("Nền tảng", plan.get("platform")),
                ("Độ tuổi khán giả", plan.get("audience_age")),
                ("Giới tính khán giả", plan.get("audience_gender")),
                ("Khu vực", plan.get("region")),
                ("Số KOC dự kiến", number(plan.get("desired_koc_count"))),
                ("Phong cách", ", ".join(plan.get("styles") or []) or c.get("tone")),
                ("Chủ đề", plan.get("topic")),
                ("Ngân sách KOC (%)", number(plan.get("koc_percent"))),
                ("Ngân sách nội dung (%)", number(plan.get("content_percent"))),
                ("Kiểm soát nội dung (%)", number(plan.get("content_control"))),
                ("Lượt xem mục tiêu", number(kpi.get("target_views"))),
                ("Tương tác mục tiêu", number(kpi.get("target_engagements"))),
                ("Đơn hàng mục tiêu", number(kpi.get("target_orders"))),
                ("ER mục tiêu (%)", number(kpi.get("target_er"))),
                ("Số nội dung dự kiến", number(kpi.get("target_content_count"))),
            ],
        )
    )
    body.add_widget(Text("KOC trong hồ sơ", size=21, bold=True))
    for k in snap.get("kocs", []):
        body.add_widget(
            info_card(
                k.get("display_name") or "KOC",
                [
                    ("Nền tảng", k.get("platform")),
                    (
                        "Nhóm",
                        {"main": "Chính", "backup": "Dự phòng", "risky": "Rủi ro"}.get(
                            k.get("group_type"), "Chưa phân nhóm"
                        ),
                    ),
                    ("Phí báo giá", money(k.get("quoted_fee_million"))),
                    ("Phí đề nghị", money(k.get("offered_fee_million"))),
                    ("Phí chốt", money(k.get("final_fee_million"))),
                    ("Ghi chú / giải trình", k.get("notes")),
                ],
            )
        )
    if not snap.get("kocs"):
        body.add_widget(Text("Chưa có KOC trong bản chụp.", color=MUTED))
    body.add_widget(Text("Chi phí khác", size=21, bold=True))
    for expense in snap.get("expenses", []):
        body.add_widget(
            info_card(
                expense.get("title") or "Chi phí",
                [
                    ("Số tiền", money(expense.get("amount_million"))),
                    ("Ngày chi", display_date(expense.get("spent_on"))),
                ],
            )
        )
    if not snap.get("expenses"):
        body.add_widget(Text("Chưa có chi phí khác trong bản chụp.", color=MUTED))
    scenario = snap.get("scenario")
    if scenario:
        body.add_widget(
            info_card(
                "Kịch bản đã chọn: " + (scenario.get("name") or ""),
                [
                    ("Định hướng", scenario.get("description")),
                    ("Chi phí dự kiến", money(scenario.get("estimated_cost_million"))),
                    ("Nguồn giả định chi phí", scenario.get("cost_source")),
                    ("Nền tảng", scenario.get("platform")),
                    ("Định dạng", scenario.get("format")),
                ],
            )
        )


def snapshot_view(app):
    body = column(spacing=16, padding=20)
    body.add_widget(Text(app.snapshot["title"], size=25, bold=True))
    body.add_widget(
        Text(
            "Đây là dữ liệu của bản hồ sơ đang xem. Việc xét duyệt dựa trên bản chụp này.",
            size=13,
            color=MUTED,
        )
    )
    snapshot_cards(body, app.snapshot["data"])
    body.add_widget(Action("Quay lại", app.close_snapshot, fill=PAPER, ink=INK))
    return page(app, "Bản hồ sơ", body, back=app.close_snapshot, navigation=False)


def approvals(app, body):
    data = app.state.detail
    people = _people(data)
    body.add_widget(Text("Hồ sơ phê duyệt", size=21, bold=True))
    if data.get("preview"):
        body.add_widget(
            Action(
                "Xem trước hồ sơ hiện tại",
                lambda: app.show_snapshot(data["preview"], "Hồ sơ chuẩn bị gửi"),
                fill=PAPER,
                ink=INK,
            )
        )
    latest = latest_packet(data)
    owner = (
        data.get("can_manage") and (app.state.profile or {}).get("role") == "marketing"
    )
    if (
        owner
        and data["campaign"].get("status") in EDITABLE
        and (not latest or latest.get("status") not in PENDING)
    ):
        issues = submission_issues(data)
        for issue in issues:
            body.add_widget(Text(issue, size=13, color=MUTED))
        body.add_widget(
            Action(
                "Gửi hồ sơ duyệt",
                lambda: app.open_editor("packet_submit", "Gửi hồ sơ duyệt"),
                fill=MINT,
                ink=INK,
                disabled=not action_allowed(app.state.profile, data, "packet_submit"),
            )
        )
    for packet in sorted(
        data.get("approvals", []), key=lambda r: r.get("packet_no", 0), reverse=True
    ):
        sla = next(
            (s for s in data.get("sla", []) if s.get("packet_id") == packet["id"]), {}
        )
        card = info_card(
            f"Hồ sơ #{packet['packet_no']}",
            [
                ("Trạng thái", status(packet["status"])),
                ("Cấp duyệt", level_title(packet.get("current_level"))),
                (
                    "Người gửi",
                    people.get(packet.get("submitted_by"), "Thành viên doanh nghiệp"),
                ),
                ("Ngày gửi", display_date(packet.get("submitted_at"))),
                ("Hạn SLA", display_date(sla.get("due_at"))),
                ("Ngày có kết quả", display_date(packet.get("resolved_at"))),
            ],
        )
        card.add_widget(
            Action(
                "Xem bản chụp đã gửi",
                lambda row=packet: app.show_snapshot(
                    row.get("snapshot"), f"Bản chụp hồ sơ #{row['packet_no']}"
                ),
                fill=PAPER,
                ink=INK,
            )
        )
        if packet.get("status") in PENDING and packet.get("snapshot") != data.get(
            "preview"
        ):
            card.add_widget(
                Text(
                    "Kế hoạch hiện tại khác bản đã gửi. Cần Marketing đối chiếu trước khi xét duyệt.",
                    size=13,
                    color=MUTED,
                )
            )
        _button(app, card, "packet_decide", "Duyệt / từ chối hồ sơ", packet, MINT)
        _button(app, card, "packet_withdraw", "Rút hồ sơ", packet)
        for decision in data.get("decisions", []):
            if decision.get("packet_id") == packet["id"]:
                card.add_widget(
                    info_card(
                        status(decision.get("decision")),
                        [
                            ("Cấp", level_title(decision.get("level"))),
                            (
                                "Người duyệt",
                                people.get(decision.get("decided_by"), "Người duyệt"),
                            ),
                            ("Lý do", decision.get("reason")),
                            (
                                "Ngày quyết định",
                                display_date(decision.get("decided_at")),
                            ),
                        ],
                        YELLOW,
                    )
                )
        body.add_widget(card)
    if not data.get("approvals"):
        body.add_widget(Text("Chưa gửi hồ sơ duyệt.", color=MUTED))
    body.add_widget(Text("Trao đổi phê duyệt", size=21, bold=True))
    for question in data.get("questions", []):
        body.add_widget(
            info_card(
                question["question"],
                [("Trả lời", question.get("answer") or "Chưa trả lời")],
            )
        )
    if not data.get("questions"):
        body.add_widget(Text("Chưa có câu hỏi.", color=MUTED))


def budgets(app, body):
    data = app.state.detail
    people = _people(data)
    body.add_widget(Text("Đề nghị ngân sách", size=21, bold=True))
    body.add_widget(
        info_card(
            "Ngân sách hiện tại",
            [
                ("Tổng kế hoạch", money(data["campaign"].get("total_budget_million"))),
                (
                    "Dự phòng còn lại",
                    money(data["campaign"].get("reserve_budget_million")),
                ),
                (
                    "Cam kết KOC",
                    money(data.get("finance", {}).get("commitment_million")),
                ),
                (
                    "Chi phí khác",
                    money(data.get("finance", {}).get("expenses_million")),
                ),
            ],
            MINT,
        )
    )
    _button(app, body, "budget_request", "Tạo đề nghị ngân sách", fill=YELLOW)
    for record in data.get("budgets", []):
        card = info_card(
            request_title(record.get("request_type")),
            [
                ("Số tiền", money(record.get("amount_million"))),
                ("Lý do đề nghị", record.get("reason")),
                ("Trạng thái", status(record.get("status"))),
                (
                    "Người đề nghị",
                    people.get(record.get("requested_by"), "Thành viên doanh nghiệp"),
                ),
                ("Ngày đề nghị", display_date(record.get("created_at"))),
                ("Người quyết định", people.get(record.get("decided_by"))),
                ("Phản hồi", record.get("decision_reason")),
                ("Ngày quyết định", display_date(record.get("decided_at"))),
            ],
        )
        _button(app, card, "budget_decide", "Duyệt / từ chối ngân sách", record, MINT)
        _button(app, card, "budget_cancel", "Rút đề nghị ngân sách", record)
        body.add_widget(card)
    if not data.get("budgets"):
        body.add_widget(Text("Chưa có đề nghị ngân sách.", color=MUTED))


def payments(app, body):
    data = app.state.detail
    kocs = {k["id"]: k for k in data.get("kocs", [])}
    body.add_widget(Text("Thanh toán KOC", size=21, bold=True))
    body.add_widget(
        Text(
            "Theo dõi và xác nhận các đợt chi đã thực hiện. App không thực hiện chuyển tiền.",
            size=13,
            color=MUTED,
        )
    )
    _button(app, body, "payment_save", "Thêm đợt thanh toán", fill=YELLOW)
    for record in data.get("payments", []):
        koc = kocs.get(record.get("campaign_koc_id"), {})
        card = info_card(
            record.get("label") or "Đợt thanh toán",
            [
                ("KOC", koc.get("display_name")),
                ("Số tiền", money(record.get("amount_million"))),
                ("Hạn thanh toán", display_date(record.get("due_date"))),
                ("Loại đợt", "Đợt cuối" if record.get("is_final") else "Đợt thường"),
                ("Trạng thái", status(record.get("status"))),
                ("Phản hồi", record.get("decision_reason")),
                ("Đã thanh toán lúc", display_date(record.get("paid_at"))),
            ],
        )
        _button(app, card, "payment_submit", record=record)
        _button(app, card, "payment_decide", "Duyệt / từ chối thanh toán", record, MINT)
        _button(app, card, "payment_paid", record=record, fill=MINT)
        if record.get("status") in (
            "planned",
            "rejected",
            "waiting_approval",
            "approved",
        ):
            action = (
                "payment_paid" if record["status"] == "approved" else "payment_submit"
            )
            for issue in payment_issues(data, record, action):
                card.add_widget(Text(issue, size=12, color=MUTED))
        body.add_widget(card)
    if not data.get("payments"):
        body.add_widget(Text("Chưa có đợt thanh toán.", color=MUTED))


def editor_summary(app, body):
    draft = app.editor
    kind, data, record = draft["kind"], draft["context"], draft["record"]
    if kind.startswith("packet_"):
        snap = (
            data.get("preview") if kind == "packet_submit" else record.get("snapshot")
        )
        c = (snap or {}).get("campaign") or {}
        body.add_widget(
            info_card(
                "Hồ sơ đang xử lý",
                [
                    ("Chiến dịch", c.get("name")),
                    (
                        "Ngân sách trong hồ sơ",
                        money(c.get("total_budget_million", c.get("budget_million"))),
                    ),
                    (
                        "Số hồ sơ",
                        number(record.get("packet_no")) if record else "Hồ sơ mới",
                    ),
                    ("Cấp duyệt", level_title(record.get("current_level"))),
                ],
                MINT,
            )
        )
        if snap:
            body.add_widget(
                Action(
                    "Xem toàn bộ bản hồ sơ",
                    lambda: app.show_snapshot(snap, "Bản hồ sơ đang xử lý"),
                    fill=PAPER,
                    ink=INK,
                )
            )
    if kind.startswith("budget_"):
        fields = [
            (
                "Tổng ngân sách hiện tại",
                money(data["campaign"].get("total_budget_million")),
            ),
            ("Dự phòng còn lại", money(data["campaign"].get("reserve_budget_million"))),
        ]
        if record:
            fields += [
                ("Loại đề nghị", request_title(record.get("request_type"))),
                ("Số tiền đề nghị", money(record.get("amount_million"))),
                ("Lý do đề nghị", record.get("reason")),
            ]
        body.add_widget(info_card("Thông tin ngân sách", fields, MINT))
        if kind == "budget_request":
            body.add_widget(
                Text(
                    "Chuyển từ dự phòng giữ nguyên tổng ngân sách; bổ sung ngân sách chỉ có hiệu lực sau khi được duyệt.",
                    size=13,
                    color=MUTED,
                )
            )
    if kind.startswith("payment_"):
        koc = next(
            (
                r
                for r in data.get("kocs", [])
                if r["id"] == record.get("campaign_koc_id")
            ),
            {},
        )
        if record:
            body.add_widget(
                info_card(
                    record.get("label") or "Đợt thanh toán",
                    [
                        ("KOC", koc.get("display_name")),
                        ("Số tiền", money(record.get("amount_million"))),
                        ("Hạn thanh toán", display_date(record.get("due_date"))),
                        (
                            "Loại đợt",
                            "Đợt cuối" if record.get("is_final") else "Đợt thường",
                        ),
                        ("Trạng thái", status(record.get("status"))),
                    ],
                    MINT,
                )
            )
        rules = data.get("rules") or [{}]
        body.add_widget(
            Text(
                "Ngưỡng cần duyệt thanh toán: "
                + money(rules[0].get("payment_approval_threshold_million", 10))
                + ". Khoản dưới ngưỡng được xử lý theo chính sách khi gửi.",
                size=13,
                color=MUTED,
            )
        )
        if kind == "payment_paid":
            body.add_widget(
                Text(
                    "Chỉ xác nhận khi đã thực hiện thanh toán. Thao tác này ghi nhận trạng thái, không chuyển tiền.",
                    bold=True,
                    size=13,
                )
            )
