"""Admin-controlled paid scans; all mutations require CSRF."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from ..core.security import require_csrf
from ..modules.studio.koc_scans import ScanRequest
from .routes import current_identity

router = APIRouter(prefix="/api/v1/operations/koc-scans")
Identity = Annotated[dict, Depends(current_identity)]


@router.get("")
def scans(request: Request, identity: Identity):
    return request.app.state.koc_scans.list(identity)


@router.post("", dependencies=[Depends(require_csrf)])
def start(request: Request, data: ScanRequest, identity: Identity):
    request.app.state.limiter.check(request, f"koc-scan:{identity['profile']['id']}", 5)
    return request.app.state.koc_scans.create(identity, data)


@router.post("/{scan_id}/refresh", dependencies=[Depends(require_csrf)])
def refresh(scan_id: UUID, request: Request, identity: Identity):
    request.app.state.limiter.check(
        request, f"koc-scan-poll:{identity['profile']['id']}", 40
    )
    return request.app.state.koc_scans.advance(identity, scan_id)


@router.get("/{scan_id}")
def detail(scan_id: UUID, request: Request, identity: Identity):
    return request.app.state.koc_scans.get(identity, scan_id)


@router.post("/{scan_id}/stop", dependencies=[Depends(require_csrf)])
def stop(scan_id: UUID, request: Request, identity: Identity):
    request.app.state.limiter.check(
        request, f"koc-scan-stop:{identity['profile']['id']}", 10
    )
    return request.app.state.koc_scans.advance(identity, scan_id, stop=True)
