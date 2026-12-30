"""Mobile KOC operations against existing RPCs in disposable PostgreSQL."""

from decimal import Decimal
from uuid import uuid4

import pytest

from apps.mobile.koc_ai_mobile.services.api_client import ApiError
from apps.mobile.koc_ai_mobile.state.collaboration import KocFilter, collab_allowed
from apps.mobile.tests.collaboration_fixtures import CollaborationHarness
from apps.mobile.tests.review_fixtures import PGLITE


@pytest.mark.skipif(not PGLITE.exists(), reason="Optional PostgreSQL-in-RAM dependency")
def test_search_shortlist_prices_and_contracts_use_real_existing_sql():
    h = CollaborationHarness()
    try:
        api = h.api
        directory = api.search_kocs(KocFilter().query())
        assert directory["schema_version"] == 2 and directory["total"] == 15
        assert len(directory["items"]) == 12
        assert len(api.search_kocs(KocFilter(page=2).query())["items"]) == 3
        candidate = api.search_kocs(KocFilter(search="@qa_2").query())["items"][0]
        assert candidate["handle"] == "@qa_2"
        filtered = api.search_kocs(
            KocFilter(
                platform="Instagram",
                max_fee="4",
                min_er="1",
                category="KOC kiểm thử",
                region="Đà Nẵng",
            ).query()
        )
        assert len(filtered["items"]) == 2
        assert not api.search_kocs(KocFilter(search="%missing").query())["items"]
        profile = api.koc_profile(candidate["id"], h.campaign_id)
        assert profile["profile"]["id"] == candidate["id"]
        with pytest.raises(ApiError) as denied:
            api.koc_profile(candidate["id"], str(uuid4()))
        assert denied.value.status == 404

        before = h.data()
        request = str(uuid4())
        result = h.command(
            "shortlist_save",
            {"group_type": "main", "notes": "Đã xem hồ sơ", "_confirmed": True},
            data=before,
            record=candidate,
            request_id=request,
        )
        assert (
            h.command(
                "shortlist_save",
                {"group_type": "main", "notes": "Đã xem hồ sơ", "_confirmed": True},
                data=before,
                record=candidate,
                request_id=request,
            )
            == result
        )
        link = h.data()["kocs"][0]
        assert link["koc_id"] == candidate["id"] and len(h.data()["kocs"]) == 1
        h.command(
            "shortlist_save", {"group_type": "backup", "_confirmed": True}, record=link
        )
        link = h.data()["kocs"][0]
        assert link["group_type"] == "backup"
        h.command(
            "shortlist_save",
            {"group_type": "risky", "notes": "Đã đánh giá rủi ro", "_confirmed": True},
            record=link,
        )
        link = h.data()["kocs"][0]
        assert link["group_type"] == "risky"
        h.command(
            "shortlist_save",
            {"group_type": "main", "notes": "Phương án chính", "_confirmed": True},
            record=link,
        )
        link = h.data()["kocs"][0]

        h.command(
            "offer_add",
            {
                "from_party": "koc",
                "amount_million": "20",
                "deliverables": "Một video",
                "_confirmed": True,
            },
            record=link,
        )
        h.command(
            "offer_add",
            {
                "from_party": "company",
                "amount_million": "18",
                "deliverables": "Một video",
                "_confirmed": True,
            },
            record=link,
        )
        h.command(
            "fee_finalize", {"amount_million": "18", "_confirmed": True}, record=link
        )
        current = h.data()
        link = current["kocs"][0]
        assert Decimal(str(link["quoted_fee_million"])) == 20
        assert Decimal(str(link["offered_fee_million"])) == 18
        assert Decimal(str(link["final_fee_million"])) == 18
        assert len(current["offers"]) == 2
        assert (
            api.koc_profile(candidate["id"])["profile"]["avg_fee_million"]
            == candidate["avg_fee_million"]
        )

        h.command(
            "contract_save",
            {
                "deliverables": "Một video TikTok",
                "usage_channels": "TikTok\nWebsite",
                "usage_months": "6",
                "exclusive_industry": True,
                "_confirmed": True,
            },
            record=link,
        )
        contract = h.data()["contracts"][0]
        h.command(
            "contract_save",
            {"deliverables": "Hai video TikTok", "_confirmed": True},
            record=contract,
        )
        contract = h.data()["contracts"][0]
        assert (
            contract["usage_channels"] == ["TikTok", "Website"]
            and contract["usage_months"] == 6
            and contract["exclusive_industry"]
        )
        h.command(
            "contract_stage", {"status": "sent", "_confirmed": True}, record=contract
        )
        contract = h.data()["contracts"][0]
        with pytest.raises(ValueError, match="liên kết"):
            h.command(
                "contract_stage",
                {"status": "signed", "_confirmed": True},
                record=contract,
            )
        h.command(
            "contract_stage", {"status": "draft", "_confirmed": True}, record=contract
        )
        contract = h.data()["contracts"][0]
        h.command(
            "contract_save",
            {"file_url": "https://example.org/signed.pdf", "_confirmed": True},
            record=contract,
        )
        contract = h.data()["contracts"][0]
        h.command(
            "contract_stage", {"status": "sent", "_confirmed": True}, record=contract
        )
        contract = h.data()["contracts"][0]
        h.command(
            "contract_stage", {"status": "signed", "_confirmed": True}, record=contract
        )
        current = h.data()
        link = current["kocs"][0]
        assert (
            link["contract_status"] == "signed" and current["contracts"][0]["signed_at"]
        )
        assert not collab_allowed(api.profile, current, "fee_finalize", link)
        assert not collab_allowed(api.profile, current, "shortlist_remove", link)
        with pytest.raises(ApiError) as locked:
            h.setup_command(
                "fee_finalize", {"campaign_koc_id": link["id"], "amount_million": "15"}
            )
        assert locked.value.status == 409
        with pytest.raises(ApiError) as locked:
            h.setup_command("shortlist_remove", {"id": link["id"]})
        assert locked.value.status == 409

        second = api.search_kocs(KocFilter(search="@qa_3").query())["items"][0]
        h.command(
            "shortlist_save",
            {"group_type": "backup", "_confirmed": True},
            record=second,
        )
        new_link = next(k for k in h.data()["kocs"] if k["koc_id"] == second["id"])
        h.command("shortlist_remove", {"_confirmed": True}, record=new_link)
        assert len(h.data()["kocs"]) == 1
        h.command(
            "shortlist_save",
            {"group_type": "backup", "_confirmed": True},
            record=second,
        )
        new_link = next(k for k in h.data()["kocs"] if k["koc_id"] == second["id"])
        h.command(
            "fee_finalize", {"amount_million": "5", "_confirmed": True}, record=new_link
        )
        h.command(
            "contract_save",
            {
                "deliverables": "Video dự phòng",
                "usage_channels": "TikTok",
                "usage_months": "3",
                "_confirmed": True,
            },
            record=new_link,
        )
        new_contract = next(
            c for c in h.data()["contracts"] if c["campaign_koc_id"] == new_link["id"]
        )
        h.command(
            "contract_stage",
            {"status": "sent", "_confirmed": True},
            record=new_contract,
        )
        new_contract = next(
            c for c in h.data()["contracts"] if c["id"] == new_contract["id"]
        )
        h.command(
            "contract_stage",
            {"status": "cancelled", "_confirmed": True},
            record=new_contract,
        )
        assert (
            next(c for c in h.data()["contracts"] if c["id"] == new_contract["id"])[
                "status"
            ]
            == "cancelled"
        )

        h.act_as("marketing_manager")
        assert api.search_kocs(KocFilter(search="@qa_2").query())["total"] == 1
        assert api.koc_profile(candidate["id"])["profile"]["id"] == candidate["id"]
        assert not collab_allowed(api.profile, h.data(), "shortlist_save", candidate)
        with pytest.raises(ApiError) as forbidden:
            h.setup_command(
                "offer_add",
                {
                    "campaign_koc_id": link["id"],
                    "from_party": "koc",
                    "amount_million": "22",
                    "deliverables": "Video",
                },
            )
        assert forbidden.value.status == 403
    finally:
        h.close()
