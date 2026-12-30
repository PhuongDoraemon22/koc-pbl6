"""Mobile -> FastAPI -> existing SQL/RLS in RAM, without a live database."""

from decimal import Decimal
from uuid import uuid4

import pytest

from apps.mobile.koc_ai_mobile.services.api_client import ApiError
from apps.mobile.koc_ai_mobile.state.editing import today
from apps.mobile.koc_ai_mobile.state.reviewing import action_allowed
from apps.mobile.tests.review_fixtures import PGLITE, ReviewHarness


@pytest.mark.skipif(
    not PGLITE.exists(), reason="Optional disposable PostgreSQL QA dependency"
)
def test_real_mobile_approval_budget_payment_roundtrip_and_retry():
    harness = ReviewHarness()
    try:
        link = harness.prepare_contract()
        owner = harness.api.profile
        data = harness.data()
        assert action_allowed(owner, data, "packet_submit")
        result = harness.command("packet_submit", {"_confirmed": True})
        assert result["campaign_id"] == harness.campaign_id and "campaign" not in result
        data = harness.data()
        packet = data["approvals"][0]
        assert data["campaign"]["status"] == "waiting_approval"
        with pytest.raises(ApiError) as denied:
            harness.command(
                "packet_decide",
                {"decision": "approve", "_confirmed": True},
                record=packet,
            )
        assert denied.value.status == 403
        harness.act_as("marketing_manager")
        assert action_allowed(
            harness.api.profile, harness.data(), "packet_decide", packet
        )
        request_id = str(uuid4())
        reviewed = harness.data()
        first = harness.command(
            "packet_decide",
            {"decision": "approve", "_confirmed": True},
            data=reviewed,
            record=packet,
            request_id=request_id,
        )
        retry = harness.command(
            "packet_decide",
            {"decision": "approve", "_confirmed": True},
            data=reviewed,
            record=packet,
            request_id=request_id,
        )
        assert first == retry
        data = harness.data()
        assert data["campaign"]["status"] == "waiting_high_approval"
        assert not action_allowed(
            harness.api.profile, data, "packet_decide", data["approvals"][0]
        )
        harness.act_as("business_admin")
        packet = harness.data()["approvals"][0]
        harness.command(
            "packet_decide",
            {
                "decision": "request_revision",
                "reason": "Bổ sung mục tiêu",
                "_confirmed": True,
            },
            record=packet,
        )
        assert harness.data()["campaign"]["status"] == "revision_required"
        harness.act_as("marketing")
        harness.command("packet_submit", {"_confirmed": True})
        packet = harness.data()["approvals"][0]
        harness.command("packet_withdraw", {"_confirmed": True}, record=packet)
        assert harness.data()["campaign"]["status"] == "planning"
        harness.command("packet_submit", {"_confirmed": True})
        harness.act_as("marketing_manager")
        packet = harness.data()["approvals"][0]
        harness.command(
            "packet_decide",
            {"decision": "reject", "reason": "Cần đổi phương án", "_confirmed": True},
            record=packet,
        )
        assert harness.data()["campaign"]["status"] == "rejected"
        harness.act_as("marketing")
        harness.command("packet_submit", {"_confirmed": True})
        harness.act_as("marketing_manager")
        harness.command(
            "packet_decide",
            {"decision": "approve", "_confirmed": True},
            record=harness.data()["approvals"][0],
        )
        harness.act_as("business_admin")
        harness.command(
            "packet_decide",
            {"decision": "approve", "_confirmed": True},
            record=harness.data()["approvals"][0],
        )
        data = harness.data()
        assert data["campaign"]["status"] == "approved"
        assert len(data["decisions"]) == 5

        harness.act_as("marketing")
        harness.command(
            "budget_request",
            {
                "request_type": "add_budget",
                "amount_million": "5",
                "reason": "Bổ sung nội dung",
                "_confirmed": True,
            },
        )
        budget = harness.data()["budgets"][0]
        harness.act_as("marketing_manager")
        harness.command(
            "budget_decide", {"decision": "approve", "_confirmed": True}, record=budget
        )
        assert Decimal(str(harness.data()["campaign"]["total_budget_million"])) == 65
        harness.act_as("marketing")
        harness.command(
            "budget_request",
            {
                "request_type": "move_from_reserve",
                "amount_million": "3",
                "reason": "Dùng dự phòng",
                "_confirmed": True,
            },
        )
        budget = harness.data()["budgets"][0]
        harness.act_as("business_admin")
        harness.command(
            "budget_decide", {"decision": "approve", "_confirmed": True}, record=budget
        )
        data = harness.data()
        assert Decimal(str(data["campaign"]["reserve_budget_million"])) == 7
        assert Decimal(str(data["campaign"]["total_budget_million"])) == 65
        harness.act_as("marketing")
        harness.command(
            "budget_request",
            {
                "amount_million": "2",
                "reason": "Đề nghị sẽ bị từ chối",
                "_confirmed": True,
            },
        )
        budget = harness.data()["budgets"][0]
        harness.act_as("marketing_manager")
        harness.command(
            "budget_decide",
            {"decision": "reject", "reason": "Chưa đủ căn cứ", "_confirmed": True},
            record=budget,
        )
        assert (
            next(b for b in harness.data()["budgets"] if b["id"] == budget["id"])[
                "status"
            ]
            == "rejected"
        )
        harness.act_as("marketing")
        harness.command(
            "budget_request",
            {"amount_million": "1", "reason": "Đề nghị sẽ rút", "_confirmed": True},
        )
        budget = harness.data()["budgets"][0]
        harness.command("budget_cancel", {"_confirmed": True}, record=budget)
        assert (
            next(b for b in harness.data()["budgets"] if b["id"] == budget["id"])[
                "status"
            ]
            == "cancelled"
        )

        harness.command(
            "payment_save",
            {
                "campaign_koc_id": link,
                "label": "Đợt đầu",
                "amount_million": "12",
                "due_date": today().isoformat(),
                "_confirmed": True,
            },
        )
        payment = harness.data()["payments"][0]
        harness.command("payment_submit", {"_confirmed": True}, record=payment)
        assert harness.data()["payments"][0]["status"] == "waiting_approval"
        harness.act_as("marketing_manager")
        payment = harness.data()["payments"][0]
        harness.command(
            "payment_decide",
            {"decision": "reject", "reason": "Cần đối soát", "_confirmed": True},
            record=payment,
        )
        harness.act_as("marketing")
        payment = harness.data()["payments"][0]
        harness.command("payment_submit", {"_confirmed": True}, record=payment)
        harness.act_as("business_admin")
        payment = harness.data()["payments"][0]
        harness.command(
            "payment_decide",
            {"decision": "approve", "_confirmed": True},
            record=payment,
        )
        harness.act_as("marketing")
        payment = harness.data()["payments"][0]
        harness.command("payment_paid", {"_confirmed": True}, record=payment)
        assert harness.data()["payments"][0]["status"] == "paid"
        harness.command(
            "payment_save",
            {
                "campaign_koc_id": link,
                "label": "Đợt cuối",
                "amount_million": "5",
                "due_date": today().isoformat(),
                "is_final": True,
                "_confirmed": True,
            },
        )
        final = next(p for p in harness.data()["payments"] if p["is_final"])
        harness.command("payment_submit", {"_confirmed": True}, record=final)
        data = harness.data()
        final = next(p for p in data["payments"] if p["is_final"])
        assert final["status"] == "approved"  # Below the existing approval threshold.
        assert not action_allowed(harness.api.profile, data, "payment_paid", final)
        with pytest.raises(ApiError) as blocked:
            harness.command("payment_paid", {"_confirmed": True}, record=final)
        assert blocked.value.status == 409
        assert (
            next(p for p in harness.data()["payments"] if p["is_final"])["status"]
            == "approved"
        )
    finally:
        harness.close()
