"""Package only public source code for the existing Colab category experiment."""
import argparse,hashlib,json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from apps.backend.scripts.build_gpu_colab import ROOT

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--folder',type=Path,default=ROOT/'test-results/colab-gpu-19')
 parser.add_argument('--notebook-name',default='koc_ai_category_19_baseline_colab.ipynb')
 parser.add_argument('--artifact-prefix',default='koc-ai-category-19')
 args=parser.parse_args()
 if Path(args.notebook_name).name!=args.notebook_name or not args.notebook_name.endswith('.ipynb'):
  raise ValueError('Expected a notebook filename without directories.')
 if not args.artifact_prefix.replace('-','').isalnum():raise ValueError('Invalid artifact prefix.')
 names=['packages/ai_core/'+name+'.py' for name in ('__init__','gpu_embedding','suite','portable','runtime','forecasting','planning','datasets','training','vietnamese','attestation')]
 names.append('packages/ai_core/requirements-gpu.txt')
 folder=args.folder.resolve();bundle=folder/'koc-ai-category-comparison-source.zip'
 with ZipFile(bundle,'w',ZIP_DEFLATED) as archive:
  for name in names:archive.write(ROOT/name,arcname=name)
  for name in ('approved-category-19.jsonl','labels.json','training-approval.json'):
   archive.write(folder/name,arcname=name)
 fingerprint=json.loads((ROOT/'data/models/embedding/ready.json').read_text())['fingerprint']
 public_key=json.loads((folder/'approval-public-key.json').read_text())['public_key']
 code='''# Frozen E5 comparison: CUDA features, CPU Logistic Regression head.
# No account credentials; retain the exact approved creator-group split.
from google.colab import files
import io,zipfile,json,hashlib,time
from pathlib import Path
uploaded=files.upload()
if len(uploaded)!=1:raise ValueError('Upload one comparison-source ZIP')
blob=next(iter(uploaded.values()))
if hashlib.sha256(blob).hexdigest()!='''+repr(hashlib.sha256(bundle.read_bytes()).hexdigest())+''':raise ValueError('Wrong comparison source hash')
allowed='''+repr(set(names)|{'approved-category-19.jsonl','labels.json','training-approval.json'})+'''
with zipfile.ZipFile(io.BytesIO(blob)) as archive:
 if set(archive.namelist())!=allowed or sum(i.file_size for i in archive.infolist())>32*1024*1024:raise ValueError('Unexpected comparison sources')
 for name in allowed:
  target=Path('/content')/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(name))
import sys,subprocess
sys.path.insert(0,'/content')
subprocess.run([sys.executable,'-m','pip','install','-q','-r','/content/packages/ai_core/requirements-gpu.txt'],check=True)
# Reused Colab runtimes may still have the previous dataset parser in memory.
# Reload only project modules, retaining the runtime and unrelated state.
import importlib
for module_name in list(sys.modules):
 if module_name.startswith('packages.ai_core'):del sys.modules[module_name]
importlib.invalidate_caches()
import torch
assert torch.cuda.is_available(),'Select T4 GPU; do not silently use CPU for E5 features.'
from packages.ai_core.attestation import SignedSnapshotVerifier
from packages.ai_core.datasets import load_dataset
from packages.ai_core.gpu_embedding import CudaE5Encoder,REVISION
from packages.ai_core.suite import train_category
from packages.ai_core.portable import write_bundle
data=load_dataset(Path('/content/approved-category-19.jsonl'))
dataset_id=data.manifest['dataset_id']
verifier=SignedSnapshotVerifier(json.loads(Path('/content/training-approval.json').read_text()),'''+repr(public_key)+''')
print(verifier.verify(data,dataset_id))
encoder=CudaE5Encoder('''+repr(fingerprint)+''')
start=time.perf_counter()
artifact=train_category(data,lambda:verifier.verify(data,dataset_id),encoder=encoder)
e5_selected=artifact['metadata']['algorithm']=='frozen_multilingual_e5_logistic_head'
artifact['metadata'].update(training_device='cuda_features_cpu_logistic_head' if e5_selected else 'cpu_tfidf_with_cuda_e5_comparison',encoder_revision=REVISION,
 encoder_weights_frozen=True,head_fit_device='cpu',serving_encoder_runtime='fastembed_onnx' if e5_selected else None,requires_encoder_probe_verification=e5_selected,
 hardware={'gpu_name':torch.cuda.get_device_name(0),'torch_version':torch.__version__,'cuda_version':torch.version.cuda},training_seconds=time.perf_counter()-start)
artifact['metadata']['limitations'].extend(['Single delegated assistant annotation, no independent gold or inter-annotator agreement.','Only 1–2 test samples per industry; metrics have large uncertainty.','GPU extracts frozen E5 features; the Logistic Regression solver uses CPU.'])
dest=Path('/content/koc-ai-category-19-comparison.zip');write_bundle([artifact],dest)
report=Path('/content/koc-ai-category-19-comparison-report.json');report.write_text(json.dumps(artifact['metadata'],ensure_ascii=False,indent=2))
probes=Path('/content/koc-ai-category-19-encoder-probes.json')
probes.write_text(json.dumps({'ids':[r.id for r in data.samples],'vectors':encoder.embeddings([r.text for r in data.samples]).tolist()},ensure_ascii=False))
print(json.dumps({'algorithm':artifact['metadata']['algorithm'],'selection':artifact['metadata']['evaluation']['selection'],'validation_macro_f1':artifact['metadata']['evaluation']['validation']['macro_f1'],'test':artifact['metadata']['evaluation']['test'],'bundle_sha256':hashlib.sha256(dest.read_bytes()).hexdigest()},ensure_ascii=False))
files.download(str(dest))
'''
 code=code.replace('/content/koc-ai-category-19-', '/content/'+args.artifact_prefix+'-')
 (ROOT/'.local/colab_category_comparison_cell.py').write_text(code,encoding='utf-8')
 notebook={'nbformat':4,'nbformat_minor':5,'metadata':{'accelerator':'GPU','kernelspec':{'display_name':'Python 3','name':'python3'}},'cells':[{'cell_type':'code','metadata':{},'execution_count':None,'outputs':[],'source':code.splitlines(keepends=True)}]}
 (folder/'category_comparison_cell.ipynb').write_text(json.dumps(notebook,ensure_ascii=False,indent=2),encoding='utf-8')
 notebook['metadata']['colab']={'name':args.notebook_name,'provenance':[]}
 (folder/args.notebook_name).write_text(json.dumps(notebook,ensure_ascii=False,indent=2),encoding='utf-8')
 (ROOT/'docs/notebooks'/args.notebook_name).write_text(json.dumps(notebook,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'source_zip':str(bundle),'bytes':bundle.stat().st_size,'sha256':hashlib.sha256(bundle.read_bytes()).hexdigest()}))

if __name__=='__main__':main()
