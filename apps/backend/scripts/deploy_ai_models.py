"""Import/activate portable bundles using an Admin's own JWT."""

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from uuid import UUID

from ..app.core.config import ROOT, Settings
from ..app.core.errors import AppError
from ..app.modules.auth.schemas import LoginData
from ..app.modules.auth.service import AuthService
from ..app.modules.studio.ai import AIAssistanceService, ActivationRequest
from ..app.services.supabase import SupabaseGateway
from packages.ai_core.runtime import ModelStore, SemanticEncoder


def deploy(bundles, *, email, password, activate=False, allow_pilot=False):
    settings = Settings.load()
    gateway = SupabaseGateway(settings)
    auth = AuthService(gateway)
    session = auth.login(LoginData(email=email, password=password)).session
    identity = auth.authenticate({"access_token": session.access_token, "refresh_token": session.refresh_token, "expires_at": session.expires_at})
    encoder = SemanticEncoder(ROOT / settings.ai_encoder_dir, enabled=settings.ai_embedding_enabled)
    service = AIAssistanceService(gateway, ModelStore(ROOT / settings.model_registry_dir, encoder), encoder)
    service.require_admin(identity)
    service.models(identity, admin=True)
    result = []
    for bundle in bundles:
        registered = service.import_models(identity, Path(bundle).read_bytes())
        for model in registered["models"]:
            if activate:
                model = service.activate(identity, UUID(model["id"]), ActivationRequest(active=True, allow_pilot=allow_pilot))
            result.append({key: model[key] for key in ("id", "task", "version", "status")})
    return result


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Nhập model JSON bằng tài khoản Admin.")
    parser.add_argument("bundles", nargs="+", type=Path)
    parser.add_argument("--email")
    parser.add_argument("--activate", action="store_true")
    parser.add_argument("--allow-pilot", action="store_true")
    args = parser.parse_args(argv)
    email = args.email or os.environ.get("AI_TRAINING_EMAIL") or input("Email Admin: ").strip()
    password = os.environ.get("AI_TRAINING_PASSWORD") or getpass.getpass("Mật khẩu Admin: ")
    try:
        result = deploy(args.bundles, email=email, password=password, activate=args.activate, allow_pilot=args.allow_pilot)
        print(json.dumps({"models": result}, ensure_ascii=False, indent=2))
        return 0
    except AppError as error:
        print(json.dumps({"error": error.message, "status": error.status_code}, ensure_ascii=False))
        return 1
    except (ValueError, OSError):
        print("Không đọc được gói model hợp lệ. Kiểm tra đường dẫn và định dạng ZIP JSON.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
