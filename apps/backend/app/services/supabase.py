import ssl
from contextlib import contextmanager

import httpx
from supabase import ClientOptions, create_client

from ..core.config import Settings
from ..core.errors import AppError


class SupabaseGateway:
    def __init__(self, settings: Settings):
        self.settings = settings

    @contextmanager
    def client(self, admin: bool = False, access_token: str | None = None):
        if not self.settings.configured:
            raise AppError("Chưa cấu hình Supabase. Hãy điền URL, publishable key và secret key trong .env.", 503)
        key = self.settings.secret_key if admin else self.settings.publishable_key
        # A separate client per operation prevents one user's session leaking into another request.
        with httpx.Client(verify=ssl.create_default_context(), timeout=25) as transport:
            client = create_client(self.settings.supabase_url, key, options=ClientOptions(
                httpx_client=transport, persist_session=False, auto_refresh_token=False,
            ))
            if access_token:
                client.postgrest.auth(access_token)
            yield client
