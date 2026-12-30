"""Admin-reviewed imports and bounded, free public video metadata collection."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from ..core.errors import AppError
from ..core.security import require_csrf
from ..modules.studio.koc_imports import (
    MAX_IMPORT_BYTES,
    ImportDecision,
    ImportOptions,
    ImportQuery,
    KocImportService,
    PublicVideoImport,
)
from .routes import current_identity

router = APIRouter(prefix="/api/v1/operations/koc-imports")


@router.post('/public-video/preview',dependencies=[Depends(require_csrf)])
async def public_video_preview(data:PublicVideoImport,request:Request,identity:Annotated[dict,Depends(current_identity)]):
    KocImportService.authorize(identity)
    request.app.state.limiter.check(request,f"public-video-import:{identity['profile']['id']}",10)
    return await run_in_threadpool(request.app.state.koc_imports.prepare_public,identity,data)


@router.get("")
def catalog(
    request: Request,
    query: Annotated[ImportQuery, Depends()],
    identity: Annotated[dict, Depends(current_identity)],
):
    return request.app.state.koc_imports.list(identity, query)


@router.post("/preview", dependencies=[Depends(require_csrf)])
async def preview(
    request: Request, identity: Annotated[dict, Depends(current_identity)]
):
    KocImportService.authorize(identity)
    request.app.state.limiter.check(
        request, f"koc-import:{identity['profile']['id']}", 10
    )
    async with request.form(max_files=1, max_fields=5) as form:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise AppError("Hãy chọn tệp JSON xuất từ TikTok Scraper.", 422)
        try:
            options = ImportOptions.model_validate(
                {
                    key: value
                    for key, value in form.items()
                    if not isinstance(value, UploadFile)
                }
            )
        except ValidationError:
            raise AppError(
                "Kiểm tra ngành hàng, thời điểm thu thập có múi giờ và link nguồn đúng nhà cung cấp, không kèm token.",
                422,
            ) from None
        content = await upload.read(MAX_IMPORT_BYTES + 1)
        return await run_in_threadpool(
            request.app.state.koc_imports.prepare,
            identity,
            content,
            upload.filename,
            options,
        )


@router.get("/{batch_id}")
def detail(
    batch_id: UUID,
    request: Request,
    identity: Annotated[dict, Depends(current_identity)],
):
    return request.app.state.koc_imports.detail(identity, batch_id)


@router.post("/{batch_id}/commands", dependencies=[Depends(require_csrf)])
def decide(
    batch_id: UUID,
    data: ImportDecision,
    request: Request,
    identity: Annotated[dict, Depends(current_identity)],
):
    request.app.state.limiter.check(
        request, f"koc-import-decision:{identity['profile']['id']}", 20
    )
    return request.app.state.koc_imports.decide(identity, batch_id, data)
