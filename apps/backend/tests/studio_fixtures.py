"""Browser-only fixtures, never inserted into the real Supabase project."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.service import StudioService
from apps.backend.app.modules.studio.schemas import CAMPAIGN_GROUPS


class FakeStudio:
    def __init__(self, profile):
        self.fail = False
        self.profile = profile
        self.today = date.today()
        self.brands = [{"id": str(uuid4()), "name": "Chạm Sáng Tạo", "industry": "Sáng tạo"}]
        states = ["draft", "planning", "koc_search", "shortlisted", "negotiating", "waiting_approval",
                  "waiting_high_approval", "approved", "running", "completed", "analyzed", "closed",
                  "revision_required", "rejected"]
        names = ["Một ngày xanh", "Sống nhẹ mùa mới", "Chạm nhịp riêng", "Bật chất sáng tạo",
                 "Thử thách 7 ngày", "Chuyện nhỏ, lan xa", "Ngày hội ý tưởng", "Phiên bản của bạn",
                 "Kể chuyện theo cách bạn", "Hành trình rực rỡ", "Mùa sáng tạo", "Chất riêng lên sóng",
                 "Kết nối điều khác biệt", "Thử một hướng mới"]
        self.rows = [{"id": str(uuid4()), "name": name, "brand_id": self.brands[0]["id"],
                      "owner_id": profile["id"] if i % 2 == 0 else str(uuid4()), "status": states[i],
                      "objective": "Kể câu chuyện thương hiệu bằng trải nghiệm và những góc nhìn mới.",
                      "brief": "Nội dung thử nghiệm UI.\nGiữ thông điệp rõ ràng, có công bố hợp tác.",
                      "tone": "Tích cực, gần gũi", "goal_type": "Nhận biết thương hiệu",
                      "total_budget_million": 30 + i, "reserve_budget_million": 6,
                      "target_revenue_million": 90, "start_date": self.today.isoformat(),
                      "end_date": (self.today + timedelta(days=21)).isoformat(),
                      "updated_at": datetime.now(timezone.utc).isoformat(),
                      "kpi": {"target_views": 100000, "target_engagements": 8000}, "metadata": {"seed_index": i + 1}}
                     for i, name in enumerate(names)]

    def snapshot(self, identity):
        StudioService.authorize(identity)
        if self.fail:
            raise AppError("Không kết nối được dữ liệu thử nghiệm.", 503)
        return {"profile": identity["profile"], "company": {"id": identity["profile"]["company_id"], "name": "Studio sáng tạo QA"},
                "brands": self.brands, "campaigns": self.rows[:6], "campaign_total": len(self.rows),
                "today": self.today.isoformat(), "tasks": [
                    {"id": str(i), "campaign_id": self.rows[i % len(self.rows)]["id"], "campaign_name": self.rows[i % len(self.rows)]["name"],
                     "title": ["Chỉnh lại thông điệp mở đầu", "Hoàn thiện brief video", "Đối soát yêu cầu công bố hợp tác"][i % 3],
                     "kind": "condition" if i % 2 else "content", "tab": "approval" if i % 2 else "content",
                     "due_date": (self.today + timedelta(days=i - 2)).isoformat()}
                    for i in range(8)] if self.rows else [],
                "notifications": [{"id": "qa-notice", "title": "Brief đã có phản hồi", "body": "Cùng xem lại thông điệp của chiến dịch.",
                                   "created_at": self.today.isoformat(), "read_at": None}]}

    def campaigns(self, identity, query):
        StudioService.authorize(identity)
        if self.fail:
            raise AppError("Không kết nối được dữ liệu thử nghiệm.", 503)
        rows = [row for row in self.rows if (not query.status or row["status"] == query.status)
                and (not query.group or row['status'] in CAMPAIGN_GROUPS[query.group])
                and (not query.owned or row["owner_id"] == identity["profile"]["id"])
                and query.search.lower() in row["name"].lower()]
        page = min(query.page, max(1, (len(rows) + query.page_size - 1) // query.page_size))
        return {"items": deepcopy(rows[(page - 1) * query.page_size:page * query.page_size]),
                "total": len(rows), "page": page, "page_size": query.page_size}

    def campaign_detail(self, identity, campaign_id):
        StudioService.authorize(identity)
        row = next((row for row in self.rows if row["id"] == campaign_id), None)
        if not row:
            raise AppError("Không tìm thấy chiến dịch trong doanh nghiệp của bạn.", 404)
        return {"campaign": deepcopy(row), "milestones": [{"id": "milestone", "title": "Chốt brief", "due_date": self.today.isoformat(), "completed_at": None, "sort_order": 1}],
                "content": [{"id": "content", "title": "Video trải nghiệm", "platform": "TikTok", "publish_date": self.today.isoformat(), "status": "needs_revision", "brief": row["brief"], "caption": "Một ngày nhiều ý tưởng."}],
                "budgets": [{"id": "budget", "request_type": "add_budget", "amount_million": 5, "reason": "Mở rộng lịch nội dung", "status": "waiting"}],
                "approvals": [{"id": "approval", "packet_no": 1, "status": "waiting", "current_level": "level_1", "submitted_at": self.today.isoformat()}],
                "conditions": [{"id": "condition", "content": "Bổ sung yêu cầu công bố hợp tác", "status": "open", "due_date": self.today.isoformat()}],
                "kocs": [], "koc_profiles": []}
