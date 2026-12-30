import ast,base64,hashlib,io,json
from datetime import UTC,datetime,timedelta
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile,ZIP_DEFLATED

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.ai import AIAssistanceService
from apps.backend.app.modules.studio import gpu_bundle,gpu_import
from apps.backend.tests.test_auth import client as client,headers,login
from apps.backend.tests.test_campaign_workflows import identity
from packages.ai_core.attestation import SignedSnapshotVerifier,canonical
from packages.ai_core.datasets import parse_jsonl
from packages.ai_core.smoke import synthetic_dataset


def exported_fixture():
    data=synthetic_dataset()
    return {**data.manifest,'dataset_id':str(uuid4()),'items':[r.export_record() for r in data.samples]}


class Service:
    require_admin=staticmethod(AIAssistanceService.require_admin)
    def __init__(self):self.exported=exported_fixture();self.registered=False
    def rpc(self,actor,name,params):
        assert actor['access_token']=='caller-jwt' and name=='ai_dataset_export'
        return self.exported
    def import_models(self,*args):self.registered=True;return {'models':[]}


def sign_fixture(path,output,*,access_token):
    assert access_token=='caller-jwt';data=parse_jsonl(Path(path).read_bytes());key=Ed25519PrivateKey.generate();now=datetime.now(UTC)
    payload={'schema':'koc-ai-training-approval-v1','task':'content_category','dataset_id':data.manifest['dataset_id'],
             'snapshot_digest':data.manifest['snapshot_digest'],'content_sha256':data.content_sha256,'file_sha256':data.file_sha256,
             'issued_at':now.isoformat(),'expires_at':(now+timedelta(hours=1)).isoformat()}
    public=base64.b64encode(key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).decode()
    Path(output,'training-approval.json').write_text(json.dumps({'payload':payload,'signature':base64.b64encode(key.sign(canonical(payload))).decode()}))
    Path(output,'approval-public-key.json').write_text(json.dumps({'public_key':public}))


def test_gpu_package_binds_the_approved_split_and_never_exports_authentication(tmp_path,monkeypatch):
    service=Service();monkeypatch.setattr(gpu_bundle,'ROOT',tmp_path);monkeypatch.setattr(gpu_bundle,'attest',sign_fixture)
    result=gpu_bundle.gpu_training_bundle(service,identity('system_admin'),service.exported['dataset_id'])
    with ZipFile(io.BytesIO(result)) as outer:
        assert set(outer.namelist())=={'koc_ai_category_gpu_colab.ipynb','koc-ai-category-19-inputs.zip','HUONG_DAN_GPU.md'}
        notebook=json.loads(outer.read('koc_ai_category_gpu_colab.ipynb'))
        source=outer.read('koc-ai-category-19-inputs.zip')
        assert hashlib.sha256(source).hexdigest() in ''.join(notebook['cells'][1]['source'])
        assert notebook['metadata']['accelerator']=='GPU' and '2 ngành' in ''.join(notebook['cells'][0]['source'])
        with ZipFile(io.BytesIO(source)) as inner:
            assert not any(name.endswith(('.pem','.env')) for name in inner.namelist())
            assert not any(b'caller-jwt' in inner.read(name) for name in inner.namelist())
            data=parse_jsonl(inner.read('approved-category-19.jsonl'));receipt=json.loads(inner.read('training-approval.json'))
            tree=ast.parse(''.join(notebook['cells'][4]['source']))
            call=next(node for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='SignedSnapshotVerifier')
            assert SignedSnapshotVerifier(receipt,call.args[1].value).verify(data,data.manifest['dataset_id'])['status']=='attested_file_matches'
    assert not list((tmp_path/'test-results/gpu-downloads').iterdir())


def test_gpu_bundle_cannot_be_downloaded_by_a_business_role(tmp_path,monkeypatch):
    monkeypatch.setattr(gpu_bundle,'ROOT',tmp_path)
    with pytest.raises(AppError) as error:gpu_bundle.gpu_training_bundle(Service(),identity('marketing'),uuid4())
    assert error.value.status_code==403 and not list(tmp_path.iterdir())


def test_failed_serving_verification_never_registers_a_gpu_model(tmp_path,monkeypatch):
    service=Service();rows=[{'record_type':'manifest',**{k:v for k,v in service.exported.items() if k!='items'}},*[{'record_type':'sample',**r} for r in service.exported['items']]]
    dataset=parse_jsonl(('\n'.join(json.dumps(r) for r in rows)+'\n').encode())
    metadata={'task':'content_category','datasets':[{'kind':'approved_snapshot','id':dataset.manifest['dataset_id'],
              'snapshot_digest':dataset.manifest['snapshot_digest'],'content_sha256':dataset.content_sha256}]}
    path=tmp_path/'model.zip'
    with ZipFile(path,'w',ZIP_DEFLATED) as archive:archive.writestr('metadata.json',json.dumps(metadata))
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(gpu_import,'install',lambda *a,**k:{'registry_bundle':str(tmp_path/'registry.zip')})
    def refuse(*a,**k):raise ValueError('CPU differs from GPU')
    monkeypatch.setattr(gpu_import,'verify',refuse)
    with pytest.raises(AppError,match='CPU differs'):gpu_import.import_category_gpu(service,identity('system_admin'),path,digest)
    assert not service.registered


def test_gpu_http_guards_admin_csrf_checksum_and_stream_size(client,tmp_path,monkeypatch):
    path='/api/v1/ai/models/import-gpu';login(client)
    options={**headers(client),'content-type':'application/zip','x-model-sha256':'a'*64}
    assert client.post(path,headers=options,content=b'zip').status_code==403
    client.app.state.auth.profile.update(role='system_admin',company_id=None)
    assert client.post(path,content=b'zip').status_code==403
    assert client.post(path,headers={**headers(client),'content-type':'application/zip'},content=b'zip').status_code==422
    monkeypatch.setattr(gpu_import,'MAX_GPU_UPLOAD_BYTES',16)
    monkeypatch.setattr('apps.backend.app.core.config.ROOT',tmp_path)
    assert client.post(path,headers=options,content=b'x'*17).status_code==413
    assert not list((tmp_path/'test-results/gpu-imports').iterdir())
    too_big={**options,'content-length':str(451*1024*1024)}
    assert client.post(path,headers=too_big,content=b'x').status_code==413
