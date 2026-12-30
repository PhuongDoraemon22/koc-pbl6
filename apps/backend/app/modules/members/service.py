from ...core.errors import AppError, supabase_error
from ...services.invitation_email import InvitationEmail, invitation_link
from .schemas import InvitationData, PeopleQuery

MIGRATION = "004_member_invitations.sql"


class MembersService:
    def __init__(self, gateway, mailer=None):
        self.gateway = gateway
        self.mailer = mailer or InvitationEmail(gateway.settings)

    @staticmethod
    def authorize(identity):
        profile = identity["profile"]
        if (profile.get("role") != "business_admin" or not profile.get("company_id")
                or not profile.get("is_active")):
            raise AppError("Chỉ Quản trị doanh nghiệp đang hoạt động được quản lý lời mời.", 403)
        return profile["id"]

    def _rpc(self, name, params):
        try:
            with self.gateway.client(admin=True) as client:
                return client.rpc(name, params).execute().data
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error, migration=MIGRATION) from None

    def _present(self, invitation):
        row = dict(invitation)
        row["activation_url"] = invitation_link(self.gateway.settings, row) if row.get("invite_code") else None
        return row

    def list(self, identity, query: PeopleQuery):
        actor = self.authorize(identity)
        result = self._rpc("list_company_people", {"p_actor_id": actor,
            **{f"p_{key}": value for key, value in query.model_dump().items()}})
        if query.view == "invitations":
            result["items"] = [self._present(row) for row in result["items"]]
        result["delivery_mode"] = self.mailer.mode
        return result

    def create(self, identity, data: InvitationData):
        return self._manage(identity, "create", data=data)

    def resend(self, identity, invitation_id):
        return self._manage(identity, "resend", invitation_id=invitation_id)

    def revoke(self, identity, invitation_id):
        return self._manage(identity, "revoke", invitation_id=invitation_id)

    def _manage(self, identity, action, data=None, invitation_id=None):
        actor = self.authorize(identity)
        if self.mailer.mode not in {"manual", "smtp"}:
            raise AppError("Cấu hình gửi lời mời chưa hợp lệ. Hãy kiểm tra INVITATION_EMAIL_MODE.", 503)
        result = self._rpc("manage_company_invitation", {
            "p_actor_id": actor, "p_action": action, "p_invitation_id": invitation_id,
            "p_email": data.email if data else None, "p_full_name": data.full_name if data else None,
            "p_role": data.role if data else None,
            "p_delivery": "pending" if self.mailer.mode == "smtp" else "manual",
        })
        invitation = result["invitation"]
        if action == "revoke":
            return {"message": "Đã thu hồi lời mời.", "invitation": self._present(invitation)}
        status = "manual"
        if self.mailer.mode == "smtp":
            try:
                self.mailer.send(invitation, result["company_name"])
                status = "sent"
            except Exception:
                # Never expose SMTP credentials or provider responses in a browser or log.
                status = "failed"
            try:
                recorded = self._rpc("record_invitation_delivery", {"p_actor_id": actor,
                    "p_invitation_id": invitation["id"], "p_invite_code": invitation["invite_code"],
                    "p_status": status})
                if not recorded:
                    status = "superseded"
                    invitation.pop("invite_code", None)
            except AppError:
                status = "unknown"
        invitation["delivery_status"] = status
        messages = {
            "manual": "Đã tạo lời mời. Email chưa được gửi; bạn có thể sao chép liên kết kích hoạt.",
            "sent": "Máy chủ email đã nhận lời mời. Bạn có thể theo dõi trạng thái kích hoạt trong danh sách.",
            "failed": "Lời mời đã được lưu nhưng chưa gửi được email. Bạn có thể sao chép liên kết hoặc gửi lại.",
            "unknown": "Lời mời đã được lưu, nhưng chưa xác nhận được trạng thái gửi. Hãy tải lại danh sách.",
            "superseded": "Lời mời vừa được thay đổi ở phiên khác. Hãy tải lại danh sách để lấy liên kết mới nhất.",
        }
        return {"message": messages[status], "invitation": self._present(invitation)}
