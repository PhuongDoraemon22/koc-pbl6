from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.checkbox import CheckBox
from kivy.uix.widget import Widget

from ..state.models import STATUSES, display_date, money
from ..widgets.core import (
    Action,
    ClaySpinner,
    Field,
    Icon,
    IconButton,
    Pill,
    SelectOption,
    Surface,
    Text,
    column,
    fact,
    heading,
    message,
    page,
    row,
)
from ..widgets.theme import MUTED, PURPLE, state_color


class CampaignCard(ButtonBehavior, Surface):
    def __init__(self, campaign, callback):
        super().__init__(
            orientation="vertical", size_hint_y=None, padding=dp(20), spacing=dp(12)
        )
        self.bind(minimum_height=self.setter("height"))
        self.campaign = campaign
        self.bind(on_release=lambda *_: callback(campaign["id"]))
        head = row(height=44)
        head.add_widget(
            Icon("megaphone", color=PURPLE, size=34, pos_hint={"center_y": 0.5})
        )
        head.add_widget(Widget())
        head.add_widget(
            Pill(
                STATUSES.get(campaign["status"], "Chưa cập nhật"),
                fill=state_color(campaign["status"]),
            )
        )
        self.add_widget(head)
        self.add_widget(Text(campaign["name"], size=20, bold=True))
        if campaign.get("objective"):
            self.add_widget(Text(campaign["objective"], color=MUTED, size=12))
        self.add_widget(
            fact("Ngân sách kế hoạch", money(campaign.get("total_budget_million")))
        )
        self.add_widget(
            Text(
                f"{display_date(campaign.get('start_date'))} - {display_date(campaign.get('end_date'))}",
                size=12,
                color=MUTED,
            )
        )
        foot = row(height=28)
        foot.add_widget(Text("Xem chiến dịch", size=12, bold=True, color=PURPLE))
        foot.add_widget(Icon("arrow-right", color=PURPLE, size=24))
        self.add_widget(foot)


class StatusOption(SelectOption):
    pass


def build(app):
    filters, data = app.state.filters, app.state.page
    body = column(spacing=16, padding=20)
    body.add_widget(heading("Chiến dịch", "Cùng biến ý tưởng thành dấu ấn."))
    if app.can_create_campaign():
        create = Action("Tạo chiến dịch", app.open_campaign_editor, disabled=app.busy)
        app.controls["create_campaign"] = create
        body.add_widget(create)
    search = row(height=52)
    field = Field(
        text=filters.search, hint_text="Tìm tên chiến dịch...", disabled=app.busy
    )
    app.controls["search"] = field
    search.add_widget(field)

    def find():
        app.search_campaigns(field.text)

    search.add_widget(IconButton("search", "Tìm chiến dịch", find, disabled=app.busy))
    field.bind(on_text_validate=lambda *_: find())
    body.add_widget(search)
    controls = row(height=44)
    values = {
        "Tất cả trạng thái": "",
        **{
            title: code
            for code, title in STATUSES.items()
            if code
            in (
                "draft",
                "planning",
                "koc_search",
                "shortlisted",
                "negotiating",
                "waiting_approval",
                "waiting_high_approval",
                "approved",
                "running",
                "completed",
                "analyzed",
                "closed",
                "revision_required",
                "rejected",
            )
        },
    }
    selected = next(
        (title for title, code in values.items() if code == filters.status),
        "Tất cả trạng thái",
    )
    spinner = ClaySpinner(
        text=selected,
        values=list(values),
        disabled=app.busy,
    )
    spinner.bind(text=lambda _, text: app.filter_campaigns(status=values[text]))
    app.controls["status"] = spinner
    controls.add_widget(spinner)
    if app.state.profile.get("role") == "marketing":
        check = CheckBox(
            active=filters.owned,
            size_hint_x=None,
            width=dp(34),
            color=PURPLE,
            disabled=app.busy,
        )
        check.bind(active=lambda _, value: app.filter_campaigns(owned=value))
        controls.add_widget(check)
        controls.add_widget(Text("Của tôi", size=12, size_hint_x=None, width=dp(48)))
        app.controls["owned"] = check
    body.add_widget(controls)
    if app.busy:
        body.add_widget(message("Đang tải chiến dịch...", icon="refresh-cw"))
    elif app.error:
        body.add_widget(message("Chưa tải được chiến dịch", app.error, "wifi-off"))
        body.add_widget(Action("Thử lại", app.load_campaigns))
    else:
        body.add_widget(
            Text(
                f"{data.get('total', 0)} chiến dịch trong danh sách",
                size=12,
                color=MUTED,
            )
        )
        if not data.get("items"):
            body.add_widget(message("Chưa có chiến dịch phù hợp", icon="megaphone"))
        for campaign in data.get("items", []):
            body.add_widget(CampaignCard(campaign, app.open_campaign))
        if data.get("total", 0) > filters.page_size:
            pages = max(1, (data["total"] + filters.page_size - 1) // filters.page_size)
            pagination = row()
            pagination.add_widget(
                IconButton(
                    "chevron-left",
                    "Trang trước",
                    lambda: app.change_page(-1),
                    disabled=filters.page <= 1,
                )
            )
            pagination.add_widget(Text(f"Trang {filters.page}/{pages}", size=12))
            pagination.add_widget(
                IconButton(
                    "chevron-right",
                    "Trang sau",
                    lambda: app.change_page(1),
                    disabled=filters.page >= pages,
                )
            )
            body.add_widget(pagination)
    return page(app, "KOC.AI Studio", body, refresh=app.load_campaigns)
