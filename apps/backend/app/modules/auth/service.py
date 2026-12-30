import time
from datetime import datetime, timezone
from uuid import uuid4

from ...core.errors import AppError, supabase_error
from ...services.supabase import SupabaseGateway
from .schemas import ActivationData, LoginData, RegistrationData, RegistrationStart

DOCUMENT_NAMES = {"dkkd": "Giấy đăng ký kinh doanh", "cccd": "CCCD/Hộ chiếu người đại diện",
                  "uq": "Giấy uỷ quyền", "tm": "Giấy chứng nhận nhãn hiệu"}


class AuthService:
    def __init__(self, gateway: SupabaseGateway):
        self.gateway = gateway

    def start_registration(self, data: RegistrationStart):
        try:
            with self.gateway.client() as client:
                result = client.auth.sign_up({"email": data.email, "password": data.password,
                                             "options": {"data": {"full_name": data.full_name}}})
            if result.user and result.user.identities == []:
                raise AppError("Email này đã được đăng ký. Hãy đăng nhập hoặc gửi lại mã xác minh.")
            return result
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def resend(self, email: str):
        try:
            with self.gateway.client() as client:
                client.auth.resend({"type": "signup", "email": email})
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def verify(self, email: str, token: str):
        try:
            with self.gateway.client() as client:
                return client.auth.verify_otp({"email": email, "token": token, "type": "signup"})
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def login(self, data: LoginData):
        try:
            with self.gateway.client() as client:
                result = client.auth.sign_in_with_password(data.model_dump())
            if not result.session:
                raise AppError("Chưa thể tạo phiên đăng nhập. Vui lòng thử lại.", 401)
            return result
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error) from None

    def authenticate(self, tokens: dict):
        try:
            refreshed = None
            with self.gateway.client() as client:
                if int(tokens["expires_at"]) <= time.time() + 30:
                    result = client.auth.refresh_session(tokens["refresh_token"])
                    refreshed = result.session
                    user = result.user
                    access_token = refreshed.access_token if refreshed else ""
                else:
                    user = client.auth.get_user(tokens["access_token"]).user
                    access_token = tokens["access_token"]
                if not user or not access_token:
                    raise AppError("Phiên đăng nhập đã hết hạn.", 401)
                client.postgrest.auth(access_token)
                rows = client.table("profiles").select("id,company_id,role,full_name,email,is_active").eq("id", user.id).limit(1).execute().data
            if not rows or not rows[0]["is_active"]:
                raise AppError("Tài khoản đã bị khoá hoặc chưa có hồ sơ người dùng.", 403)
            return {"profile": rows[0], "user": user, "access_token": access_token,
                    "refreshed_session": refreshed}
        except AppError:
            raise
        except Exception as error:
            if str(getattr(error, "code", "")) in {"bad_jwt", "session_not_found", "refresh_token_not_found",
                    "refresh_token_already_used", "user_not_found"}:
                raise AppError("Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.", 401) from None
            raise supabase_error(error) from None

    def logout(self, tokens: dict):
        try:
            with self.gateway.client() as client:
                client.auth.set_session(tokens["access_token"], tokens["refresh_token"])
                client.auth.sign_out({"scope": "local"})
        except Exception:
            # Removing the local cookie must still work when Supabase is unavailable.
            pass

    def touch_login(self, user_id: str):
        with self.gateway.client(admin=True) as client:
            client.table("profiles").update({"last_login_at": datetime.now(timezone.utc).isoformat()}).eq("id", user_id).execute()

    def secure_account(self, identity, data, change_password=False):
        try:
            with self.gateway.client() as client:
                result = client.auth.sign_in_with_password({'email':identity['profile']['email'], 'password':data.current_password.get_secret_value()})
                if not result.user or not result.session or result.user.id != identity['profile']['id']:
                    raise AppError('Mật khẩu hiện tại chưa đúng.', 400)
                if change_password:
                    if data.new_password is None:
                        raise AppError('Hãy nhập mật khẩu mới.', 422)
                    if data.new_password.get_secret_value() == data.current_password.get_secret_value():
                        raise AppError('Mật khẩu mới phải khác mật khẩu hiện tại.', 422)
                    client.auth.update_user({'password':data.new_password.get_secret_value()})
                client.auth.sign_out({'scope':'others'})
                # This fresh session replaces the browser cookie after revoking older sessions.
                return result
        except AppError:
            raise
        except Exception as error:
            if str(getattr(error,'code','')) == 'invalid_credentials':
                raise AppError('Mật khẩu hiện tại chưa đúng.', 400) from None
            raise supabase_error(error,migration=None) from None

    def submit_registration(self, identity: dict, data: RegistrationData, documents: dict):
        if data.email != identity["profile"]["email"].lower():
            raise AppError("Email hồ sơ phải trùng với email vừa xác minh.", 403)
        if identity["profile"].get("company_id"):
            raise AppError("Tài khoản đã thuộc một doanh nghiệp.", 409)
        required = {"dkkd", "cccd"}
        if data.representative_position == "Người được uỷ quyền":
            required.add("uq")
        if not required.issubset(documents):
            raise AppError("Bạn chưa tải đủ giấy tờ bắt buộc.")
        uploaded = []
        stored = {}
        details = data.model_dump(exclude={"identity_number"})
        details["identity_last4"] = data.identity_number[-4:]
        bucket_name = self.gateway.settings.storage_bucket
        try:
            with self.gateway.client(admin=True) as client:
                bucket = client.storage.from_(bucket_name)
                for key, doc in documents.items():
                    path = f"{identity['profile']['id']}/{uuid4().hex}/{key}.{doc['extension']}"
                    bucket.upload(path, doc["content"], {"content-type": doc["content_type"]})
                    uploaded.append(path)
                    stored[key] = {"path": path, "name": doc["name"], "size": len(doc["content"]),
                                   "label": DOCUMENT_NAMES[key], "bucket": bucket_name}
                result = client.rpc("submit_company_registration", {
                    "p_applicant_id": identity["profile"]["id"], "p_details": details,
                    "p_documents": stored,
                }).execute()
            return result.data
        except Exception as error:
            if uploaded:
                try:
                    with self.gateway.client(admin=True) as client:
                        client.storage.from_(bucket_name).remove(uploaded)
                except Exception:
                    pass
            if isinstance(error, AppError):
                raise
            raise supabase_error(error) from None

    def activate(self, data: ActivationData):
        created_id = None
        existing_session = None
        try:
            with self.gateway.client(admin=True) as client:
                invites = client.table("invitations").select("*").eq("email", data.email).eq("invite_code", data.invite_code.strip().upper()).is_("accepted_at", "null").is_("revoked_at", "null").limit(1).execute().data
                if not invites:
                    raise AppError("Email hoặc mã mời không đúng, hoặc lời mời đã được sử dụng.")
                invitation = invites[0]
                if not invitation.get("expires_at"):
                    raise AppError("Database cần cập nhật. Hãy chạy file 004_member_invitations.sql trong Supabase SQL Editor.", 503)
                expires = datetime.fromisoformat(invitation["expires_at"].replace("Z", "+00:00"))
                if expires <= datetime.now(timezone.utc) or invitation["role"] not in {"marketing", "marketing_manager"}:
                    raise AppError("Lời mời đã hết hạn hoặc không còn hợp lệ. Hãy liên hệ quản trị doanh nghiệp.", 409)
                companies = client.table("companies").select("id").eq("id", invitation["company_id"]).eq("status", "active").limit(1).execute().data
                if not companies:
                    raise AppError("Doanh nghiệp của lời mời chưa hoạt động.", 403)
                try:
                    created = client.auth.admin.create_user({"email": data.email, "password": data.password,
                                                            "email_confirm": True,
                                                            "user_metadata": {"full_name": data.full_name}})
                    created_id = created.user.id
                    user_id = created_id
                except Exception as error:
                    if str(getattr(error, "code", "")) not in {"email_exists", "user_already_exists"}:
                        raise
                    # Existing accounts must prove ownership; never reset their password or role from metadata.
                    existing_session = self.login(LoginData(email=data.email, password=data.password))
                    identity = self.authenticate({"access_token": existing_session.session.access_token,
                        "refresh_token": existing_session.session.refresh_token,
                        "expires_at": existing_session.session.expires_at})
                    if identity["profile"].get("company_id") or identity["profile"]["role"] != "marketing":
                        raise AppError("Tài khoản này đã thuộc doanh nghiệp hoặc không thể nhận lời mời.", 409)
                    user_id = identity["profile"]["id"]
                client.rpc("accept_company_invitation", {"p_invitation_id": invitation["id"],
                           "p_user_id": user_id, "p_invite_code": data.invite_code.strip().upper()}).execute()
                created_id = None
            return existing_session or self.login(LoginData(email=data.email, password=data.password))
        except Exception as error:
            if created_id:
                try:
                    with self.gateway.client(admin=True) as client:
                        profiles = client.table("profiles").select("company_id").eq("id", created_id).limit(1).execute().data
                        # A lost RPC response may still have committed the membership.
                        if profiles and profiles[0].get("company_id") is None:
                            client.auth.admin.delete_user(created_id)
                except Exception:
                    pass
            if isinstance(error, AppError):
                raise
            raise supabase_error(error, migration="004_member_invitations.sql") from None
