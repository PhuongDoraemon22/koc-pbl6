import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[4]
WEB_ROOT = ROOT / "apps" / "web"


@dataclass(frozen=True)
class Settings:
    supabase_url: str = ""
    publishable_key: str = ""
    secret_key: str = ""
    public_url: str = "http://127.0.0.1:8000"
    session_secret: str = ""
    cookie_secure: bool = False
    storage_bucket: str = "company-verification"
    invitation_email_mode: str = "manual"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_security: str = "starttls"
    allowed_hosts: tuple[str, ...] = ()
    apify_enabled: bool = False
    apify_token: str = ""
    apify_max_charge_usd: Decimal = Decimal("1.00")
    apify_collection_worker_enabled: bool = True
    ai_embedding_enabled: bool = True
    model_registry_dir: str = "data/models"
    ai_encoder_dir: str = "data/models/embedding"
    ai_monitoring_worker_enabled: bool = True

    def __post_init__(self):
        if not self.apify_max_charge_usd.is_finite() or not Decimal("0.05") <= self.apify_max_charge_usd <= 5:
            raise ValueError("APIFY_MAX_CHARGE_USD must be between 0.05 and 5.")

    @property
    def configured(self) -> bool:
        return bool(self.supabase_url and self.publishable_key and self.secret_key)

    @classmethod
    def load(cls):
        values = {**dotenv_values(ROOT / ".env"), **os.environ}
        return cls(
            supabase_url=values.get("SUPABASE_URL", "").rstrip("/"),
            publishable_key=values.get("SUPABASE_PUBLISHABLE_KEY") or values.get("SUPABASE_ANON_KEY", ""),
            secret_key=values.get("SUPABASE_SECRET_KEY") or values.get("SUPABASE_SERVICE_ROLE_KEY", ""),
            public_url=values.get("PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/"),
            session_secret=values.get("APP_SECRET_KEY", ""),
            cookie_secure=values.get("COOKIE_SECURE", "false").lower() == "true",
            storage_bucket=values.get("SUPABASE_DOCUMENT_BUCKET", "company-verification"),
            invitation_email_mode=values.get("INVITATION_EMAIL_MODE", "manual").lower(),
            smtp_host=values.get("SMTP_HOST", ""),
            smtp_port=int(values.get("SMTP_PORT") or 587),
            smtp_username=values.get("SMTP_USERNAME", ""),
            smtp_password=values.get("SMTP_PASSWORD", ""),
            smtp_from=values.get("SMTP_FROM", ""),
            smtp_security=values.get("SMTP_SECURITY", "starttls").lower(),
            allowed_hosts=tuple(host.strip() for host in values.get('ALLOWED_HOSTS','').split(',') if host.strip()),
            apify_enabled=values.get("APIFY_ENABLED", "false").lower() == "true",
            apify_token=values.get("APIFY_TOKEN", ""),
            apify_max_charge_usd=Decimal(values.get("APIFY_MAX_CHARGE_USD") or "1.00"),
            apify_collection_worker_enabled=values.get("APIFY_COLLECTION_WORKER_ENABLED", "true").lower() == "true",
            ai_embedding_enabled=values.get("AI_EMBEDDING_ENABLED", "true").lower() == "true",
            model_registry_dir=values.get("MODEL_REGISTRY_DIR") or "data/models",
            ai_encoder_dir=values.get("AI_ENCODER_DIR") or "data/models/embedding",
            ai_monitoring_worker_enabled=values.get('AI_MONITORING_WORKER_ENABLED','true').lower()=='true',
        )
