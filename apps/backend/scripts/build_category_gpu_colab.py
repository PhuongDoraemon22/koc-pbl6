"""Build a separate, reproducible 19-industry Colab GPU experiment."""
import argparse,hashlib,json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from apps.backend.scripts.build_gpu_colab import ROOT,SOURCES
from packages.ai_core.gpu_training import read_rows

def main(argv=None,*,publish_docs=True):
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--folder',type=Path,default=ROOT/'test-results/colab-gpu-19')
 parser.add_argument('--notebook-name',default='koc_ai_category_19_colab.ipynb')
 parser.add_argument('--artifact-prefix',default='koc-ai-category-19')
 args=parser.parse_args(argv)
 if Path(args.notebook_name).name!=args.notebook_name or not args.notebook_name.endswith('.ipynb'):
  raise ValueError('Expected a notebook filename without directories.')
 if not args.artifact_prefix.replace('-','').isalnum():raise ValueError('Invalid artifact prefix.')
 output=args.folder.resolve();output.mkdir(parents=True,exist_ok=True)
 data=output/'approved-category-19.jsonl';labels=json.loads((output/'labels.json').read_text(encoding='utf-8'))
 parts,_,source=read_rows(data,'content_category',labels)
 row_count=sum(len(rows) for rows in parts.values())
 creator_count=len({r['koc_id'] for rows in parts.values() for r in rows})
 files=(*SOURCES,'packages/ai_core/attestation.py')
 bundle=output/'koc-ai-category-19-inputs.zip'
 with ZipFile(bundle,'w',ZIP_DEFLATED) as archive:
  for name in files:archive.write(ROOT/name,arcname=name)
  archive.write(data,arcname='approved-category-19.jsonl');archive.write(output/'labels.json',arcname='labels.json')
  archive.write(output/'training-approval.json',arcname='training-approval.json')
 digest=hashlib.sha256(bundle.read_bytes()).hexdigest()
 public_key=json.loads((output/'approval-public-key.json').read_text())['public_key']
 def code(value):return {'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':value.splitlines(keepends=True)}
 cells=[{'cell_type':'markdown','metadata':{},'source':[f'# KOC.AI — Phân loại {len(labels)} ngành, fine-tune ViSoBERT trên GPU\n',
  f'Dataset đã duyệt: {row_count} caption công khai, {creator_count} tài khoản, đủ {len(labels)} ngành trong train/validation/test. Nhãn do một trợ lý rà soát theo ủy quyền; chưa có gold độc lập hoặc xác minh quốc tịch. Mỗi ngành chỉ 1–2 mẫu test: kết quả pilot có độ bất định lớn. Các tập đã dùng so sánh trước đây là benchmark phát triển, không phải test độc lập mới.\n',
  'Chọn **T4 GPU**, upload đúng ZIP. Máy chủ đã xác minh Supabase trước khi ký biên nhận một giờ. Colab kiểm chữ ký và hash trước/sau train; đây không phải truy vấn Supabase trực tiếp. Máy chủ phải kiểm tra lại dataset trước triển khai. Không tài khoản, email, token hoặc API key trong gói.\n',
  'ViSoBERT: nghiên cứu học thuật, model card ghi AGPL-3.0 và research purposes only. Giữ riêng thí nghiệm cảm xúc UIT-VSFC.\n']},
 code('''from google.colab import files
from pathlib import Path
import io,zipfile,hashlib
uploaded=files.upload()
if len(uploaded)!=1:raise ValueError('Upload đúng một ZIP đầu vào 19 ngành')
blob=next(iter(uploaded.values()))
if hashlib.sha256(blob).hexdigest()!='''+repr(digest)+''':raise ValueError('Sai SHA-256 gói đầu vào')
allowed='''+repr(set(files)|{'approved-category-19.jsonl','labels.json','training-approval.json'})+'''
with zipfile.ZipFile(io.BytesIO(blob)) as archive:
 if set(archive.namelist())!=allowed or sum(f.file_size for f in archive.infolist())>32*1024*1024:raise ValueError('Sai gói nguồn')
 for name in allowed:
  target=Path('/content')/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(name))
print('Đã kiểm tra SHA-256 và danh sách file.')
'''),
 code('''import sys,subprocess
subprocess.run([sys.executable,'-m','pip','install','-q','-r','/content/packages/ai_core/requirements-gpu.txt'],check=True)
'''),
 code('''import torch,json,sys
sys.path.insert(0,'/content')
assert torch.cuda.is_available(),'Chọn T4 GPU; không chạy ngầm trên CPU.'
print(json.dumps({'gpu':torch.cuda.get_device_name(0),'cuda':torch.version.cuda,'torch':torch.__version__}))
'''),
 code('''from packages.ai_core.attestation import SignedSnapshotVerifier
from packages.ai_core.datasets import load_dataset
from pathlib import Path
verifier=SignedSnapshotVerifier(json.loads(Path('/content/training-approval.json').read_text()),'''+repr(public_key)+''')
dataset_id='''+repr(source['id'])+'''
print(verifier.verify(load_dataset(Path('/content/approved-category-19.jsonl')),dataset_id))
'''),
 code('''from packages.ai_core.gpu_training import train
labels=json.loads(Path('/content/labels.json').read_text())
trained_folder=train('/content/approved-category-19.jsonl','/content/koc-ai-category-output',task='content_category',epochs=10,learning_rate=3e-5,expected_labels=labels,verifier=verifier,dataset_id=dataset_id)
verifier.__exit__()
'''),
 code('''import zipfile,hashlib
metadata=json.loads((trained_folder/'metadata.json').read_text())
report=Path('/content/koc-ai-category-19-report.json');report.write_text(json.dumps(metadata,ensure_ascii=False,indent=2))
archive_path=Path('/content/koc-ai-category-19-model.zip')
with zipfile.ZipFile(archive_path,'w',zipfile.ZIP_DEFLATED) as archive:
 for path in trained_folder.rglob('*'):
  if path.is_file():archive.write(path,arcname=str(path.relative_to(trained_folder)))
print({'bundle_sha256':hashlib.sha256(archive_path.read_bytes()).hexdigest(),'bundle_bytes':archive_path.stat().st_size,'test':metadata['evaluation']['test']})
files.download(str(archive_path))
''')]
 for cell in cells:
  if cell['cell_type']=='code':cell['source']=[line.replace('koc-ai-category-19-report',args.artifact_prefix+'-report').replace('koc-ai-category-19-model',args.artifact_prefix+'-model') for line in cell['source']]
 notebook={'nbformat':4,'nbformat_minor':5,'metadata':{'colab':{'name':args.notebook_name,'provenance':[]},'accelerator':'GPU','kernelspec':{'display_name':'Python 3','name':'python3'}},'cells':cells}
 for path in ([output/args.notebook_name,ROOT/'docs/notebooks'/args.notebook_name] if publish_docs else [output/args.notebook_name]):
  path.write_text(json.dumps(notebook,ensure_ascii=False,indent=2),encoding='utf-8')
 result={'notebook':str(output/args.notebook_name),'bundle':str(bundle),'sha256':digest,'splits':{s:len(r) for s,r in parts.items()},'labels':len(labels)}
 if publish_docs:print(json.dumps(result,ensure_ascii=False))
 return result

if __name__=='__main__':main()
