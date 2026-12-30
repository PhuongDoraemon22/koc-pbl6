"""Same cookie/CSRF contract as the web. Sessions are memory-only in this MVP."""

import ssl
from urllib.parse import unquote
from uuid import UUID

import certifi
import httpx

from ..config import MobileConfig
from ..state.models import CampaignFilter


class ApiError(Exception):
    def __init__(self, message, status=0):
        super().__init__(message)
        self.message, self.status = message, status


class ApiClient:
    def __init__(self, config: MobileConfig, *, transport=None):
        self.config = config
        context = ssl.create_default_context()
        context.load_verify_locations(certifi.where())
        self.http = httpx.Client(
            base_url=config.api_url,
            transport=transport,
            verify=context,
            timeout=httpx.Timeout(60, connect=8),
            follow_redirects=False,
        )
        self.profile = None

    def _request(self, method, path, **kwargs):
        if not path.startswith("/api/v1/") or path.startswith("//") or "?" in path:
            raise ValueError("Only fixed API paths are allowed.")
        token = next(
            (
                cookie.value
                for cookie in self.http.cookies.jar
                if cookie.name == "koc_csrf"
            ),
            "",
        )
        headers = {"X-CSRF-Token": unquote(token)} if method != "GET" else {}
        try:
            response = self.http.request(method, path, headers=headers, **kwargs)
        except httpx.TimeoutException:
            raise ApiError("Máy chủ phản hồi quá lâu. Vui lòng thử lại.") from None
        except httpx.TransportError:
            raise ApiError(
                "Không kết nối được máy chủ. Hãy kiểm tra mạng và địa chỉ kết nối."
            ) from None
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code >= 300:
            if response.status_code == 401 and path != "/api/v1/auth/login":
                self.profile = None
                self.http.cookies.clear()
            message = data.get("message") if isinstance(data, dict) else None
            raise ApiError(
                message or "Máy chủ chưa xử lý được yêu cầu. Vui lòng thử lại.",
                response.status_code,
            )
        if not isinstance(data, dict):
            raise ApiError("Phản hồi máy chủ chưa đúng định dạng.", 502)
        return data

    def login(self, email, password):
        self.profile = None
        self.http.cookies.clear()
        # Bootstrap the same public CSRF cookie as the browser, without storing the HTML.
        try:
            response = self.http.get("/auth/login")
        except httpx.TransportError:
            raise ApiError("Không kết nối được máy chủ. Vui lòng thử lại.") from None
        if response.status_code != 200 or not self.http.cookies.get("koc_csrf"):
            raise ApiError("Chưa khởi tạo được phiên đăng nhập.", 503)
        self._request(
            "POST",
            "/api/v1/auth/login",
            json={"email": email.strip(), "password": password},
        )
        profile = self._request("GET", "/api/v1/auth/me")["profile"]
        self.profile = profile
        return profile

    def logout(self):
        warning = ""
        try:
            self._request("POST", "/api/v1/auth/logout")
        except ApiError:
            warning = "Đã xóa phiên trên thiết bị. Chưa xác nhận được thu hồi phiên trên máy chủ."
        finally:
            self.http.cookies.clear()
            self.profile = None
        return warning

    def campaigns(self, filters: CampaignFilter):
        role = (self.profile or {}).get("role")
        if role == "marketing":
            return self._request(
                "GET",
                "/api/v1/studio/campaigns",
                params={
                    "search": filters.search.strip(),
                    "status": filters.status,
                    "owned": str(filters.owned).lower(),
                    "page": filters.page,
                    "page_size": filters.page_size,
                },
            )
        if role not in ("marketing_manager", "business_admin"):
            raise ApiError("Tài khoản này không có quyền truy cập chiến dịch.", 403)
        portfolio = self._request("GET", "/api/v1/studio/portfolio")
        rows = [
            row
            for row in portfolio["items"]
            if (
                not filters.search
                or filters.search.casefold() in row["name"].casefold()
            )
            and (not filters.status or row["status"] == filters.status)
        ]
        page = max(
            1,
            min(filters.page, (len(rows) + filters.page_size - 1) // filters.page_size),
        )
        start = (page - 1) * filters.page_size
        return {
            "items": rows[start : start + filters.page_size],
            "total": len(rows),
            "page": page,
            "page_size": filters.page_size,
        }

    def campaign(self, campaign_id):
        campaign_id = str(UUID(campaign_id))
        return self._request("GET", f"/api/v1/studio/campaigns/{campaign_id}/workflow")

    def campaign_options(self):
        return {
            "brands": self._request("GET", "/api/v1/studio/workbench").get("brands", [])
        }

    def campaign_draft(self, campaign_id):
        return self._request(
            "GET", f"/api/v1/studio/campaigns/{UUID(campaign_id)}/draft"
        )

    def create_campaign(self, data):
        return self._request("POST", "/api/v1/studio/campaigns", json=data)

    def update_campaign(self, campaign_id, data):
        return self._request(
            "PUT", f"/api/v1/studio/campaigns/{UUID(campaign_id)}", json=data
        )

    def manual(self, campaign_id):
        return self._request(
            "GET", f"/api/v1/studio/campaigns/{UUID(campaign_id)}/manual"
        )

    def campaign_command(self, campaign_id, data):
        return self._request(
            "POST", f"/api/v1/studio/campaigns/{UUID(campaign_id)}/commands", json=data
        )

    def search_kocs(self, query):
        return self._request("POST", "/api/v1/studio/kocs/search", json=query)

    def koc_profile(self, koc_id, campaign_id=None):
        params = {"campaign_id": str(UUID(campaign_id))} if campaign_id else {}
        return self._request(
            "GET", f"/api/v1/studio/kocs/{UUID(koc_id)}", params=params
        )

    def notifications(self):
        role = (self.profile or {}).get("role")
        path = "/api/v1/studio" if role == "marketing" else "/api/v1/dashboard"
        return self._request("GET", path).get("notifications", [])

    def close(self):
        self.http.cookies.clear()
        self.profile = None
        self.http.close()
