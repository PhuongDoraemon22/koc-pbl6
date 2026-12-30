"""Hidden Kivy -> real FastAPI -> existing PostgreSQL RPCs in RAM."""

import logging
from copy import deepcopy

# Configure Kivy before importing any window/widget module.
# isort: off
from apps.mobile.scripts.mobile_editing_qa import ROOT, tick, until
# isort: on

from kivy.core.window import Window
from kivy.logger import Logger
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.spinner import Spinner

from apps.mobile.koc_ai_mobile.app import MobileApp
from apps.mobile.koc_ai_mobile.services.api_client import ApiError
from apps.mobile.koc_ai_mobile.state.editing import specs
from apps.mobile.tests.collaboration_fixtures import CollaborationHarness


def main():
    Logger.setLevel("WARNING")
    for name in ("httpx", "httpcore", "asyncio"):
        logging.getLogger(name).setLevel(logging.WARNING)
    h = CollaborationHarness()
    app = MobileApp(api=h.api)
    output = ROOT / "test-results/mobile-collaboration"
    output.mkdir(parents=True, exist_ok=True)

    def ready():
        until(lambda: not app.busy)
        assert not app.error, app.error

    def shot(name, width=390):
        ratio = Window.width / Window.system_size[0]
        Window.size = (round(width / ratio), round(844 / ratio))
        tick(10)
        for widget in app.root.walk():
            if isinstance(widget, Label) and widget.text:
                assert widget.font_size > 0 and widget.texture_size[1] > 0, (
                    name,
                    widget.text,
                )
                assert widget.width <= app.root.width + 1, (
                    name,
                    widget.text,
                    widget.width,
                )
        app.root.export_to_png(str(output / f"{name}-{width}.png"))

    def open_form(action, record):
        app.open_editor(
            action,
            {
                "shortlist_save": "Shortlist KOC",
                "offer_add": "Cập nhật giá",
                "fee_finalize": "Chốt giá",
                "contract_save": "Soạn / sửa hợp đồng",
                "contract_stage": "Chuyển bước hợp đồng",
                "shortlist_remove": "Gỡ KOC",
            }[action],
            record,
        )
        assert app.view == "editor", (action, app.error)

    def fields(**changes):
        for key, value in changes.items():
            widget = app.controls[key]
            if isinstance(widget, CheckBox):
                widget.active = bool(value)
            elif isinstance(widget, Spinner):
                spec = next(
                    f
                    for _, items in specs(app.editor["kind"], app.editor["context"])
                    for f in items
                    if f.key == key
                )
                widget.text = next(
                    title for code, title in spec.choices if code == value
                )
            else:
                widget.text = str(value)

    def save():
        app.controls["save"].dispatch("on_release")
        try:
            until(
                lambda: not app.busy and app.view == "detail" and bool(app.state.detail)
            )
        except AssertionError:
            raise AssertionError((app.error, app.view, app.editor)) from None

    try:
        app._run_prepare()
        app.state.profile = deepcopy(h.api.profile)
        app.selected_campaign, app.view, app.detail_tab = (
            h.campaign_id,
            "detail",
            "kocs",
        )
        app.reload_campaign()
        ready()
        shot("empty-shortlist", 320)
        app.open_koc_directory(in_campaign=True)
        ready()
        assert app.state.koc_page["total"] == 15
        shot("directory", 390)
        app.change_koc_page(1)
        ready()
        assert app.state.koc_filters.page == 2 and len(app.state.koc_page["items"]) == 3
        app.toggle_koc_filters()
        app.controls["koc_search"].text = "@qa_2"
        app.controls["koc_platform"].text = "Instagram"
        app.controls["koc_max_fee"].text = "4"
        app.search_kocs()
        ready()
        assert app.state.koc_page["total"] == 1 and app.state.koc_filters.page == 1
        shot("filters", 320)
        candidate = app.state.koc_page["items"][0]
        open_form("shortlist_save", candidate)
        app._keyboard(None, 27)
        ready()
        assert app.view == "koc_directory" and app.koc_scope == h.campaign_id
        app.open_koc_profile(candidate["id"])
        ready()
        assert app.state.koc_detail["profile"]["id"] == candidate["id"]
        shot("profile", 390)
        open_form("shortlist_save", app.state.koc_detail["profile"])
        app.cancel_editor()
        ready()
        assert app.view == "koc_profile"
        open_form("shortlist_save", app.state.koc_detail["profile"])
        fields(group_type="main", notes="KOC chính sau khi xem hồ sơ", _confirmed=True)
        shot("shortlist-form", 320)
        save()
        assert app.state.detail["kocs"][0]["koc_id"] == candidate["id"]
        link = app.state.detail["kocs"][0]
        open_form("shortlist_save", link)
        fields(
            group_type="risky", notes="Đã đánh giá và ghi nhận rủi ro", _confirmed=True
        )
        save()
        assert app.state.detail["kocs"][0]["group_type"] == "risky"
        open_form("shortlist_save", app.state.detail["kocs"][0])
        fields(group_type="main", notes="Phương án chính", _confirmed=True)
        save()

        original = app.api.campaign_command
        sent, lose = [], [True]

        def lose_once(campaign_id, body):
            sent.append(deepcopy(body))
            result = original(campaign_id, body)
            if lose[0]:
                lose[0] = False
                raise ApiError("Mất phản hồi sau khi lưu giá.")
            return result

        app.api.campaign_command = lose_once
        open_form("offer_add", app.state.detail["kocs"][0])
        fields(
            from_party="koc",
            amount_million="20",
            deliverables="Một video tiếng Việt",
            note="Báo giá có nguồn",
            _confirmed=True,
        )
        shot("offer-form", 390)
        app.save_editor()
        until(lambda: not app.busy and app.editor and app.editor["uncertain"])
        assert app.controls["amount_million"].disabled
        save()
        assert sent[0] == sent[1] and len(app.state.detail["offers"]) == 1
        app.api.campaign_command = original
        open_form("offer_add", app.state.detail["kocs"][0])
        fields(
            from_party="company",
            amount_million="18",
            deliverables="Một video tiếng Việt",
            _confirmed=True,
        )
        save()
        open_form("fee_finalize", app.state.detail["kocs"][0])
        fields(amount_million="18", _confirmed=True)
        h.setup_command("note_add", {"text": "Thay đổi đồng thời từ web"})
        app.save_editor()
        until(lambda: not app.busy and app.editor and app.editor["conflict"])
        assert app.editor["values"]["amount_million"] == "18"
        app.refresh_editor()
        until(lambda: not app.busy and not app.editor["conflict"])
        assert not app.editor["values"]["_confirmed"]
        fields(_confirmed=True)
        save()
        assert app.state.detail["kocs"][0]["final_fee_million"] == 18
        shot("negotiated-prices", 390)

        link = app.state.detail["kocs"][0]
        open_form("contract_save", link)
        fields(
            deliverables="Một video TikTok và hai bài đăng",
            usage_channels="TikTok\nWebsite",
            usage_months="6",
            exclusive_industry=True,
            file_url="https://example.org/contract.pdf",
            _confirmed=True,
        )
        shot("contract-form", 320)
        shot("contract-form", 768)
        save()
        app.change_detail_tab("contracts")
        ready()
        contract = app.state.detail["contracts"][0]
        open_form("contract_save", contract)
        assert app.controls["usage_channels"].text == "TikTok\nWebsite"
        fields(deliverables="Hai video TikTok và hai bài đăng", _confirmed=True)
        save()
        assert app.state.detail["contracts"][0]["usage_channels"] == [
            "TikTok",
            "Website",
        ]
        open_form("contract_stage", app.state.detail["contracts"][0])
        fields(status="sent", _confirmed=True)
        shot("contract-send", 390)
        save()
        assert app.state.detail["contracts"][0]["status"] == "sent"
        open_form("contract_stage", app.state.detail["contracts"][0])
        fields(status="signed", _confirmed=True)
        save()
        assert app.state.detail["contracts"][0]["status"] == "signed"
        shot("signed-contract", 390)
        app.change_detail_tab("kocs")
        labels = [w.text for w in app.root.walk() if hasattr(w, "text")]
        assert "Chốt giá" not in labels and "Cập nhật giá đàm phán" not in labels
        open_form("shortlist_save", app.state.detail["kocs"][0])
        assert app.controls["group_type"].disabled
        fields(notes="Ghi chú được bổ sung sau khi ký", _confirmed=True)
        save()

        app.open_koc_directory(in_campaign=True)
        ready()
        app.controls["koc_search"].text = "@qa_4"
        app.controls["koc_platform"].text = "Tất cả nền tảng"
        app.search_kocs()
        ready()
        other = app.state.koc_page["items"][0]
        open_form("shortlist_save", other)
        fields(group_type="backup", _confirmed=True)
        save()
        record = next(k for k in app.state.detail["kocs"] if k["koc_id"] == other["id"])
        open_form("shortlist_remove", record)
        fields(_confirmed=True)
        save()
        assert len(app.state.detail["kocs"]) == 1

        app.navigate("koc_directory")
        ready()
        assert not app.koc_scope and not app.state.detail
        app.open_koc_profile(candidate["id"])
        ready()
        labels = [w.text for w in app.root.walk() if hasattr(w, "text")]
        assert "Thêm / cập nhật shortlist" not in labels
        app.close_koc_profile()
        ready()
        app.state.profile = h.act_as("marketing_manager")
        app.selected_campaign, app.view, app.detail_tab = (
            h.campaign_id,
            "detail",
            "kocs",
        )
        app.reload_campaign()
        ready()
        labels = [w.text for w in app.root.walk() if hasattr(w, "text")]
        assert (
            "Sửa nhóm / ghi chú" not in labels and "Cập nhật giá đàm phán" not in labels
        )
        print(
            "PASS: native Kivy -> FastAPI -> PostgreSQL RAM: KOC search/filter/page/profile, shortlist groups/removal, offers/retry, stale finalization, contract create/edit/send/sign, locked fees, role visibility; screenshots 320/390/768."
        )
    finally:
        app.stop()
        h.close()
        Window.close()


if __name__ == "__main__":
    main()
