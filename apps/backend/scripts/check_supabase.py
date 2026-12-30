import sys

from apps.backend.app.core.config import Settings
from apps.backend.app.core.errors import AppError, supabase_error
from apps.backend.app.services.supabase import SupabaseGateway


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings.load()
    gateway = SupabaseGateway(settings)
    migration = "003_auth_onboarding.sql"
    try:
        with gateway.client(admin=True) as client:
            result = client.table("koc_profiles").select("id", count="exact").limit(0).execute()
            print(f"Database connected. KOC records: {result.count or 0}. No data was changed.")
            client.table("company_registration_applications").select("applicant_id").limit(0).execute()
            print("Auth onboarding migration: ready.")
            migration = "004_member_invitations.sql"
            client.table("invitations").select("expires_at,delivery_status,last_sent_at").limit(0).execute()
            print("Member invitations migration: ready.")
        return 0
    except Exception as error:
        safe = error if isinstance(error, AppError) else supabase_error(error, migration=migration)
        print(safe.message)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
