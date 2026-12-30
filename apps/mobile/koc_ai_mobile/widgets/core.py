from functools import lru_cache

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import BoxShadow, Color, InstructionGroup, Line, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.properties import ListProperty, NumericProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput

from ..state.collaboration import can_browse
from .theme import (
    ASSETS,
    EDGE,
    INK,
    LAVENDER,
    MUTED,
    PAPER,
    PURPLE,
    SHADOW,
    WELL,
    WHITE,
)


def column(spacing=12, padding=0):
    box = BoxLayout(
        orientation="vertical",
        spacing=dp(spacing),
        padding=dp(padding),
        size_hint_y=None,
    )
    box.bind(minimum_height=box.setter("height"))
    return box


def row(height=48, spacing=10):
    return BoxLayout(size_hint_y=None, height=dp(height), spacing=dp(spacing))


@lru_cache(maxsize=32)
def _gradient(fill):
    """Small native texture; matching cards share the same material."""
    pixels = bytearray()
    for y in range(64):
        highlight = 0.13 * y / 63
        pixels.extend(round(255 * (c + (1 - c) * highlight)) for c in fill[:3])
        pixels.append(round(255 * fill[3]))
    texture = Texture.create(size=(1, 64), colorfmt="rgba")
    texture.blit_buffer(bytes(pixels), colorfmt="rgba", bufferfmt="ubyte")
    return texture


class Clay(InstructionGroup):
    """Soft light, contact shadow and rounded edges drawn entirely in Kivy."""

    def __init__(self, widget, fill, radius=20, depth=1, inset=False):
        super().__init__()
        self.widget, self.fill = widget, fill
        self.radius, self.depth, self.inset = dp(radius), depth, inset
        self.dark = Color(*SHADOW)
        self.add(self.dark)
        self.shadow = BoxShadow(blur_radius=dp(16), offset=(dp(3), -dp(5)))
        self.add(self.shadow)
        self.light = Color(1, 1, 1, 0.65)
        self.add(self.light)
        self.highlight = BoxShadow(blur_radius=dp(10), offset=(-dp(3), dp(3)))
        self.add(self.highlight)
        self.add(Color(1, 1, 1, 1))
        self.face = RoundedRectangle()
        self.add(self.face)
        self.inset_color = Color(*SHADOW[:3], 0.13 if inset else 0.06)
        self.add(self.inset_color)
        self.inner = BoxShadow(inset=True, blur_radius=dp(9), offset=(dp(2), -dp(3)))
        self.add(self.inner)
        self.edge_color = Color(*EDGE)
        self.add(self.edge_color)
        self.edge = Line(width=dp(0.8))
        self.add(self.edge)
        self.add(Color(1, 1, 1, 1))
        # Leave the native input's text/cursor instructions after its material.
        widget.canvas.before.insert(0, self)
        widget.bind(pos=self.draw, size=self.draw)
        self.draw()

    def draw(self, *_):
        widget = self.widget
        pressed = getattr(widget, "state", "normal") == "down"
        radius = min(self.radius, widget.height / 2, widget.width / 2)
        pos = (widget.x, widget.y - (dp(1) if pressed else 0))
        self.face.pos, self.face.size, self.face.radius = pos, widget.size, [radius]
        fill = self.fill
        if pressed:
            fill = [c * 0.96 for c in fill[:3]] + [fill[3]]
        self.face.texture = _gradient(tuple(fill))
        depth = 0 if self.inset or pressed else self.depth
        self.dark.a = SHADOW[3] * depth
        self.light.a = 0.65 * depth
        for shadow in (self.shadow, self.highlight, self.inner):
            shadow.pos, shadow.size = pos, widget.size
            shadow.border_radius = (radius,) * 4
        self.edge.rounded_rectangle = (*pos, *widget.size, radius)
        self.edge_color.rgba = (
            (*PURPLE[:3], 0.55) if getattr(widget, "focus", False) else EDGE
        )


class Text(Label):
    def __init__(self, text="", *, size=14, bold=False, color=INK, **kwargs):
        font = kwargs.pop("font_name", "Studio" if bold else "Vietnam")
        super().__init__(
            text=str(text),
            font_name=font,
            font_size=sp(size),
            bold=bold,
            color=color,
            halign="left",
            valign="middle",
            markup=False,
            size_hint_y=None,
            **kwargs,
        )
        self.bind(width=self._wrap, texture_size=self._height)
        self._wrap()

    def _wrap(self, *_):
        self.text_size = (max(dp(1), self.width), None)

    def _height(self, *_):
        self.height = max(dp(20), self.texture_size[1] + dp(4))


class Surface(BoxLayout):
    fill = ListProperty(PAPER)
    radius = NumericProperty(dp(24))
    shadow = NumericProperty(1)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.material = Clay(self, self.fill, depth=self.shadow)
        self.bind(fill=self._draw, radius=self._draw, shadow=self._draw)
        if "state" in self.properties():
            self.bind(state=self.material.draw)
        self._draw()

    def _draw(self, *_):
        self.material.fill, self.material.radius = self.fill, self.radius
        self.material.depth = self.shadow
        self.material.draw()


def card(*, fill=PAPER, padding=20, spacing=12):
    box = Surface(
        orientation="vertical",
        size_hint_y=None,
        padding=dp(padding),
        spacing=dp(spacing),
        fill=fill,
    )
    box.bind(minimum_height=box.setter("height"))
    return box


class Action(Button):
    def __init__(self, text, callback, *, fill=PURPLE, ink=WHITE, height=48, **kwargs):
        kwargs.setdefault("font_size", sp(14))
        super().__init__(
            text=text,
            font_name="Studio",
            bold=True,
            color=ink,
            disabled_color=MUTED,
            size_hint_y=None,
            height=dp(height),
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            **kwargs,
        )
        self.material = Clay(self, fill, radius=16)
        self.bind(
            state=self.material.draw, size=self._draw, on_release=lambda *_: callback()
        )
        self._draw()

    def _draw(self, *_):
        self.text_size = (max(dp(1), self.width - dp(18)), self.height)
        self.halign, self.valign = "center", "middle"


class Icon(Image):
    def __init__(self, name, *, color=INK, size=28, **kwargs):
        super().__init__(
            source=str(ASSETS / f"icons/{name}.png"),
            color=color,
            size_hint=(None, None),
            size=(dp(size), dp(size)),
            **kwargs,
        )


class IconButton(ButtonBehavior, FloatLayout):
    def __init__(self, icon, title, callback, *, fill=PAPER, ink=PURPLE, **kwargs):
        kwargs.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(size_hint=(None, None), size=(dp(44), dp(44)), **kwargs)
        self.title = title
        self._tooltip = None
        self._event = None
        self.material = Clay(self, fill, radius=15, depth=0.65)
        self.image = Icon(
            icon,
            color=ink,
            size=30,
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.add_widget(self.image)
        self.bind(
            state=self.material.draw,
            on_release=lambda *_: callback(),
            parent=self._parent,
        )

    def _parent(self, _, parent):
        Window.unbind(mouse_pos=self._hover)
        self._hide()
        if parent:
            Window.bind(mouse_pos=self._hover)

    def _hover(self, _, pos):
        if self.get_root_window() and self.collide_point(*self.to_widget(*pos)):
            if not self._event and not self._tooltip:
                self._event = Clock.schedule_once(self._show, 0.6)
        else:
            self._hide()

    def _show(self, *_):
        self._event = None
        self._tooltip = Surface(
            size_hint=(None, None),
            size=(dp(190), dp(38)),
            fill=INK,
            shadow=0,
            padding=dp(8),
            radius=dp(12),
        )
        self._tooltip.add_widget(Text(self.title, size=11, color=WHITE))
        x, y = self.to_window(self.x, self.y)
        self._tooltip.pos = (
            min(max(dp(4), x), Window.width - dp(194)),
            max(dp(4), y - dp(42)),
        )
        Window.add_widget(self._tooltip)

    def _hide(self):
        if self._event:
            self._event.cancel()
            self._event = None
        if self._tooltip:
            Window.remove_widget(self._tooltip)
            self._tooltip = None

    def dispose(self):
        Window.unbind(mouse_pos=self._hover)
        self._hide()


class Field(TextInput):
    def __init__(self, **kwargs):
        kwargs.setdefault("multiline", False)
        kwargs.setdefault("height", dp(52))
        super().__init__(
            font_name="Vietnam",
            font_size=sp(14),
            padding=[dp(15), dp(15)],
            size_hint_y=None,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=INK,
            disabled_foreground_color=MUTED,
            hint_text_color=MUTED,
            cursor_color=PURPLE,
            selection_color=(*PURPLE[:3], 0.2),
            **kwargs,
        )
        self.material = Clay(self, WELL, radius=16, inset=True)
        self.bind(focus=self.material.draw)


class ClayOption(SpinnerOption):
    def __init__(self, **kwargs):
        kwargs.setdefault("font_name", "Vietnam")
        kwargs.setdefault("font_size", sp(12))
        kwargs.setdefault("color", INK)
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", PAPER)
        kwargs.setdefault("height", dp(46))
        super().__init__(**kwargs)


class ClaySpinner(Spinner):
    def __init__(self, **kwargs):
        kwargs.setdefault("font_name", "Vietnam")
        kwargs.setdefault("font_size", sp(12))
        kwargs.setdefault("color", INK)
        kwargs.setdefault("disabled_color", MUTED)
        kwargs.setdefault("option_cls", ClayOption)
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        kwargs["background_normal"] = ""
        kwargs["background_down"] = ""
        kwargs["background_color"] = (0, 0, 0, 0)
        super().__init__(**kwargs)
        self.material = Clay(self, PAPER, radius=15, depth=0.5)
        self.bind(state=self.material.draw, size=self._wrap)
        self._wrap()

    def _wrap(self, *_):
        self.text_size = (max(dp(1), self.width - dp(16)), self.height)


# The v2 forms use these names for the same native controls.
SelectOption = ClayOption
Select = ClaySpinner


class Pill(Text):
    def __init__(self, text, *, fill=LAVENDER):
        super().__init__(text, size=11, bold=True, size_hint_x=None)
        self.halign = "center"
        self.material = Clay(self, fill, radius=10, depth=0)
        self.bind(texture_size=self._pill_size)
        self.width = dp(140)

    def _pill_size(self, *_):
        self.height = max(dp(30), self.texture_size[1] + dp(6))


class Brand(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", spacing=0, **kwargs)
        self.add_widget(Text("KOC.AI", size=26, bold=True, color=PURPLE))
        self.add_widget(Text("S T U D I O", size=8, color=MUTED))


def heading(title, subtitle=""):
    box = column(spacing=3)
    box.add_widget(Text(title, size=28, bold=True))
    if subtitle:
        box.add_widget(Text(subtitle, size=12, color=MUTED))
    return box


def message(title, body="", icon="circle-alert"):
    box = card(fill=WELL, padding=22, spacing=10)
    box.add_widget(Icon(icon, color=PURPLE, size=38))
    box.add_widget(Text(title, size=19, bold=True))
    if body:
        box.add_widget(Text(body, color=MUTED, size=13))
    return box


def fact(title, value):
    box = column(spacing=3)
    box.add_widget(Text(title, size=11, color=MUTED))
    box.add_widget(
        Text(value if value is not None and value != "" else "Chưa có", size=14)
    )
    return box


def info_card(title, fields, fill=PAPER):
    box = card(fill=fill)
    box.add_widget(Text(title, size=17, bold=True))
    for key, value in fields:
        box.add_widget(fact(key, value))
    return box


class NavItem(ButtonBehavior, Surface):
    def __init__(self, icon, text, callback, selected=False, **kwargs):
        super().__init__(
            orientation="vertical",
            fill=LAVENDER if selected else PAPER,
            radius=dp(18),
            shadow=0.4 if selected else 0,
            padding=[dp(2), dp(5)],
            spacing=0,
            **kwargs,
        )
        tint = PURPLE if selected else MUTED
        self.add_widget(Icon(icon, size=24, color=tint, pos_hint={"center_x": 0.5}))
        label = Text(text, size=10, bold=selected, color=tint)
        label.halign = "center"
        self.add_widget(label)
        self.bind(state=self.material.draw, on_release=lambda *_: callback())


def page(app, title, body, *, back=False, refresh=None, navigation=True, header=True):
    root = BoxLayout(orientation="vertical")
    if header:
        bar = BoxLayout(
            size_hint_y=None, height=dp(78), padding=[dp(20), dp(10)], spacing=dp(12)
        )
        if back:
            bar.add_widget(
                IconButton(
                    "arrow-left",
                    "Quay lại",
                    back if callable(back) else app.show_campaigns,
                    disabled=app.busy,
                )
            )
        bar.add_widget(Brand())
        if refresh:
            bar.add_widget(
                IconButton("refresh-cw", "Cập nhật dữ liệu", refresh, disabled=app.busy)
            )
        root.add_widget(bar)
    scroll = ScrollView(
        do_scroll_x=False,
        bar_width=dp(3),
        scroll_type=["bars", "content"],
        bar_color=(*PURPLE[:3], 0.35),
        bar_inactive_color=(*PURPLE[:3], 0.1),
    )
    scroll.add_widget(body)
    root.add_widget(scroll)
    if navigation:
        dock = BoxLayout(
            size_hint_y=None, height=dp(90), padding=[dp(14), dp(6), dp(14), dp(12)]
        )
        nav = Surface(padding=[dp(7), dp(6)], spacing=dp(6), radius=dp(24))
        sections = [
            ("campaigns", "Chiến dịch", "megaphone"),
            ("notifications", "Hộp thư", "bell"),
            ("account", "Tài khoản", "user-round"),
        ]
        if can_browse(app.state.profile):
            sections.insert(1, ("koc_directory", "KOC", "user-round"))
        for key, text, icon in sections:
            selected = app.view == key or (key == "campaigns" and app.view == "detail")
            selected = selected or (
                key == "koc_directory" and app.view == "koc_profile"
            )
            nav.add_widget(
                NavItem(
                    icon,
                    text,
                    lambda view=key: app.navigate(view),
                    selected=selected,
                    disabled=app.busy,
                )
            )
        dock.add_widget(nav)
        root.add_widget(dock)
    return root
