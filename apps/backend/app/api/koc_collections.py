"""Admin-owned collection jobs; worker access is not exposed through HTTP."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from ..core.security import require_csrf
from ..modules.studio.koc_collections import CollectionDecision, CollectionRequest
from .routes import current_identity

router = APIRouter(prefix="/api/v1/operations/koc-collections")
Identity = Annotated[dict, Depends(current_identity)]


def with_worker(request, result):
    runner = request.app.state.koc_collection_runner
    settings = request.app.state.settings
    if runner is not None:
        worker = runner.snapshot()
    elif not settings.apify_collection_worker_enabled:
        worker = {
            "status": "external",
            "message": "Backend đang dùng worker riêng. Cần giữ worker riêng chạy để xử lý tác vụ.",
        }
    else:
        worker = {
            "status": "disabled",
            "message": "Bộ xử lý chưa khởi động. Kiểm tra cấu hình Supabase/Apify và khởi động lại backend.",
        }
    return {**result, "worker": worker}


@router.get("")
def catalog(request: Request, identity: Identity):
    return with_worker(request, request.app.state.koc_collections.list(identity))


@router.post("", dependencies=[Depends(require_csrf)])
def create(request: Request, data: CollectionRequest, identity: Identity):
    request.app.state.limiter.check(
        request, f"koc-collection:{identity['profile']['id']}", 5
    )
    return with_worker(
        request, request.app.state.koc_collections.create(identity, data)
    )


@router.get("/{job_id}")
def detail(job_id: UUID, request: Request, identity: Identity):
    return with_worker(
        request, request.app.state.koc_collections.detail(identity, job_id)
    )


@router.post("/{job_id}/commands", dependencies=[Depends(require_csrf)])
def decide(
    job_id: UUID, request: Request, data: CollectionDecision, identity: Identity
):
    request.app.state.limiter.check(
        request, f"koc-collection-decision:{identity['profile']['id']}", 20
    )
    return request.app.state.koc_collections.decide(identity, job_id, data)
