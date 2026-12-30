from kivy.clock import Clock
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

from ..state.editing import can_manage, can_toggle_task
from ..state.models import display_date, money, number, status
from ..widgets.core import (
    Action,
    Icon,
    Pill,
    Text,
    column,
    fact,
    message,
    page,
    row,
)
from ..widgets.core import info_card as entry
from ..widgets.theme import INK, LAVENDER, MINT, MUTED, PAPER, PURPLE, state_color
from . import business, collaboration, reviews


def build(app):
    body = column(spacing=16, padding=20)
    if app.notice:
        body.add_widget(Text(app.notice, bold=True))
    if app.busy:
        body.add_widget(message("Đang tải chiến dịch...", icon="refresh-cw"))
    elif app.error:
        body.add_widget(message("Chưa tải được chi tiết", app.error, "circle-alert"))
        body.add_widget(Action("Thử lại", app.reload_campaign))
    elif app.state.detail:
        data = app.state.detail
        c, finance = data["campaign"], data["finance"]
        body.add_widget(Text(c["name"], size=26, bold=True))
        body.add_widget(Pill(status(c["status"]), fill=state_color(c["status"])))
        editable = can_manage(app.state.profile, data)
        if editable and c["status"] == "draft":
            body.add_widget(
                Action("Sửa chiến dịch", lambda: app.open_campaign_editor(editing=True))
            )
        scroll = ScrollView(
            size_hint_y=None, height=dp(48), do_scroll_y=False, bar_width=0
        )
        tabs = BoxLayout(
            size_hint_x=None, spacing=dp(10), padding=[0, dp(2), dp(4), dp(4)]
        )
        tabs.bind(minimum_width=tabs.setter("width"))
        active_tab = None
        for key, text in [
            ("overview", "Tổng quan"),
            ("kocs", "KOC"),
            ("contracts", "Hợp đồng"),
            ("approvals", "Hồ sơ"),
            ("budget", "Ngân sách"),
            ("payments", "Thanh toán"),
            ("plan", "Kế hoạch"),
            ("tasks", "Công việc"),
            ("content", "Nội dung"),
            ("results", "Kết quả"),
        ]:
            button = Action(
                text,
                lambda tab=key: app.change_detail_tab(tab),
                height=40,
                size_hint_x=None,
                width=dp(108),
                font_size=sp(12),
                ink=PURPLE if app.detail_tab == key else INK,
                fill=LAVENDER if app.detail_tab == key else PAPER,
            )
            tabs.add_widget(button)
            if key == app.detail_tab:
                active_tab = button
        scroll.add_widget(tabs)
        body.add_widget(scroll)
        if active_tab:
            Clock.schedule_once(
                lambda _: scroll.scroll_to(active_tab, padding=dp(6), animate=False)
            )
        if app.detail_tab == "overview":
            body.add_widget(Text(c.get("objective") or "Chưa có mục tiêu.", size=16))
            body.add_widget(
                entry(
                    "Ngân sách",
                    [
                        ("Kế hoạch", money(c["total_budget_million"])),
                        ("Cam kết KOC", money(finance["commitment_million"])),
                        ("Chi phí khác", money(finance["expenses_million"])),
                        ("Dự phòng", money(c["reserve_budget_million"])),
                    ],
                    MINT,
                )
            )
            body.add_widget(
                fact(
                    "Thời gian",
                    f"{display_date(c.get('start_date'))} - {display_date(c.get('end_date'))}",
                )
            )
            body.add_widget(Text("Sẵn sàng triển khai", size=21, bold=True))
            for check in finance["checks"]:
                item = row(height=58)
                item.add_widget(
                    Icon("circle-check" if check["ok"] else "circle-alert", size=28)
                )
                item.add_widget(
                    Text(check["title"], size=12, pos_hint={"center_y": 0.5})
                )
                body.add_widget(item)
        elif app.detail_tab == "plan":
            kpi, plan = c.get("kpi") or {}, c.get("metadata", {}).get("planning") or {}
            for title, value in [
                ("Mục tiêu", c.get("goal_type")),
                ("Sản phẩm", plan.get("product")),
                ("Nền tảng", plan.get("platform")),
                ("Khán giả", plan.get("audience_age")),
                ("Khu vực", plan.get("region")),
                ("Lượt xem mục tiêu", number(kpi.get("target_views"))),
                ("Tương tác mục tiêu", number(kpi.get("target_engagements"))),
                ("Nội dung dự kiến", number(kpi.get("target_content_count"))),
                ("Doanh thu mục tiêu", money(c.get("target_revenue_million"))),
            ]:
                body.add_widget(fact(title, value))
            body.add_widget(Text("Brief chiến dịch", size=21, bold=True))
            body.add_widget(Text(c.get("brief") or "Chưa có brief."))
            body.add_widget(Text("Kịch bản", size=21, bold=True))
            for scenario in data["scenarios"]:
                body.add_widget(
                    entry(
                        scenario["name"],
                        [
                            (
                                "Ngân sách dự kiến",
                                money(scenario["estimated_cost_million"]),
                            ),
                            ("Định hướng", scenario.get("description")),
                        ],
                    )
                )
            if not data["scenarios"]:
                body.add_widget(Text("Chưa có phương án.", color=MUTED))
        elif app.detail_tab == "tasks":
            people = {p["id"]: p["full_name"] for p in data["members"]}
            for key, title in [
                ("tasks", "Việc cần làm"),
                ("milestones", "Mốc triển khai"),
            ]:
                body.add_widget(Text(title, size=21, bold=True))
                action = "task" if key == "tasks" else "milestone"
                if editable:
                    body.add_widget(
                        Action(
                            "Thêm công việc" if key == "tasks" else "Thêm mốc",
                            lambda prefix=action: app.open_editor(
                                f"{prefix}_save",
                                "Thêm công việc" if prefix == "task" else "Thêm mốc",
                            ),
                        )
                    )
                for task in data[key]:
                    card = entry(
                        task["title"],
                        [
                            (
                                "Trạng thái",
                                "Hoàn thành"
                                if task.get("completed_at")
                                else "Cần thực hiện",
                            ),
                            ("Hạn", display_date(task.get("due_date"))),
                            (
                                "Phụ trách",
                                people.get(task.get("assigned_to"), "Chủ chiến dịch"),
                            ),
                        ],
                    )
                    if editable:
                        card.add_widget(
                            Action(
                                "Sửa",
                                lambda record=task, prefix=action: app.open_editor(
                                    f"{prefix}_save",
                                    "Sửa công việc" if prefix == "task" else "Sửa mốc",
                                    record,
                                ),
                                fill=PAPER,
                                ink=INK,
                            )
                        )
                    if editable or (
                        key == "tasks"
                        and can_toggle_task(app.state.profile, data, task)
                    ):
                        card.add_widget(
                            Action(
                                "Cập nhật tiến độ",
                                lambda record=task, prefix=action: app.open_editor(
                                    f"{prefix}_toggle", "Cập nhật tiến độ", record
                                ),
                                fill=MINT,
                                ink=INK,
                            )
                        )
                    body.add_widget(card)
                if not data[key]:
                    body.add_widget(Text("Chưa có công việc.", color=MUTED))
            body.add_widget(Text("Điều kiện kèm theo", size=21, bold=True))
            for condition in data["conditions"]:
                body.add_widget(
                    entry(
                        condition["content"],
                        [
                            ("Trạng thái", status(condition["status"])),
                            ("Hạn", display_date(condition["due_date"])),
                            ("Báo cáo", condition.get("report_note")),
                        ],
                    )
                )
            if not data["conditions"]:
                body.add_widget(Text("Chưa có điều kiện.", color=MUTED))
        elif app.detail_tab == "content":
            business.content(app, body, entry)
        elif app.detail_tab == "results":
            business.results(app, body, entry)
        elif app.detail_tab == "approvals":
            reviews.approvals(app, body)
        elif app.detail_tab == "budget":
            reviews.budgets(app, body)
        elif app.detail_tab == "payments":
            reviews.payments(app, body)
        elif app.detail_tab == "kocs":
            collaboration.shortlist(app, body)
        elif app.detail_tab == "contracts":
            collaboration.contracts(app, body)
    return page(app, "Chi tiết", body, back=True, refresh=app.reload_campaign)
