"""KOC discovery, shortlist, negotiated fees and contract screens."""

from urllib.parse import urlsplit

from kivy.metrics import dp, sp

from ..state.collaboration import (
    COLLAB_LABELS,
    GROUPS,
    collab_allowed,
    group_locked,
    latest_contract,
    link_record,
)
from ..state.models import display_date, money, number, status
from ..widgets.core import (
    Action,
    Field,
    IconButton,
    Select,
    Text,
    column,
    info_card,
    page,
    row,
)
from ..widgets.theme import INK, MINT, MUTED, PAPER, YELLOW
from .campaigns import StatusOption


def safe_url(value):
    try:
        parsed = urlsplit(value or "")
        return (
            value
            if parsed.scheme == "https"
            and parsed.hostname
            and not parsed.username
            and not parsed.password
            and not any(c.isspace() for c in value)
            else None
        )
    except ValueError:
        return None


def _button(app, body, action, record, label=None, fill=PAPER):
    if collab_allowed(app.state.profile, app.state.detail, action, record):
        body.add_widget(
            Action(
                label or COLLAB_LABELS[action],
                lambda: app.open_editor(action, label or COLLAB_LABELS[action], record),
                fill=fill,
                ink=INK,
            )
        )


def _selector(app, key, options, label):
    filters = app.state.koc_filters
    chosen = next(
        (title for code, title in options if code == getattr(filters, key)), label
    )
    widget = Select(
        text=chosen,
        values=[title for _, title in options],
        option_cls=StatusOption,
        font_name="Vietnam",
        font_size=sp(13),
        color=INK,
        background_normal="",
        background_color=PAPER,
        size_hint_y=None,
        height=dp(48),
        disabled=app.busy,
    )
    mapping = {title: code for code, title in options}
    widget.bind(text=lambda _, value: setattr(filters, key, mapping[value]))
    app.controls[f"koc_{key}"] = widget
    return widget


def directory(app):
    filters, data = app.state.koc_filters, app.state.koc_page
    body = column(spacing=16, padding=20)
    body.add_widget(Text("Tìm kiếm KOC", size=28, bold=True))
    if app.koc_scope:
        body.add_widget(
            Text(
                "Shortlist cho: "
                + app.state.detail.get("campaign", {}).get("name", "Chiến dịch"),
                size=13,
                color=MUTED,
            )
        )
    else:
        body.add_widget(
            Text(
                "Để lập shortlist, chọn một chiến dịch rồi mở tab KOC.",
                size=13,
                color=MUTED,
            )
        )
        body.add_widget(
            Action("Chọn chiến dịch", app.show_campaigns, fill=PAPER, ink=INK)
        )
    search = row()
    field = Field(
        text=filters.search,
        hint_text="Tên KOC, @username, ngành hàng...",
        disabled=app.busy,
    )
    field.bind(
        text=lambda _, value: setattr(filters, "search", value),
        on_text_validate=lambda *_: app.search_kocs(),
    )
    app.controls["koc_search"] = field
    search.add_widget(field)
    search.add_widget(
        IconButton("search", "Tìm KOC", app.search_kocs, disabled=app.busy)
    )
    body.add_widget(search)
    body.add_widget(
        Action(
            "Ẩn bộ lọc" if app.koc_filters_open else "Bộ lọc tìm kiếm",
            app.toggle_koc_filters,
            fill=PAPER,
            ink=INK,
            disabled=app.busy,
        )
    )
    if app.koc_filters_open:
        panel = info_card("Bộ lọc", [])
        for key, label, options in (
            (
                "platform",
                "Nền tảng",
                (
                    ("", "Tất cả nền tảng"),
                    *((v, v) for v in ("TikTok", "Instagram", "YouTube", "Facebook")),
                ),
            ),
            (
                "sort",
                "Sắp xếp",
                (
                    ("followers", "Người theo dõi giảm dần"),
                    ("engagement", "ER giảm dần"),
                    ("fee", "Giá tham khảo tăng dần"),
                    ("name", "Tên KOC"),
                ),
            ),
        ):
            panel.add_widget(Text(label, size=12, color=MUTED))
            panel.add_widget(_selector(app, key, options, label))
        for key, label in (
            ("category", "Ngành hàng (tên chính xác)"),
            ("region", "Khu vực"),
            ("max_fee", "Giá tham khảo tối đa (triệu đồng)"),
            ("min_er", "ER nguồn tối thiểu (%)"),
        ):
            panel.add_widget(Text(label, size=12, color=MUTED))
            widget = Field(
                text=str(getattr(filters, key)),
                disabled=app.busy,
                input_type="number" if key in ("max_fee", "min_er") else "text",
            )
            widget.bind(text=lambda _, value, key=key: setattr(filters, key, value))
            app.controls[f"koc_{key}"] = widget
            panel.add_widget(widget)
        panel.add_widget(Action("Áp dụng bộ lọc", app.search_kocs, disabled=app.busy))
        panel.add_widget(
            Action(
                "Đặt lại bộ lọc",
                app.reset_koc_filters,
                fill=PAPER,
                ink=INK,
                disabled=app.busy,
            )
        )
        body.add_widget(panel)
    if app.busy:
        body.add_widget(Text("Đang tìm KOC...", color=MUTED))
    elif app.error:
        body.add_widget(Text(app.error, bold=True))
        body.add_widget(Action("Thử lại", app.load_koc_directory))
    else:
        body.add_widget(Text(f"{data.get('total', 0)} KOC", size=13, color=MUTED))
        for candidate in data.get("items", []):
            card = info_card(
                candidate["display_name"],
                [
                    ("Tài khoản", candidate.get("handle")),
                    ("Nền tảng", candidate.get("platform")),
                    ("Ngành hàng", ", ".join(candidate.get("categories") or [])),
                    ("Khu vực", candidate.get("region")),
                    ("Người theo dõi", number(candidate.get("follower_count"))),
                    ("ER nguồn (%)", number(candidate.get("engagement_rate"))),
                    ("Giá tham khảo", money(candidate.get("avg_fee_million"))),
                ],
            )
            card.add_widget(
                Action(
                    "Xem hồ sơ KOC",
                    lambda row=candidate: app.open_koc_profile(row["id"]),
                    fill=PAPER,
                    ink=INK,
                )
            )
            if app.koc_scope:
                _button(
                    app,
                    card,
                    "shortlist_save",
                    candidate,
                    "Thêm / cập nhật shortlist",
                    MINT,
                )
            body.add_widget(card)
        if not data.get("items"):
            body.add_widget(
                Text("Không có KOC phù hợp với bộ lọc hiện tại.", color=MUTED)
            )
        pages = max(1, (data.get("total", 0) + 11) // 12)
        if pages > 1:
            pager = row()
            pager.add_widget(
                IconButton(
                    "chevron-left",
                    "Trang trước",
                    lambda: app.change_koc_page(-1),
                    disabled=filters.page <= 1,
                )
            )
            pager.add_widget(Text(f"Trang {filters.page}/{pages}", size=12))
            pager.add_widget(
                IconButton(
                    "chevron-right",
                    "Trang sau",
                    lambda: app.change_koc_page(1),
                    disabled=filters.page >= pages,
                )
            )
            body.add_widget(pager)
    return page(
        app,
        "Kho KOC",
        body,
        back=app.back_from_koc_directory if app.koc_scope else False,
        refresh=app.load_koc_directory,
    )


def profile(app):
    body = column(spacing=16, padding=20)
    data = app.state.koc_detail
    if app.busy:
        body.add_widget(Text("Đang tải hồ sơ KOC...", color=MUTED))
    elif app.error:
        body.add_widget(Text(app.error, bold=True))
        body.add_widget(Action("Thử lại", app.load_koc_profile))
    elif data:
        k = data["profile"]
        body.add_widget(Text(k["display_name"], size=27, bold=True))
        body.add_widget(
            info_card(
                "Thông tin KOC",
                [
                    ("Tài khoản", k.get("handle")),
                    ("Nền tảng", k.get("platform")),
                    ("Ngành hàng", ", ".join(k.get("categories") or [])),
                    ("Khu vực", k.get("region")),
                    ("Người theo dõi", number(k.get("follower_count"))),
                    ("ER nguồn (%)", number(k.get("engagement_rate"))),
                    ("Giá tham khảo", money(k.get("avg_fee_million"))),
                    ("Liên kết hồ sơ", safe_url(k.get("profile_url"))),
                ],
                MINT,
            )
        )
        body.add_widget(
            Text(
                "Giá trong kho là tham khảo; báo giá và giá chốt được lưu theo từng chiến dịch.",
                size=13,
                color=MUTED,
            )
        )
        if app.koc_scope:
            _button(app, body, "shortlist_save", k, "Thêm / cập nhật shortlist", YELLOW)
        body.add_widget(Text("Lịch sử trong doanh nghiệp", size=21, bold=True))
        for item in data.get("history", []):
            body.add_widget(
                info_card(
                    item.get("campaign_name") or "Chiến dịch",
                    [
                        ("Trạng thái", status(item.get("campaign_status"))),
                        ("Nhóm", dict(GROUPS).get(item.get("group_type"))),
                        ("Giá chốt", money(item.get("final_fee_million"))),
                        ("Hợp đồng", status(item.get("contract_status"))),
                    ],
                )
            )
        if not data.get("history"):
            body.add_widget(
                Text("Chưa có lịch sử hợp tác trong doanh nghiệp.", color=MUTED)
            )
        body.add_widget(Text("Rủi ro đã ghi nhận", size=21, bold=True))
        for risk in data.get("risks", []):
            body.add_widget(
                info_card(
                    risk.get("title") or "Rủi ro",
                    [
                        ("Mô tả", risk.get("description")),
                        ("Trạng thái", status(risk.get("status"))),
                    ],
                )
            )
        if not data.get("risks"):
            body.add_widget(
                Text("Chưa có cảnh báo được ghi nhận trong doanh nghiệp.", color=MUTED)
            )
    return page(
        app, "Hồ sơ KOC", body, back=app.close_koc_profile, refresh=app.load_koc_profile
    )


def shortlist(app, body):
    data = app.state.detail
    body.add_widget(Text("KOC & shortlist", size=23, bold=True))
    body.add_widget(
        Action("Tìm KOC trong kho", lambda: app.open_koc_directory(in_campaign=True))
    )
    for group, title in GROUPS:
        body.add_widget(Text("Nhóm " + title, size=21, bold=True))
        rows = [k for k in data.get("kocs", []) if k.get("group_type") == group]
        for k in rows:
            card = info_card(
                k.get("display_name") or "KOC",
                [
                    ("Nền tảng", k.get("platform")),
                    ("KOC báo giá", money(k.get("quoted_fee_million"))),
                    ("Doanh nghiệp đề nghị", money(k.get("offered_fee_million"))),
                    ("Giá chốt", money(k.get("final_fee_million"))),
                    ("Đàm phán", status(k.get("negotiation_status"))),
                    ("Hợp đồng", status(k.get("contract_status"))),
                    ("Ghi chú", k.get("notes")),
                ],
                MINT if group == "main" else PAPER,
            )
            card.add_widget(
                Action(
                    "Xem hồ sơ KOC",
                    lambda row=k: app.open_koc_profile(row["koc_id"]),
                    fill=PAPER,
                    ink=INK,
                )
            )
            for action, label in (
                ("shortlist_save", "Sửa nhóm / ghi chú"),
                ("offer_add", "Cập nhật giá đàm phán"),
                ("fee_finalize", "Chốt giá"),
                ("contract_save", "Soạn / sửa hợp đồng"),
                ("shortlist_remove", "Gỡ khỏi shortlist"),
            ):
                _button(app, card, action, k, label)
            if group_locked(data, k):
                card.add_widget(
                    Text(
                        "Giá và nhóm đang được bảo vệ bởi hợp đồng hoặc thanh toán.",
                        size=12,
                        color=MUTED,
                    )
                )
            offers = [
                r for r in data.get("offers", []) if r.get("campaign_koc_id") == k["id"]
            ]
            for offer in offers:
                card.add_widget(
                    info_card(
                        "KOC báo giá"
                        if offer["from_party"] == "koc"
                        else "Doanh nghiệp đề nghị",
                        [
                            ("Số tiền", money(offer.get("amount_million"))),
                            ("Bàn giao", offer.get("deliverables")),
                            ("Hạn", display_date(offer.get("deadline"))),
                            ("Ghi chú", offer.get("note")),
                            ("Ghi nhận lúc", display_date(offer.get("created_at"))),
                        ],
                    )
                )
            body.add_widget(card)
        if not rows:
            body.add_widget(Text("Chưa có KOC trong nhóm này.", color=MUTED))


def contracts(app, body):
    data = app.state.detail
    kocs = {k["id"]: k for k in data.get("kocs", [])}
    body.add_widget(Text("Hợp đồng KOC", size=23, bold=True))
    body.add_widget(
        Text(
            "Lưu nội dung bàn giao, quyền sử dụng và liên kết tệp. Các nút chuyển bước ghi nhận trạng thái; không tự gửi email hoặc ký điện tử.",
            size=13,
            color=MUTED,
        )
    )
    for k in data.get("kocs", []):
        if not latest_contract(data, k["id"]):
            _button(
                app,
                body,
                "contract_save",
                k,
                "Soạn hợp đồng: " + (k.get("display_name") or "KOC"),
                MINT,
            )
    for item in data.get("contracts", []):
        k = kocs.get(item["campaign_koc_id"], {})
        card = info_card(
            k.get("display_name") or "Hợp đồng KOC",
            [
                ("Trạng thái", status(item.get("status"))),
                ("Giá chốt", money(k.get("final_fee_million"))),
                ("Bàn giao", item.get("deliverables")),
                ("Kênh sử dụng", ", ".join(item.get("usage_channels") or [])),
                (
                    "Thời hạn sử dụng",
                    f"{item.get('usage_months')} tháng"
                    if item.get("usage_months") is not None
                    else None,
                ),
                (
                    "Độc quyền ngành",
                    "Có" if item.get("exclusive_industry") else "Không",
                ),
                ("Liên kết hợp đồng", safe_url(item.get("file_url"))),
                ("Ngày ký", display_date(item.get("signed_at"))),
            ],
        )
        _button(app, card, "contract_save", item, "Sửa hợp đồng")
        _button(app, card, "contract_stage", item, "Chuyển bước hợp đồng", MINT)
        body.add_widget(card)
    if not data.get("contracts"):
        body.add_widget(
            Text(
                "Chưa có hợp đồng. Chốt giá KOC trong tab KOC trước khi soạn hợp đồng.",
                color=MUTED,
            )
        )


def editor_summary(app, body):
    draft = app.editor
    data, record, action = draft["context"], draft["record"], draft["kind"]
    k = link_record(data, record, action) or record
    body.add_widget(
        info_card(
            k.get("display_name") or "KOC đang xử lý",
            [
                ("Chiến dịch", data["campaign"].get("name")),
                ("Nhóm", dict(GROUPS).get(k.get("group_type"))),
                ("KOC báo giá", money(k.get("quoted_fee_million"))),
                ("Doanh nghiệp đề nghị", money(k.get("offered_fee_million"))),
                ("Giá chốt", money(k.get("final_fee_million"))),
                ("Hợp đồng", status(k.get("contract_status"))),
            ],
            MINT,
        )
    )
    if action in ("offer_add", "fee_finalize"):
        body.add_widget(
            Text(
                "Giá được lưu theo chiến dịch, không thay giá tham khảo trong kho KOC.",
                size=13,
                color=MUTED,
            )
        )
    if action == "offer_add":
        body.add_widget(
            Text(
                "Ghi nhận đề nghị giá mới sẽ đưa KOC về đàm phán và bỏ giá chốt cũ.",
                size=13,
                color=MUTED,
            )
        )
    if action == "shortlist_remove":
        body.add_widget(
            Text(
                "Xác nhận gỡ KOC khỏi chiến dịch này. Hồ sơ trong kho được giữ nguyên.",
                size=13,
                color=MUTED,
            )
        )
    if action in ("contract_save", "contract_stage"):
        body.add_widget(
            Text(
                "Cần lưu liên kết tệp hợp đồng trước khi xác nhận đã ký. Khi đã gửi, đưa về bản nháp để bổ sung nội dung nếu cần.",
                size=13,
                color=MUTED,
            )
        )
