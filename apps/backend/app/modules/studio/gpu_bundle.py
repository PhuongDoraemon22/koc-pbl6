"""Admin download of a GPU training package bound to a live approved snapshot."""
import io,json,tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED,ZipFile

from apps.backend.scripts.attest_ai_dataset import attest
from apps.backend.scripts.build_category_gpu_colab import main as build_notebook
from packages.ai_core.datasets import DatasetError,parse_jsonl
from packages.ai_core.gpu_training import read_rows

from ...core.config import ROOT
from ...core.errors import AppError


def gpu_training_bundle(service,identity,dataset_id):
    service.require_admin(identity)
    exported=service.rpc(identity,'ai_dataset_export',{'p_dataset':str(dataset_id)})
    lines=[{'record_type':'manifest',**{key:value for key,value in exported.items() if key!='items'},'dataset_id':str(dataset_id)}]
    lines.extend({'record_type':'sample',**row} for row in exported['items'])
    content=('\n'.join(json.dumps(row,ensure_ascii=False,allow_nan=False) for row in lines)+'\n').encode('utf-8')
    try:
        dataset=parse_jsonl(content)
        parent=ROOT/'test-results/gpu-downloads';parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as temporary:
            folder=Path(temporary);data_path=folder/'approved-category-19.jsonl';data_path.write_bytes(content)
            if not folder.resolve().is_relative_to(parent.resolve()):raise ValueError('Invalid temporary bundle directory.')
            labels=dataset.labels;(folder/'labels.json').write_text(json.dumps(labels,ensure_ascii=False),encoding='utf-8')
            # Apply training quality gates before creating a signed package.
            read_rows(data_path,'content_category',labels)
            attest(data_path,folder,access_token=identity['access_token'])
            built=build_notebook(['--folder',str(folder),'--notebook-name','koc_ai_category_gpu_colab.ipynb'],publish_docs=False)
            instructions=(f'# KOC.AI — Colab GPU\n\nDataset: {dataset_id}\nNgành: {len(labels)}\n'
                '1. Mở notebook .ipynb trong Google Colab, chọn T4 GPU.\n'
                '2. Upload koc-ai-category-19-inputs.zip khi notebook yêu cầu.\n'
                '3. Chạy trong một giờ kể từ lúc tải gói. Gói hết hạn: quay lại Admin tải gói mới.\n'
                '4. Tải báo cáo và model ZIP. Cài checkpoint/kiểm hash và so suy luận máy chủ trước khi kích hoạt.\n'
                '5. Đánh giá baseline trên cùng split; chọn bằng validation, giữ test cho đánh giá.\n\n'
                'Biên nhận xác nhận kiểm tra tại máy chủ, không phải truy vấn Supabase trực tiếp từ Colab. '
                'Gói chỉ có mã, snapshot đã duyệt và chữ ký/public key; không có tài khoản, token hoặc private key. '
                'Nhãn đã duyệt trong ứng dụng chưa thay thế gold độc lập. Model vẫn ở mức pilot.\n')
            output=io.BytesIO()
            with ZipFile(output,'w',ZIP_DEFLATED) as archive:
                archive.write(built['notebook'],Path(built['notebook']).name)
                archive.write(built['bundle'],Path(built['bundle']).name)
                archive.writestr('HUONG_DAN_GPU.md',instructions)
            return output.getvalue()
    except (DatasetError,ValueError) as error:
        raise AppError('Chưa tạo được gói GPU: '+str(error),422) from None
