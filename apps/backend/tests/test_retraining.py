import subprocess
from contextlib import contextmanager
from datetime import UTC,datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError
from apps.backend.app.core.config import ROOT
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.retraining import RetrainingService,RetrainingCreate,RetrainingCommand,RetrainingQuery
from apps.backend.tests.test_auth import client as client,headers,login
from apps.backend.tests.test_campaign_workflows import identity


class Gateway:
    def __init__(self):self.calls=[];self.scopes=[]
    @contextmanager
    def client(self,**kwargs):self.scopes.append(kwargs);yield self
    def rpc(self,name,params):self.calls.append((name,params));return SimpleNamespace(execute=lambda:SimpleNamespace(data={'items':[],'id':str(uuid4())}))


def create(**changes):return RetrainingCreate(request_id=uuid4(),task='content_category',reason='Nguồn mới cần được rà và huấn luyện lại.',**changes)


def test_request_uses_caller_scope_and_keeps_workflow_out_of_ai_inference():
    gateway=Gateway();service=RetrainingService(gateway,None);actor=identity()
    service.create(actor,create());service.catalog(actor,RetrainingQuery())
    assert gateway.scopes==[{'access_token':'caller-jwt'}]*2
    assert gateway.calls[0][0]=='ai_retraining_create'
    assert not {'company_id','source','threshold_verified','status'} & set(gateway.calls[0][1]['p_data'])


@pytest.mark.parametrize('role',['system_admin','business_admin'])
def test_only_marketing_roles_can_submit_manual_requests(role):
    gateway=Gateway()
    with pytest.raises(AppError) as error:RetrainingService(gateway,None).create(identity(role),create())
    assert error.value.status_code==403 and not gateway.calls


@pytest.mark.parametrize('extra',[{'company_id':str(uuid4())},{'source':'automatic'},{'status':'completed'},{'threshold_verified':True}])
def test_client_cannot_choose_tenant_or_claim_an_automatic_threshold(extra):
    with pytest.raises(ValidationError):RetrainingCreate.model_validate({'request_id':str(uuid4()),'task':'sentiment','reason':'Lý do kiểm thử hợp lệ',**extra})


def test_completion_requires_a_new_ready_artifact_before_any_write():
    gateway=Gateway();model=str(uuid4())
    ai=SimpleNamespace(models=lambda *a,**k:[{'id':model,'local_ready':False,'sources_ready':True}])
    service=RetrainingService(gateway,ai)
    command=RetrainingCommand(request_id=uuid4(),expected_updated_at=datetime.now(UTC),status='completed',new_model_id=model,note='Đã xem đánh giá nguồn và model.')
    with pytest.raises(AppError) as error:service.command(identity('system_admin'),uuid4(),command)
    assert error.value.status_code==409 and not gateway.calls
    ai.models=lambda *a,**k:[{'id':model,'local_ready':True,'sources_ready':True}]
    service.command(identity('system_admin'),uuid4(),command)
    assert gateway.calls[0][0]=='ai_retraining_command'


def test_http_retraining_requires_auth_csrf_and_reviewer_role(client):
    endpoint='/api/v1/ai/retraining'
    assert client.get(endpoint).status_code==401
    login(client)
    assert client.post(endpoint,json=create().model_dump(mode='json')).status_code==403
    client.app.state.auth.profile.update(company_id=str(uuid4()))
    gateway=Gateway();client.app.state.retraining=RetrainingService(gateway,None)
    assert client.post(endpoint,headers=headers(client),json=create().model_dump(mode='json')).status_code==200
    assert client.get(endpoint).status_code==200
    body={'request_id':str(uuid4()),'expected_updated_at':datetime.now(UTC).isoformat(),'status':'in_review'}
    assert client.post(endpoint+'/'+str(uuid4())+'/commands',headers=headers(client),json=body).status_code==403


@pytest.mark.skipif(not (ROOT/'.local/frontend-tools/node_modules/@electric-sql/pglite').exists(),reason='PGlite unavailable')
def test_retraining_transactions_in_disposable_postgres():
    result=subprocess.run(['node','--max-old-space-size=512','apps/backend/tests/retraining_postgres.mjs'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
    assert result.returncode==0,(result.stdout+result.stderr)[-5000:]
