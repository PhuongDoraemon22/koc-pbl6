from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from uuid import uuid4

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.checkbox import CheckBox
from kivy.uix.modalview import ModalView

from .config import MobileConfig
from .desktop import fit_window_to_work_area
from .screens import account, campaigns, collaboration, detail, editor, login, reviews
from .services.api_client import ApiClient, ApiError
from .state.collaboration import (
    COLLAB_ACTIONS,
    KocFilter,
    can_browse,
    collab_allowed,
    current_collab_record,
)
from .state.editing import (
    can_manage,
    can_toggle_task,
    convert,
    initial_values,
    payload,
    specs,
)
from .state.models import AppState
from .state.reviewing import (
    RECORD_LISTS,
    REVIEW_ACTIONS,
    action_allowed,
    current_record,
)
from .widgets.core import Action, Field, IconButton, Surface, Text, row
from .widgets.theme import BG, MUTED, register_fonts


class MobileApp(App):
    title = "KOC.AI Studio"

    def __init__(self, config=None, *, api=None, **kwargs):
        super().__init__(**kwargs)
        self.api_config = config or MobileConfig()
        self.api = api or ApiClient(self.api_config)
        self.state = AppState()
        self.view = "login"
        self.detail_tab = "overview"
        self.selected_campaign = ""
        self.login_email = ""
        self.error = ""
        self.notice = ""
        self.busy = False
        self.controls = {}
        self.editor = None
        self.snapshot = None
        self.koc_scope = ""
        self.koc_profile_id = ""
        self.koc_profile_return = "koc_directory"
        self.koc_filters_open = False
        self._generation = 0
        self._stopped = False
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="mobile-api"
        )

    def build(self):
        register_fonts()
        Window.clearcolor = BG
        Window.softinput_mode = "below_target"
        Window.bind(on_keyboard=self._keyboard)
        self.container = AnchorLayout(anchor_x="center", anchor_y="center")
        with self.container.canvas.before:
            Color(*BG)
            self._background = Rectangle()
        self.container.bind(size=self._resize, pos=self._resize)
        self.paint()
        return self.container

    def on_start(self):
        self._desktop_fit = Clock.create_trigger(self._fit_desktop_window, 0.1)
        Window.bind(
            on_restore=self._schedule_desktop_fit, dpi=self._schedule_desktop_fit
        )
        self._desktop_fit()

    def _schedule_desktop_fit(self, *_):
        if not self._stopped and hasattr(self, "_desktop_fit"):
            self._desktop_fit()

    def _fit_desktop_window(self, *_):
        if not self._stopped:
            fit_window_to_work_area(Window)

    def paint(self):
        if self._stopped or not hasattr(self, "container"):
            return
        if "password" in self.controls:
            self.controls["password"].text = ""
        for widget in list(self.container.walk()):
            if isinstance(widget, IconButton):
                widget.dispose()
        self.controls = {}
        self.container.clear_widgets()
        if self.view == "login":
            widget = login.build(self)
        elif self.view == "campaigns":
            widget = campaigns.build(self)
        elif self.view == "detail":
            widget = detail.build(self)
        elif self.view == "editor":
            widget = editor.build(self)
        elif self.view == "snapshot":
            widget = reviews.snapshot_view(self)
        elif self.view == "koc_directory":
            widget = collaboration.directory(self)
        elif self.view == "koc_profile":
            widget = collaboration.profile(self)
        elif self.view == "notifications":
            widget = account.inbox(self)
        else:
            widget = account.build(self)
        widget.size_hint_x = None
        widget.width = min(self.container.width, dp(680))
        self.container.add_widget(widget)

    def _resize(self, *_):
        self._background.pos, self._background.size = (
            self.container.pos,
            self.container.size,
        )
        if self.container.children:
            self.container.children[0].width = min(self.container.width, dp(680))

    def _submit(self, operation, success, failure=None):
        if self.busy or self._stopped:
            return
        self._generation += 1
        generation = self._generation
        self.busy, self.error = True, ""
        self.paint()
        future = self._executor.submit(operation)

        def completed(future):
            try:
                value, error = future.result(), None
            except ApiError as caught:
                value, error = None, caught
            except Exception:  # noqa: BLE001 - Keep worker details out of user-facing errors.
                value, error = (
                    None,
                    ApiError("Chưa xử lý được dữ liệu. Vui lòng thử lại."),
                )

            def update(_):
                if self._stopped or generation != self._generation:
                    return
                self.busy = False
                if error:
                    self.error = error.message
                    if error.status == 401 and self.view != "login":
                        self.state.clear()
                        self.editor = None
                        self.snapshot = None
                        self.koc_scope, self.koc_profile_id = "", ""
                        self.notice = ""
                        self.selected_campaign = ""
                        self.view = "login"
                    elif failure:
                        failure(error)
                else:
                    success(value)
                self.paint()

            Clock.schedule_once(update)

        future.add_done_callback(completed)

    def do_login(self):
        if self.busy:
            return
        email, password = (
            self.controls["email"].text.strip(),
            self.controls["password"].text,
        )
        self.login_email = email
        if not email or "@" not in email or not password:
            self.error = "Vui lòng nhập email và mật khẩu hợp lệ."
            self.paint()
            return
        self.notice = ""

        def authenticated(profile):
            self.state.clear()
            self.editor = None
            self.snapshot = None
            self.koc_scope, self.koc_profile_id = "", ""
            self.state.profile = profile
            self.login_email = ""
            self.view = (
                "campaigns"
                if profile.get("company_id") and profile.get("role") != "system_admin"
                else "account"
            )
            if self.view == "campaigns":
                Clock.schedule_once(lambda _: self.load_campaigns())

        self._submit(lambda: self.api.login(email, password), authenticated)

    def navigate(self, view):
        if self.busy:
            return
        if view == "koc_directory":
            self.open_koc_directory()
            return
        self.koc_scope, self.koc_profile_id = "", ""
        self.view, self.error, self.notice = view, "", ""
        self.snapshot = None
        self.state.detail.clear()
        if view == "campaigns":
            self.load_campaigns()
        elif view == "notifications":
            self.load_notifications()
        else:
            self.paint()

    def show_campaigns(self):
        self.navigate("campaigns")

    def load_campaigns(self):
        self.view = "campaigns"

        def loaded(result):
            self.state.page = result
            self.state.filters.page = result["page"]

        self._submit(lambda: self.api.campaigns(self.state.filters), loaded)

    def search_campaigns(self, value):
        self.state.filters.search = value.strip()[:100]
        self.state.filters.page = 1
        self.load_campaigns()

    def filter_campaigns(self, **changes):
        if self.busy:
            return
        for key, value in changes.items():
            setattr(self.state.filters, key, value)
        self.state.filters.page = 1
        self.load_campaigns()

    def change_page(self, change):
        self.state.filters.page = max(1, self.state.filters.page + change)
        self.load_campaigns()

    def open_campaign(self, campaign_id):
        if self.busy:
            return
        self.koc_scope = ""
        self.selected_campaign, self.view, self.detail_tab = (
            campaign_id,
            "detail",
            "overview",
        )
        self.state.detail.clear()
        self.reload_campaign()

    def reload_campaign(self):
        load = (
            self.api.manual
            if self.detail_tab
            in ("content", "results", "payments", "kocs", "contracts")
            else self.api.campaign
        )
        self._submit(
            lambda: load(self.selected_campaign),
            lambda result: setattr(self.state, "detail", result),
        )

    def change_detail_tab(self, tab):
        if self.busy:
            return
        self.detail_tab = tab
        if (
            tab in ("content", "results", "payments", "kocs", "contracts")
            and "content" not in self.state.detail
        ):
            self.reload_campaign()
        else:
            self.paint()

    def open_koc_directory(self, in_campaign=False):
        if self.busy or not can_browse(self.state.profile):
            return
        self.koc_scope = self.selected_campaign if in_campaign else ""
        if not in_campaign:
            self.state.detail.clear()
        self.view, self.error, self.notice = "koc_directory", "", ""
        self.load_koc_directory()

    def load_koc_directory(self):
        if self.busy:
            return
        try:
            query = self.state.koc_filters.query()
        except ValueError as error:
            self.error = str(error)
            self.paint()
            return
        scope = self.koc_scope

        def load():
            campaign = self.api.manual(scope) if scope else None
            return self.api.search_kocs(query), campaign

        def loaded(result):
            directory, campaign = result
            self.state.koc_page = directory
            self.state.koc_filters.page = directory["page"]
            if campaign is not None:
                self.state.detail = campaign

        self._submit(load, loaded)

    def search_kocs(self):
        if not self.busy:
            self.state.koc_filters.page = 1
            self.load_koc_directory()

    def reset_koc_filters(self):
        if not self.busy:
            self.state.koc_filters = KocFilter()
            self.load_koc_directory()

    def toggle_koc_filters(self):
        if not self.busy:
            self.koc_filters_open = not self.koc_filters_open
            self.paint()

    def change_koc_page(self, direction):
        if not self.busy:
            self.state.koc_filters.page = max(
                1, self.state.koc_filters.page + direction
            )
            self.load_koc_directory()

    def back_from_koc_directory(self):
        if not self.busy:
            self.view, self.detail_tab, self.error = "detail", "kocs", ""
            self.reload_campaign()

    def open_koc_profile(self, koc_id):
        if self.busy or not can_browse(self.state.profile):
            return
        if self.view == "detail":
            self.koc_scope = self.selected_campaign
        self.koc_profile_return = self.view
        self.koc_profile_id = koc_id
        self.view = "koc_profile"
        self.state.koc_detail.clear()
        self.load_koc_profile()

    def load_koc_profile(self):
        scope, koc_id = self.koc_scope, self.koc_profile_id

        def load():
            campaign = self.api.manual(scope) if scope else None
            return self.api.koc_profile(koc_id, scope or None), campaign

        def loaded(result):
            profile, campaign = result
            self.state.koc_detail = profile
            if campaign is not None:
                self.state.detail = campaign

        self._submit(load, loaded)

    def close_koc_profile(self):
        if not self.busy:
            self.view, self.error = self.koc_profile_return, ""
            self.state.koc_detail.clear()
            if self.view == "detail":
                self.reload_campaign()
            else:
                self.load_koc_directory()

    def can_create_campaign(self):
        profile = self.state.profile or {}
        return bool(
            profile.get("is_active")
            and profile.get("company_id")
            and profile.get("role") == "marketing"
        )

    def open_campaign_editor(self, editing=False):
        if self.busy or not self.can_create_campaign():
            return
        if editing and not (
            can_manage(self.state.profile, self.state.detail)
            and self.state.detail["campaign"]["status"] == "draft"
        ):
            return

        def opened(context):
            self._start_editor(
                "campaign", "Sửa chiến dịch" if editing else "Tạo chiến dịch", context
            )

        self._submit(
            lambda: (
                self.api.campaign_draft(self.selected_campaign)
                if editing
                else self.api.campaign_options()
            ),
            opened,
        )

    def _allowed_editor(self, kind, context, record=None):
        if kind in COLLAB_ACTIONS:
            return collab_allowed(self.state.profile, context, kind, record)
        if kind in REVIEW_ACTIONS:
            return action_allowed(self.state.profile, context, kind, record)
        if kind == "campaign":
            c = context.get("campaign")
            return self.can_create_campaign() and (
                not c
                or (
                    c.get("owner_id") == self.state.profile["id"]
                    and c.get("status") == "draft"
                )
            )
        if kind == "task_toggle":
            current = next(
                (
                    r
                    for r in context.get("tasks", [])
                    if r["id"] == (record or {}).get("id")
                ),
                None,
            )
            return bool(
                current and can_toggle_task(self.state.profile, context, current)
            )
        if not can_manage(self.state.profile, context):
            return False
        if record:
            key = (
                "tasks"
                if kind.startswith("task_")
                else "milestones"
                if kind.startswith("milestone_")
                else "content"
            )
            current = next(
                (r for r in context.get(key, []) if r["id"] == record["id"]), None
            )
            if not current:
                return False
            if kind == "content_save" and current.get("status") == "published":
                return False
            if kind == "content_stage":
                return current.get("status") in (
                    ("approved",)
                    if context.get("stage") == "published"
                    else ("assigned", "needs_revision")
                )
        return True

    def open_editor(self, kind, title, record=None, stage=None):
        if self.busy:
            return
        context = deepcopy(self.state.detail)
        if stage:
            context["stage"] = stage
        if self._allowed_editor(kind, context, record):
            self._start_editor(kind, title, context, record)
            self.paint()

    def _start_editor(self, kind, title, context, record=None):
        if kind in COLLAB_ACTIONS:
            context["_collab_record"] = deepcopy(record or {})
        values = initial_values(kind, context, record)
        self.editor = {
            "kind": kind,
            "title": title,
            "context": deepcopy(context),
            "record": deepcopy(record or {}),
            "values": values,
            "initial": deepcopy(values),
            "step": 0,
            "return": self.view,
            "pending": None,
            "conflict": False,
            "uncertain": False,
            "request_id": str(uuid4()),
        }
        self.view, self.error, self.notice = "editor", "", ""

    def show_snapshot(self, data, title):
        if self.busy:
            return
        self.snapshot = {
            "data": deepcopy(data or {}),
            "title": title,
            "return": self.view,
        }
        self.view = "snapshot"
        self.paint()

    def close_snapshot(self):
        if self.snapshot:
            self.view = self.snapshot["return"]
            self.snapshot = None
            self.paint()

    def set_editor_value(self, key, value):
        if not self.editor or self.busy or self.editor.get("uncertain"):
            return
        if (
            self.editor["kind"] in REVIEW_ACTIONS | COLLAB_ACTIONS
            and key != "_confirmed"
            and self.editor["values"].get(key) != value
        ):
            self.editor["values"]["_confirmed"] = False
            confirmation = self.controls.get("_confirmed")
            if confirmation:
                confirmation.active = False
        self.editor["values"][key] = value
        if key == "_reallocate":
            self.paint()

    def editor_step(self, change):
        if self.busy or not self.editor:
            return
        draft = self.editor
        if change > 0:
            try:
                for field in specs(draft["kind"], draft["context"])[draft["step"]][1]:
                    convert(field, draft["values"].get(field.key))
            except ValueError as error:
                self.error = str(error)
                self.paint()
                return
        draft["step"] = max(
            0,
            min(
                len(specs(draft["kind"], draft["context"])) - 1, draft["step"] + change
            ),
        )
        self.error = ""
        self.paint()

    def refresh_editor(self):
        if self.busy or not self.editor or self.editor.get("uncertain"):
            return
        draft = self.editor
        kind, campaign_id = draft["kind"], self.selected_campaign

        def loaded(context):
            if "stage" in draft["context"]:
                context["stage"] = draft["context"]["stage"]
            record = next(
                (
                    r
                    for key in (
                        "tasks",
                        "milestones",
                        "content",
                        RECORD_LISTS.get(kind, ""),
                    )
                    for r in context.get(key, [])
                    if r["id"] == draft["record"].get("id")
                ),
                None,
            )
            if kind in COLLAB_ACTIONS:
                record = current_collab_record(context, kind, draft["record"])
                draft["record"] = deepcopy(record or draft["record"])
                context["_collab_record"] = deepcopy(draft["record"])
            latest = initial_values(kind, context, record)
            changes = []
            for _, fields in specs(kind, context):
                for field in fields:
                    if latest.get(field.key) != draft["initial"].get(field.key):
                        changes.append(
                            f"{field.label.rstrip(' *')}: {latest.get(field.key) if latest.get(field.key) is not None else 'Chưa có'}"
                        )
            draft["context"], draft["pending"] = context, None
            if kind in REVIEW_ACTIONS:
                record = current_record(context, kind, draft["record"])
                draft["record"] = deepcopy(record or draft["record"])
                draft["values"]["_confirmed"] = False
            if kind in COLLAB_ACTIONS:
                draft["values"]["_confirmed"] = False
            draft["conflict"] = not self._allowed_editor(
                kind, context, draft["record"] or None
            )
            draft["message"] = (
                "Đã tải bản mới, giữ phần bạn nhập. Hãy đối chiếu trước khi lưu."
                + ("\nGiá trị trên máy chủ:\n" + "\n".join(changes) if changes else "")
            )
            if kind in REVIEW_ACTIONS:
                draft["message"] = (
                    "Đã tải thông tin mới và giữ lựa chọn/lý do của bạn. Hãy xem lại hồ sơ, số tiền, cấp duyệt và xác nhận lại trước khi gửi."
                )
            if kind in COLLAB_ACTIONS:
                draft["message"] += (
                    " Kiểm tra lại shortlist, giá và hợp đồng rồi xác nhận lại trước khi lưu."
                )
            if draft["conflict"]:
                self.error = "Quyền hoặc trạng thái đã thay đổi; hiện không thể lưu biểu mẫu này."

        self._submit(
            lambda: (
                self.api.campaign_draft(campaign_id)
                if kind == "campaign"
                else self.api.manual(campaign_id)
            ),
            loaded,
        )

    def save_editor(self):
        if self.busy or not self.editor or self.editor.get("conflict"):
            return
        draft = self.editor
        if not self._allowed_editor(
            draft["kind"], draft["context"], draft["record"] or None
        ):
            self.error = (
                "Bạn không có quyền sửa hoặc trạng thái hiện tại không cho phép lưu."
            )
            self.paint()
            return
        kind, context = draft["kind"], draft["context"]
        if draft.get("uncertain"):
            body = draft["pending"]["body"]
        else:
            try:
                data = payload(kind, draft["values"], context, draft["record"] or None)
            except ValueError as error:
                self.error = str(error)
                self.paint()
                return
            version = context.get("campaign", {}).get("updated_at")
            if context.get("campaign") and not version:
                self.error = "Chưa có phiên bản chiến dịch. Hãy tải lại dữ liệu."
                self.paint()
                return
            if kind == "campaign":
                body = (
                    {**data, "expected_updated_at": version}
                    if context.get("campaign")
                    else {**data, "request_id": draft["request_id"]}
                )
            else:
                pending = draft.get("pending")
                request_id = (
                    pending["body"]["request_id"]
                    if pending
                    and pending["body"]["payload"] == data
                    and pending["body"]["expected_updated_at"] == version
                    else str(uuid4())
                )
                body = {
                    "action": kind,
                    "payload": data,
                    "expected_updated_at": version,
                    "request_id": request_id,
                }
            draft["pending"] = {"body": deepcopy(body)}
        campaign_id = self.selected_campaign

        def write():
            if kind == "campaign":
                return (
                    self.api.update_campaign(campaign_id, body)
                    if context.get("campaign")
                    else self.api.create_campaign(body)
                )
            return self.api.campaign_command(campaign_id, body)

        def saved(result):
            self.selected_campaign = (
                (result.get("campaign") or {}).get("id")
                or result.get("campaign_id")
                or self.selected_campaign
            )
            self.editor = None
            self.snapshot = None
            self.view, self.notice = "detail", "Đã lưu thay đổi thành công."
            if kind == "campaign":
                self.detail_tab = "overview"
            self.state.detail.clear()
            Clock.schedule_once(lambda _: self.reload_campaign())

        def failed(error):
            draft["conflict"] = error.status == 409
            draft["uncertain"] = error.status == 0 or error.status >= 500
            if draft["uncertain"]:
                self.error += " Chưa xác nhận được kết quả lưu. Giữ nguyên nội dung và thử xác nhận lại để tránh gửi trùng."

        self._submit(write, saved, failed)

    def cancel_editor(self):
        if self.busy or not self.editor:
            return

        def leave():
            previous = self.editor["return"]
            self.editor = None
            self.view, self.error = previous, ""
            if previous == "detail":
                self.reload_campaign()
            elif previous == "koc_directory":
                self.load_koc_directory()
            elif previous == "koc_profile":
                self.load_koc_profile()
            else:
                self.load_campaigns()

        if self.editor["values"] == self.editor["initial"] and not self.editor.get(
            "pending"
        ):
            leave()
            return
        popup = ModalView(
            size_hint=(0.92, None),
            height=dp(320),
            background="",
            background_color=(0, 0, 0, 0),
        )
        content = Surface(orientation="vertical", padding=dp(20), spacing=dp(14))
        content.add_widget(Text("Rời biểu mẫu?", size=22, bold=True))
        content.add_widget(
            Text(
                "Phần đang nhập sẽ bị bỏ. Nếu lần lưu trước chưa có phản hồi, hãy tải lại dữ liệu để kiểm tra trước khi nhập lại."
            )
        )
        content.add_widget(Action("Tiếp tục chỉnh sửa", popup.dismiss))

        def discard():
            popup.dismiss()
            leave()

        content.add_widget(Action("Rời biểu mẫu", discard))
        popup.add_widget(content)
        popup.open()

    def load_notifications(self):
        self.view = "notifications"
        self._submit(
            self.api.notifications,
            lambda result: setattr(self.state, "notifications", result),
        )

    def logout(self):
        def clear(warning):
            self.state.clear()
            self.editor = None
            self.snapshot = None
            self.koc_scope, self.koc_profile_id = "", ""
            self.login_email, self.selected_campaign = "", ""
            self.view, self.notice = "login", warning

        self._submit(self.api.logout, clear)

    def show_server_settings(self):
        if self.busy or self.state.profile:
            return
        popup = ModalView(
            size_hint=(0.92, None),
            height=min(dp(400), Window.height - dp(30)),
            background="",
            background_color=(0, 0, 0, 0),
        )
        content = Surface(orientation="vertical", padding=dp(18), spacing=dp(12))
        head = row()
        head.add_widget(Text("Máy chủ kết nối", size=20, bold=True))
        head.add_widget(IconButton("arrow-left", "Đóng", popup.dismiss))
        content.add_widget(head)
        content.add_widget(Text("Địa chỉ API", size=12, color=MUTED))
        url = Field(text=self.api_config.api_url, hint_text="https://api.example.org")
        content.add_widget(url)
        dev = row()
        insecure = CheckBox(
            active=self.api_config.allow_http, size_hint_x=None, width=dp(36)
        )
        dev.add_widget(insecure)
        dev.add_widget(Text("Cho phép HTTP khi phát triển", size=12))
        content.add_widget(dev)
        error = Text("", size=12)
        content.add_widget(error)

        def save():
            try:
                config = MobileConfig(url.text.strip(), allow_http=insecure.active)
            except ValueError as caught:
                error.text = str(caught)
                return
            self.api.close()
            self.api_config, self.api = config, ApiClient(config)
            self.state.clear()
            self.error, self.notice = "", ""
            popup.dismiss()
            self.paint()

        content.add_widget(Action("Áp dụng", save))
        popup.add_widget(content)
        popup.bind(
            on_dismiss=lambda *_: [
                widget.dispose()
                for widget in popup.walk()
                if isinstance(widget, IconButton)
            ]
        )
        popup.open()

    def _keyboard(self, _, key, *_args):
        if key != 27:
            return False
        if self.busy:
            return True
        if self.view == "editor":
            self.cancel_editor()
            return True
        if self.view == "snapshot":
            self.close_snapshot()
            return True
        if self.view == "koc_profile":
            self.close_koc_profile()
            return True
        if self.view == "koc_directory" and self.koc_scope:
            self.back_from_koc_directory()
            return True
        if (
            self.view in ("detail", "notifications", "account")
            and self.state.profile
            and self.state.profile.get("company_id")
            and self.state.profile.get("role") != "system_admin"
        ):
            self.show_campaigns()
            return True
        return False

    def on_pause(self):
        return True

    def on_stop(self):
        self._stopped = True
        Window.unbind(
            on_restore=self._schedule_desktop_fit, dpi=self._schedule_desktop_fit
        )
        if hasattr(self, "_desktop_fit"):
            self._desktop_fit.cancel()
        self._generation += 1
        Window.unbind(on_keyboard=self._keyboard)
        self.container.unbind(size=self._resize, pos=self._resize)
        self._executor.shutdown(wait=True, cancel_futures=True)
        self.api.close()
        self.state.clear()
        self.editor = None
        self.snapshot = None
        self.koc_scope, self.koc_profile_id = "", ""
        self.controls.clear()
