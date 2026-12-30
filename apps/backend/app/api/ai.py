"""Authenticated AI endpoints; all persisted actions use the caller's JWT."""

import io
import tempfile
import zipfile
import re
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from starlette.datastructures import UploadFile

from packages.ai_core.portable import MAX_ARTIFACT_BYTES

from ..core.errors import AppError
from ..core.security import require_csrf
from ..modules.studio.ai import (
    ActivationRequest, BriefFiltersRequest, CampaignContext, ContentCheckRequest, MemoryRequest,
    OptimizationRequest, RecommendationRequest, DiscoveryScope, DecisionContext, ContentGenerateRequest,
)
from .routes import current_identity

router = APIRouter(prefix="/api/v1/ai")
Identity = Annotated[dict, Depends(current_identity)]


def limit(request, identity, task, count=20):
    request.app.state.limiter.check(request, f"ai-{task}:{identity['profile']['id']}", count)


@router.get("/status")
def status(request: Request, identity: Identity):
    return request.app.state.ai.status(identity)


@router.get("/models")
def models(request: Request, identity: Identity):
    return request.app.state.ai.status(identity, admin=True)


@router.post("/models/import", dependencies=[Depends(require_csrf)])
async def import_models(request: Request, identity: Identity):
    request.app.state.ai.require_admin(identity)
    limit(request, identity, "import", 5)
    async with request.form(max_files=1, max_fields=0, max_part_size=MAX_ARTIFACT_BYTES) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile) or not str(file.filename).lower().endswith(".zip"):
            raise AppError("Hãy chọn gói model .zip được xuất từ notebook.", 422)
        content = await file.read(MAX_ARTIFACT_BYTES + 1)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(request.app.state.ai.import_models, identity, content)


@router.post('/models/import-gpu',dependencies=[Depends(require_csrf)])
async def import_gpu(request:Request,identity:Identity):
    service=request.app.state.ai;service.require_admin(identity);limit(request,identity,'import-gpu',3)
    from ..modules.studio.gpu_import import MAX_GPU_UPLOAD_BYTES,import_category_gpu
    from ..core.config import ROOT
    from starlette.concurrency import run_in_threadpool
    digest=request.headers.get('x-model-sha256','').lower()
    if not re.fullmatch('[a-f0-9]{64}',digest):raise AppError('Cần SHA-256 64 ký tự được Colab in ra khi xuất model.',422)
    if request.headers.get('content-type','').split(';')[0] not in ('application/zip','application/octet-stream'):
        raise AppError('Gửi trực tiếp tệp ZIP checkpoint GPU.',422)
    parent=(ROOT/'test-results/gpu-imports').resolve();parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as temporary:
        folder=Path(temporary).resolve()
        if not folder.is_relative_to(parent):raise AppError('Không tạo được thư mục kiểm tra model.',503)
        path=folder/'model.zip';size=0
        with path.open('wb') as target:
            async for part in request.stream():
                size+=len(part)
                if size>MAX_GPU_UPLOAD_BYTES:raise AppError('Checkpoint GPU tối đa 450 MB.',413)
                target.write(part)
        if not size:raise AppError('Tệp checkpoint GPU rỗng.',422)
        return await run_in_threadpool(import_category_gpu,service,identity,path,digest)


@router.post("/models/{model_id}/activate", dependencies=[Depends(require_csrf)])
def activate(model_id: UUID, data: ActivationRequest, request: Request, identity: Identity):
    limit(request, identity, "activate", 15)
    return request.app.state.ai.activate(identity, model_id, data)


@router.get("/colab")
def colab(request: Request, identity: Identity):
    request.app.state.ai.require_admin(identity)
    from packages.ai_core.colab import build_suite_bundle
    with tempfile.TemporaryDirectory() as directory:
        files = build_suite_bundle(directory)
        content = io.BytesIO()
        with zipfile.ZipFile(content, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in ("notebook", "source_bundle"):
                path = Path(files[name])
                archive.write(path, path.name)
        return Response(content.getvalue(), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="koc-ai-colab-vietnam.zip"'})


@router.post("/recommend", dependencies=[Depends(require_csrf)])
def recommend(data: RecommendationRequest, request: Request, identity: Identity):
    limit(request, identity, "recommend")
    return request.app.state.ai.recommend(identity, data)


@router.post("/brands/recommend", dependencies=[Depends(require_csrf)])
def recommend_for_brand(data: RecommendationRequest, request: Request, identity: Identity):
    limit(request, identity, "brand-recommend")
    return request.app.state.ai.recommend_for_brand(identity, data)


@router.post('/brief/filters',dependencies=[Depends(require_csrf)])
def brief_filters(data:BriefFiltersRequest,request:Request,identity:Identity):
    limit(request,identity,'brief-filters')
    return request.app.state.ai.brief_filters(identity,data)


@router.post("/kocs/{koc_id}/similar", dependencies=[Depends(require_csrf)])
def similar_creators(koc_id: UUID, data: DiscoveryScope, request: Request, identity: Identity):
    limit(request, identity, "similar")
    return request.app.state.ai.similar_creators(identity, koc_id, data)


@router.post("/kocs/{koc_id}/analyze", dependencies=[Depends(require_csrf)])
def analyze(koc_id: UUID, data: RecommendationRequest, request: Request, identity: Identity):
    limit(request, identity, "analyze")
    return request.app.state.ai.analyze(identity, koc_id, data)


@router.post("/optimize", dependencies=[Depends(require_csrf)])
def optimize(data: OptimizationRequest, request: Request, identity: Identity):
    limit(request, identity, "optimize", 10)
    return request.app.state.ai.optimize(identity, data)


@router.post("/content/check", dependencies=[Depends(require_csrf)])
def content_check(data: ContentCheckRequest, request: Request, identity: Identity):
    limit(request, identity, "content")
    return request.app.state.ai.check_content(identity, data)


@router.get('/content/writer')
def content_writer_status(request:Request,identity:Identity):
    service=request.app.state.ai;service.require_business(identity)
    if service.writer is None:return {'state':'unavailable','loaded':False,'ready':False}
    service.writer.warm()
    return service.writer.status()


@router.post('/content/generate',dependencies=[Depends(require_csrf)])
def generate_content(data:ContentGenerateRequest,request:Request,identity:Identity):
    limit(request,identity,'generate-content',6)
    return request.app.state.ai.generate_content(identity,data)


@router.post("/content/brief", dependencies=[Depends(require_csrf)])
def brief(data: CampaignContext, request: Request, identity: Identity):
    limit(request, identity, "brief")
    return request.app.state.ai.brief(identity, data.campaign_id)


@router.post("/memory", dependencies=[Depends(require_csrf)])
def memory(data: MemoryRequest, request: Request, identity: Identity):
    limit(request, identity, "memory")
    return request.app.state.ai.memory(identity, data.question)


@router.post("/forecast", dependencies=[Depends(require_csrf)])
def forecast(data: CampaignContext, request: Request, identity: Identity):
    limit(request, identity, "forecast", 10)
    return request.app.state.ai.forecast_campaign(identity, data.campaign_id)


@router.post('/reports/campaign',dependencies=[Depends(require_csrf)])
def campaign_report(data:CampaignContext,request:Request,identity:Identity):
    limit(request,identity,'campaign-report',10)
    return request.app.state.ai.campaign_report(identity,data.campaign_id)


@router.post('/datasets/{dataset_id}/colab-gpu',dependencies=[Depends(require_csrf)])
def colab_gpu(dataset_id:UUID,request:Request,identity:Identity):
    request.app.state.ai.require_admin(identity)
    limit(request,identity,'colab-gpu',5)
    from ..modules.studio.gpu_bundle import gpu_training_bundle
    content=gpu_training_bundle(request.app.state.ai,identity,dataset_id)
    return Response(content,media_type='application/zip',headers={
        'Content-Disposition':f'attachment; filename="koc-ai-gpu-{dataset_id}.zip"',
        'Cache-Control':'no-store'})


@router.post('/reports/decision',dependencies=[Depends(require_csrf)])
def decision_report(data:DecisionContext,request:Request,identity:Identity):
    limit(request,identity,'decision-report',10)
    return request.app.state.ai.decision_report(identity,data)
