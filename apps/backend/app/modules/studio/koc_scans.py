"""One public TikTok account -> durable run -> reviewed import and metric preview."""

import json
import re
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from pydantic import Field, StrictBool, field_validator, model_validator

from ...core.errors import AppError
from ...services.apify import ApifyHTTPError
from ..metrics import post_metrics
from .koc_discovery import normalize_candidates
from .koc_imports import ImportOptions, KocImportService, normalize_apify
from .operations import Payload


class ScanRequest(Payload):
    request_id: UUID
    username: str = Field(min_length=1, max_length=250)
    category: str = Field(min_length=2, max_length=100)
    max_posts: int = Field(default=200, ge=20, le=500, strict=True)
    max_charge_usd: Decimal = Field(ge=Decimal("0.05"), le=5, decimal_places=2)
    acknowledge_cost: StrictBool

    @field_validator("username")
    @classmethod
    def account(cls, value):
        if value.startswith("https://"):
            url = urlsplit(value)
            if (
                url.hostname not in ("www.tiktok.com", "tiktok.com")
                or url.username
                or url.password
                or url.port not in (None, 443)
                or url.query
                or url.fragment
                or not re.fullmatch(r"/@[A-Za-z0-9._]{1,100}/?", url.path)
            ):
                raise ValueError(
                    "Cần link hồ sơ TikTok đầy đủ, không phải link rút gọn hoặc bài đăng."
                )
            value = url.path.rstrip("/")[2:]
        value = value.removeprefix("@")
        if not re.fullmatch(r"[A-Za-z0-9._]{1,100}", value):
            raise ValueError("Dùng @username hoặc link hồ sơ, không dùng tên hiển thị.")
        return value.lower()

    @model_validator(mode="after")
    def consent(self):
        if not self.acknowledge_cost:
            raise ValueError("Cần xác nhận chi phí quét và quyền thu thập dữ liệu.")
        return self

    def payload(self):
        return {
            **self.model_dump(exclude={"request_id"}, mode="json"),
            "max_charge_usd": float(self.max_charge_usd),
        }


def collection_report(payload, limit):
    profile = payload["profiles"][0]
    observed = ImportOptions.model_validate(
        {
            "observed_at": payload["observed_at"],
            "category": payload["category"],
            "request_id": uuid4(),
        }
    ).observed_at
    sample = post_metrics(
        [
            {
                **post,
                "observed_at": payload["observed_at"],
                "source": "Apify / Clockworks",
            }
            for post in payload["posts"]
        ],
        profile["follower_count"],
        as_of=observed,
    )
    return {
        "sample": sample,
        "follower_count": profile["follower_count"],
        "at_limit": payload["input_rows"] >= limit,
        "coverage_verified": False,
        "missing": [
            {
                "metric": "AF chuẩn hóa",
                "reason": "Cần nhóm KOC cùng ngành, tầm cỡ và nền tảng; xem ở hồ sơ Marketing sau khi lưu.",
            },
            {
                "metric": "PP",
                "reason": "Cần brief, độ tương đồng, lịch sử ngành 12 tháng và phân tích cảm xúc.",
            },
            {
                "metric": "CES",
                "reason": "Cần nhóm đối chiếu, cảm xúc bình luận và tỷ lệ trùng lặp nội dung.",
            },
            {
                "metric": "PF / Fit",
                "reason": "Cần ngữ cảnh chiến dịch và mô hình dự đoán; chưa bật AI.",
            },
        ],
        "exclude_from_ai_training": True,
    }


class KocScanService(KocImportService):
    def __init__(self, gateway, provider):
        super().__init__(gateway)
        self.provider = provider

    def list(self, identity):
        self.authorize(identity)
        return {
            "enabled": self.provider.enabled,
            "max_charge_usd": float(self.provider.settings.apify_max_charge_usd),
            "items": self.call(identity, "koc_scan_list", {}),
        }

    def create(self, identity, data):
        self.authorize(identity)
        self.provider.require_enabled()
        if data.max_charge_usd > self.provider.settings.apify_max_charge_usd:
            raise AppError("Giới hạn chi phí vượt mức cho phép của backend.", 422)
        job = self.call(
            identity,
            "koc_scan_create",
            {"p_request": str(data.request_id), "p_data": data.payload()},
        )
        return self.advance(identity, UUID(job["id"]))

    def get(self, identity, scan_id):
        return self.call(identity, "koc_scan_list", {"p_scan": str(scan_id)})

    def advance(self, identity, scan_id, *, stop=False):
        self.authorize(identity)
        job = self.call(identity, "koc_scan_list", {"p_scan": str(scan_id)})
        if stop and job["status"] != "running":
            raise AppError(
                "Chỉ dừng được run đang chạy và đã nhận ID. Kiểm tra Apify Console nếu chưa rõ trạng thái.",
                409,
            )
        if job["status"] not in ("created", "starting", "running"):
            return job
        self.provider.require_enabled()
        kind = "refresh" if job["status"] == "running" else "start"
        lease = str(uuid4())
        claim = self.call(
            identity,
            "koc_scan_claim",
            {"p_scan": str(scan_id), "p_lease": lease, "p_kind": kind},
        )
        if not claim["acquired"]:
            return claim["job"]
        job = claim["job"]
        try:
            if kind == "start":
                run_id = (
                    self.provider.discover(job["input"])
                    if job.get("kind") == "discovery"
                    else self.provider.start(job["input"])
                )
                update = {"status": "running", "run_id": run_id}
            elif stop:
                self.provider.stop(job["run_id"])
                update = {
                    "status": "running",
                    "message": "Đã gửi yêu cầu dừng; chờ Apify xác nhận. Chi phí đã phát sinh không được hoàn tác.",
                }
            else:
                run = self.provider.run(job["run_id"])
                status = run.get("status")
                if status in ("READY", "RUNNING", "TIMING-OUT", "ABORTING"):
                    update = {"status": "running"}
                elif status != "SUCCEEDED":
                    update = {
                        "status": "failed",
                        "message": "Run không hoàn tất thành công. Kiểm tra Apify Console; chưa nhập dữ liệu một phần.",
                    }
                else:
                    if job.get("kind") == "discovery":
                        limit = (
                            len(job["input"]["queries"])
                            * job["input"]["limit_per_query"]
                        )
                        rows, observed = self.provider.posts(run, limit)
                        return self.call(
                            identity,
                            "koc_discovery_finish",
                            {
                                "p_scan": str(scan_id),
                                "p_lease": lease,
                                "p_data": normalize_candidates(
                                    rows, job["input"]["queries"], observed, limit
                                ),
                            },
                        )
                    rows, observed = self.provider.posts(run, job["input"]["max_posts"])
                    options = ImportOptions(
                        observed_at=observed,
                        category=job["input"]["category"],
                        request_id=scan_id,
                        source_url="https://console.apify.com/actors/runs/"
                        + job["run_id"],
                    )
                    result = normalize_apify(
                        json.dumps(rows).encode(),
                        "tiktok-" + job["id"] + ".json",
                        options,
                    )
                    if not result["can_prepare"]:
                        raise AppError(
                            "Nguồn chưa hợp lệ: "
                            + "; ".join(
                                f"Dòng {e['row']}: {e['message']}"
                                for e in result["errors"][:3]
                            ),
                            422,
                        )
                    payload = result["payload"]
                    if (
                        len(payload["profiles"]) != 1
                        or payload["profiles"][0]["handle"].lower()
                        != job["input"]["username"]
                        or (
                            job.get("expected_platform_user_id") is not None
                            and payload["profiles"][0]["platform_user_id"]
                            != job["expected_platform_user_id"]
                        )
                    ):
                        raise AppError(
                            "Kết quả không khớp tài khoản đã chọn; chưa lưu hồ sơ.", 422
                        )
                    batch = self.call(
                        identity,
                        "koc_import_prepare",
                        {"p_request": str(scan_id), "p_data": payload},
                    )
                    update = {
                        "status": "preview",
                        "batch_id": batch["id"],
                        "report": collection_report(payload, job["input"]["max_posts"]),
                    }
        except AppError as error:
            # GET failures can be retried against the same run without buying another run.
            update = {
                "status": (
                    "failed"
                    if isinstance(error, ApifyHTTPError) and error.request_rejected
                    else "uncertain"
                )
                if kind == "start"
                else "running"
                if error.status_code >= 500
                else "failed",
                "message": error.message[:2000],
            }
        return self.call(
            identity,
            "koc_scan_update",
            {"p_scan": str(scan_id), "p_lease": lease, "p_data": update},
        )


class KocDiscoveryService(KocScanService):
    def list(self, identity):
        self.authorize(identity)
        return {
            "enabled": self.provider.enabled,
            "max_charge_usd": float(self.provider.settings.apify_max_charge_usd),
            "items": self.call(identity, "koc_discovery_list", {}),
        }

    def create(self, identity, data):
        self.authorize(identity)
        self.provider.require_enabled()
        if data.max_charge_usd > self.provider.settings.apify_max_charge_usd:
            raise AppError("Giới hạn chi phí vượt mức cho phép của backend.", 422)
        job = self.call(
            identity,
            "koc_discovery_create",
            {"p_request": str(data.request_id), "p_data": data.payload()},
        )
        return self.advance(identity, UUID(job["id"]))

    def detail(self, identity, scan_id):
        return self.call(identity, "koc_discovery_list", {"p_scan": str(scan_id)})

    def command(self, identity, scan_id, data, action):
        self.authorize(identity)
        if action == "launch":
            self.provider.require_enabled()
            if data.total_max_charge_usd > self.provider.settings.apify_max_charge_usd:
                raise AppError(
                    "Tổng giới hạn chi phí vượt mức cho phép của backend.", 422
                )
        payload = data.model_dump(
            mode="json", exclude={"request_id", "expected_updated_at"}
        )
        if action == "launch":
            payload["total_max_charge_usd"] = float(data.total_max_charge_usd)
        result = self.call(
            identity,
            "koc_candidate_command",
            {
                "p_scan": str(scan_id),
                "p_request": str(data.request_id),
                "p_version": data.expected_updated_at.isoformat(),
                "p_action": action,
                "p_data": payload,
            },
        )
        if action == "launch":
            jobs = []
            for job_id in result["scan_ids"]:
                try:
                    jobs.append(self.advance(identity, UUID(job_id)))
                except AppError:
                    # The durable child can be resumed without creating another paid job.
                    jobs.append(
                        self.call(identity, "koc_scan_list", {"p_scan": job_id})
                    )
            result = {**result, "jobs": jobs}
        return result
