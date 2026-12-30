"""Two-step, Admin-owned candidate discovery and explicit paid handoff."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from ..core.security import require_csrf
from ..modules.studio.koc_discovery import (
    CandidateLaunch,
    CandidateReview,
    DiscoveryRequest,
)
from .routes import current_identity

router = APIRouter(prefix="/api/v1/operations/koc-discovery")
Identity = Annotated[dict, Depends(current_identity)]


@router.get("")
def lists(request: Request, identity: Identity):
    return request.app.state.koc_discovery.list(identity)


@router.post("", dependencies=[Depends(require_csrf)])
def create(data: DiscoveryRequest, request: Request, identity: Identity):
    request.app.state.limiter.check(
        request, f"koc-discovery:{identity['profile']['id']}", 5
    )
    return request.app.state.koc_discovery.create(identity, data)


@router.get("/{scan_id}")
def detail(scan_id: UUID, request: Request, identity: Identity):
    return request.app.state.koc_discovery.detail(identity, scan_id)


@router.post("/{scan_id}/review", dependencies=[Depends(require_csrf)])
def review(scan_id: UUID, data: CandidateReview, request: Request, identity: Identity):
    request.app.state.limiter.check(
        request, f"koc-candidate-review:{identity['profile']['id']}", 60
    )
    return request.app.state.koc_discovery.command(identity, scan_id, data, "review")


@router.post("/{scan_id}/launch", dependencies=[Depends(require_csrf)])
def launch(scan_id: UUID, data: CandidateLaunch, request: Request, identity: Identity):
    request.app.state.limiter.check(
        request, f"koc-candidate-launch:{identity['profile']['id']}", 5
    )
    return request.app.state.koc_discovery.command(identity, scan_id, data, "launch")
