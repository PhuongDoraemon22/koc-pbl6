import base64
import hashlib
import json
import secrets
import time
from collections import defaultdict, deque
from threading import Lock
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Request, Response

from .config import ROOT, Settings
from .errors import AppError

SESSION_COOKIE = "koc_session"
CSRF_COOKIE = "koc_csrf"
SESSION_TTL = 7 * 24 * 60 * 60


class SessionStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        secret = settings.session_secret
        if not secret:
            secret_file = ROOT / ".local" / "session.key"
            secret_file.parent.mkdir(parents=True, exist_ok=True)
            try:
                with secret_file.open("x", encoding="ascii") as stream:
                    stream.write(secrets.token_urlsafe(48))
            except FileExistsError:
                pass
            secret = secret_file.read_text(encoding="ascii").strip()
        self.fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))

    def read(self, request: Request) -> dict | None:
        value = request.cookies.get(SESSION_COOKIE)
        if not value:
            return None
        try:
            data = json.loads(self.fernet.decrypt(value.encode(), ttl=SESSION_TTL))
            if not all(data.get(key) for key in ("access_token", "refresh_token", "expires_at")):
                return None
            return data
        except (InvalidToken, ValueError, TypeError, UnicodeError):
            return None

    def write(self, response: Response, session):
        data = {key: getattr(session, key) for key in ("access_token", "refresh_token", "expires_at")}
        value = self.fernet.encrypt(json.dumps(data).encode()).decode()
        response.set_cookie(SESSION_COOKIE, value, max_age=SESSION_TTL, httponly=True,
                            secure=self.settings.cookie_secure, samesite="lax", path="/")

    def clear(self, response: Response):
        response.delete_cookie(SESSION_COOKIE, path="/", httponly=True,
                               secure=self.settings.cookie_secure, samesite="lax")


def require_csrf(request: Request):
    cookie = request.cookies.get(CSRF_COOKIE, "")
    token = request.headers.get("x-csrf-token", "")
    settings = request.app.state.settings
    allowed = {settings.public_url, str(request.base_url).rstrip("/")}
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    if not origin and referer:
        parsed = urlsplit(referer)
        origin = f"{parsed.scheme}://{parsed.netloc}"
    if origin and origin not in allowed:
        raise AppError("Yêu cầu không hợp lệ. Hãy tải lại trang.", 403)
    if not cookie or not token or not secrets.compare_digest(cookie, token):
        raise AppError("Phiên biểu mẫu đã hết hạn. Hãy tải lại trang.", 403)


class RateLimiter:
    def __init__(self):
        self.attempts = defaultdict(deque)
        self.lock = Lock()

    def check(self, request: Request, action: str, limit: int, window: int = 60):
        key = (request.client.host if request.client else "local", action)
        now = time.monotonic()
        with self.lock:
            if len(self.attempts) > 2048:
                self.attempts = defaultdict(deque, {
                    k: v for k, v in self.attempts.items() if v and now - v[-1] < window
                })
            queue = self.attempts[key]
            while queue and queue[0] <= now - window:
                queue.popleft()
            if len(queue) >= limit:
                raise AppError("Bạn thao tác quá nhanh. Vui lòng thử lại sau một phút.", 429)
            queue.append(now)
