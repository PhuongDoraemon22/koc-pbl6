"""Scrollable, memory-only forms using the existing mobile visual language."""

from kivy.metrics import dp, sp
from kivy.uix.checkbox import CheckBox

from ..state.collaboration import (
    COLLAB_ACTIONS,
    COLLAB_LABELS,
    group_locked,
    link_record,
)
from ..state.editing import specs
from ..state.reviewing import ACTION_LABELS, REVIEW_ACTIONS
from ..widgets.core import Action, Field, Select, Surface, Text, column, page, row
from ..widgets.theme import INK, MINT, MUTED, PAPER, PURPLE, YELLOW
from . import collaboration, reviews
from .campaigns import StatusOption


def build(app):
    draft = app.editor
    kind, values, context = draft["kind"], draft["values"], draft["context"]
    steps = specs(kind, context)
    step = draft["step"]
    title, fields = steps[step]
    body = column(spacing=16, padding=20)
    body.add_widget(Text(draft["title"], size=26, bold=True))
    if draft.get("record", {}).get("title"):
        body.add_widget(Text(draft["record"]["title"], size=16, bold=True))
    if len(steps) > 1:
        body.add_widget(
            Text(f"Bước {step + 1}/{len(steps)} · {title}", size=14, bold=True)
        )
    if draft.get("message"):
        body.add_widget(Text(draft["message"], size=13, color=MUTED))
    if kind in REVIEW_ACTIONS:
        reviews.editor_summary(app, body)
    if kind in COLLAB_ACTIONS:
        collaboration.editor_summary(app, body)
    if kind == "campaign" and step == 2 and context.get("campaign"):
        body.add_widget(
            Text(
                "Giữ phân bổ ngân sách hiện tại. Bật cập nhật bên dưới nếu muốn thay tổng ngân sách hoặc tỷ lệ.",
                size=13,
                color=MUTED,
            )
        )
    if kind in ("actual_save", "performance_add"):
        body.add_widget(
            Text(
                "Để trống số chưa biết; nhập 0 chỉ khi đã đo được bằng 0. Mỗi lần lưu thêm một bản đo có nguồn.",
                size=13,
                color=MUTED,
            )
        )
    if kind == "content_save" and draft.get("record"):
        body.add_widget(
            Text(
                "Lưu thay đổi sẽ đưa nội dung về bước phân công và cần kiểm tra lại.",
                size=13,
                color=MUTED,
            )
        )
    if app.error:
        body.add_widget(Text(app.error, bold=True, size=14))
    if draft.get("conflict"):
        body.add_widget(
            Action(
                "Tải phiên bản mới, giữ phần đang nhập",
                app.refresh_editor,
                fill=YELLOW,
                ink=INK,
                disabled=app.busy,
            )
        )
    card = Surface(
        orientation="vertical", size_hint_y=None, padding=dp(16), spacing=dp(12)
    )
    card.bind(minimum_height=card.setter("height"))
    for field in fields:
        value = values.get(field.key)
        disabled = (
            app.busy
            or bool(draft.get("uncertain"))
            or bool(
                kind == "campaign"
                and context.get("campaign")
                and not values.get("_reallocate")
                and field.key in ("koc_percent", "content_percent")
            )
            or bool(
                kind == "shortlist_save"
                and field.key == "group_type"
                and group_locked(context, link_record(context, draft["record"], kind))
            )
        )
        card.add_widget(Text(field.label, size=12, color=MUTED))
        if field.kind == "bool":
            widget = CheckBox(
                active=bool(value),
                color=PURPLE,
                size_hint=(None, None),
                size=(dp(44), dp(44)),
                disabled=disabled,
            )
            widget.bind(active=lambda _, v, key=field.key: app.set_editor_value(key, v))
        elif field.kind == "select":
            choices = {}
            for code, label in field.choices:
                candidate, suffix = label, 2
                while candidate in choices:
                    candidate = f"{label} ({suffix})"
                    suffix += 1
                choices[candidate] = code
            selected = next(
                (label for label, code in choices.items() if code == (value or None)),
                "Chọn...",
            )
            widget = Select(
                text=selected,
                values=list(choices),
                option_cls=StatusOption,
                font_name="Vietnam",
                font_size=sp(13),
                color=INK,
                halign="left",
                valign="middle",
                padding=[dp(12), 0],
                background_normal="",
                background_color=PAPER,
                size_hint_y=None,
                height=dp(48),
                disabled=disabled,
            )
            widget.bind(
                text=lambda _, v, key=field.key, options=choices: app.set_editor_value(
                    key, options.get(v)
                )
            )
        else:
            multiline = field.kind in ("long", "lines", "channels")
            text = (
                "\n".join(value)
                if isinstance(value, list)
                else ""
                if value is None
                else str(value)
            )
            hint = (
                "dd/mm/yyyy"
                if field.kind == "date"
                else "HH:MM"
                if field.kind == "time"
                else ""
            )
            widget = Field(
                text=text,
                hint_text=hint,
                multiline=multiline,
                input_type="number"
                if field.kind in ("int", "money", "decimal")
                else "text",
                height=dp(116 if multiline else 48),
                disabled=disabled,
            )
            widget.bind(text=lambda _, v, key=field.key: app.set_editor_value(key, v))
        app.controls[field.key] = widget
        card.add_widget(widget)
    body.add_widget(card)
    if app.busy:
        body.add_widget(Text("Đang xử lý...", color=MUTED))
    controls = row(height=52)
    if step:
        controls.add_widget(
            Action(
                "Trước",
                lambda: app.editor_step(-1),
                fill=PAPER,
                ink=INK,
                disabled=app.busy,
            )
        )
    if step < len(steps) - 1:
        controls.add_widget(
            Action("Tiếp tục", lambda: app.editor_step(1), disabled=app.busy)
        )
    else:
        save = Action(
            "Thử xác nhận lại"
            if draft.get("uncertain")
            else ACTION_LABELS[kind]
            if kind in REVIEW_ACTIONS
            else COLLAB_LABELS[kind]
            if kind in COLLAB_ACTIONS
            else "Lưu thay đổi"
            if draft.get("record") or context.get("campaign") and kind == "campaign"
            else "Lưu",
            app.save_editor,
            disabled=app.busy or bool(draft.get("conflict")),
            fill=MINT,
            ink=INK,
        )
        app.controls["save"] = save
        controls.add_widget(save)
    body.add_widget(controls)
    body.add_widget(
        Action("Hủy", app.cancel_editor, fill=PAPER, ink=INK, disabled=app.busy)
    )
    return page(
        app,
        "Xác nhận" if kind in REVIEW_ACTIONS else "Chỉnh sửa",
        body,
        back=app.cancel_editor,
        navigation=False,
    )
