"""Readiness audit, immutable dataset versions and reviewed JSONL export."""

import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from ..core.security import require_csrf
from ..modules.studio.ai_datasets import DatasetCommand, DatasetCreate, DatasetQuery, ReviewedDatasetCreate
from .routes import current_identity

router = APIRouter(prefix="/api/v1/operations/ai-datasets")
Identity = Annotated[dict, Depends(current_identity)]


@router.get("/audit")
def audit(
    request: Request, identity: Identity, query: Annotated[DatasetQuery, Depends()]
):
    return request.app.state.ai_datasets.audit(identity, query)


@router.get("")
def catalog(request: Request, identity: Identity):
    return request.app.state.ai_datasets.call(identity, "ai_dataset_list")


@router.post("", dependencies=[Depends(require_csrf)])
def create(request: Request, identity: Identity, data: DatasetCreate):
    request.app.state.limiter.check(
        request, f"ai-dataset:{identity['profile']['id']}", 10
    )
    return request.app.state.ai_datasets.create(identity, data)


@router.post('/reviewed', dependencies=[Depends(require_csrf)])
def create_reviewed(request: Request, identity: Identity, data: ReviewedDatasetCreate):
    request.app.state.limiter.check(request, f"ai-dataset:{identity['profile']['id']}", 10)
    return request.app.state.ai_datasets.create_reviewed(identity, data)


@router.get("/{dataset_id}")
def detail(
    dataset_id: UUID,
    request: Request,
    identity: Identity,
    page: int = Query(default=1, ge=1, le=100000),
):
    return request.app.state.ai_datasets.detail(identity, dataset_id, page)


@router.post("/{dataset_id}/commands", dependencies=[Depends(require_csrf)])
def command(
    dataset_id: UUID, request: Request, identity: Identity, data: DatasetCommand
):
    request.app.state.limiter.check(
        request, f"ai-dataset-command:{identity['profile']['id']}", 30
    )
    return request.app.state.ai_datasets.command(identity, dataset_id, data)


@router.get("/{dataset_id}/export")
def export(dataset_id: UUID, request: Request, identity: Identity):
    request.app.state.limiter.check(
        request, f"ai-dataset-export:{identity['profile']['id']}", 10
    )
    data = request.app.state.ai_datasets.call(
        identity, "ai_dataset_export", {"p_dataset": str(dataset_id)}
    )
    manifest = {key: value for key, value in data.items() if key != "items"}
    manifest["dataset_id"] = str(dataset_id)
    lines = [{"record_type": "manifest", **manifest}]
    lines.extend({"record_type": "sample", **row} for row in data["items"])
    content = (
        "\n".join(json.dumps(row, ensure_ascii=False, allow_nan=False) for row in lines)
        + "\n"
    )
    return Response(
        content,
        media_type="application/x-ndjson",
        headers={
            "Content-Disposition": f'attachment; filename="dataset-{dataset_id}-{data["version"]}.jsonl"',
        },
    )
