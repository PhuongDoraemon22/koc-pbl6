"""Transparent budget optimization and evidence-based Vietnamese content checks."""

import re
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR

from .vietnamese import fold, normalize_text


def optimize_team(candidates, budget_million, *, max_count=5, min_count=1, max_fee_share=0.4, required_categories=()):
    """0/1 dynamic programming, conservative cost units, deterministic ties.

    Costs round up and budget rounds down, so a returned team cannot overspend.
    Values are supplied ranking utilities, never projected revenue.
    """
    budget = Decimal(str(budget_million))
    if not budget.is_finite() or budget <= 0 or not 1 <= min_count <= max_count <= 20:
        raise ValueError("Ngân sách hoặc số lượng KOC không hợp lệ.")
    required = list(dict.fromkeys(required_categories))
    if len(required) > 6:
        raise ValueError("Tối đa sáu ngành bắt buộc trong một phương án.")
    step = max(Decimal("0.01"), budget / Decimal(5000))
    capacity = int((budget / step).to_integral_value(rounding=ROUND_FLOOR))
    rows, excluded, seen = [], [], set()
    for candidate in candidates:
        kid = str(candidate["id"])
        if kid in seen:
            continue
        seen.add(kid)
        try:
            fee = Decimal(str(candidate.get("fee_million")))
            utility = float(candidate.get("utility", 0))
            if not fee.is_finite() or fee < 0 or not 0 < utility <= 100:
                raise ValueError
        except (InvalidOperation, ValueError, TypeError):
            excluded.append({"id": kid, "reason": "Thiếu phí hoặc điểm phù hợp có nguồn."})
            continue
        if fee > budget * Decimal(str(max_fee_share)):
            excluded.append({"id": kid, "reason": "Phí vượt giới hạn tỷ trọng ngân sách đã chọn."})
            continue
        mask = sum(1 << i for i, label in enumerate(required) if label in candidate.get("categories", []))
        rows.append((candidate, fee, int((fee / step).to_integral_value(rounding=ROUND_CEILING)), utility, mask))
    # (count, cost units, category mask) -> (utility, row indices)
    states = {(0, 0, 0): (0.0, ())}
    for index, (_, _, cost, utility, mask) in enumerate(rows):
        for (count, used, covered), (total, indices) in list(states.items()):
            if count >= max_count or used + cost > capacity:
                continue
            key, value = (count + 1, used + cost, covered | mask), (total + utility, indices + (index,))
            old = states.get(key)
            if old is None or value[0] > old[0] + 1e-9:
                states[key] = value
        # Remove cost-dominated states within each count/coverage group.
        if len(states) > 25000:
            best, kept = {}, {}
            for key in sorted(states, key=lambda k: (k[0], k[2], k[1])):
                group = (key[0], key[2])
                if states[key][0] > best.get(group, -1):
                    kept[key] = states[key]
                    best[group] = states[key][0]
            states = kept
    full_mask = (1 << len(required)) - 1
    feasible = [(key, val) for key, val in states.items() if min_count <= key[0] <= max_count and key[2] == full_mask]
    if not feasible:
        return {"feasible": False, "team": [], "excluded": excluded, "reason": "Chưa có đội hình thỏa đồng thời ngân sách, số lượng và ngành bắt buộc."}
    (_, used, _), (utility, indices) = max(feasible, key=lambda item: (item[1][0], -item[0][1], tuple(-i for i in item[1][1])))
    total = sum((rows[i][1] for i in indices), Decimal(0))
    return {"feasible": True, "team": [rows[i][0] for i in indices], "cost_million": float(total),
            "remaining_million": float(budget - total), "objective_value": utility, "excluded": excluded,
            "method": "0_1_budget_dynamic_programming", "cost_rounding_million": float(step),
            "objective": "Tổng điểm phù hợp nội dung; không phải dự báo doanh thu.", "required_categories": required}


def content_checks(text, *, required_terms=(), forbidden_terms=(), disclosure="#QuangCao", require_disclosure=True):
    content = fold(text)
    flags = []
    for term in forbidden_terms:
        position = content.find(fold(term))
        if fold(term) and position >= 0:
            flags.append({"type": "forbidden_term", "term": term, "message": f"Có từ/cụm từ cần tránh: {term}", "severity": "review"})
    missing = [term for term in required_terms if fold(term) not in content]
    if missing:
        flags.append({"type": "missing_required", "terms": missing, "message": "Thiếu ý bắt buộc trong brief.", "severity": "review"})
    if require_disclosure and disclosure and fold(disclosure) not in content:
        flags.append({"type": "disclosure", "term": disclosure, "message": "Chưa thấy nhãn quảng cáo theo cấu hình thương hiệu.", "severity": "review"})
    for claim in ("cam ket khoi", "chua khoi 100%", "hieu qua 100%", "tot nhat viet nam", "khong tac dung phu"):
        if claim in content:
            flags.append({"type": "absolute_claim", "term": claim, "message": "Có khẳng định tuyệt đối cần đối chiếu bằng chứng.", "severity": "review"})
    return {"method": "brand_rules_vi_v1", "flags": flags, "requires_human_review": True,
            "result": "needs_review" if flags else "no_configured_rule_matched", "is_legal_opinion": False}


def draft_brief(campaign, *, brand_name="", disclosure="#QuangCao", avoid_terms=()):
    """A labeled template, populated exclusively from authorized campaign facts."""
    name = campaign.get("name") or "Chiến dịch"
    source = campaign.get("brief") or ""
    lines = [f"BRIEF NỘI DUNG — {name}", f"Thương hiệu: {brand_name or 'Cần bổ sung'}", "",
             "1. Mục tiêu và thông điệp", source or "[Bổ sung mục tiêu và thông điệp đã được duyệt]", "",
             "2. Cấu trúc gợi ý", "• Mở đầu bằng tình huống sử dụng thực tế.",
             "• Giới thiệu trải nghiệm, nêu ưu/nhược điểm có căn cứ.",
             "• Kết thúc bằng lời kêu gọi hành động đã thống nhất.", "",
             "3. Yêu cầu trước khi gửi duyệt", f"• Hiển thị nhãn: {disclosure}",
             "• Không tự thêm công dụng, kết quả hoặc cam kết chưa có trong tài liệu thương hiệu."]
    if avoid_terms:
        lines.append("• Tránh: " + ", ".join(avoid_terms))
    lines.append("• Gửi bản nháp cho người phụ trách trước khi đăng.")
    return {"text": "\n".join(lines), "method": "campaign_grounded_template_vi_v1", "generated_by_language_model": False,
            "source_campaign_id": campaign.get("id"), "requires_review": True}
