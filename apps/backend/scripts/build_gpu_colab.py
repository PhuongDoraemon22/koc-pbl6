"""Build a credential-free GPU notebook and an explicit training upload ZIP."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED,ZipFile

ROOT=Path(__file__).resolve().parents[3]
SOURCES=('packages/ai_core/__init__.py','packages/ai_core/gpu_training.py','packages/ai_core/vietnamese.py',
         'packages/ai_core/training.py','packages/ai_core/datasets.py','packages/ai_core/requirements-gpu.txt')

def build(output, sentiment):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    data=Path(sentiment)
    from packages.ai_core.gpu_training import read_rows
    parts,labels,_=read_rows(data,'sentiment')
    bundle=output/'koc-ai-gpu-inputs.zip'
    with ZipFile(bundle,'w',ZIP_DEFLATED) as archive:
        for name in SOURCES:archive.write(ROOT/name,arcname=name)
        archive.write(data,arcname='sentiment-vsfc.json')
    def code(source):return {'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':source.splitlines(keepends=True)}
    notebook={'nbformat':4,'nbformat_minor':5,'metadata':{'colab':{'name':'koc_ai_gpu_colab.ipynb','provenance':[]},'accelerator':'GPU','kernelspec':{'display_name':'Python 3','name':'python3'}},'cells':[
        {'cell_type':'markdown','metadata':{},'source':['# KOC.AI — fine-tune ViSoBERT trên GPU Colab\n','Chọn Runtime → Change runtime type → **T4 GPU**. Upload `koc-ai-gpu-inputs.zip`. Không có mật khẩu/token trong gói. Notebook sẽ dừng nếu không có CUDA.\n','Encoder UIT ViSoBERT dành cho văn bản mạng xã hội tiếng Việt, dùng checkpoint công khai cố định. Model card giới hạn cho nghiên cứu, ghi AGPL-3.0. Đây không phải model PhoBERT.\n','Lượt cảm xúc này dùng UIT-VSFC, giữ split tác giả. Kết quả không thay thế đánh giá bình luận KOC. Không gọi lượt này là train đầy đủ 19 ngành.\n']},
        code('''from google.colab import files
from pathlib import Path
import io, zipfile
uploaded=files.upload()
if len(uploaded)!=1: raise ValueError('Upload đúng một gói koc-ai-gpu-inputs.zip')
allowed='''+repr(set(SOURCES)|{'sentiment-vsfc.json'})+'''
with zipfile.ZipFile(io.BytesIO(next(iter(uploaded.values())))) as archive:
    if set(archive.namelist()) != allowed: raise ValueError('Sai danh sách file trong gói')
    if sum(item.file_size for item in archive.infolist()) > 32*1024*1024: raise ValueError('Gói quá lớn')
    for name in allowed:
        target=Path('/content')/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(archive.read(name))
print('Đã nạp mã và dữ liệu; không có credential.')
'''),
        code('''import sys, subprocess
subprocess.run([sys.executable,'-m','pip','install','-q','-r','/content/packages/ai_core/requirements-gpu.txt'],check=True)
'''),
        code('''import torch, json
assert torch.cuda.is_available(), 'Cần chọn T4 GPU; không chạy ngầm trên CPU.'
print(json.dumps({'cuda':torch.version.cuda,'torch':torch.__version__,'gpu':torch.cuda.get_device_name(0),'memory_bytes':torch.cuda.get_device_properties(0).total_memory},indent=2))
'''),
        code('''import sys
sys.path.insert(0,'/content')
from packages.ai_core.gpu_training import train
trained_folder=train('/content/sentiment-vsfc.json','/content/koc-ai-gpu-output',task='sentiment',epochs=5,learning_rate=2e-5)
'''),
        code('''import json, zipfile, hashlib
from pathlib import Path
from google.colab import files
metadata=json.loads((trained_folder/'metadata.json').read_text())
report=Path('/content/koc-ai-gpu-report.json')
report.write_text(json.dumps(metadata,ensure_ascii=False,indent=2))
archive_path=Path('/content/koc-ai-gpu-sentiment.zip')
with zipfile.ZipFile(archive_path,'w',zipfile.ZIP_DEFLATED) as archive:
    for path in trained_folder.rglob('*'):
        if path.is_file(): archive.write(path,arcname=str(path.relative_to(trained_folder)))
print({'bundle_sha256':hashlib.sha256(archive_path.read_bytes()).hexdigest(),'bundle_bytes':archive_path.stat().st_size,'test':metadata['evaluation']['test']})
files.download(str(report))
files.download(str(archive_path))
'''),
    ]}
    notebook_path=output/'koc_ai_gpu_colab.ipynb'
    notebook_path.write_text(json.dumps(notebook,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'docs/notebooks/koc_ai_gpu_colab.ipynb').write_text(notebook_path.read_text(encoding='utf-8'),encoding='utf-8')
    print(json.dumps({'notebook':str(notebook_path),'bundle':str(bundle),'sha256':hashlib.sha256(bundle.read_bytes()).hexdigest(),'rows':{s:len(v) for s,v in parts.items()},'labels':labels},ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT/'test-results/colab-gpu')
    parser.add_argument('--sentiment',type=Path,default=ROOT/'test-results/colab-vietnam/sentiment-vsfc.json')
    args=parser.parse_args();build(args.output,args.sentiment)
