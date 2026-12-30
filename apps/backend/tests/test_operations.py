from pathlib import Path
import subprocess
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.config import ROOT
from apps.backend.app.modules.studio.campaigns import CampaignCommand
from apps.backend.app.modules.studio.operations import WorkspaceCommand
from apps.backend.app.core.errors import AppError
from apps.backend.tests.test_campaign_workflows import Gateway, identity


@pytest.mark.parametrize(
    "action,payload",
    [
        (
            "member_update",
            {"id": str(uuid4()), "role": "system_admin", "is_active": True},
        ),
        ("company_save", {"name": "X", "company_id": str(uuid4())}),
        (
            "policies_save",
            {
                "require_disclosure": "false",
                "require_rejection_reason": True,
                "allow_exports": True,
            },
        ),
        ("rules_save", {"approval_sla_days": 0}),
        (
            "broadcast_save",
            {
                "title": "Valid",
                "body": "Text",
                "active_from": "2026-10-19T00:00:00Z",
                "active_until": "2026-10-18T00:00:00Z",
            },
        ),
    ],
)
def test_workspace_input_rejects_invalid_or_privileged_fields(action, payload):
    with pytest.raises(ValidationError):
        WorkspaceCommand.model_validate(
            {
                "action": action,
                "request_id": str(uuid4()),
                "expected_updated_at": "2026-10-19T00:00:00Z",
                "payload": payload,
            }
        )


@pytest.mark.parametrize(
    "action,payload",
    [
        (
            "content_save",
            {"title": "Real content", "platform": "TikTok", "status": "approved"},
        ),
        ("fee_finalize", {"campaign_koc_id": str(uuid4()), "amount_million": -1}),
        (
            "review_add",
            {
                "campaign_koc_id": str(uuid4()),
                "content_score": 6,
                "timeliness_score": 5,
                "communication_score": 5,
                "decision": "repeat",
                "note": "Bad score",
            },
        ),
        (
            "actual_save",
            {
                "views": 10,
                "engagements": 1,
                "clicks": 1,
                "cost_million": 1,
                "revenue_million": 1,
                "source": "",
                "measured_from": "2026-10-01",
                "measured_to": "2026-10-02",
            },
        ),
        (
            "shortlist_save",
            {"koc_id": str(uuid4()), "group_type": "main", "fit_score": 100},
        ),
        ("compliance_review", {"id": str(uuid4()), "decision": "auto_ai_approved"}),
    ],
)
def test_manual_workflow_input_never_accepts_ai_or_self_approval_fields(
    action, payload
):
    with pytest.raises(ValidationError):
        CampaignCommand.model_validate(
            {
                "action": action,
                "request_id": str(uuid4()),
                "expected_updated_at": "2026-10-19T00:00:00Z",
                "payload": payload,
            }
        )


@pytest.mark.skipif(
    not (ROOT / ".local/frontend-tools/node_modules/@electric-sql/pglite").exists(),
    reason="PGlite QA dependency not installed",
)
def test_non_ai_workflows_on_real_ephemeral_postgres():
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("operations_postgres.mjs"))],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert '"ok":true' in result.stdout


@pytest.mark.parametrize("code,mentions_migration", [("", False), ("PGRST202", True)])
def test_manual_network_error_is_not_misreported_as_missing_migration(
    code, mentions_migration
):
    from apps.backend.app.modules.studio.campaigns import CampaignService

    error = RuntimeError("Private upstream detail")
    error.code = code
    with pytest.raises(AppError) as caught:
        CampaignService(Gateway(error)).manual(identity(), str(uuid4()))
    assert caught.value.status_code == 503
    assert (
        "008_manual_business_workflows.sql" in caught.value.message
    ) == mentions_migration
    assert "Private upstream detail" not in caught.value.message
