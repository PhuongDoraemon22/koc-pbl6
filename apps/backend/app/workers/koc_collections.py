"""Durable, service-role collection worker. No browser JWT or training pipeline."""

import argparse
import logging
import signal
import threading
import time
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from ..core.config import Settings
from ..core.errors import AppError
from ..modules.studio.koc_collections import (
    comment_evidence,
    history_evidence,
    readiness,
)
from ..services.apify import ApifyHTTPError, ApifyProvider
from ..services.supabase import SupabaseGateway

logger = logging.getLogger(__name__)
ACTIVE = {"READY", "RUNNING", "TIMING-OUT", "ABORTING"}


def worker_error_message(error):
    # Never return exception text: database/provider errors may contain credentials.
    code = getattr(error, "code", None)
    if code in ("PGRST202", "PGRST205", "42883", "42P01"):
        return "Bộ xử lý chưa tìm thấy RPC/bảng thu thập sâu. Kiểm tra migration 018 trên Supabase."
    if code == "42501":
        return "Bộ xử lý thiếu quyền gọi RPC thu thập sâu. Kiểm tra secret key backend và quyền service_role của migration 018."
    return "Bộ xử lý bị gián đoạn. Kiểm tra kết nối Supabase, cấu hình backend và migration 018; hệ thống sẽ kiểm tra lại."


class CollectionWorker:
    def __init__(self, gateway, provider):
        self.gateway, self.provider = gateway, provider

    def rpc(self, name, params):
        with self.gateway.client(admin=True) as client:
            return client.rpc(name, params).execute().data

    def tick(self):
        lease = str(uuid4())
        job = self.rpc("koc_collection_claim", {"p_lease": lease})
        if job is None:
            return False

        def save(action, data):
            self.rpc(
                "koc_collection_step",
                {
                    "p_job": job["id"],
                    "p_lease": lease,
                    "p_action": action,
                    "p_data": data,
                },
            )

        stage = job["stage"]
        data = job["input"]
        dispatch = stage in ("history_starting", "comments_starting")
        try:
            self.provider.require_enabled()
            if job["cancel_requested"]:
                run_id = job.get("comments_run_id") or job.get("history_run_id")
                if run_id and self.provider.run(run_id).get("status") in ACTIVE:
                    self.provider.stop(run_id)
                    save("poll", {})
                else:
                    save("cancelled", {})
            elif dispatch:
                if (
                    Decimal(str(data["history_max_charge_usd"]))
                    + Decimal(str(data["comments_max_charge_usd"]))
                    > self.provider.settings.apify_max_charge_usd
                ):
                    raise AppError(
                        "Tổng giới hạn vượt cấu hình backend hiện tại; chưa khởi chạy lượt mới.",
                        422,
                    )
                run_id = (
                    self.provider.collect_history(data)
                    if stage == "history_starting"
                    else self.provider.collect_comments(
                        job["evidence"]["comment_urls"], data
                    )
                )
                save("started", {"run_id": run_id})
            elif stage == "prepare":
                save("preview", readiness(job["evidence"], data))
            else:
                run_id = (
                    job["history_run_id"]
                    if stage == "history_poll"
                    else job["comments_run_id"]
                )
                run = self.provider.run(run_id)
                status = run.get("status")
                if status in ACTIVE:
                    save("poll", {})
                elif status != "SUCCEEDED":
                    message = "Lượt thu thập không thành công; không nhập kết quả một phần hoặc tự chạy lại."
                    save(
                        "partial" if stage == "comments_poll" else "error",
                        {
                            "status": "failed",
                            "message": message,
                        },
                    )
                elif stage == "history_poll":
                    rows, observed = self.provider.posts(run, data["max_history_posts"])
                    job["input"] = {
                        **data,
                        "expected_platform_user_id": job.get("pinned_platform_user_id"),
                    }
                    save("history", history_evidence(rows, observed, job))
                else:
                    rows, observed = self.provider.posts(
                        run,
                        len(job["evidence"]["comment_urls"])
                        * data["comments_per_post"],
                        fields="cid,text,videoWebUrl,createTimeISO,createTime,diggCount,error,is_demo",
                    )
                    save(
                        "comments",
                        comment_evidence(rows, observed, job["evidence"], data),
                    )
        except AppError as error:
            rejected = isinstance(error, ApifyHTTPError) and error.request_rejected
            if stage in ("comments_starting", "comments_poll") and (
                rejected or error.status_code == 422
            ):
                save("partial", {"message": error.message[:2000]})
            else:
                save(
                    "error",
                    {
                        "status": (
                            "failed"
                            if rejected or error.status_code == 422
                            else "uncertain"
                        )
                        if dispatch
                        else "running"
                        if error.status_code >= 500
                        else "failed",
                        "message": error.message[:2000],
                    },
                )
        # Unexpected failures leave a lease. A starting lease expires to uncertain, never another POST.
        return True


class CollectionWorkerRunner:
    """One background loop per API process; database leases coordinate all workers."""

    def __init__(self, worker, interval=5):
        self.worker = worker
        self.interval = interval
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._status = "starting"
        self._message = "Bộ xử lý đang khởi động."
        self._last_tick_at = None
        self._last_tick_clock = time.monotonic()

    def snapshot(self):
        with self._lock:
            status, message = self._status, self._message
            if (
                status in ("starting", "running")
                and time.monotonic() - self._last_tick_clock > 90
            ):
                status = "stalled"
                message = "Bộ xử lý chưa phản hồi hơn 90 giây. Kiểm tra kết nối backend trước khi tạo tác vụ mới."
            return {
                "status": status,
                "message": message,
                "last_tick_at": self._last_tick_at,
            }

    def process_once(self):
        try:
            self.worker.tick()
        except Exception as error:  # noqa: BLE001 - retain leases and avoid exposing source data/secrets
            status, message = "error", worker_error_message(error)
            logger.error(message)
        else:
            status, message = "running", "Bộ xử lý đang hoạt động."
        with self._lock:
            self._status, self._message = status, message
            self._last_tick_at = datetime.now(UTC).isoformat()
            self._last_tick_clock = time.monotonic()
        return status == "running"

    def run(self):
        logger.info("KOC collection worker started.")
        try:
            while not self._stop.is_set():
                self.process_once()
                self._stop.wait(self.interval)
        finally:
            with self._lock:
                self._status, self._message = "stopped", "Bộ xử lý đã dừng."

    def start(self):
        self._thread = threading.Thread(
            target=self.run, name="koc-collection-worker", daemon=True
        )
        self._thread.start()

    def request_stop(self):
        self._stop.set()

    def stop(self):
        self.request_stop()
        if self._thread is not None:
            # In-flight requests keep their leases and can resume safely after restart.
            self._thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(
        description="KOC collection worker (explicit paid-job consent required)."
    )
    parser.add_argument(
        "--once", action="store_true", help="Process at most one queue step."
    )
    args = parser.parse_args()
    settings = Settings.load()
    if not settings.configured:
        parser.error("Configure Supabase in the root .env before starting the worker.")
    provider = ApifyProvider(settings)
    provider.require_enabled()
    runner = CollectionWorkerRunner(
        CollectionWorker(SupabaseGateway(settings), provider)
    )
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: runner.request_stop())
    if args.once:
        if not runner.process_once():
            raise SystemExit(1)
    else:
        runner.run()


if __name__ == "__main__":
    main()
