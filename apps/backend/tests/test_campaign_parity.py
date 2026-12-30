import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import ROOT
from apps.backend.app.modules.studio.schemas import (
    CAMPAIGN_GROUPS,
    CampaignDraft,
    CampaignQuery,
)
from apps.backend.app.modules.studio.service import StudioService
from apps.backend.app.modules.studio.workbench import WorkbenchService
from apps.backend.tests.test_marketing_workbench import draft as draft_payload
from apps.backend.tests.test_studio import IDENTITY, StudioGateway


@pytest.mark.parametrize("group", ["active", "pending", "finished"])
def test_campaign_group_is_filtered_on_server(group):
    gateway = StudioGateway()
    StudioService(gateway).campaigns(IDENTITY, CampaignQuery(group=group))
    query = next(q for name, q in gateway.queries if name == "campaigns")
    query.in_.assert_called_once_with("status", CAMPAIGN_GROUPS[group])


@pytest.mark.parametrize(
    "script",
    [
        "campaign_insights.mjs",
        "marketing_report_visuals.mjs",
        "marketing_dossiers.mjs",
        "campaign_shelf.mjs",
        "campaign_chrome.mjs",
    ],
)
def test_campaign_insights_contract(script):
    result = subprocess.run(
        ["node", str(Path(__file__).with_name(script))],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "change", [{"target_orders": -1}, {"target_er": 101}, {"desired_koc_count": 0}]
)
def test_extended_planning_fields_are_validated(change):
    with pytest.raises(ValidationError):
        CampaignDraft.model_validate({**draft_payload(), **change})


def test_extended_targets_are_planning_inputs_not_ai_values():
    data = CampaignDraft.model_validate(
        {
            **draft_payload(),
            "target_orders": 0,
            "target_er": "3.5",
            "desired_koc_count": 4,
        }
    )
    values, planning, kpi = WorkbenchService._plan_values(data)
    assert planning["desired_koc_count"] == 4
    assert kpi["target_orders"] == 0 and kpi["target_er"] == "3.5"
    assert kpi["metrics_type"] == "planning_targets_not_measurements"
    assert not {"target_orders", "target_er", "desired_koc_count"} & values.keys()
