"""Validate a staged category GPU ZIP, verify serving, register it inactive."""
import hashlib,json
from pathlib import Path
from zipfile import ZipFile,BadZipFile

from apps.backend.scripts.install_transformer import install
from apps.backend.scripts.verify_transformer_serving import verify
from packages.ai_core.datasets import parse_jsonl
from packages.ai_core.portable import ArtifactError

from ...core.config import ROOT,Settings
from ...core.errors import AppError

MAX_GPU_UPLOAD_BYTES=450*1024*1024


def import_category_gpu(service,identity,path,expected_sha256):
    service.require_admin(identity);path=Path(path)
    try:
        with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if digest!=expected_sha256:raise ValueError('SHA-256 tệp tải lên khác hash đã nhập từ Colab.')
        with ZipFile(path) as archive:
            entry=archive.getinfo('metadata.json')
            if entry.file_size>2*1024*1024:raise ValueError('Metadata quá lớn.')
            metadata=json.loads(archive.read(entry))
        if metadata.get('task')!='content_category':raise ValueError('Luồng này nhận checkpoint phân loại ngành ViSoBERT.')
        source=metadata['datasets'][0]
        if source.get('kind')!='approved_snapshot':raise ValueError('Cần snapshot đã duyệt để kiểm tra model trên máy chủ.')
        exported=service.rpc(identity,'ai_dataset_export',{'p_dataset':source['id']})
        lines=[{'record_type':'manifest',**{k:v for k,v in exported.items() if k!='items'},'dataset_id':source['id']}]
        lines.extend({'record_type':'sample',**row} for row in exported['items'])
        data_path=path.with_suffix('.dataset.jsonl');data_path.write_text('\n'.join(json.dumps(row,ensure_ascii=False,allow_nan=False) for row in lines)+'\n',encoding='utf-8')
        dataset=parse_jsonl(data_path.read_bytes())
        if dataset.content_sha256!=source['content_sha256'] or dataset.manifest['snapshot_digest']!=source['snapshot_digest']:
            raise ValueError('Nguồn model khác snapshot đang được duyệt.')
        settings=Settings.load();root=ROOT/settings.model_registry_dir
        installed=install(path,root,expected_sha256=expected_sha256)
        verification=verify(path,data_path,expected_sha256=expected_sha256,root=root)
        registered=service.import_models(identity,Path(installed['registry_bundle']).read_bytes())
        return {**registered,'serving_verification':verification,
                'message':'Đã kiểm tra checkpoint và đối chiếu suy luận với Colab. Xem đánh giá rồi chọn kích hoạt pilot.'}
    except AppError:raise
    except (BadZipFile,KeyError,ValueError,OSError,RuntimeError,ArtifactError) as error:
        raise AppError('Chưa nhập được checkpoint GPU: '+str(error),422) from None
