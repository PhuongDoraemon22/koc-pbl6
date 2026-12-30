"""Scoped monitoring reads and explicit Admin policy/reconciliation commands."""
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter,Depends,Request
from ..core.security import require_csrf
from ..modules.studio.monitoring import MonitoringPolicy
from .routes import current_identity

router=APIRouter(prefix='/api/v1/ai/monitoring')
Identity=Annotated[dict,Depends(current_identity)]


@router.get('')
def catalog(request:Request,identity:Identity,company_id:UUID|None=None):
    data=request.app.state.monitoring.catalog(identity,company_id)
    runner=request.app.state.ai_monitoring_runner
    data['worker_status']=runner.status() if runner else {'running':False,'state':'stopped','last_attempt_at':None,'last_success_at':None,'interval_seconds':300}
    data['worker_enabled']=data['worker_status']['running']
    return data


@router.post('/reconcile',dependencies=[Depends(require_csrf)])
def reconcile(request:Request,identity:Identity):
    request.app.state.limiter.check(request,f"monitoring-tick:{identity['profile']['id']}",4)
    return request.app.state.monitoring.tick(identity)


@router.post('/policy',dependencies=[Depends(require_csrf)])
def policy(data:MonitoringPolicy,request:Request,identity:Identity):
    request.app.state.limiter.check(request,f"monitoring-policy:{identity['profile']['id']}",10)
    return request.app.state.monitoring.policy(identity,data)
