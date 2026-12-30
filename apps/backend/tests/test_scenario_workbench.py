import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import ROOT
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService
from apps.backend.tests.test_campaign_workflows import Gateway, command, identity


def plan(**changes):
    return {
        "name": "Kịch bản thủ công",
        "estimated_cost_million": "40",
        "koc_percent": 70,
        "ads_percent": 15,
        "large_count": 0,
        "medium_count": 0,
        "micro_count": 3,
        "platform": "TikTok",
        "format": "Video ngắn",
        **changes,
    }


@pytest.mark.parametrize(
    "change",
    [
        {"micro_fee_million": "-1"},
        {"production_cost_million": "0.001"},
        {"micro_fee_million": 0},
        {"micro_fee_million": 2, "cost_source": "  "},
        {"micro_count": 1001},
        {"ads_percent": 31},
        {"predicted_views_min": 100},
    ],
)
def test_invalid_scenario_assumptions(change):
    with pytest.raises(ValidationError):
        CampaignCommand.model_validate(command("scenario_save", plan(**change)))


def test_zero_and_missing_costs_stay_distinct_and_use_caller_rpc():
    data = CampaignCommand.model_validate(
        command(
            "scenario_save",
            plan(
                micro_fee_million="2.25",
                production_cost_million=0,
                cost_source="Báo giá tham chiếu",
            ),
        )
    )
    assert data.payload["production_cost_million"] == "0"
    assert data.payload["large_fee_million"] is None
    gateway = Gateway()
    CampaignService(gateway).command(identity(), "campaign-id", data)
    assert gateway.scopes == [(False, "caller-jwt")]
    assert gateway.client_mock.rpc.call_args.args[0] == "campaign_scenario_command"


@pytest.mark.parametrize("code", ["PGRST202", "42P01", "42883", "42703"])
def test_missing_scenario_migration_names_011(code):
    error = RuntimeError("Private database detail")
    error.code = code
    with pytest.raises(AppError) as caught:
        CampaignService(Gateway(error)).command(
            identity(),
            "campaign-id",
            CampaignCommand.model_validate(command("scenario_save", plan())),
        )
    assert caught.value.status_code == 503
    assert "011_scenario_workbench.sql" in caught.value.message
    assert "Private" not in caught.value.message


def test_network_error_is_not_reported_as_missing_migration():
    with pytest.raises(AppError) as caught:
        CampaignService(Gateway(RuntimeError("Network unavailable"))).command(
            identity(),
            "id",
            CampaignCommand.model_validate(command("scenario_save", plan())),
        )
    assert "011_" not in caught.value.message


def test_scenario_model():
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("scenario_model.mjs"))],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr
