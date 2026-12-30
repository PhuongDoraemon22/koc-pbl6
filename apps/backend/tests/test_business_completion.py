"""Manual web completion: no network, real users or AI fixtures."""

from io import BytesIO
from unittest.mock import Mock
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from openpyxl import Workbook, load_workbook
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService
from apps.backend.app.modules.studio.measurements import (
    Measurement,
    ResultsImport,
    observation_metrics,
)
from apps.backend.app.modules.studio.operations import (
    OperationsService,
    WorkspaceCommand,
)
from apps.backend.app.modules.studio.spreadsheets import (
    parse_measurements,
    report_bytes,
    template_bytes,
)
from apps.backend.tests.test_auth import client as client  # noqa: PLC0414
from apps.backend.tests.test_auth import headers, login
from apps.backend.tests.test_campaign_workflows import Gateway, identity


def measurement(**changes):
    return {
        "measured_from": "2026-01-01",
        "measured_to": "2026-01-07",
        "source": "Isolated test",
        "views": 10000,
        "likes": 600,
        "comments": 120,
        "shares": 40,
        "saves": 20,
        "clicks": 200,
        "orders": 10,
        "cost_million": 1,
        "revenue_million": 3.4,
        "attribution_method": "utm",
        **changes,
    }


def workspace():
    return {
        "business_schema_version": 1,
        "can_manage": True,
        "export_allowed": True,
        "campaign": {
            "id": str(uuid4()),
            "name": '=HYPERLINK("test")',
            "status": "running",
            "updated_at": "2026-10-19T00:00:00Z",
        },
        "kocs": [],
        "actuals": [measurement(engagements=780)],
        "performance": [],
    }


def csv_bytes(values):
    import csv
    from io import StringIO

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(values.keys())
    writer.writerow(values.values())
    return output.getvalue().encode("utf-8-sig")


def test_measurement_unknown_is_not_zero_and_components_must_match():
    result = Measurement.model_validate(measurement())
    assert result.engagements == 780
    assert Measurement.model_validate(measurement(saves=None)).engagements is None
    assert (
        Measurement.model_validate(
            {
                "source": "Known zero",
                "views": 0,
                "measured_from": "2026-01-01",
                "measured_to": "2026-01-07",
            }
        ).clicks
        is None
    )
    with pytest.raises(ValidationError):
        Measurement.model_validate(measurement(engagements=999))
    with pytest.raises(ValidationError):
        Measurement.model_validate(measurement(measured_to="2099-01-01"))


def test_derived_metrics_require_attributed_revenue_and_use_vnd():
    result = observation_metrics(measurement(engagements=780))
    assert result["er"] == pytest.approx(0.078) and result["cvr"] == pytest.approx(0.05)
    assert result["cpv"] == 100 and result["roi"] == pytest.approx(2.4)
    assert observation_metrics(measurement(attribution_method=None))["roas"] is None
    assert observation_metrics(measurement(cost_million=0))["roi"] is None


def test_duplicate_batch_and_overlarge_batch_rejected():
    with pytest.raises(ValidationError):
        ResultsImport(kind="actuals", rows=[measurement(), measurement()])
    with pytest.raises(ValidationError):
        ResultsImport(kind="actuals", rows=[measurement()] * 201)


def test_spreadsheet_template_has_no_fabricated_measurements():
    book = load_workbook(
        BytesIO(template_bytes("actuals", workspace())), read_only=True
    )
    assert book.active.max_row == 1 and "orders" in next(book.active.values)
    book.close()


def test_csv_preview_normalizes_but_does_not_persist():
    result = parse_measurements(
        csv_bytes(measurement()), "test.csv", "actuals", workspace()
    )
    assert result["can_import"] and result["rows"][0]["engagements"] == 780
    assert result["rows"][0]["orders"] == 10
    bad = parse_measurements(
        csv_bytes(measurement(orders=-1)), "test.csv", "actuals", workspace()
    )
    assert not bad["can_import"] and not bad["rows"] and bad["errors"][0]["row"] == 2


@pytest.mark.parametrize(
    "mutation",
    [
        {"measured_to": "2099-01-01"},
        {"source": ""},
        {"views": "NaN"},
        {"engagements": 999},
    ],
)
def test_preview_rejects_invalid_source_rows(mutation):
    result = parse_measurements(
        csv_bytes(measurement(**mutation)), "test.csv", "actuals", workspace()
    )
    assert not result["can_import"] and result["rows"] == []


def test_excel_formula_macro_external_link_and_oversize_rejected():
    book = Workbook()
    sheet = book.active
    sheet.append(["source", "views", "measured_from", "measured_to"])
    sheet.append(["Test source", "=1+1", "2026-01-01", "2026-01-07"])
    out = BytesIO()
    book.save(out)
    book.close()
    with pytest.raises(AppError):
        parse_measurements(out.getvalue(), "test.xlsx", "actuals", workspace())
    for name in ["xl/vbaProject.bin", "xl/externalLinks/externalLink1.xml"]:
        archive = BytesIO()
        with ZipFile(archive, "w", ZIP_DEFLATED) as z:
            z.writestr(name, "invalid")
        with pytest.raises(AppError):
            parse_measurements(archive.getvalue(), "test.xlsx", "actuals", workspace())
    with pytest.raises(AppError):
        parse_measurements(
            b"x" * (2 * 1024 * 1024 + 1), "test.csv", "actuals", workspace()
        )


def test_excel_real_values_and_unknown_header():
    book = Workbook()
    sheet = book.active
    row = measurement()
    sheet.append(list(row))
    sheet.append(list(row.values()))
    out = BytesIO()
    book.save(out)
    book.close()
    result = parse_measurements(out.getvalue(), "test.xlsx", "actuals", workspace())
    assert result["can_import"] and result["count"] == 1
    with pytest.raises(AppError):
        parse_measurements(
            csv_bytes(measurement(extra="unknown")), "test.csv", "actuals", workspace()
        )


def test_export_xlsx_real_workbook_csv_preserves_zero_and_neutralizes_formula():
    data = workspace()
    data["actuals"][0]["orders"] = 0
    result = report_bytes(data, "actuals", "csv").decode("utf-8-sig")
    assert "'=HYPERLINK" in result and ",0," in result
    book = load_workbook(
        BytesIO(report_bytes(data, "actuals", "xlsx")), data_only=False
    )
    assert book.active["A2"].data_type == "s" and book.active["A2"].value.startswith(
        "'="
    )
    assert book.active.freeze_panes == "A2"
    book.close()


def test_lifecycle_reports_use_current_budget_and_preserve_source_documents():
    import csv
    from io import StringIO
    data = workspace()
    data['campaign'].update(total_budget_million=50, reserve_budget_million=5)
    data['finance'] = {'commitment_million': 12, 'expenses_million': 3, 'paid_million': 0}
    data['budgets'] = [{'amount_million': 999, 'status': 'rejected'}]
    budget = list(csv.reader(StringIO(report_bytes(data, 'budgets', 'csv').decode('utf-8-sig'))))
    assert budget[1][1:] == ['50', '5', '12', '3', '0']
    data['kocs'] = [{'id':'ck', 'display_name':'KOC Việt Nam'}]
    data['content'] = [{'id':'post', 'campaign_koc_id':'ck', 'title':'Bài đăng'}]
    data['compliance'] = [{'content_item_id':'post', 'status':'failed', 'checklist':[{'label':'Quyền', 'checked':False}], 'issues':['=malicious()'], 'override_reason':'Chưa đủ bằng chứng'}]
    data['offers'] = [{'campaign_koc_id':'ck', 'from_party':'koc', 'amount_million':2, 'note':'=malicious()'}]
    data['approvals'] = [{'id':'packet', 'packet_no':2, 'status':'waiting', 'current_level':'level_1'}]
    data['contracts'] = [{'campaign_koc_id':'ck', 'usage_channels':['TikTok','Facebook'], 'exclusive_industry':False}]
    for kind in ('compliance','negotiations','approvals','contracts'):
        raw = report_bytes(data, kind, 'csv').decode('utf-8-sig')
        assert ('KOC Việt Nam' in raw) if kind != 'approvals' else ('level_1' in raw)
        book = load_workbook(BytesIO(report_bytes(data, kind, 'xlsx')), data_only=False)
        assert book.active.max_row == 2
        assert all(cell.data_type != 'f' for row in book.active for cell in row)
        book.close()
    assert 'checked' in report_bytes(data, 'compliance', 'csv').decode('utf-8-sig')
    data['members'] = [{'id':'manager','full_name':'Quản lý'}, {'id':'admin','full_name':'Quản trị'}]
    data['decisions'] = [{'packet_id':'packet','level':'level_1','decided_by':'manager','decision':'approve','reason':'Đủ hồ sơ'},
                         {'packet_id':'packet','level':'high_level','decided_by':'admin','decision':'approve','reason':'Trong hạn mức'}]
    approvals = list(csv.reader(StringIO(report_bytes(data, 'approvals', 'csv').decode('utf-8-sig'))))
    assert len(approvals) == 3
    assert 'Quản lý' in approvals[1] and 'Quản trị' in approvals[2]
    assert 'Đủ hồ sơ' in approvals[1] and 'Trong hạn mức' in approvals[2]


def test_rpcs_use_caller_and_new_migration_only_for_new_commands():
    gateway = Gateway()
    service = CampaignService(gateway)
    data = CampaignCommand(
        action="actual_save",
        request_id=uuid4(),
        expected_updated_at="2026-10-19T00:00:00Z",
        payload=measurement(),
    )
    service.command(identity(), "campaign", data)
    assert gateway.client_mock.rpc.call_args.args[0] == "campaign_extra_command"
    brand = WorkspaceCommand(
        action="brand_save",
        request_id=uuid4(),
        expected_updated_at="2026-10-19T00:00:00Z",
        payload={
            "name": "Brand",
            "primary_color": "#C9C3F2",
            "secondary_color": "#B5D8C5",
            "competitors": ["Competitor"],
        },
    )
    OperationsService(gateway).command(identity("business_admin"), brand)
    assert gateway.client_mock.rpc.call_args.args[0] == "brand_command"
    assert all(scope == (False, "caller-jwt") for scope in gateway.scopes)


def test_import_routes_auth_csrf_owner_and_validated_preview(client):
    path = f"/api/v1/studio/campaigns/{uuid4()}/import-preview"
    assert client.post(path, headers=headers(client)).status_code == 401
    login(client)
    mock = Mock()
    client.app.state.campaign_workflows = mock
    mock.manual.return_value = workspace()
    assert client.post(path).status_code == 403
    response = client.post(
        path,
        headers=headers(client),
        files={"file": ("test.csv", csv_bytes(measurement()), "text/csv")},
    )
    assert response.status_code == 200 and response.json()["can_import"]
    mock.manual.return_value = {**workspace(), "can_manage": False}
    assert (
        client.post(
            path,
            headers=headers(client),
            files={"file": ("test.csv", csv_bytes(measurement()), "text/csv")},
        ).status_code
        == 403
    )


def test_runtime_health_is_admin_only(client):
    login(client)
    assert client.get("/api/v1/operations/health").status_code == 403
    client.app.state.auth.profile["role"] = "system_admin"
    response = client.get("/api/v1/operations/health")
    assert response.status_code == 200 and response.json()["api_memory_mb"] > 0


def test_risk_source_is_not_an_ai_finding_and_calendar_dates_ordered():
    base = {"request_id": uuid4(), "expected_updated_at": "2026-10-19T00:00:00Z"}
    result = CampaignCommand(
        action="risk_create",
        payload={
            "title": "Manual risk",
            "description": "Reported source",
            "level": "medium",
            "source": "Known evidence",
        },
        **base,
    )
    assert result.payload["source"] == "Known evidence"
    with pytest.raises(ValidationError):
        CampaignCommand(
            action="content_schedule",
            payload={
                "id": uuid4(),
                "draft_due_date": "2026-01-09",
                "publish_date": "2026-01-07",
            },
            **base,
        )


@pytest.mark.parametrize(
    "argv,send,limit", [([], False, 500), (["--send", "--limit", "20"], True, 20)]
)
def test_reminder_cli_defaults_to_preview(monkeypatch, capsys, argv, send, limit):
    from apps.backend.scripts import send_reminders

    gateway = Gateway()
    monkeypatch.setattr(send_reminders.Settings, "load", lambda: object())
    monkeypatch.setattr(send_reminders, "SupabaseGateway", lambda settings: gateway)
    assert send_reminders.main(argv) == 0
    assert gateway.client_mock.rpc.call_args.args == (
        "send_business_reminders",
        {"p_send": send, "p_limit": limit},
    )
    assert gateway.scopes == [(True, None)]
    assert "ok" in capsys.readouterr().out


def test_reminder_cli_sanitizes_provider_failure(monkeypatch, capsys):
    from apps.backend.scripts import send_reminders

    monkeypatch.setattr(send_reminders.Settings, "load", lambda: object())
    monkeypatch.setattr(
        send_reminders,
        "SupabaseGateway",
        lambda settings: Gateway(RuntimeError("SECRET-DONT-PRINT")),
    )
    assert send_reminders.main([]) == 1
    assert "SECRET-DONT-PRINT" not in capsys.readouterr().out
