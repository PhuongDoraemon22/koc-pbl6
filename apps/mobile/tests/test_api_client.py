import asyncio
import json
from uuid import uuid4

import httpx
import pytest

from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient, ApiError
from apps.mobile.koc_ai_mobile.state.models import (
    AppState,
    CampaignFilter,
    display_date,
    money,
    number,
)


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.org",
        "https://user:pass@example.org",
        "https://example.org/api",
        "https://example.org?key=secret",
        "https://example.org#hash",
        "https://example.org:bad",
        "http://192.168.1.2:8000",
        "http://10.0.2.2:8000",
        "https://api example.org",
        "https://api.example.org\n",
        "http://[broken",
    ],
)
def test_invalid_or_insecure_url(url):
    with pytest.raises(ValueError):
        MobileConfig(url)


@pytest.mark.parametrize(
    "url", ["http://localhost:8000", "http://127.0.0.1:8000", "https://api.example.org"]
)
def test_safe_urls(url):
    assert MobileConfig(url).api_url == url


def test_lan_http_requires_explicit_development_opt_in():
    assert (
        MobileConfig("http://10.0.2.2:8000/", allow_http=True).api_url
        == "http://10.0.2.2:8000"
    )


def test_login_follows_web_csrf_rotation_without_persisting_secrets():
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.path == "/auth/login":
            return httpx.Response(
                200, headers={"set-cookie": "koc_csrf=bootstrap; Path=/"}, text="HTML"
            )
        if request.url.path == "/api/v1/auth/login":
            assert request.headers["x-csrf-token"] == "bootstrap"
            assert json.loads(request.content) == {
                "email": "test@example.org",
                "password": "Test!123",
            }
            return httpx.Response(
                200,
                headers=[
                    ("set-cookie", "koc_csrf=rotated; Path=/"),
                    ("set-cookie", "koc_session=encrypted; Path=/; HttpOnly"),
                ],
                json={"message": "OK"},
            )
        if request.url.path == "/api/v1/auth/me":
            assert "koc_session=encrypted" in request.headers["cookie"]
            return httpx.Response(
                200, json={"profile": {"id": "profile", "role": "marketing"}}
            )
        assert request.headers["x-csrf-token"] == "rotated"
        return httpx.Response(200, json={"message": "logged out"})

    api = ApiClient(MobileConfig(), transport=httpx.MockTransport(handler))
    assert api.login(" test@example.org ", "Test!123")["role"] == "marketing"
    assert api.http.cookies["koc_csrf"] == "rotated"
    api.logout()
    assert not api.http.cookies and api.profile is None
    assert not any("password" in key for key in api.__dict__)
    api.close()


def test_wrong_password_is_not_session_expiry_and_error_is_vietnamese():
    def handler(request):
        if request.url.path == "/auth/login":
            return httpx.Response(200, headers={"set-cookie": "koc_csrf=x; Path=/"})
        return httpx.Response(401, json={"message": "Email hoặc mật khẩu chưa đúng."})

    with pytest.raises(ApiError, match="Email hoặc mật khẩu") as error:
        ApiClient(MobileConfig(), transport=httpx.MockTransport(handler)).login(
            "email@qa.org", "bad"
        )
    assert error.value.status == 401


def test_session_expiry_clears_cookie_and_profile():
    api = ApiClient(
        MobileConfig(),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(401, json={"message": "Phiên hết hạn."})
        ),
    )
    api.profile = {"role": "marketing"}
    api.http.cookies.set("koc_session", "old")
    with pytest.raises(ApiError):
        api.campaigns(CampaignFilter())
    assert api.profile is None and not api.http.cookies


def test_offline_logout_always_clears_local_session():
    def handler(request):
        raise httpx.ConnectError("private transport error", request=request)

    api = ApiClient(MobileConfig(), transport=httpx.MockTransport(handler))
    api.http.cookies.set("koc_session", "old")
    api.profile = {"id": "user"}
    assert "Chưa xác nhận" in api.logout()
    assert not api.http.cookies and api.profile is None


def test_marketing_filter_contract_uses_server_pagination():
    def handler(request):
        assert request.url.path == "/api/v1/studio/campaigns"
        assert dict(request.url.params) == {
            "search": "50% test",
            "status": "draft",
            "owned": "true",
            "page": "2",
            "page_size": "12",
        }
        return httpx.Response(
            200, json={"items": [], "page": 2, "total": 20, "page_size": 12}
        )

    api = ApiClient(MobileConfig(), transport=httpx.MockTransport(handler))
    api.profile = {"role": "marketing"}
    assert (
        api.campaigns(
            CampaignFilter(search="50% test", status="draft", owned=True, page=2)
        )["total"]
        == 20
    )


@pytest.mark.parametrize("role", ["marketing_manager", "business_admin"])
def test_review_roles_filter_the_authorized_portfolio(role):
    items = [
        {
            "id": str(i),
            "name": f"Campaign {i}",
            "status": "draft" if i % 2 else "running",
        }
        for i in range(30)
    ]
    api = ApiClient(
        MobileConfig(),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json={"items": items})
        ),
    )
    api.profile = {"role": role}
    result = api.campaigns(CampaignFilter(status="draft", page=999))
    assert result["total"] == 15 and result["page"] == 2 and len(result["items"]) == 3


def test_system_admin_cannot_enter_tenant_campaigns():
    api = ApiClient(MobileConfig())
    api.profile = {"role": "system_admin"}
    with pytest.raises(ApiError) as error:
        api.campaigns(CampaignFilter())
    assert error.value.status == 403
    api.close()


@pytest.mark.parametrize(
    "value,expected",
    [
        (0, "0"),
        (100000, "100.000"),
        ("2.35", "2,35"),
        (None, "Chưa có"),
        ("NaN", "Chưa có"),
    ],
)
def test_numbers_are_vietnamese_and_missing_is_not_zero(value, expected):
    assert number(value) == expected


def test_dates_use_vietnam_timezone():
    assert display_date("2026-10-17T22:30:00Z") == "18/10/2026"
    assert display_date("2026-10-17") == "17/10/2026"
    assert display_date("broken") == "Chưa đặt"
    assert money("2.35") == "2,35 triệu"


def test_logout_drops_user_specific_view_state():
    state = AppState(
        profile={"id": "private"},
        detail={"campaign": "private"},
        notifications=[{"body": "private"}],
    )
    state.clear()
    assert state.profile is None and not state.detail and not state.notifications


class FastAPITransport(httpx.BaseTransport):
    """Exercise the real FastAPI cookie/CSRF middleware without a TCP port."""

    def __init__(self, app):
        self.app = app

    def handle_request(self, request):
        async def send():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://127.0.0.1:8000",
            ) as client:
                response = await client.request(
                    request.method,
                    str(request.url),
                    headers=request.headers,
                    content=request.read(),
                )
                return httpx.Response(
                    response.status_code,
                    headers=response.headers.multi_items(),
                    content=response.content,
                )

        return asyncio.run(send())


def test_mobile_contract_against_real_backend_auth_and_campaign_routes():
    from apps.backend.app.core.config import Settings
    from apps.backend.app.main import create_app
    from apps.backend.tests.test_auth import FakeAuth, PROFILE
    from apps.backend.tests.studio_fixtures import FakeStudio

    app = create_app(Settings(session_secret="mobile-contract-test"))
    app.state.auth = FakeAuth()
    app.state.auth.profile["company_id"] = str(uuid4())
    app.state.studio = FakeStudio(app.state.auth.profile)
    api = ApiClient(MobileConfig(), transport=FastAPITransport(app))
    assert api.login(PROFILE["email"], "Valid@123")["company_id"]
    first = api.campaigns(CampaignFilter())
    assert first["total"] == 14 and len(first["items"]) == 12
    second = api.campaigns(CampaignFilter(page=2))
    assert second["page"] == 2 and len(second["items"]) == 2
    assert not api.logout()
    assert app.state.auth.revoked
    with pytest.raises(ApiError) as error:
        api.notifications()
    assert error.value.status == 401


def test_backend_mobile_hosts_are_opt_in():
    from apps.backend.app.core.config import Settings
    from apps.backend.app.main import create_app
    from fastapi.testclient import TestClient

    for hosts, expected in [((), 400), (("10.0.2.2",), 200)]:
        with TestClient(
            create_app(Settings(session_secret="mobile-host-test", allowed_hosts=hosts))
        ) as client:
            assert (
                client.get("/auth/login", headers={"host": "10.0.2.2:8000"}).status_code
                == expected
            )
