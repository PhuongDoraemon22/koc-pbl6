from ..state.models import ROLES, display_date
from ..widgets.core import (
    Action,
    Icon,
    Text,
    card,
    column,
    fact,
    heading,
    message,
    page,
    row,
)
from ..widgets.theme import INK, LAVENDER, MUTED, PINK, PURPLE


def build(app):
    profile = app.state.profile
    body = column(spacing=18, padding=22)
    body.add_widget(heading("Tài khoản", "Góc riêng của bạn trong Studio."))
    identity = card(fill=LAVENDER)
    identity.add_widget(Icon("user-round", size=46, color=PURPLE))
    identity.add_widget(
        Text(profile.get("full_name") or "Tài khoản của bạn", size=24, bold=True)
    )
    identity.add_widget(Text(ROLES.get(profile.get("role"), ""), size=12, color=MUTED))
    body.add_widget(identity)
    info = card(spacing=18)
    for title, value in [
        ("Họ và tên", profile.get("full_name")),
        ("Email", profile.get("email")),
        ("Vai trò", ROLES.get(profile.get("role"))),
        ("Trạng thái", "Đang hoạt động" if profile.get("is_active") else "Tạm khóa"),
        ("Máy chủ", app.api_config.api_url),
    ]:
        info.add_widget(fact(title, value))
    body.add_widget(info)
    body.add_widget(
        Action(
            "Đang đăng xuất..." if app.busy else "Đăng xuất",
            app.logout,
            fill=PINK,
            ink=INK,
            disabled=app.busy,
        )
    )
    return page(app, "KOC.AI Studio", body)


def inbox(app):
    body = column(spacing=16, padding=20)
    body.add_widget(heading("Hộp thư", "Những cập nhật để cả đội luôn kết nối."))
    if app.busy:
        body.add_widget(message("Đang tải thông báo...", icon="refresh-cw"))
    elif app.error:
        body.add_widget(message("Chưa tải được thông báo", app.error, "wifi-off"))
        body.add_widget(Action("Thử lại", app.load_notifications))
    elif not app.state.notifications:
        body.add_widget(message("Chưa có thông báo", icon="bell"))
    else:
        for notice in app.state.notifications:
            item = card(spacing=10)
            top = row(height=32)
            top.add_widget(Icon("bell", size=30, color=PURPLE))
            top.add_widget(
                Text(display_date(notice.get("created_at")), size=11, color=MUTED)
            )
            item.add_widget(top)
            item.add_widget(Text(notice["title"], size=19, bold=True))
            item.add_widget(Text(notice.get("body") or "", size=13, color=MUTED))
            body.add_widget(item)
    return page(app, "KOC.AI Studio", body, refresh=app.load_notifications)
