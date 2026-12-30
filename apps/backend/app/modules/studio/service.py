from datetime import datetime, timedelta, timezone

from ...core.errors import AppError, supabase_error
from .schemas import CAMPAIGN_GROUPS

CAMPAIGN_FIELDS = ("id,brand_id,owner_id,name,objective,goal_type,tone,status,total_budget_million,"
                   "reserve_budget_million,target_revenue_million,start_date,end_date,brief,kpi,metadata,created_at,updated_at")
FINISHED = {"completed", "analyzed", "closed", "rejected"}


class StudioService:
    """Read-only Marketing views. All queries use the caller's JWT plus explicit tenant filters."""
    def __init__(self, gateway):
        self.gateway = gateway

    @staticmethod
    def authorize(identity):
        profile = identity["profile"]
        if profile.get("role") != "marketing" or not profile.get("company_id") or not profile.get("is_active"):
            raise AppError("Không gian này dành cho Marketing đang hoạt động trong doanh nghiệp.", 403)
        return profile

    @staticmethod
    def company(client, company_id):
        rows = client.table("companies").select("id,name,status").eq("id", company_id).limit(1).execute().data
        if not rows or rows[0]["status"] != "active":
            raise AppError("Doanh nghiệp chưa hoạt động hoặc đã bị tạm khóa.", 403)
        return rows[0]

    def snapshot(self, identity):
        profile = self.authorize(identity)
        company_id = profile["company_id"]
        try:
            with self.gateway.client(access_token=identity["access_token"]) as client:
                company = self.company(client, company_id)
                recent = client.table("campaigns").select(CAMPAIGN_FIELDS, count="exact").eq("company_id", company_id).order("created_at", desc=True).order("id").limit(12).execute()
                brands = client.table("brands").select("id,name,industry").eq("company_id", company_id).order("name").execute().data
                notifications = client.table("notifications").select("id,title,body,created_at,read_at").eq("company_id", company_id).eq("user_id", profile["id"]).order("created_at", desc=True).limit(30).execute().data
                # Task eligibility is based on current ownership/status, not illustrative KPI numbers.
                owned = client.table("campaigns").select("id,name,status").eq("company_id", company_id).eq("owner_id", profile["id"]).execute().data
                active = {row["id"]: row for row in owned if row["status"] not in FINISHED}
                tasks = []
                if active:
                    ids = list(active)
                    conditions = client.table("approval_conditions").select("id,campaign_id,content,due_date,status").eq("company_id", company_id).eq("assigned_to", profile["id"]).in_("campaign_id", ids).in_("status", ["open", "reopened"]).order("due_date").limit(50).execute().data
                    content = client.table("content_items").select("id,campaign_id,title,publish_date,status").eq("company_id", company_id).in_("campaign_id", ids).in_("status", ["not_assigned", "assigned", "needs_revision"]).order("publish_date").limit(50).execute().data
                    for row in conditions:
                        tasks.append({"id": "condition:" + row["id"], "campaign_id": row["campaign_id"],
                            "campaign_name": active[row["campaign_id"]]["name"], "title": row["content"],
                            "due_date": row["due_date"], "kind": "condition", "tab": "approval"})
                    for row in content:
                        tasks.append({"id": "content:" + row["id"], "campaign_id": row["campaign_id"],
                            "campaign_name": active[row["campaign_id"]]["name"], "title": row["title"],
                            "due_date": row["publish_date"], "kind": "content", "tab": "content"})
                tasks.sort(key=lambda row: (row["due_date"] or "9999-12-31", row["id"]))
                return {"profile": profile, "company": company, "brands": brands,
                        "campaigns": recent.data, "campaign_total": recent.count or 0,
                        "tasks": tasks, "notifications": notifications,
                        "today": datetime.now(timezone(timedelta(hours=7))).date().isoformat()}
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def campaigns(self, identity, query):
        profile = self.authorize(identity)
        try:
            with self.gateway.client(access_token=identity["access_token"]) as client:
                self.company(client, profile["company_id"])
                def filtered():
                    request = client.table("campaigns").select(CAMPAIGN_FIELDS, count="exact").eq("company_id", profile["company_id"])
                    if query.owned:
                        request = request.eq("owner_id", profile["id"])
                    if query.status:
                        request = request.eq("status", query.status)
                    if query.group:
                        request = request.in_('status', CAMPAIGN_GROUPS[query.group])
                    if query.search.strip():
                        literal = query.search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("*", "\\*")
                        request = request.ilike("name", f"%{literal}%")
                    return request.order("created_at", desc=True).order("id")
                offset = (query.page - 1) * query.page_size
                try:
                    result = filtered().range(offset, offset + query.page_size - 1).execute()
                except Exception as error:
                    if str(getattr(error, "code", "")) != "PGRST103":
                        raise
                    # PostgREST reports an out-of-range offset as 416, not an empty page.
                    count = filtered().limit(0).execute().count or 0
                    page = min(query.page, max(1, (count + query.page_size - 1) // query.page_size))
                    result = filtered().range((page - 1) * query.page_size, page * query.page_size - 1).execute()
                    return {"items": result.data, "total": result.count or 0,
                            "page": page, "page_size": query.page_size}
                total = result.count or 0
                page = min(query.page, max(1, (total + query.page_size - 1) // query.page_size))
                if page != query.page:
                    result = filtered().range((page - 1) * query.page_size, page * query.page_size - 1).execute()
                return {"items": result.data, "total": total, "page": page, "page_size": query.page_size}
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def campaign_detail(self, identity, campaign_id):
        profile = self.authorize(identity)
        company_id = profile["company_id"]
        try:
            with self.gateway.client(access_token=identity["access_token"]) as client:
                self.company(client, company_id)
                rows = client.table("campaigns").select(CAMPAIGN_FIELDS).eq("company_id", company_id).eq("id", campaign_id).limit(1).execute().data
                if not rows:
                    raise AppError("Không tìm thấy chiến dịch trong doanh nghiệp của bạn.", 404)
                campaign = rows[0]
                result = {"campaign": campaign}
                for key, table, fields in (
                    ("milestones", "campaign_milestones", "id,title,due_date,completed_at,sort_order"),
                    ("content", "content_items", "id,title,platform,brief,caption,publish_date,status"),
                    ("budgets", "budget_requests", "id,request_type,amount_million,reason,status,created_at"),
                    ("approvals", "approval_packets", "id,packet_no,status,current_level,submitted_at,resolved_at"),
                    ("conditions", "approval_conditions", "id,content,status,due_date,assigned_to"),
                    ("kocs", "campaign_kocs", "id,koc_id,group_type,negotiation_status,contract_status"),
                ):
                    result[key] = client.table(table).select(fields).eq("company_id", company_id).eq("campaign_id", campaign_id).order("created_at").execute().data
                koc_ids = [row["koc_id"] for row in result["kocs"]]
                result["koc_profiles"] = (client.table("koc_profiles").select("id,display_name,platform,handle").in_("id", koc_ids).execute().data if koc_ids else [])
                return result
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None
