"""Explicit bootstrap for four real demo logins, never AI training data."""
import argparse
import json
import secrets
import sys
from datetime import datetime, timezone
from uuid import uuid4

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.core.errors import AppError, supabase_error
from apps.backend.app.modules.auth.schemas import LoginData
from apps.backend.app.modules.auth.service import AuthService
from apps.backend.app.services.supabase import SupabaseGateway

ACCOUNTS = (
    ("marketing", "marketing", "Marketing Demo"),
    ("marketing_manager", "manager", "Quản lý Marketing Demo"),
    ("business_admin", "company", "Quản trị doanh nghiệp Demo"),
    ("system_admin", "admin", "Admin hệ thống Demo"),
)
OUTPUT = ROOT / ".local" / "demo_accounts.json"


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def create_accounts(gateway, path=OUTPUT):
    if path.exists():
        raise AppError("Đã có file tài khoản demo. Không tạo thêm hoặc tự đổi mật khẩu tài khoản cũ.", 409)
    batch = str(uuid4())
    company_id = str(uuid4())
    suffix = secrets.token_hex(4)
    record = {"supabase_url": gateway.settings.supabase_url, "batch_id": batch,
              "created_at": datetime.now(timezone.utc).isoformat(), "complete": False,
              "company_id": company_id, "company_name": "Doanh nghiệp Demo PBL6", "accounts": []}
    # Reserve the local record before any remote write. Reruns never overwrite credentials.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
    with gateway.client(admin=True) as client:
        client.table("companies").insert({"id": company_id, "name": record["company_name"],
            "status": "active", "metadata": {"is_demo": True, "demo_batch_id": batch,
            "purpose": "ui_and_business_flow_testing_not_ai_training"}}).execute()
        for role, alias, name in ACCOUNTS:
            email = f"demo.{alias}.{suffix}@example.org"
            password = f"Demo!{secrets.token_urlsafe(14)}Aa7"
            created = client.auth.admin.create_user({"email": email, "password": password,
                "email_confirm": True, "user_metadata": {"full_name": name},
                "app_metadata": {"is_demo": True, "demo_batch_id": batch}})
            if not created.user:
                raise AppError("Supabase chưa trả về tài khoản demo vừa tạo.", 503)
            account = {"id": str(created.user.id), "email": email, "password": password,
                       "role": role, "full_name": name, "company_id": None if role == "system_admin" else company_id}
            record["accounts"].append(account)
            save(path, record)
            # Only IDs created above are updated; roles never come from public signup metadata.
            updated = client.table("profiles").update({"role": role, "company_id": account["company_id"],
                "is_active": True, "metadata": {"is_demo": True, "demo_batch_id": batch}}).eq("id", account["id"]).execute().data
            if not updated:
                raise AppError("Chưa tìm thấy profile từ trigger Supabase. Kiểm tra schema và file tài khoản demo.", 503)
    record["complete"] = True
    save(path, record)
    return record


def verify_accounts(gateway, record):
    if record.get("supabase_url") != gateway.settings.supabase_url:
        raise AppError("File demo thuộc project Supabase khác. Không sử dụng hoặc thay đổi tài khoản.")
    if not record.get("complete") or len(record.get("accounts", [])) != 4:
        raise AppError("Lần tạo trước chưa hoàn tất. Kiểm tra file .local/demo_accounts.json; không tự tạo trùng.", 409)
    service = AuthService(gateway)
    for account in record["accounts"]:
        result = service.login(LoginData(email=account["email"], password=account["password"]))
        identity = service.authenticate({key: getattr(result.session, key)
                                         for key in ("access_token", "refresh_token", "expires_at")})
        profile = identity["profile"]
        if any(profile.get(key) != account[key] for key in ("id", "email", "role", "company_id")):
            raise AppError("Thông tin hoặc quyền tài khoản demo chưa khớp database.", 409)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Create or verify four isolated demo accounts, including a real system admin.")
    parser.add_argument("--create", action="store_true", help="Explicitly create users/company in the configured Supabase project.")
    args = parser.parse_args()
    gateway = SupabaseGateway(Settings.load())
    try:
        if OUTPUT.exists():
            record = json.loads(OUTPUT.read_text(encoding="utf-8"))
        elif args.create:
            record = create_accounts(gateway)
        else:
            raise AppError("Chưa có tài khoản demo. Dùng --create để xác nhận tạo 4 tài khoản trong Supabase.")
        verify_accounts(gateway, record)
        print("Đã kiểm tra đăng nhập và quyền thật cho 4 tài khoản. Không gửi email, không tạo dữ liệu AI.")
        for account in record["accounts"]:
            print(f"{account['role']} | {account['email']} | {account['password']}")
        print(f"Thông tin riêng tư lưu tại: {OUTPUT}")
        print("Admin hệ thống có quyền toàn hệ thống. Chỉ dùng để phát triển; xóa hoặc đổi mật khẩu trước khi public.")
        return 0
    except Exception as error:
        safe = error if isinstance(error, AppError) else supabase_error(error)
        print(safe.message)
        print("Nếu đã tạo một phần, thông tin và ID đã tạo nằm trong .local/demo_accounts.json. Không sửa tài khoản hiện có.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
