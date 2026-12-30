from ...core.errors import AppError, supabase_error
from ...services.supabase import SupabaseGateway

ROLE_LABELS = {"marketing": "Marketing", "marketing_manager": "Quản lý Marketing",
               "business_admin": "Quản trị doanh nghiệp", "system_admin": "Admin hệ thống"}


class DashboardService:
    def __init__(self, gateway: SupabaseGateway):
        self.gateway = gateway

    def snapshot(self, identity: dict):
        profile = identity["profile"]
        try:
            with self.gateway.client(access_token=identity["access_token"]) as client:
                notifications = client.table("notifications").select("id,title,body,created_at,read_at").eq("user_id", profile["id"]).order("created_at", desc=True).limit(10).execute().data
                if profile["role"] == "system_admin":
                    applications = client.table("company_registration_applications").select("*").order("created_at", desc=True).limit(100).execute().data
                    companies = client.table("companies").select("id,name,status").order("created_at", desc=True).limit(20).execute().data
                    company_count = client.table("companies").select("id", count="exact").limit(0).execute().count
                    user_count = client.table("profiles").select("id", count="exact").limit(0).execute().count
                    pending_count = client.table("company_registration_applications").select("id", count="exact").eq("status", "pending_review").limit(0).execute().count
                    return {"mode": "system_admin", "profile": profile, "notifications": notifications,
                            "applications": applications, "companies": companies,
                            "stats": {"companies": company_count or 0, "users": user_count or 0,
                                      "pending": pending_count or 0}}
                if not profile.get("company_id"):
                    applications = client.table("company_registration_applications").select("*").eq("applicant_id", profile["id"]).limit(1).execute().data
                    return {"mode": "onboarding", "profile": profile, "notifications": notifications,
                            "application": applications[0] if applications else None}
                companies = client.table("companies").select("*").eq("id", profile["company_id"]).limit(1).execute().data
                if not companies or companies[0]["status"] != "active":
                    raise AppError("Doanh nghiệp chưa hoạt động hoặc đã bị tạm khoá.", 403)
                campaigns = client.table("campaigns").select("id,name,status,total_budget_million,start_date,end_date").eq("company_id", profile["company_id"]).order("created_at", desc=True).limit(10).execute().data
                stats = {}
                for name, table, column, values in (
                    ("running", "campaigns", "status", ["running"]),
                    ("pending", "approval_packets", "status", ["waiting", "waiting_high_approval"]),
                    ("risks", "brand_safety_flags", "status", ["open", "assigned", "reported"]),
                ):
                    stats[name] = client.table(table).select("id", count="exact").eq("company_id", profile["company_id"]).in_(column, values).limit(0).execute().count or 0
                members = client.table("profiles").select("id,full_name,email,role,is_active").eq("company_id", profile["company_id"]).execute().data
                return {"mode": profile["role"], "profile": profile, "company": companies[0],
                        "campaigns": campaigns, "notifications": notifications,
                        "members": members, "stats": stats}
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def review(self, identity: dict, application_id: str, data):
        if identity["profile"]["role"] != "system_admin":
            raise AppError("Chỉ Admin hệ thống được xét duyệt doanh nghiệp.", 403)
        try:
            with self.gateway.client(admin=True) as client:
                return client.rpc("review_company_registration", {
                    "p_application_id": application_id, "p_reviewer_id": identity["profile"]["id"],
                    "p_decision": data.decision, "p_note": data.note,
                    "p_documents_checked": data.documents_checked, "p_tax_checked": data.tax_checked,
                }).execute().data
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def document_url(self, identity: dict, application_id: str, document_key: str):
        if identity["profile"]["role"] != "system_admin":
            raise AppError("Bạn không có quyền xem giấy tờ này.", 403)
        try:
            with self.gateway.client(admin=True) as client:
                rows = client.table("company_registration_applications").select("documents").eq("id", application_id).limit(1).execute().data
                document = rows[0]["documents"].get(document_key) if rows else None
                if not document:
                    raise AppError("Không tìm thấy giấy tờ.", 404)
                signed = client.storage.from_(self.gateway.settings.storage_bucket).create_signed_url(document["path"], 60)
                return signed["signedURL"]
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None
