"""Permissions, confirmation and financial DTO contracts without a real account."""

from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

import pytest

from apps.backend.app.modules.studio.campaigns import CampaignCommand
from apps.mobile.koc_ai_mobile.state.editing import initial_values, payload, today
from apps.mobile.koc_ai_mobile.state.reviewing import (
    action_allowed,
    latest_packet,
    payment_issues,
    submission_issues,
)
from apps.mobile.tests.test_editing import KOC, OWNER, PROFILE_DATA, VERSION, context

MANAGER, ADMIN = str(uuid4()), str(uuid4())


def review_context():
    data = context()
    data["campaign"]["company_id"] = PROFILE_DATA["company_id"]
    data["members"] += [
        {"id": MANAGER, "full_name": "Quản lý", "role": "marketing_manager"},
        {"id": ADMIN, "full_name": "Quản trị", "role": "business_admin"},
    ]
    data["kocs"][0].update(
        group_type="main",
        final_fee_million="30",
        negotiation_status="finalized",
        contract_status="signed",
    )
    data["preview"] = {
        "campaign": deepcopy(data["campaign"]),
        "kocs": deepcopy(data["kocs"]),
        "expenses": [],
    }
    data.update(
        finance={"checks": [{"key": "budget", "ok": True}]},
        delegations=[],
        decisions=[],
        compliance=[],
    )
    data["approvals"] = [
        {
            "id": str(uuid4()),
            "packet_no": 1,
            "status": "waiting",
            "current_level": "level_1",
            "snapshot": deepcopy(data["preview"]),
        }
    ]
    data["budgets"] = [
        {
            "id": str(uuid4()),
            "requested_by": OWNER,
            "status": "waiting",
            "request_type": "add_budget",
            "amount_million": "5",
            "reason": "Lý do gốc của người đề nghị",
        }
    ]
    data["payments"] = [
        {
            "id": str(uuid4()),
            "campaign_koc_id": KOC,
            "status": "planned",
            "amount_million": "12",
            "is_final": False,
            "label": "Đợt 1",
        }
    ]
    return data


def reviewer(role="marketing_manager", **changes):
    return {
        **PROFILE_DATA,
        "id": MANAGER if role == "marketing_manager" else ADMIN,
        "role": role,
        **changes,
    }


@pytest.mark.parametrize(
    "action,key,changes",
    [
        ("packet_decide", "approvals", {"decision": "approve"}),
        (
            "packet_decide",
            "approvals",
            {"decision": "reject", "reason": "Không phù hợp"},
        ),
        (
            "packet_decide",
            "approvals",
            {"decision": "request_revision", "reason": "Bổ sung brief"},
        ),
        ("packet_withdraw", "approvals", {}),
        ("budget_decide", "budgets", {"decision": "approve"}),
        (
            "budget_decide",
            "budgets",
            {"decision": "reject", "reason": "Cần điều chỉnh"},
        ),
        ("budget_cancel", "budgets", {}),
        ("payment_submit", "payments", {}),
        ("payment_decide", "payments", {"decision": "approve"}),
        (
            "payment_decide",
            "payments",
            {"decision": "reject", "reason": "Cần đối soát"},
        ),
        ("payment_paid", "payments", {}),
        (
            "payment_save",
            None,
            {
                "campaign_koc_id": KOC,
                "label": "Đợt 2",
                "amount_million": "10,25",
                "due_date": "25/10/2026",
                "is_final": True,
            },
        ),
        (
            "budget_request",
            None,
            {"amount_million": "2,35", "reason": "Mở rộng nội dung"},
        ),
    ],
)
def test_review_forms_match_existing_backend_contract(action, key, changes):
    data = review_context()
    record = data[key][0] if key else None
    values = initial_values(action, data, record)
    values.update(changes, _confirmed=True)
    result = payload(action, values, data, record)
    parsed = CampaignCommand(
        action=action,
        payload=result,
        request_id=str(uuid4()),
        expected_updated_at=VERSION,
    )
    assert "_confirmed" not in parsed.payload
    assert (
        not {"company_id", "owner_id", "decided_by", "status"} & parsed.payload.keys()
    )
    if action.endswith("_decide"):
        assert parsed.payload["decision"] == changes["decision"]


def test_packet_submit_has_empty_payload_and_requires_explicit_confirmation():
    data = review_context()
    values = initial_values("packet_submit", data)
    with pytest.raises(ValueError, match="xác nhận"):
        payload("packet_submit", values, data)
    values["_confirmed"] = True
    assert payload("packet_submit", values, data) == {}


@pytest.mark.parametrize(
    "action,key",
    [
        ("packet_decide", "approvals"),
        ("budget_decide", "budgets"),
        ("payment_decide", "payments"),
    ],
)
def test_no_automatic_approval_or_reusing_request_reason(action, key):
    data = review_context()
    row = data[key][0]
    values = initial_values(action, data, row)
    assert (
        values["decision"] == "" and values["reason"] == "" and not values["_confirmed"]
    )
    values["_confirmed"] = True
    with pytest.raises(ValueError, match="chọn"):
        payload(action, values, data, row)
    for reason in ("", "  ", "ab"):
        values.update(decision="reject", reason=reason)
        with pytest.raises(ValueError, match="lý do"):
            payload(action, values, data, row)


def test_packet_roles_levels_latest_and_self_approval():
    data = review_context()
    row = data["approvals"][0]
    assert action_allowed(reviewer(), data, "packet_decide", row)
    assert not action_allowed(PROFILE_DATA, data, "packet_decide", row)
    assert not action_allowed(reviewer("business_admin"), data, "packet_decide", row)
    assert not action_allowed(reviewer(id=OWNER), data, "packet_decide", row)
    row.update(current_level="high_level", status="waiting_high_approval")
    assert not action_allowed(reviewer(), data, "packet_decide", row)
    assert action_allowed(reviewer("business_admin"), data, "packet_decide", row)
    newer = {**deepcopy(row), "id": str(uuid4()), "packet_no": 2}
    data["approvals"].insert(0, newer)
    assert latest_packet(data) == newer
    assert not action_allowed(reviewer("business_admin"), data, "packet_decide", row)
    assert action_allowed(reviewer("business_admin"), data, "packet_decide", newer)


def test_valid_delegation_needs_active_manager_valid_date_and_correct_level():
    data = review_context()
    row = data["approvals"][0]
    delegation = {
        "delegate_id": ADMIN,
        "delegator_id": MANAGER,
        "level": "level_1",
        "is_active": True,
        "active_until": today().isoformat(),
    }
    data["delegations"] = [delegation]
    assert action_allowed(reviewer("business_admin"), data, "packet_decide", row)
    for changes in (
        {"is_active": False},
        {"active_until": (today() - timedelta(days=1)).isoformat()},
        {"delegator_id": "not-a-manager"},
        {"level": "high_level"},
    ):
        data["delegations"] = [{**delegation, **changes}]
        assert not action_allowed(
            reviewer("business_admin"), data, "packet_decide", row
        )


def test_unseen_or_drifted_snapshot_cannot_be_approved():
    data = review_context()
    row = data["approvals"][0]
    data["preview"]["campaign"]["total_budget_million"] = "999"
    assert not action_allowed(reviewer(), data, "packet_decide", row)
    row["snapshot"] = None
    assert not action_allowed(reviewer(), data, "packet_decide", row)


def test_submit_checks_existing_business_prerequisites_and_pending_packet():
    data = review_context()
    data["approvals"] = []
    assert not submission_issues(data) and action_allowed(
        PROFILE_DATA, data, "packet_submit"
    )
    for change in ("missing_fee", "no_manager", "over_budget", "no_koc"):
        broken = deepcopy(data)
        if change == "missing_fee":
            broken["preview"]["kocs"][0]["final_fee_million"] = None
        elif change == "no_manager":
            broken["members"] = []
        elif change == "over_budget":
            broken["finance"]["checks"][0]["ok"] = False
        else:
            broken["preview"]["kocs"] = []
        assert submission_issues(broken) and not action_allowed(
            PROFILE_DATA, broken, "packet_submit"
        )
    data["approvals"] = review_context()["approvals"]
    assert not action_allowed(PROFILE_DATA, data, "packet_submit")


@pytest.mark.parametrize(
    "action,key",
    [
        ("packet_decide", "approvals"),
        ("budget_decide", "budgets"),
        ("payment_decide", "payments"),
    ],
)
@pytest.mark.parametrize(
    "changes",
    [
        {"is_active": False},
        {"company_id": None},
        {"company_id": "other-tenant"},
        {"role": "system_admin"},
    ],
)
def test_review_controls_require_active_authorized_tenant(action, key, changes):
    data = review_context()
    data["payments"][0]["status"] = "waiting_approval"
    assert not action_allowed(reviewer(**changes), data, action, data[key][0])


def test_budget_decision_and_cancel_are_only_for_correct_actor_and_state():
    data = review_context()
    row = data["budgets"][0]
    assert action_allowed(reviewer(), data, "budget_decide", row)
    assert action_allowed(reviewer("business_admin"), data, "budget_decide", row)
    assert not action_allowed(reviewer(id=OWNER), data, "budget_decide", row)
    assert action_allowed(PROFILE_DATA, data, "budget_cancel", row)
    row["status"] = "approved"
    assert not action_allowed(reviewer(), data, "budget_decide", row)
    assert not action_allowed(PROFILE_DATA, data, "budget_cancel", row)


def test_reserve_and_payment_cap_validation():
    data = review_context()
    values = initial_values("budget_request", data)
    values.update(
        request_type="move_from_reserve",
        amount_million="18",
        reason="Cần dùng dự phòng",
        _confirmed=True,
    )
    with pytest.raises(ValueError, match="dự phòng"):
        payload("budget_request", values, data)
    values = initial_values("payment_save", data)
    values.update(
        campaign_koc_id=KOC,
        label="Đợt 2",
        amount_million="19",
        due_date=today().isoformat(),
        _confirmed=True,
    )
    with pytest.raises(ValueError, match="phí KOC"):
        payload("payment_save", values, data)
    data["payments"][0]["status"] = "rejected"
    assert payload("payment_save", values, data)["amount_million"] == "19"


def test_payment_contract_and_final_content_checks():
    data = review_context()
    row = data["payments"][0]
    assert action_allowed(PROFILE_DATA, data, "payment_submit", row)
    data["kocs"][0]["contract_status"] = "draft"
    assert payment_issues(data, row, "payment_submit") and not action_allowed(
        PROFILE_DATA, data, "payment_submit", row
    )
    data["kocs"][0]["contract_status"] = "signed"
    row["status"] = "waiting_approval"
    assert action_allowed(reviewer(), data, "payment_decide", row)
    assert not action_allowed(reviewer(id=OWNER), data, "payment_decide", row)
    row.update(status="approved", is_final=True)
    assert not action_allowed(PROFILE_DATA, data, "payment_paid", row)
    item = {"id": str(uuid4()), "campaign_koc_id": KOC, "status": "published"}
    data["content"] = [item]
    data["compliance"] = [
        {
            "id": "1",
            "content_item_id": item["id"],
            "created_at": VERSION,
            "status": "passed",
        }
    ]
    assert action_allowed(PROFILE_DATA, data, "payment_paid", row)
    data["compliance"].append(
        {
            "id": "2",
            "content_item_id": item["id"],
            "created_at": "2026-10-18T00:00:00Z",
            "status": "pending",
        }
    )
    assert not action_allowed(PROFILE_DATA, data, "payment_paid", row)
    row["status"] = "paid"
    assert not action_allowed(PROFILE_DATA, data, "payment_paid", row)


def test_closed_campaign_keeps_all_financial_controls_read_only():
    data = review_context()
    data["campaign"]["status"] = "closed"
    for action, record in (
        ("packet_submit", None),
        ("budget_request", None),
        ("payment_save", None),
        ("packet_decide", data["approvals"][0]),
        ("budget_decide", data["budgets"][0]),
        ("payment_decide", data["payments"][0]),
    ):
        assert not action_allowed(PROFILE_DATA, data, action, record)
        assert not action_allowed(reviewer(), data, action, record)
