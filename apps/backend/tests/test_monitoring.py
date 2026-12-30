import subprocess
from contextlib import contextmanager
from datetime import date,timedelta
from types import SimpleNamespace
from uuid import uuid4
import pytest
from pydantic import ValidationError
from apps.backend.app.core.config import ROOT
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.monitoring import MonitoringService,MonitoringPolicy,MonitoringRunner
from apps.backend.tests.test_auth import client as client,login,headers
from apps.backend.tests.test_campaign_workflows import identity


class Gateway:
    def __init__(self):self.scopes=[];self.calls=[]
    @contextmanager
    def client(self,**kwargs):self.scopes.append(kwargs);yield self
    def rpc(self,name,params):
        self.calls.append((name,params))
        return SimpleNamespace(execute=lambda:SimpleNamespace(data={'items':[],'recorded':1}))


def policy(**kwargs):
    return MonitoringPolicy(request_id=uuid4(),company_id=uuid4(),**kwargs)


def test_monitoring_reads_use_caller_jwt_and_writes_are_admin_only():
    gateway=Gateway();service=MonitoringService(gateway)
    service.catalog(identity());assert gateway.scopes==[{'access_token':'caller-jwt'}]
    for action in (lambda:service.policy(identity(),policy()),lambda:service.tick(identity())):
        with pytest.raises(AppError) as e:action()
        assert e.value.status_code==403
    assert len(gateway.calls)==1
    service.tick(identity('system_admin'));assert gateway.scopes[-1]=={'admin':True}


@pytest.mark.parametrize('values',[{'mape_threshold':True},{'mape_threshold':float('nan')},{'coverage_threshold':1.1},{'min_weekly_samples':0},{'min_weekly_samples':2.5},{'source':'automatic'}])
def test_monitoring_policy_rejects_forged_or_invalid_thresholds(values):
    with pytest.raises(ValidationError):policy(**values)


def test_capture_requires_real_future_campaign_and_uses_private_rpc():
    gateway=Gateway();service=MonitoringService(gateway)
    future=date.today()+timedelta(days=2);campaign={'start_date':str(future),'end_date':str(future+timedelta(days=6))}
    rows=[{'prediction':10}]
    assert service.capture(identity(),uuid4(),{**campaign,'metadata':{'is_demo':True}},rows)['recorded']==0
    assert service.capture(identity(),uuid4(),campaign,[])['recorded']==0
    assert service.capture(identity(),uuid4(),{**campaign,'end_date':str(future+timedelta(days=10))},rows)['recorded']==0
    assert not gateway.calls
    result=service.capture(identity(),uuid4(),campaign,rows)
    assert result['state']=='frozen_model_forecast' and result['recorded']==1
    assert gateway.scopes==[{'admin':True}] and gateway.calls[0][0]=='ai_monitoring_record'


def test_worker_failure_does_not_stop_later_reconciliation():
    calls=[]
    def tick():
        calls.append(1)
        if len(calls)==1:raise AppError('Migration unavailable',503)
        return {'new_requests':0}
    runner=MonitoringRunner(SimpleNamespace(tick=tick));runner.run_once();assert runner.last_error=='AppError'
    assert runner.last_attempt_at and runner.last_success_at is None
    runner.run_once();assert runner.last_result=={'new_requests':0} and runner.last_error is None
    assert runner.last_success_at and runner.status()['state']=='stopped'


def test_monitoring_http_auth_csrf_and_policy_admin_scope(client):
    endpoint='/api/v1/ai/monitoring';assert client.get(endpoint).status_code==401
    login(client);client.app.state.auth.profile.update(company_id=str(uuid4()))
    client.app.state.monitoring=MonitoringService(Gateway())
    assert client.get(endpoint).status_code==200
    assert client.post(endpoint+'/reconcile').status_code==403
    assert client.post(endpoint+'/reconcile',headers=headers(client)).status_code==403
    client.app.state.auth.profile['role']='system_admin'
    assert client.post(endpoint+'/reconcile',headers=headers(client)).status_code==200
    assert client.post(endpoint+'/policy',headers=headers(client),json=policy().model_dump(mode='json')).status_code==200


@pytest.mark.skipif(not (ROOT/'.local/frontend-tools/node_modules/@electric-sql/pglite').exists(),reason='PGlite unavailable')
def test_monitoring_sql_in_disposable_ram_only():
    result=subprocess.run(['node','--max-old-space-size=512','apps/backend/tests/monitoring_postgres.mjs'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
    assert result.returncode==0,(result.stdout+result.stderr)[-5000:]
