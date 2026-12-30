"""Bounded spreadsheet IO. Never evaluate formulas or execute workbook links."""

import csv
import json
from datetime import date, datetime
from io import BytesIO, StringIO
from pathlib import PurePath
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import ValidationError

from ...core.errors import AppError
from .measurements import (
    Measurement,
    PerformanceMeasurement,
    ResultsImport,
    observation_metrics,
)

MAX_UPLOAD = 2 * 1024 * 1024
MEASUREMENT_COLUMNS = [
    "measured_from",
    "measured_to",
    "views",
    "likes",
    "comments",
    "shares",
    "saves",
    "engagements",
    "clicks",
    "orders",
    "revenue_million",
    "cost_million",
    "attribution_method",
    "source",
]
REPORTS = {
    "actuals": (
        [
            "Ngày nhập",
            "Kỳ đo từ",
            "Kỳ đo đến",
            "Lượt xem",
            "Tương tác",
            "Lượt nhấp",
            "Đơn hàng",
            "Doanh thu (triệu)",
            "Chi phí (triệu)",
            "Quy doanh thu",
            "Nguồn",
        ],
        [
            "created_at",
            "measured_from",
            "measured_to",
            "views",
            "engagements",
            "clicks",
            "orders",
            "revenue_million",
            "cost_million",
            "attribution_method",
            "source",
        ],
    ),
    "performance": (
        [
            "KOC",
            "Mã hợp tác KOC",
            "Kỳ đo từ",
            "Kỳ đo đến",
            "Lượt xem",
            "Tương tác",
            "Lượt nhấp",
            "Đơn hàng",
            "Doanh thu (triệu)",
            "Chi phí (triệu)",
            "Quy doanh thu",
            "Nguồn",
        ],
        [
            "koc_name",
            "campaign_koc_id",
            "measured_from",
            "measured_to",
            "views",
            "engagements",
            "clicks",
            "orders",
            "revenue_million",
            "cost_million",
            "attribution_method",
            "source",
        ],
    ),
    "contracts": (
        ["KOC", "Trạng thái", "Bàn giao", "Kênh được sử dụng", "Số tháng sử dụng", "Độc quyền ngành", "Ngày ký"],
        ["koc_name", "status", "deliverables", "usage_channels", "usage_months", "exclusive_industry", "signed_at"],
    ),
    "payments": (
        ["KOC", "Khoản chi", "Số tiền (triệu)", "Hạn chi", "Trạng thái", "Ngày chi"],
        ["koc_name", "label", "amount_million", "due_date", "status", "paid_at"],
    ),
    "content": (
        [
            "Nội dung",
            "Nền tảng",
            "Hạn bản nháp",
            "Hạn duyệt",
            "Ngày đăng",
            "Giờ đăng",
            "Trạng thái",
            "Link bài",
        ],
        [
            "title",
            "platform",
            "draft_due_date",
            "review_due_date",
            "publish_date",
            "publish_time",
            "status",
            "published_url",
        ],
    ),
    "reviews": (
        ["KOC", "Chất lượng", "Đúng hạn", "Giao tiếp", "Hợp tác lần sau", "Ghi chú"],
        [
            "koc_name",
            "content_score",
            "timeliness_score",
            "communication_score",
            "decision",
            "note",
        ],
    ),
    "budgets": (
        ["Tổng ngân sách (triệu)", "Dự phòng (triệu)", "Cam kết KOC (triệu)", "Chi phí khác (triệu)", "Đã chi KOC (triệu)"],
        ["total_budget_million", "reserve_budget_million", "commitment_million", "expenses_million", "paid_million"],
    ),
    "compliance": (
        ["Nội dung", "KOC", "Trạng thái", "Checklist", "Vấn đề", "Lý do quyết định", "Ngày kiểm tra"],
        ["content_title", "koc_name", "status", "checklist", "issues", "override_reason", "checked_at"],
    ),
    "negotiations": (
        ["KOC", "Bên đề nghị", "Phí (triệu)", "Bàn giao", "Hạn", "Ghi chú", "Ngày ghi nhận"],
        ["koc_name", "from_party", "amount_million", "deliverables", "deadline", "note", "created_at"],
    ),
    "approvals": (
        ["Mã hồ sơ", "Phiên bản", "Trạng thái", "Cấp hiện tại", "Người gửi", "Ngày gửi", "Ngày giải quyết", "Cấp quyết định", "Quyết định", "Người duyệt", "Lý do", "Thời điểm quyết định"],
        ["id", "packet_no", "status", "current_level", "submitted_by", "submitted_at", "resolved_at", "decision_level", "decision", "decided_by", "reason", "decided_at"],
    ),
}


def safe_cell(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub("", value)
        if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + value
    return value


def workbook_bytes(sheets):
    book = Workbook()
    book.remove(book.active)
    for title, rows in sheets:
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append([safe_cell(v) for v in row])
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="353258")
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = min(
                48, max(16, len(str(column[0].value or "")) + 3)
            )
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


def template_bytes(kind, workspace):
    if kind not in ("actuals", "performance"):
        raise AppError("Loại nhập dữ liệu không hợp lệ.", 422)
    columns = (
        ["campaign_koc_id"] if kind == "performance" else []
    ) + MEASUREMENT_COLUMNS
    sheets = [("Du lieu", [columns])]
    if kind == "performance" and workspace.get("export_allowed"):
        sheets.append(
            (
                "Ma hop tac KOC",
                [["campaign_koc_id", "KOC"]]
                + [[k["id"], k["display_name"]] for k in workspace["kocs"]],
            )
        )
    return workbook_bytes(sheets)


def report_bytes(workspace, kind, output_format):
    if kind not in REPORTS or output_format not in ("csv", "xlsx"):
        raise AppError("Loại báo cáo không hợp lệ.", 422)
    titles, keys = REPORTS[kind]
    if kind in ("actuals", "performance"):
        titles = titles + [
            "Lượt thích",
            "Bình luận",
            "Chia sẻ",
            "Lượt lưu",
            "ER (%)",
            "CTR (%)",
            "CVR (%)",
            "ROI (%)",
            "CPV (VND)",
            "CPE (VND)",
            "CPM (VND)",
            "ROAS",
        ]
        keys = keys + [
            "likes",
            "comments",
            "shares",
            "saves",
            "er",
            "ctr",
            "cvr",
            "roi",
            "cpv",
            "cpe",
            "cpm",
            "roas",
        ]
    names = {k["id"]: k["display_name"] for k in workspace["kocs"]}
    rows = [["Chiến dịch", *titles]]
    records = workspace.get(kind, [])
    if kind == "budgets":
        records = [{**workspace.get("finance", {}), **{key:workspace["campaign"].get(key) for key in ("total_budget_million", "reserve_budget_million")}}]
    elif kind == "negotiations":
        records = workspace.get("offers", [])
    elif kind == "compliance":
        content = {item["id"]:item for item in workspace.get("content", [])}
        records = [{**row, "content_title":content.get(row.get("content_item_id"), {}).get("title"),
                    "campaign_koc_id":content.get(row.get("content_item_id"), {}).get("campaign_koc_id")} for row in records]
    elif kind == "approvals":
        members = {member['id']:member.get('full_name') or member['id'] for member in workspace.get('members', [])}
        records = [{**packet, 'submitted_by':members.get(packet.get('submitted_by'), packet.get('submitted_by')),
                    **{key:decision.get(key) for key in ('decision','reason','decided_at')},
                    'decision_level':decision.get('level'), 'decided_by':members.get(decision.get('decided_by'), decision.get('decided_by'))}
                   for packet in records for decision in ([d for d in workspace.get('decisions', []) if d.get('packet_id') == packet['id']] or [{}])]
    for record in records:
        record = {**record, "koc_name": names.get(record.get("campaign_koc_id"), "")}
        if kind in ("actuals", "performance"):
            metrics = observation_metrics(record)
            record.update(
                {
                    key: value * 100
                    if value is not None and key in ("er", "ctr", "cvr", "roi")
                    else value
                    for key, value in metrics.items()
                }
            )
        rows.append([workspace["campaign"]["name"], *[record.get(key) for key in keys]])
    if output_format == "xlsx":
        return workbook_bytes([("Bao cao", rows)])
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerows([[safe_cell(v) for v in row] for row in rows])
    return ("\ufeff" + stream.getvalue()).encode("utf-8")


def parse_measurements(content, filename, kind, workspace):
    if not content or len(content) > MAX_UPLOAD:
        raise AppError("Tệp phải có dữ liệu và không vượt 2 MB.", 422)
    if kind not in ("actuals", "performance"):
        raise AppError("Loại dữ liệu không hợp lệ.", 422)
    extension = PurePath(filename or "").suffix.lower()
    book = None
    try:
        if extension == ".csv":
            iterator = csv.reader(
                StringIO(content.decode("utf-8-sig"), newline=""), strict=True
            )
        elif extension == ".xlsx":
            with ZipFile(BytesIO(content)) as archive:
                entries = archive.infolist()
                if (
                    len(entries) > 300
                    or sum(e.file_size for e in entries) > 20 * 1024 * 1024
                    or any(
                        "vbaproject" in e.filename.lower()
                        or "externallinks/" in e.filename.lower()
                        for e in entries
                    )
                ):
                    raise AppError(
                        "Tệp Excel quá lớn hoặc chứa macro/liên kết ngoài.", 422
                    )
            book = load_workbook(
                BytesIO(content), read_only=True, data_only=False, keep_links=False
            )
            sheet = book.worksheets[0]
            if (
                not sheet.max_column
                or not sheet.max_row
                or sheet.max_row > 201
                or sheet.max_column > 24
            ):
                raise AppError("Mỗi lần nhập tối đa 200 dòng và 24 cột.", 422)

            def cell_rows():
                for cells in sheet.iter_rows(
                    max_row=min(sheet.max_row, 202), max_col=sheet.max_column
                ):
                    if any(c.data_type == "f" for c in cells):
                        raise AppError(
                            "Không nhận ô công thức. Hãy chuyển thành giá trị trước khi nhập.",
                            422,
                        )
                    yield [
                        c.value.isoformat()
                        if isinstance(c.value, (datetime, date))
                        else c.value
                        for c in cells
                    ]

            iterator = cell_rows()
        else:
            raise AppError("Chỉ nhận CSV UTF-8 hoặc Excel .xlsx.", 422)
        header = [str(c or "").strip() for c in next(iterator)]
        allowed = set(
            MEASUREMENT_COLUMNS
            + (["campaign_koc_id", "note"] if kind == "performance" else [])
        )
        if (
            not header
            or len(header) != len(set(header))
            or any(k not in allowed for k in header)
            or not {"source", "measured_from", "measured_to"} <= set(header)
        ):
            raise AppError("Tên cột chưa đúng hoặc bị trùng. Hãy dùng tệp mẫu.", 422)
        if kind == "performance" and "campaign_koc_id" not in header:
            raise AppError("Thiếu cột campaign_koc_id.", 422)
        normalized, errors = [], []
        model = Measurement if kind == "actuals" else PerformanceMeasurement
        for index, values in enumerate(iterator, 2):
            if index > 201:
                raise AppError("Mỗi lần nhập tối đa 200 dòng.", 422)
            if not any(v not in (None, "") for v in values):
                continue
            if len(values) != len(header):
                errors.append({"row": index, "message": "Số cột không khớp tiêu đề."})
                continue
            row = dict(zip(header, values))
            row = {k: (v.strip() if isinstance(v, str) else v) for k, v in row.items()}
            row = {k: (None if v == "" or v is None else v) for k, v in row.items()}
            if "note" in row and row["note"] is None:
                row["note"] = ""
            for key in ("measured_from", "measured_to"):
                if isinstance(row.get(key), str):
                    row[key] = row[key].split("T")[0]
            try:
                record = model.model_validate(row).model_dump(mode="json")
                if kind == "performance" and not any(
                    k["id"] == record["campaign_koc_id"] for k in workspace["kocs"]
                ):
                    raise ValueError("Mã hợp tác KOC không thuộc chiến dịch này.")
                normalized.append(record)
            except (ValidationError, ValueError):
                errors.append(
                    {
                        "row": index,
                        "message": "Số liệu, nguồn, kỳ đo hoặc mã hợp tác KOC chưa hợp lệ.",
                    }
                )
        if not normalized and not errors:
            raise AppError("Tệp chưa có dòng dữ liệu.", 422)
        if not errors:
            try:
                ResultsImport(kind=kind, rows=normalized)
            except ValidationError:
                errors.append(
                    {"row": 0, "message": "Có dòng trùng KOC/kỳ đo trong cùng tệp."}
                )
        return {
            "kind": kind,
            "rows": normalized if not errors else [],
            "errors": errors,
            "count": len(normalized),
            "can_import": not errors,
        }
    except AppError:
        raise
    except (
        UnicodeError,
        csv.Error,
        BadZipFile,
        StopIteration,
        ValueError,
        KeyError,
        OSError,
        IndexError,
        InvalidFileException,
        DefusedXmlException,
        ParseError,
        RuntimeError,
    ):
        raise AppError(
            "Không đọc được tệp. Hãy kiểm tra định dạng và dùng tệp mẫu.", 422
        ) from None
    finally:
        if book is not None:
            book.close()
