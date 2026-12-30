"""Content and sourced results, sharing the existing campaign cards."""

from ..state.editing import can_manage
from ..state.models import display_date, money, number, status
from ..widgets.core import Action, Text
from ..widgets.theme import INK, MINT, MUTED, PAPER


def content(app, body, entry):
    data = app.state.detail
    editable = can_manage(app.state.profile, data)
    body.add_widget(Text("Nội dung & lịch đăng", size=21, bold=True))
    if editable:
        body.add_widget(
            Action(
                "Tạo nội dung", lambda: app.open_editor("content_save", "Tạo nội dung")
            )
        )
    kocs = {r["id"]: r["display_name"] for r in data.get("kocs", [])}
    for item in data.get("content", []):
        card = entry(
            item["title"],
            [
                ("Trạng thái", status(item["status"])),
                ("Nền tảng", item["platform"]),
                ("KOC", kocs.get(item.get("campaign_koc_id"), "Chưa phân công")),
                ("Ngày đăng", display_date(item.get("publish_date"))),
                ("Giờ đăng", item.get("publish_time") or "Chưa đặt"),
                ("Brief", item.get("brief")),
                ("Caption", item.get("caption")),
                ("Liên kết bản nội dung", item.get("file_url")),
                ("Liên kết bài đã đăng", item.get("published_url")),
            ],
        )
        if editable and item["status"] != "published":
            card.add_widget(
                Action(
                    "Sửa nội dung",
                    lambda record=item: app.open_editor(
                        "content_save", "Sửa nội dung", record
                    ),
                    fill=PAPER,
                    ink=INK,
                )
            )
        if editable and item["status"] in ("assigned", "needs_revision"):
            card.add_widget(
                Action(
                    "Nộp kiểm tra",
                    lambda record=item: app.open_editor(
                        "content_stage",
                        "Nộp nội dung kiểm tra",
                        record,
                        stage="submitted",
                    ),
                )
            )
        if editable and item["status"] == "approved":
            card.add_widget(
                Action(
                    "Xác nhận đã đăng",
                    lambda record=item: app.open_editor(
                        "content_stage", "Xác nhận đã đăng", record, stage="published"
                    ),
                    fill=MINT,
                    ink=INK,
                )
            )
        body.add_widget(card)
    if not data.get("content"):
        body.add_widget(Text("Chưa có nội dung.", color=MUTED))


def results(app, body, entry):
    data = app.state.detail
    body.add_widget(Text("Kết quả thực tế", size=21, bold=True))
    if can_manage(app.state.profile, data):
        body.add_widget(
            Action(
                "Nhập kết quả chiến dịch",
                lambda: app.open_editor("actual_save", "Nhập kết quả chiến dịch"),
            )
        )
        if data.get("kocs"):
            body.add_widget(
                Action(
                    "Nhập kết quả theo KOC",
                    lambda: app.open_editor("performance_add", "Nhập kết quả KOC"),
                    fill=PAPER,
                    ink=INK,
                )
            )
    body.add_widget(
        Text(
            "Các bản đo được lưu riêng theo nguồn và kỳ đo; không cộng dồn các kỳ có thể trùng nhau.",
            size=12,
            color=MUTED,
        )
    )
    kocs = {r["id"]: r["display_name"] for r in data.get("kocs", [])}
    for key, title in (("actuals", "Toàn chiến dịch"), ("performance", "Theo KOC")):
        body.add_widget(Text(title, size=19, bold=True))
        for item in data.get(key, []):
            fields = [
                (
                    "Kỳ đo",
                    f"{display_date(item.get('measured_from'))} - {display_date(item.get('measured_to'))}",
                ),
                ("Nguồn", item.get("source")),
                *(
                    (label, number(item.get(name)))
                    for name, label in (
                        ("views", "Lượt xem"),
                        ("engagements", "Tương tác"),
                        ("likes", "Lượt thích"),
                        ("comments", "Bình luận"),
                        ("shares", "Chia sẻ"),
                        ("saves", "Lượt lưu"),
                        ("clicks", "Lượt nhấp"),
                        ("orders", "Đơn hàng"),
                    )
                ),
                ("Doanh thu", money(item.get("revenue_million"))),
                ("Chi phí", money(item.get("cost_million"))),
                (
                    "Quy nguồn doanh thu",
                    {
                        "utm": "UTM",
                        "coupon": "Mã giảm giá",
                        "affiliate": "Tiếp thị liên kết",
                    }.get(item.get("attribution_method"), "Chưa xác định"),
                ),
            ]
            if key == "performance":
                fields.append(("Ghi chú", item.get("note")))
            body.add_widget(
                entry(
                    kocs.get(item.get("campaign_koc_id"), "Kết quả chiến dịch"),
                    fields,
                    MINT,
                )
            )
        if not data.get(key):
            body.add_widget(Text("Chưa có số liệu được nhập.", color=MUTED))
