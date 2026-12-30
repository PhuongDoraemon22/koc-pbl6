"""Bounded provider calls. Never retries a potentially paid start request."""

import json
import re
import ssl
from datetime import UTC, datetime
from decimal import Decimal

import httpx

from ..core.errors import AppError
from ..modules.studio.koc_imports import MAX_IMPORT_BYTES

BASE = "https://api.apify.com/v2"
ACTOR = "clockworks~tiktok-scraper"
COMMENTS_ACTOR = "clockworks~tiktok-comments-scraper"
ID = re.compile(r"[A-Za-z0-9]{5,40}")
FIELDS = "id,text,createTimeISO,createTime,webVideoUrl,authorMeta,playCount,diggCount,commentCount,shareCount,collectCount"
ERROR_REASONS = {
    "invalid-input": "Cấu hình đầu vào của TikTok Scraper chưa hợp lệ.",
    "invalid-parameter": "Tham số gọi API Apify chưa hợp lệ.",
    "invalid-token": "Token Apify không hợp lệ; kiểm tra cấu hình token của backend.",
    "missing-api-token": "Apify chưa nhận được token của backend.",
    "insufficient-permissions": "Token chưa có đủ quyền cho thao tác này.",
    "missing-actor-rights": "Token chưa có quyền chạy Actor TikTok Scraper.",
    "max-total-charge-usd-below-minimum": "Giới hạn USD đã chọn thấp hơn mức tối thiểu của Actor. Kiểm tra Pricing trên Apify; hệ thống không tự tăng giới hạn chi phí.",
    "not-enough-usage-to-run-paid-actor": "Tài khoản Apify không còn đủ hạn mức để chạy Actor trả phí.",
    "monthly-usage-limit-too-low": "Hạn mức sử dụng tháng trên Apify không đủ để chạy lượt này.",
    "concurrent-runs-limit-exceeded": "Đã đạt giới hạn lượt chạy đồng thời trên Apify. Chờ lượt hiện tại hoàn tất.",
    "actor-memory-limit-exceeded": "Bộ nhớ Actor yêu cầu vượt hạn mức của tài khoản Apify.",
    "actor-not-found": "Không tìm thấy Actor TikTok Scraper trên Apify.",
    "record-not-found": "Run hoặc dataset không còn tồn tại hoặc token không có quyền đọc.",
    "rate-limit-exceeded": "Apify đang giới hạn tần suất yêu cầu; chờ rồi cập nhật lại cùng lượt.",
}


class ApifyHTTPError(AppError):
    def __init__(self, message, request_rejected):
        super().__init__(message, 502)
        self.request_rejected = request_rejected


class ApifyProvider:
    def __init__(self, settings, transport=None):
        self.settings = settings
        self.transport = transport

    @property
    def enabled(self):
        return self.settings.apify_enabled and bool(self.settings.apify_token)

    def require_enabled(self):
        if not self.enabled:
            raise AppError(
                "Chưa bật quét TikTok. Cấu hình APIFY_TOKEN và APIFY_ENABLED ở backend.",
                503,
            )

    def request(self, method, path, **kwargs):
        self.require_enabled()
        try:
            with (
                httpx.Client(
                    headers={"Authorization": "Bearer " + self.settings.apify_token},
                    # Match Supabase's OS trust store without disabling TLS checks.
                    verify=ssl.create_default_context(),
                    timeout=httpx.Timeout(25, connect=10),
                    transport=self.transport,
                    follow_redirects=False,
                    trust_env=False,
                ) as client,
                client.stream(method, BASE + path, **kwargs) as response,
            ):
                if not 200 <= response.status_code < 300:
                    raise self.http_error(response, method, path)
                content = bytearray()
                for chunk in response.iter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_IMPORT_BYTES:
                        raise AppError(
                            "Kết quả Apify vượt 5 MB. Dừng nhập tự động; kiểm tra dataset và chia lô thủ công.",
                            422,
                        )
                return json.loads(content)
        except httpx.ConnectError:
            raise AppError(
                "Không kết nối HTTPS được với Apify. Kiểm tra mạng và chứng chỉ tin cậy trên máy; không tạo run mới trước khi kiểm tra Apify Console.",
                502,
            ) from None
        except (httpx.HTTPError, ValueError, RecursionError):
            raise AppError(
                "Không nhận được phản hồi hợp lệ từ Apify. Không tự tạo lại run trả phí; hãy kiểm tra Apify Console.",
                502,
            ) from None

    @staticmethod
    def http_error(response, method, path):
        # Decode a bounded error, but expose only known codes and field names.
        content = bytearray()
        for chunk in response.iter_bytes():
            content.extend(chunk[: 8192 - len(content)])
            if len(content) == 8192:
                break
        try:
            body = json.loads(content)
        except (ValueError, RecursionError):
            body = None
        error = body.get("error") if isinstance(body, dict) else None
        code = error.get("type") if isinstance(error, dict) else None
        if not isinstance(code, str) or code not in ERROR_REASONS:
            code = None
        detail = ERROR_REASONS.get(
            code,
            {
                401: "Kiểm tra token Apify của backend.",
                403: "Token không có quyền thực hiện thao tác này trên Apify.",
                404: "Không tìm thấy Actor, run hoặc dataset; kiểm tra quyền truy cập và thời hạn lưu.",
                429: "Apify đang giới hạn tần suất; chờ rồi cập nhật lại cùng lượt.",
            }.get(
                response.status_code,
                "Kiểm tra trạng thái dịch vụ và yêu cầu trong Apify Console.",
            ),
        )
        if code == "invalid-input" and isinstance(error.get("message"), str):
            for field in (
                "profiles",
                "profileScrapeSections",
                "profileSorting",
                "oldestPostDateUnified",
                "resultsPerPage",
                "searchQueries",
                "searchSection",
                "postURLs",
                "commentsPerPost",
                "maxRepliesPerComment",
            ):
                if re.search(r"\binput\." + field + r"\b", error["message"]):
                    detail += f" Trường bị từ chối: {field}."
                    break
        operation = (
            "tạo lượt quét"
            if method == "POST"
            and path in (f"/actors/{ACTOR}/runs", f"/actors/{COMMENTS_ACTOR}/runs")
            else "đọc kết quả"
            if method == "GET" and path.startswith("/datasets/")
            else "đọc tiến độ"
            if method == "GET" and path.startswith("/actor-runs/")
            else "dừng quét"
            if method == "POST" and path.endswith("/abort")
            else "gọi dịch vụ"
        )
        marker = f"HTTP {response.status_code}" + (f", {code}" if code else "")
        return ApifyHTTPError(
            f"Apify từ chối yêu cầu {operation} ({marker}). {detail}",
            code is not None
            and response.status_code in (400, 401, 402, 403, 404, 422, 429),
        )

    def start(self, data):
        return self.start_run(
            {
                "profiles": [data["username"]],
                "resultsPerPage": data["max_posts"],
                "profileScrapeSections": ["videos"],
                "profileSorting": "latest",
                "oldestPostDateUnified": "90 days",
                "excludePinnedPosts": False,
            },
            data["max_charge_usd"],
        )

    def discover(self, data):
        return self.start_run(
            {
                "searchQueries": data["queries"],
                "searchSection": "/video",
                "resultsPerPage": data["limit_per_query"],
                "scrapeAdditionalAuthorMeta": True,
            },
            data["max_charge_usd"],
        )

    def collect_history(self, data):
        return self.start_run(
            {
                "profiles": [data["username"]],
                "resultsPerPage": data["max_history_posts"],
                "profileScrapeSections": ["videos"],
                "profileSorting": "latest",
                "oldestPostDateUnified": "365 days",
                "excludePinnedPosts": False,
            },
            data["history_max_charge_usd"],
        )

    def collect_comments(self, urls, data):
        return self.start_run(
            {
                "postURLs": urls,
                "commentsPerPost": data["comments_per_post"],
                "maxRepliesPerComment": 0,
            },
            data["comments_max_charge_usd"],
            actor=COMMENTS_ACTOR,
        )

    def start_run(self, payload, max_charge_usd, *, actor=ACTOR):
        if actor not in (ACTOR, COMMENTS_ACTOR):
            raise AppError("Actor thu thập không được hỗ trợ.", 422)
        if (
            not Decimal("0.05")
            <= Decimal(str(max_charge_usd))
            <= self.settings.apify_max_charge_usd
        ):
            raise AppError(
                "Giới hạn chi phí vượt mức cho phép hiện tại của backend.", 422
            )
        result = self.request(
            "POST",
            f"/actors/{actor}/runs",
            params={
                "timeout": 300,
                "maxTotalChargeUsd": max_charge_usd,
                "waitForFinish": 0,
            },
            json={
                **payload,
                "shouldDownloadVideos": False,
                "shouldDownloadCovers": False,
                "shouldDownloadAvatars": False,
                "shouldDownloadSlideshowImages": False,
                "shouldDownloadMusicCovers": False,
                "maxFollowersPerProfile": 0,
                "maxFollowingPerProfile": 0,
            },
        )
        run = result.get("data") if isinstance(result, dict) else None
        if not isinstance(run, dict) or not ID.fullmatch(str(run.get("id", ""))):
            raise AppError(
                "Phản hồi tạo run không có ID hợp lệ. Kiểm tra Apify Console trước khi chạy lại.",
                502,
            )
        return str(run["id"])

    def run(self, run_id):
        if not ID.fullmatch(run_id):
            raise AppError("ID run chưa hợp lệ.", 422)
        result = self.request("GET", "/actor-runs/" + run_id)
        run = result.get("data") if isinstance(result, dict) else None
        if not isinstance(run, dict) or run.get("id") != run_id:
            raise AppError("Phản hồi Apify không khớp run đang theo dõi.", 502)
        return run

    def stop(self, run_id):
        if not ID.fullmatch(run_id):
            raise AppError("ID run chưa hợp lệ.", 422)
        self.request("POST", f"/actor-runs/{run_id}/abort")

    def posts(self, run, limit, *, fields=FIELDS + ",searchQuery"):
        dataset = run.get("defaultDatasetId", "")
        if not isinstance(dataset, str) or not ID.fullmatch(dataset):
            raise AppError("Run chưa có dataset hợp lệ.", 502)
        try:
            observed = datetime.fromisoformat(run["finishedAt"]).astimezone(UTC)
            if datetime.fromisoformat(
                run["finishedAt"]
            ).tzinfo is None or observed > datetime.now(UTC):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            raise AppError(
                "Run thiếu thời điểm hoàn tất có múi giờ hợp lệ.", 502
            ) from None
        rows = self.request(
            "GET",
            f"/datasets/{dataset}/items",
            params={
                "format": "json",
                "limit": limit + 1,
                "fields": fields,
            },
        )
        if not isinstance(rows, list) or len(rows) > limit:
            raise AppError(
                "Dataset vượt giới hạn đã chọn hoặc không đúng định dạng. Hãy kiểm tra trên Apify.",
                422,
            )
        return rows, observed
