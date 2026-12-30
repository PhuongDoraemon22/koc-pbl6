import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apps.backend.app.api.routes import validate_document
from apps.backend.app.core.config import Settings
from apps.backend.app.core.errors import AppError
from apps.backend.app.main import create_app
from apps.backend.app.modules.auth.schemas import RegistrationData

USER_ID = str(uuid4())
APP_ID = str(uuid4())
PROFILE = {"id": USER_ID, "role": "marketing", "email": "owner@example.org",
           "full_name": "Test Owner", "company_id": None, "is_active": True}


def session():
    return SimpleNamespace(access_token="private-test-token", refresh_token="private-refresh-token",
                           expires_at=int(time.time()) + 3600)


class FakeAuth:
    def __init__(self):
        self.profile = PROFILE.copy()
        self.started = None
        self.submitted = None
        self.revoked = False

    def login(self, data):
        if data.password != "Valid@123":
            raise AppError("Email hoặc mật khẩu chưa đúng.", 401)
        return SimpleNamespace(session=session())

    def authenticate(self, tokens):
        if tokens["access_token"] != "private-test-token":
            raise AppError("Phiên đăng nhập không hợp lệ.", 401)
        return {"profile": self.profile.copy(), "access_token": tokens["access_token"], "refreshed_session": None}

    def touch_login(self, user_id):
        pass

    def start_registration(self, data):
        self.started = data.model_dump()
        return SimpleNamespace(session=None)

    def verify(self, email, token):
        if token != "12345678":
            raise AppError("Mã xác minh không đúng hoặc đã hết hạn.")
        return SimpleNamespace(session=session())

    def submit_registration(self, identity, data, documents):
        if data.email != identity["profile"]["email"]:
            raise AppError("Email hồ sơ phải trùng với email vừa xác minh.", 403)
        if not {"dkkd", "cccd"}.issubset(documents):
            raise AppError("Bạn chưa tải đủ giấy tờ bắt buộc.")
        self.submitted = (data, documents)
        return APP_ID

    def logout(self, tokens):
        self.revoked = True


class FakeDashboard:
    def snapshot(self, identity):
        return {"mode": "onboarding", "profile": identity["profile"], "application": None, "notifications": []}

    def review(self, identity, application_id, data):
        if identity["profile"]["role"] != "system_admin":
            raise AppError("Chỉ Admin hệ thống được xét duyệt doanh nghiệp.", 403)
        return str(uuid4())


@pytest.fixture
def client():
    app = create_app(Settings(session_secret="test-secret-that-is-not-used-in-production"))
    app.state.auth = FakeAuth()
    app.state.dashboard = FakeDashboard()
    with TestClient(app) as client:
        client.get("/auth/login")
        yield client


def headers(client):
    return {"X-CSRF-Token": client.cookies.get("koc_csrf")}


def login(client):
    return client.post("/api/v1/auth/login", headers=headers(client), json={"email": PROFILE["email"], "password": "Valid@123"})


def details():
    return {"company_name": "Test Company", "tax_code": "0123456789", "address": "123 Test Street",
            "industry": "Công nghệ", "company_email": "contact@example.org", "phone": "0901234567",
            "full_name": "Test Owner", "representative_position": "Người đại diện theo pháp luật",
            "identity_number": "012345678901", "email": PROFILE["email"], "agree_truth": "true",
            "agree_terms": "true", "agree_verification": "true"}


def files():
    return {key: (f"{key}.pdf", b"%PDF-1.7\nTest fixture", "application/pdf") for key in ("dkkd", "cccd")}


def test_public_pages_are_vietnamese_and_do_not_contain_demo_accounts(client):
    for path in ("/", "/auth/login", "/auth/register", "/auth/activate"):
        response = client.get(path)
        assert response.status_code == 200
        assert '<html lang="vi"' in response.text
        assert "Demo@123" not in response.text
        assert "Mai Linh" not in response.text


def test_workspace_requires_login(client):
    assert client.get("/app", follow_redirects=False).headers["location"] == "/auth/login"
    assert client.get("/api/v1/dashboard").status_code == 401


def test_auth_posts_require_csrf_and_same_origin(client):
    body = {"email": PROFILE["email"], "password": "Valid@123"}
    assert client.post("/api/v1/auth/login", json=body).status_code == 403
    assert client.post("/api/v1/auth/login", json=body, headers={**headers(client), "Origin": "https://evil.example"}).status_code == 403


def test_login_encrypts_tokens_and_logout_clears_session(client):
    response = login(client)
    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert "private-test-token" not in cookie and "private-refresh-token" not in response.text
    assert client.get("/api/v1/auth/me").json()["profile"]["email"] == PROFILE["email"]
    assert client.get("/app").status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers(client)).status_code == 200
    assert client.app.state.auth.revoked
    assert client.get("/api/v1/auth/me").status_code == 401


def test_tampered_session_is_rejected(client):
    client.cookies.set("koc_session", "forged-admin-session")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_failed_login_is_vietnamese_and_rate_limited(client):
    body = {"email": PROFILE["email"], "password": "wrong"}
    for _ in range(10):
        response = client.post("/api/v1/auth/login", json=body, headers=headers(client))
        assert response.status_code == 401
        assert response.json()["message"] == "Email hoặc mật khẩu chưa đúng."
    assert client.post("/api/v1/auth/login", json=body, headers=headers(client)).status_code == 429


def test_registration_cannot_forward_a_requested_admin_role(client):
    response = client.post("/api/v1/auth/register/start", headers=headers(client), json={
        "email": PROFILE["email"], "password": "Valid@123", "full_name": "Test Owner",
        "role": "system_admin", "company_id": str(uuid4()),
    })
    assert response.status_code == 200 and response.json()["requires_confirmation"]
    assert "role" not in client.app.state.auth.started
    assert "company_id" not in client.app.state.auth.started


def test_verify_and_submit_full_registration_without_seed_data(client):
    bad = client.post("/api/v1/auth/register/verify", headers=headers(client), json={"email": PROFILE["email"], "token": "00000000"})
    assert bad.status_code == 400
    good = client.post("/api/v1/auth/register/verify", headers=headers(client), json={"email": PROFILE["email"], "token": "12345678"})
    assert good.status_code == 200
    response = client.post("/api/v1/auth/register", headers=headers(client), data=details(), files=files())
    assert response.status_code == 200 and response.json()["application_id"] == APP_ID
    assert set(client.app.state.auth.submitted[1]) == {"dkkd", "cccd"}


def test_registration_requires_verified_session_and_matching_email(client):
    assert client.post("/api/v1/auth/register", headers=headers(client), data=details(), files=files()).status_code == 401
    login(client)
    payload = {**details(), "email": "another@example.org"}
    assert client.post("/api/v1/auth/register", headers=headers(client), data=payload, files=files()).status_code == 403


def test_registration_rejects_wrong_domain_and_missing_consent():
    with pytest.raises(ValidationError):
        RegistrationData.model_validate({**details(), "email": "owner@other.org"})
    with pytest.raises(ValidationError):
        RegistrationData.model_validate({**details(), "agree_truth": "false"})


@pytest.mark.parametrize("filename,content", [("fake.pdf", b"executable"), ("photo.jpg", b"%PDF-1.7"), ("file.exe", b"%PDF-1.7"), ("empty.pdf", b""), ("large.pdf", b"%PDF-" + b"x" * (5 * 1024 * 1024))], ids=["spoofed-pdf", "wrong-image-type", "wrong-extension", "empty-file", "oversized-file"])
def test_document_validation_rejects_spoofed_or_oversized_files(filename, content):
    with pytest.raises(AppError):
        validate_document(filename, content)


def test_marketing_cannot_approve_business_registration(client):
    login(client)
    response = client.post(f"/api/v1/admin/registrations/{APP_ID}/review", headers=headers(client), json={
        "decision": "approve", "documents_checked": True, "tax_checked": True,
    })
    assert response.status_code == 403


def test_system_admin_approval_requires_explicit_checks_and_rejection_reason(client):
    client.app.state.auth.profile["role"] = "system_admin"
    login(client)
    url = f"/api/v1/admin/registrations/{APP_ID}/review"
    assert client.post(url, headers=headers(client), json={"decision": "approve"}).status_code == 422
    assert client.post(url, headers=headers(client), json={"decision": "reject", "note": ""}).status_code == 422
    assert client.post(url, headers=headers(client), json={"decision": "approve", "documents_checked": True, "tax_checked": True}).status_code == 200
