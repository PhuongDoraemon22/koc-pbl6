from uuid import uuid4

from ...core.errors import AppError, supabase_error
from .operations import OperationsService
from .campaigns import CampaignService


class BusinessFiles:
    bucket = "business-private"

    def __init__(self, gateway):
        self.gateway = gateway

    def upload(
        self,
        identity,
        content,
        name,
        extension,
        content_type,
        campaign_id=None,
        document_type=None,
    ):
        profile = identity["profile"]
        if campaign_id:
            flow = CampaignService(self.gateway).manual(identity, campaign_id)
            if not flow["can_manage"] or flow["campaign"]["status"] == "closed":
                raise AppError("Chỉ Marketing phụ trách được tải tệp chiến dịch.", 403)
        else:
            OperationsService(self.gateway).load(identity)
            if profile["role"] != "business_admin" or document_type not in (
                "dkkd",
                "cccd",
                "uq",
                "tm",
            ):
                raise AppError("Bạn không có quyền nộp giấy tờ này.", 403)
        file_id = str(uuid4())
        path = f"{profile['company_id']}/{campaign_id or 'legal'}/{file_id}.{extension}"
        try:
            with self.gateway.client(admin=True) as client:
                storage = client.storage.from_(self.bucket)
                storage.upload(
                    path, content, {"content-type": content_type, "upsert": "false"}
                )
                try:
                    if campaign_id:
                        client.rpc(
                            "record_campaign_attachment",
                            {
                                "p_actor": profile["id"],
                                "p_campaign": campaign_id,
                                "p_id": file_id,
                                "p_path": path,
                                "p_name": name,
                            },
                        ).execute()
                        result = {"reference": f"attachment:{file_id}", "name": name}
                    else:
                        rid = (
                            client.rpc(
                                "record_company_document",
                                {
                                    "p_actor": profile["id"],
                                    "p_path": path,
                                    "p_type": document_type,
                                    "p_name": name,
                                },
                            )
                            .execute()
                            .data
                        )
                        result = {"id": rid, "name": name}
                except Exception:
                    storage.remove([path])
                    raise
                return result
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error, migration=None) from None

    def signed(self, identity, file_id, kind):
        # Admin Storage is used only after live tenant/role and record checks.
        profile = identity["profile"]
        workspace = OperationsService(self.gateway).load(identity)
        live_company = (workspace.get("company") or {}).get("id")
        if kind == "legal":
            if profile["role"] not in ("business_admin", "system_admin") or not any(
                str(row["id"]) == file_id for row in workspace["legal"]
            ):
                raise AppError("Không có quyền xem giấy tờ này.", 403)
            table = "company_legal_documents"
        elif kind == "campaign" and live_company and profile["role"] != "system_admin":
            table = "campaign_attachments"
        else:
            raise AppError("Không có quyền xem tệp này.", 403)
        try:
            with self.gateway.client(admin=True) as client:
                query = client.table(table).select("*").eq("id", file_id)
                if profile["role"] != "system_admin":
                    query = query.eq("company_id", live_company)
                rows = query.limit(1).execute().data
                if not rows:
                    raise AppError("Không tìm thấy tệp trong doanh nghiệp.", 404)
                path = rows[0]["path" if kind == "campaign" else "file_url"]
                bucket = (
                    self.gateway.settings.storage_bucket
                    if kind == "legal" and not rows[0].get("uploaded_by")
                    else self.bucket
                )
                return client.storage.from_(bucket).create_signed_url(path, 60)[
                    "signedURL"
                ]
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error, migration=None) from None
