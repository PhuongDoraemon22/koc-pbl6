"""Render the clay mobile theme with the existing in-memory API, never Supabase."""

# Configure the hidden window before importing any Kivy module.
# isort: off
from apps.mobile.scripts.mobile_editing_qa import ROOT, MemoryApi, tick, until
# isort: on

from kivy.core.window import Window
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView

from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.widgets.core import NavItem, Text


class StyleApi(MemoryApi):
    def notifications(self):
        return []


def main():
    app = MobileApp(api=StyleApi())
    output = ROOT / "test-results/mobile-clay"
    output.mkdir(parents=True, exist_ok=True)

    def shot(name, width):
        ratio = Window.width / Window.system_size[0]
        Window.size = (round(width / ratio), round(844 / ratio))
        tick(15)
        for widget in app.root.walk():
            if isinstance(widget, Label) and widget.text:
                assert widget.texture_size[1] > 0, (name, widget.text)
            if isinstance(widget, NavItem):
                assert widget.y >= 0 and widget.top <= app.root.height
                label = next(w for w in widget.children if isinstance(w, Text))
                assert label.texture_size[1] <= widget.height
        app.root.export_to_png(str(output / f"{name}-{width}.png"))

    try:
        app._run_prepare()
        tick(20)
        for width in (320, 390, 420, 768):
            shot("login", width)
        app.controls["email"].text = "mobile@qa.org"
        app.controls["password"].text = "OnlyInMemory"
        app.do_login()
        until(lambda: not app.busy and app.view == "campaigns" and app.state.page)
        for width in (320, 390, 420, 768):
            shot("campaigns", width)
        next(
            w
            for w in app.root.walk()
            if isinstance(w, NavItem)
            and any(isinstance(c, Text) and c.text == "Tài khoản" for c in w.children)
        ).dispatch("on_release")
        assert app.view == "account"
        shot("account", 390)
        app.navigate("notifications")
        until(lambda: not app.busy)
        shot("inbox-empty", 390)
        app.state.notifications = [
            {
                "title": "Thông báo kiểm tra giao diện",
                "body": "Chỉ hiển thị trong kiểm thử bằng RAM.",
                "created_at": "2026-10-30T00:00:00+00:00",
            }
        ]
        app.paint()
        shot("inbox", 390)
        app.show_campaigns()
        until(lambda: not app.busy)
        app.open_campaign(app.state.page["items"][0]["id"])
        until(lambda: not app.busy and app.state.detail)
        for tab in ("overview", "tasks", "content", "results"):
            app.change_detail_tab(tab)
            shot("detail-" + tab, 390)
        app.show_campaigns()
        until(lambda: not app.busy)
        app.busy = True
        app.paint()
        shot("loading", 320)
        app.busy, app.error = False, "Không thể kết nối trong lần kiểm tra giao diện."
        app.paint()
        shot("offline", 320)
        app.view, app.error = "login", ""
        app.paint()
        app.controls["email"].text = "mobile@qa.org"
        app.controls["password"].text = "OnlyInMemory"
        # Exercise focus, typing, and scroll-to-submit while preserving text contrast.
        app.controls["email"].focus = True
        assert list(app.controls["email"]._text_ink.rgba) == list(
            app.controls["email"].foreground_color
        )
        shot("login-filled", 390)
        scroll = next(w for w in app.root.walk() if isinstance(w, ScrollView))
        scroll.scroll_y = 0
        shot("login-submit", 320)
        print(
            "PASS: clay login, campaign list, account, inbox, detail, loading/offline, navigation and focus; 320/390/420/768 px; RAM only."
        )
    finally:
        app.stop()
        Window.close()


if __name__ == "__main__":
    main()
