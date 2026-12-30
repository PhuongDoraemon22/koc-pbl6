import json
import io
import sys
import types
import zipfile
from pathlib import Path

import httpx
import numpy as np
import pytest

from packages.ai_core.colab import ROOT, SUITE_FILES, SUITE_NOTEBOOK, build_suite_bundle
from packages.ai_core.remote import ApprovedDatasetClient
from packages.ai_core.smoke import synthetic_dataset


@pytest.mark.parametrize('single_upload',[False,True])
def test_vietnam_notebook_runs_upload_train_verify_and_portable_export(tmp_path, monkeypatch,single_upload):
    from packages.ai_core import remote as remote_module, runtime, suite
    bundle = build_suite_bundle(tmp_path / 'upload')
    with zipfile.ZipFile(bundle['source_bundle']) as source:
        assert set(source.namelist()) == set(SUITE_FILES)
        assert not any(name.endswith(('.env','.jsonl','.joblib')) for name in source.namelist())
    dataset = synthetic_dataset()
    dataset_id = 'f22582d2-27ed-41c4-8ebd-a33a5036478f'
    exported = {**dataset.manifest, 'dataset_id':dataset_id, 'items':[row.export_record() for row in dataset.samples]}
    manifest = {k:v for k,v in exported.items() if k!='items'}
    content = ('\n'.join(json.dumps(r,ensure_ascii=False) for r in [manifest,*[{'record_type':'sample',**r} for r in exported['items']]])+'\n').encode()
    sentiment_rows=[]
    for split in ['train','validation','test']:
        for i in range(12):
            label=['negative','neutral','positive'][i%3]
            sentiment_rows.append({'id':f'{split}-{i}','text':f'Đánh giá tiếng Việt {split} {i} {label}','label':label,'split':split})
    sentiment={'task':'sentiment','data_kind':'public_research_dataset','source_url':'https://example.invalid/fixture','license_note':'synthetic notebook test only','rows':sentiment_rows}
    uploads={'koc-ai-source.zip':Path(bundle['source_bundle']).read_bytes(),'dataset.jsonl':content,'sentiment-vsfc.json':json.dumps(sentiment).encode()}
    if single_upload:
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as zipped:
            for name,value in uploads.items(): zipped.writestr(name,value)
        uploads={'koc-ai-training-inputs.zip':archive.getvalue()}
    downloads, requests = [], []
    google, colab = types.ModuleType('google'), types.ModuleType('google.colab')
    colab.files = types.SimpleNamespace(upload=lambda:uploads.copy(),download=downloads.append)
    secrets={'SUPABASE_URL':'https://project.supabase.co','SUPABASE_PUBLISHABLE_KEY':'test-publishable','AI_TRAINING_ACCESS_TOKEN':'private-test-colab-token'}
    colab.userdata = types.SimpleNamespace(get=secrets.__getitem__,SecretNotFoundError=KeyError,NotebookAccessError=PermissionError)
    google.colab=colab
    monkeypatch.setitem(sys.modules,'google',google)
    monkeypatch.setitem(sys.modules,'google.colab',colab)
    ipython, display = types.ModuleType('IPython'), types.ModuleType('IPython.display')
    display.Markdown, display.display = lambda value:value, lambda value:None
    ipython.display = display
    monkeypatch.setitem(sys.modules,'IPython',ipython)
    monkeypatch.setitem(sys.modules,'IPython.display',display)
    def handler(request):
        requests.append(request)
        assert request.url.path=='/rest/v1/rpc/ai_dataset_export'
        return httpx.Response(200,json=exported)
    transport=httpx.MockTransport(handler)
    monkeypatch.setattr(remote_module,'ApprovedDatasetClient',lambda url,key:ApprovedDatasetClient(url,key,transport=transport))
    monkeypatch.setattr('tempfile.mkdtemp',lambda **kwargs:str(tmp_path/'runtime'))
    monkeypatch.setattr(suite,'prepare_encoder',lambda directory:None)
    class Encoder:
        model_name='intfloat/multilingual-e5-small'
        def __init__(self,*args,**kwargs): pass
        def status(self): return {'fingerprint':None}
        def embeddings(self,texts):
            result=np.zeros((len(texts),384))
            for i,text in enumerate(texts):
                for char in text: result[i,ord(char)%384]+=1
            return result
    monkeypatch.setattr(runtime,'SemanticEncoder',Encoder)
    notebook=json.loads((ROOT/SUITE_NOTEBOOK).read_text(encoding='utf-8'))
    scope={}
    for cell in notebook['cells']:
        if cell['cell_type']=='code':
            assert cell['execution_count'] is None and cell['outputs']==[]
            code=compile(''.join(cell['source']),f'colab-suite:{cell["id"]}','exec')
            if cell['id']!='install': exec(code,scope)
    assert len(requests)==3 and len(downloads)==2
    with zipfile.ZipFile(downloads[0]) as result:
        assert set(result.namelist())=={'manifest.json','content_category.json','sentiment.json'}
        assert not any(b'private-test-colab-token' in result.read(name) for name in result.namelist())
        assert json.loads(result.read('content_category.json'))['metadata']['training_environment']=='google_colab'
