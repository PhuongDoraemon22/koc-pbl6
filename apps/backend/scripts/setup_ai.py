"""Check AI over Supabase API; DATABASE_URL is only an optional SQL apply route."""

import argparse
import getpass
import json
import os
import ssl
import sys
from urllib.parse import urlsplit

import httpx
from dotenv import dotenv_values

from ..app.core.config import ROOT, Settings
from ..app.core.errors import AppError

MIGRATION = "021_ai_runtime.sql"


def check_supabase_api(settings, *, access_token=None, transport=None):
    result = {"supabase_api_connected": False, "ai_migration_ready": None, "migration": MIGRATION}
    if not settings.configured:
        return {**result, "message": "Thiếu URL/publishable key/secret key để backend kết nối Supabase."}
    headers = {"apikey": settings.publishable_key if access_token else settings.secret_key}
    if access_token:
        headers["Authorization"] = "Bearer " + access_token
    try:
        with httpx.Client(base_url=settings.supabase_url + "/rest/v1/", headers=headers,
                          verify=ssl.create_default_context(), timeout=30, transport=transport) as client:
            response = client.get("koc_profiles", params={"select": "id", "limit": 1})
            result["supabase_api_http"] = response.status_code
            if not response.is_success:
                return {**result, "message": "Chưa đọc được dữ liệu qua Supabase API. Kiểm tra cấu hình API hoặc quyền truy cập."}
            result["supabase_api_connected"] = True
            if not access_token:
                return {**result, "message": "Kết nối Supabase API hoạt động. Cần phiên Admin để kiểm tra migration AI; DATABASE_URL không bắt buộc."}
            response = client.post("rpc/ai_runtime_models", json={"p_admin": True})
            result["runtime_models_http"] = response.status_code
            data = response.json()
            if response.is_success and isinstance(data, list):
                return {**result, "ai_migration_ready": True, "model_count": len(data),
                        "message": "Kết nối Supabase và registry AI đã sẵn sàng; không cần DATABASE_URL."}
            code = data.get("code") if isinstance(data, dict) else None
            result["runtime_error_code"] = code
            if response.status_code == 404 and code == "PGRST202":
                return {**result, "ai_migration_ready": False, "next_step": "supabase_sql_editor",
                        "message": f"Kết nối Supabase hoạt động nhưng chưa có hàm AI. Chạy {MIGRATION} trong Supabase SQL Editor; không cần đổi URL/khóa API hoặc thêm DATABASE_URL."}
            return {**result, "message": "Supabase API kết nối được nhưng chưa xác minh được registry AI. Kiểm tra phiên/quyền Admin hoặc trạng thái dịch vụ."}
    except (httpx.HTTPError, ValueError):
        return {**result, "message": "Chưa xác minh được Supabase API do kết nối hoặc phản hồi không hợp lệ. Không phải yêu cầu bổ sung DATABASE_URL."}


def configured_dsn(value):
    dsn = str(value or "").replace("postgresql+psycopg://", "postgresql://")
    try:
        parsed = urlsplit(dsn)
        valid = parsed.scheme in {"postgres", "postgresql"} and parsed.hostname and "your-project" not in parsed.hostname and parsed.password not in (None, "password", "your-password")
    except ValueError:
        valid = False
    return dsn if valid else None


def apply_database_migration(dsn):
    import psycopg
    with psycopg.connect(dsn, connect_timeout=20, sslmode="require") as connection:
        with connection.cursor() as cursor:
            cursor.execute("select to_regclass('public.ai_dataset_snapshots'),to_regprocedure('public.ai_dataset_create(uuid,jsonb)')")
            if not all(cursor.fetchone()):
                raise AppError("Cần chạy đủ migration 001–020 trước migration AI.", 409)
            cursor.execute((ROOT / "database/supabase" / MIGRATION).read_text(encoding="utf-8"))
            cursor.execute("select to_regprocedure('public.ai_koc_corpus(uuid,uuid[],integer)'),to_regprocedure('public.ai_runtime_register(jsonb,text)')")
            return all(cursor.fetchone())


def main(argv=None, *, access_token=None, transport=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Kiểm tra AI qua Supabase API; tùy chọn áp dụng migration bằng PostgreSQL.")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--email", help="Admin để kiểm tra registry qua API; mật khẩu nhập ẩn.")
    args = parser.parse_args(argv)
    values = {**dotenv_values(ROOT / ".env"), **os.environ}
    settings = Settings.load()
    access_token = access_token or values.get("AI_TRAINING_ACCESS_TOKEN")
    try:
        email = args.email or values.get("AI_TRAINING_EMAIL")
        if not access_token and email:
            from ..app.modules.auth.schemas import LoginData
            from ..app.modules.auth.service import AuthService
            from ..app.services.supabase import SupabaseGateway
            password = values.get("AI_TRAINING_PASSWORD") or getpass.getpass("Mật khẩu Admin: ")
            auth = AuthService(SupabaseGateway(settings))
            session = auth.login(LoginData(email=email, password=password)).session
            identity = auth.authenticate({"access_token": session.access_token, "refresh_token": session.refresh_token, "expires_at": session.expires_at})
            access_token = identity["access_token"]
        result = check_supabase_api(settings, access_token=access_token, transport=transport)
        result.update(ready=result["ai_migration_ready"] is True, applied=False)
        if result["ready"]:
            print(json.dumps(result, ensure_ascii=False))
            return 0
        if not result["supabase_api_connected"]:
            print(json.dumps(result, ensure_ascii=False))
            return 1
        dsn = configured_dsn(values.get("DATABASE_URL", ""))
        if args.apply and dsn:
            result["ready"] = apply_database_migration(dsn)
            result["ai_migration_ready"] = result["ready"]
            result["applied"] = result["ready"]
            result["migration_verified_via"] = "postgresql"
            if 'runtime_models_http' in result:
                result['before_apply_runtime_models_http'] = result.pop('runtime_models_http')
            result.pop('runtime_error_code', None)
            result["message"] = "Đã áp dụng migration AI qua kết nối PostgreSQL tùy chọn."
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ready"] else 2
    except AppError as error:
        print(json.dumps({"ready": False, "message": error.message}, ensure_ascii=False))
        return 1
    except Exception as error:
        # Driver exceptions can contain credentials/hostnames; show a bounded category only.
        print(json.dumps({"ready": False, "error_type": type(error).__name__, "message": "Chưa xác minh/áp dụng được migration. Các khóa API và kết nối PostgreSQL là hai cách truy cập khác nhau."}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
