"""Verify a snapshot via the same user-scoped RPC used by the Admin export."""

import ssl
from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from .datasets import DatasetError, from_export


class ApprovedDatasetClient:
    def __init__(self, url, publishable_key, *, transport=None):
        parsed = urlsplit(url)
        if (
            (
                parsed.scheme != "https"
                and not (
                    parsed.scheme == "http"
                    and parsed.hostname in ("localhost", "127.0.0.1", "::1")
                )
            )
            or not parsed.netloc
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise DatasetError(
                "SUPABASE_URL phải dùng HTTPS (HTTP chỉ dành cho localhost)."
            )
        if not publishable_key:
            raise DatasetError("Thiếu SUPABASE_PUBLISHABLE_KEY hoặc SUPABASE_ANON_KEY.")
        self.client = httpx.Client(
            base_url=url.rstrip("/") + "/",
            headers={"apikey": publishable_key},
            timeout=30,
            follow_redirects=False,
            transport=transport,
            verify=ssl.create_default_context(),
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.client.close()

    def _post(self, path, payload):
        try:
            response = self.client.post(path, json=payload)
            if response.status_code >= 300:
                raise DatasetError(
                    f"Không xác minh được dataset (HTTP {response.status_code}). Kiểm tra đăng nhập, quyền Admin sở hữu dataset và trạng thái đã duyệt/chưa thu hồi."
                )
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            if isinstance(error, DatasetError):
                raise
            raise DatasetError(
                "Không kết nối được Supabase hoặc phản hồi không hợp lệ. Không thể tiếp tục xác minh dataset."
            ) from None

    def authenticate(self, *, access_token=None, email=None, password=None):
        if not access_token:
            if not email or not password:
                raise DatasetError("Cần đăng nhập bằng Admin đã tạo dataset.")
            result = self._post(
                "auth/v1/token?grant_type=password",
                {"email": email, "password": password},
            )
            access_token = (
                result.get("access_token") if isinstance(result, dict) else None
            )
        if not isinstance(access_token, str) or not access_token.strip():
            raise DatasetError("Không nhận được access token hợp lệ.")
        self.client.headers["Authorization"] = "Bearer " + access_token

    def export(self, dataset_id):
        try:
            dataset_id = str(UUID(str(dataset_id)))
        except ValueError:
            raise DatasetError("dataset_id phải là UUID hợp lệ.") from None
        value = self._post("rest/v1/rpc/ai_dataset_export", {"p_dataset": dataset_id})
        if not isinstance(value, dict):
            raise DatasetError("Server không trả về dataset hợp lệ.")
        return from_export({**value, "dataset_id": dataset_id})

    def verify(self, dataset, dataset_id):
        dataset_id = str(UUID(str(dataset_id)))
        if dataset.manifest.get("dataset_id", dataset_id) != dataset_id:
            raise DatasetError("dataset_id không khớp tệp JSONL.")
        current = self.export(dataset_id)
        if dataset.content_sha256 != current.content_sha256:
            raise DatasetError(
                "JSONL không khớp bản đã duyệt hiện tại. Hãy xuất lại dataset; chưa chạy train hoặc lưu model."
            )
        return {
            "dataset_id": dataset_id,
            "status": "ready",
            "checked_at": datetime.now(UTC).isoformat(),
            "snapshot_digest": current.manifest["snapshot_digest"],
            "content_sha256": current.content_sha256,
        }
