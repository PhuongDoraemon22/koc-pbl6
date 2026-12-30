"""KOC UI permissions, input contracts and existing API endpoints."""

from uuid import uuid4

import httpx
import pytest

from apps.backend.app.modules.studio.campaigns import CampaignCommand
from apps.backend.app.modules.studio.kocs import DirectoryQuery
from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient
from apps.mobile.koc_ai_mobile.state.collaboration import (
    KocFilter,
    collab_allowed,
    group_locked,
)
from apps.mobile.koc_ai_mobile.state.editing import initial_values, payload
from apps.mobile.koc_ai_mobile.state.models import AppState
from apps.mobile.tests.test_editing import KOC, PROFILE_DATA, VERSION, context


def data():
    result = context()
    result["campaign"]["company_id"] = PROFILE_DATA["company_id"]
    result["kocs"][0].update(
        koc_id=str(uuid4()),
        group_type="main",
        negotiation_status="finalized",
        final_fee_million="12",
        contract_status="draft",
    )
    result.update(
        contracts=[],
        offers=[],
        payments=[],
        finance={"koc_cap_million": "50", "expenses_million": 0},
    )
    return result


@pytest.mark.parametrize(
    "changes",
    [
        {"search": "@qa_2"},
        {"platform": "TikTok", "max_fee": "2,35", "min_er": "1,25"},
        {"category": "Làm đẹp", "region": "Đà Nẵng", "sort": "name", "page": 2},
    ],
)
def test_filter_contract_matches_backend(changes):
    result = KocFilter(**changes).query()
    parsed = DirectoryQuery.model_validate(result)
    assert parsed.page == changes.get("page", 1)
    assert "company_id" not in result
    if changes.get("max_fee"):
        assert parsed.max_fee == 2.35 and parsed.min_er == 1.25


@pytest.mark.parametrize(
    "changes",
    [
        {"max_fee": "NaN"},
        {"max_fee": "-1"},
        {"max_fee": "abc"},
        {"min_er": "101"},
        {"platform": "unknown"},
        {"sort": "fake_ai"},
        {"search": "x" * 101},
        {"page": 0},
    ],
)
def test_invalid_filters_fail_before_request(changes):
    with pytest.raises(ValueError):
        KocFilter(**changes).query()


@pytest.mark.parametrize(
    "action,changes",
    [
        ("shortlist_save", {"group_type": "main", "notes": "Ứng viên"}),
        ("shortlist_remove", {}),
        (
            "offer_add",
            {
                "from_party": "koc",
                "amount_million": "15,25",
                "deliverables": "Một video",
                "deadline": "25/10/2026",
            },
        ),
        ("fee_finalize", {"amount_million": "12,35"}),
        (
            "contract_save",
            {
                "deliverables": "Một video và hai bài đăng",
                "usage_channels": "TikTok\nWebsite",
                "usage_months": "6",
                "file_url": "https://example.org/contract.pdf",
                "exclusive_industry": True,
            },
        ),
    ],
)
def test_collaboration_forms_match_existing_backend_schema(action, changes):
    current = data()
    record = current["kocs"][0]
    current["_collab_record"] = record
    values = initial_values(action, current, record)
    values.update(changes, _confirmed=True)
    result = payload(action, values, current, record)
    model = CampaignCommand(
        action=action,
        payload=result,
        request_id=str(uuid4()),
        expected_updated_at=VERSION,
    )
    assert "_confirmed" not in model.payload
    assert (
        not {"company_id", "owner_id", "quoted_fee_million", "final_fee_million"}
        & model.payload.keys()
    )
    if action == "shortlist_save":
        assert model.payload["koc_id"] == record["koc_id"] and "id" not in model.payload
    elif action in ("offer_add", "fee_finalize", "contract_save"):
        assert (
            model.payload["campaign_koc_id"] == record["id"]
            and "id" not in model.payload
        )


def test_candidate_uses_profile_id_and_existing_link_uses_global_koc_id():
    current = data()
    record = current["kocs"][0]
    candidate = {"id": record["koc_id"], "display_name": "KOC"}
    values = initial_values("shortlist_save", current, candidate)
    values.update(_confirmed=True)
    assert (
        payload("shortlist_save", values, current, candidate)["koc_id"]
        == record["koc_id"]
    )
    candidate = {"id": str(uuid4()), "display_name": "KOC mới"}
    assert collab_allowed(PROFILE_DATA, current, "shortlist_save", candidate)


def test_risky_group_and_confirmation_are_required():
    current = data()
    record = current["kocs"][0]
    values = initial_values("shortlist_save", current, record)
    with pytest.raises(ValueError, match="xác nhận"):
        payload("shortlist_save", values, current, record)
    values.update(_confirmed=True, group_type="risky", notes="")
    with pytest.raises(ValueError, match="giải trình"):
        payload("shortlist_save", values, current, record)


@pytest.mark.parametrize(
    "changes",
    [
        {"role": "marketing_manager"},
        {"role": "business_admin"},
        {"id": "not-owner"},
        {"is_active": False},
        {"company_id": None},
        {"company_id": "other-company"},
    ],
)
def test_collaboration_writes_require_active_owner(changes):
    current = data()
    for action in (
        "shortlist_save",
        "shortlist_remove",
        "offer_add",
        "fee_finalize",
        "contract_save",
    ):
        assert not collab_allowed(
            {**PROFILE_DATA, **changes}, current, action, current["kocs"][0]
        )


@pytest.mark.parametrize(
    "phase",
    [
        "waiting_approval",
        "waiting_high_approval",
        "approved",
        "running",
        "completed",
        "closed",
    ],
)
def test_shortlist_and_fee_are_locked_outside_planning(phase):
    current = data()
    current["campaign"]["status"] = phase
    for action in ("shortlist_save", "shortlist_remove", "offer_add", "fee_finalize"):
        assert not collab_allowed(PROFILE_DATA, current, action, current["kocs"][0])


def test_signed_or_protected_payments_lock_fee_and_group_but_preserve_notes():
    current = data()
    record = current["kocs"][0]
    for protected in ("contract", "payment"):
        record["contract_status"] = "signed" if protected == "contract" else "draft"
        current["payments"] = (
            [{"campaign_koc_id": record["id"], "status": "approved"}]
            if protected == "payment"
            else []
        )
        assert group_locked(current, record)
        assert not collab_allowed(PROFILE_DATA, current, "offer_add", record)
        assert not collab_allowed(PROFILE_DATA, current, "fee_finalize", record)
        values = initial_values("shortlist_save", current, record)
        values.update(notes="Ghi chú mới", _confirmed=True)
        assert (
            payload("shortlist_save", values, current, record)["notes"] == "Ghi chú mới"
        )
        values["group_type"] = "backup"
        with pytest.raises(ValueError, match="đổi nhóm"):
            payload("shortlist_save", values, current, record)


@pytest.mark.parametrize("key", ["contracts", "payments", "content"])
def test_shortlist_removal_cannot_orphan_related_records(key):
    current = data()
    record = current["kocs"][0]
    current[key] = [{"campaign_koc_id": record["id"], "status": "cancelled"}]
    assert not collab_allowed(PROFILE_DATA, current, "shortlist_remove", record)


def test_finalize_cannot_exceed_cap_and_offer_does_not_invent_final_price():
    current = data()
    record = current["kocs"][0]
    values = initial_values("fee_finalize", current, record)
    values.update(amount_million="51", _confirmed=True)
    with pytest.raises(ValueError, match="ngân sách"):
        payload("fee_finalize", values, current, record)
    values = initial_values("offer_add", current, record)
    assert values["amount_million"] == "" and values["from_party"] == ""


def test_contract_edit_preserves_terms_and_stages_follow_existing_lifecycle():
    current = data()
    record = current["kocs"][0]
    contract = {
        "id": str(uuid4()),
        "campaign_koc_id": record["id"],
        "status": "draft",
        "deliverables": "Giao video",
        "usage_channels": ["TikTok", "Website"],
        "usage_months": 9,
        "exclusive_industry": True,
        "file_url": "",
    }
    current["contracts"] = [contract]
    current["_collab_record"] = contract
    values = initial_values("contract_save", current, contract)
    values.update(deliverables="Giao hai video", _confirmed=True)
    result = payload("contract_save", values, current, contract)
    assert (
        result["usage_channels"] == ["TikTok", "Website"]
        and result["usage_months"] == 9
    )
    assert result["exclusive_industry"] and result["campaign_koc_id"] == record["id"]
    values = initial_values("contract_stage", current, contract)
    values.update(status="sent", _confirmed=True)
    parsed = CampaignCommand(
        action="contract_stage",
        payload=payload("contract_stage", values, current, contract),
        request_id=str(uuid4()),
        expected_updated_at=VERSION,
    )
    assert str(parsed.payload["id"]) == contract["id"]
    contract["status"] = "sent"
    values["status"] = "signed"
    with pytest.raises(ValueError, match="liên kết"):
        payload("contract_stage", values, current, contract)
    contract["file_url"] = "https://example.org/signed.pdf"
    assert payload("contract_stage", values, current, contract)["status"] == "signed"
    contract["status"] = "signed"
    assert not collab_allowed(PROFILE_DATA, current, "contract_save", contract)
    assert not collab_allowed(PROFILE_DATA, current, "contract_stage", contract)


def test_contract_channels_must_not_be_empty_or_duplicate():
    current = data()
    record = current["kocs"][0]
    values = initial_values("contract_save", current, record)
    values.update(deliverables="Một video", usage_months="6", _confirmed=True)
    for channels in ([], "TikTok\nTikTok"):
        values["usage_channels"] = channels
        with pytest.raises(ValueError, match="kênh"):
            payload("contract_save", values, current, record)


def test_directory_and_profile_use_existing_csrf_and_optional_campaign_scope():
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"items": [], "profile": {}})

    api = ApiClient(MobileConfig(), transport=httpx.MockTransport(handle))
    try:
        api.http.cookies.set("koc_csrf", "csrf-token")
        api.search_kocs(KocFilter(search="@creator").query())
        api.koc_profile(KOC)
        campaign = str(uuid4())
        api.koc_profile(KOC, campaign)
        assert (
            requests[0].method == "POST"
            and requests[0].url.path == "/api/v1/studio/kocs/search"
        )
        assert requests[0].headers["X-CSRF-Token"] == "csrf-token"
        assert (
            not requests[1].url.params
            and requests[2].url.params["campaign_id"] == campaign
        )
    finally:
        api.close()


def test_logout_drops_koc_filters_directory_and_profile():
    state = AppState(
        koc_filters=KocFilter(search="Dữ liệu riêng"),
        koc_page={"private": True},
        koc_detail={"private": True},
    )
    state.clear()
    assert (
        state.koc_filters.search == "" and not state.koc_page and not state.koc_detail
    )
