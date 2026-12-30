"""Scoped retraining requests and Admin review, with CSRF and rate limits."""
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter,Depends,Request
from ..core.security import require_csrf
from ..modules.studio.retraining import RetrainingQuery,RetrainingCreate,RetrainingCommand
from .routes import current_identity

router=APIRouter(prefix='/api/v1/ai/retraining')
Identity=Annotated[dict,Depends(current_identity)]


@router.get('')
def catalog(request:Request,identity:Identity,query:Annotated[RetrainingQuery,Depends()]):
    return request.app.state.retraining.catalog(identity,query)


@router.post('',dependencies=[Depends(require_csrf)])
def create(data:RetrainingCreate,request:Request,identity:Identity):
    request.app.state.limiter.check(request,f"retraining-create:{identity['profile']['id']}",10)
    return request.app.state.retraining.create(identity,data)


@router.post('/{record_id}/commands',dependencies=[Depends(require_csrf)])
def command(record_id:UUID,data:RetrainingCommand,request:Request,identity:Identity):
    request.app.state.limiter.check(request,f"retraining-command:{identity['profile']['id']}",20)
    return request.app.state.retraining.command(identity,record_id,data)
