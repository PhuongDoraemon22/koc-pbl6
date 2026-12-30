from kivy.metrics import dp, sp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.widget import Widget

from ..widgets.core import (
    Action,
    Brand,
    Field,
    IconButton,
    Surface,
    Text,
    card,
    column,
    page,
    row,
)
from ..widgets.theme import ASSETS, ERROR, LAVENDER, MUTED, PINK, PURPLE


def build(app):
    body = column(spacing=20, padding=20)
    top = row(height=58)
    top.add_widget(Brand())
    top.add_widget(
        IconButton(
            "settings", "Máy chủ kết nối", app.show_server_settings, disabled=app.busy
        )
    )
    body.add_widget(top)
    welcome = Surface(size_hint_y=None, height=dp(206), fill=LAVENDER, padding=dp(16))
    art = FloatLayout()
    copy = column(spacing=6)
    copy.size_hint_x = 0.60
    copy.pos_hint = {"x": 0, "top": 1}
    copy.add_widget(Text("GÓC SÁNG TẠO CỦA BẠN", size=8, color=PURPLE))
    title = Text("Một góc riêng.\nNhiều ý tưởng hay.", size=22, bold=True)
    copy.add_widget(title)
    welcome.bind(
        width=lambda _, width: setattr(
            title, "font_size", sp(min(25, max(20, (width / dp(1) - 32) * 0.075)))
        )
    )
    copy.add_widget(Text("Tìm đúng người,\ncùng kể chuyện.", size=11, color=MUTED))
    art.add_widget(
        Image(
            source=str(ASSETS / "images/clay-creator-v1.png"),
            size_hint=(0.62, 1.05),
            pos_hint={"right": 1.06, "y": -0.05},
            fit_mode="contain",
        )
    )
    art.add_widget(copy)
    welcome.add_widget(art)
    body.add_widget(welcome)
    form = card(padding=22, spacing=12)
    form.add_widget(Text("Đăng nhập", size=30, bold=True))
    form.add_widget(
        Text("Chào bạn trở lại. Ý tưởng hay đang chờ!", size=12, color=MUTED)
    )
    email = Field(
        text=app.login_email,
        hint_text="ten@congty.vn",
        input_type="mail",
        disabled=app.busy,
    )
    password = Field(hint_text="Nhập mật khẩu", password=True, disabled=app.busy)
    app.controls.update(email=email, password=password)
    form.add_widget(Text("Email doanh nghiệp", size=12, bold=True))
    form.add_widget(email)
    form.add_widget(Text("Mật khẩu", size=12, bold=True))
    password_row = row(height=52)
    password_row.add_widget(password)

    def reveal():
        password.password = not password.password
        eye.image.source = str(
            ASSETS / f"icons/{'eye' if password.password else 'eye-off'}.png"
        )

    eye = IconButton("eye", "Hiện hoặc ẩn mật khẩu", reveal, disabled=app.busy)
    password_row.add_widget(eye)
    form.add_widget(password_row)
    email.bind(on_text_validate=lambda *_: setattr(password, "focus", True))
    password.bind(on_text_validate=lambda *_: app.do_login())
    if app.error:
        error = card(fill=PINK, padding=12, spacing=0)
        error.add_widget(Text(app.error, color=ERROR, size=12))
        form.add_widget(error)
    if app.notice:
        form.add_widget(Text(app.notice, size=12, color=MUTED))
    button = Action(
        "Đang đăng nhập..." if app.busy else "Đăng nhập",
        app.do_login,
        disabled=app.busy,
    )
    app.controls["login"] = button
    form.add_widget(Widget(size_hint_y=None, height=dp(2)))
    form.add_widget(button)
    form.add_widget(Text("Một không gian. Cả hành trình.", size=11, color=MUTED))
    body.add_widget(form)
    footer = Text("Ý tưởng đẹp.  Kết nối hay.", size=11, color=MUTED)
    footer.halign = "center"
    body.add_widget(footer)
    return page(app, "KOC.AI Studio", body, navigation=False, header=False)
