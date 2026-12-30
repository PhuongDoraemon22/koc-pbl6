"""Extract SRS requirements and preserve manually reviewed acceptance columns."""
import csv
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = {
    "AUTH":"apps/backend/tests/test_auth.py; apps/backend/tests/test_business_security.py",
    "ORG":"apps/backend/tests/test_operations.py; docs/BUSINESS_COMPLETION.md",
    "KOC":"apps/backend/tests/test_koc_workspace.py; apps/backend/tests/operations_postgres.mjs",
    "CAM":"apps/backend/tests/test_campaign_workflows.py; apps/backend/tests/marketing_lifecycle_postgres.mjs",
    "COL":"apps/backend/tests/operations_postgres.mjs; docs/MARKETING_LIFECYCLE.md",
    "CNT":"apps/backend/tests/test_business_completion.py; apps/backend/scripts/ai_runtime_qa.py",
    "APR":"apps/backend/tests/marketing_lifecycle_postgres.mjs; apps/backend/tests/operations_postgres.mjs",
    "SLA":"apps/backend/scripts/campaign_sql_qa.mjs; apps/backend/tests/test_campaign_parity.py",
    "DEC":"docs/AI_DELIVERY_STATUS.md; docs/AI_IMPLEMENTATION.md",
    "BUD":"apps/backend/tests/operations_postgres.mjs; apps/backend/tests/test_scenario_workbench.py",
    "RSK":"apps/backend/tests/operations_postgres.mjs; docs/BUSINESS_COMPLETION.md",
    "ALR":"apps/backend/tests/home_postgres.mjs; docs/MARKETING_HOME.md",
    "DSH":"apps/backend/tests/role_overview.mjs; docs/WEB_PARITY.md",
    "RPT":"apps/backend/tests/test_business_completion.py; apps/backend/tests/operations_postgres.mjs",
    "NTF":"docs/WEB_PARITY.md; apps/backend/tests/test_marketing_home.py",
    "AIX":"apps/backend/tests/test_ai_runtime.py; docs/AI_EXPERIMENT_REPORT.md",
    "BR":"apps/backend/tests/operations_postgres.mjs; apps/backend/scripts/campaign_sql_qa.mjs",
    "NFR":"apps/web/tests/role_page_audit.py; apps/backend/tests/test_business_security.py",
    "AT":"apps/backend/tests/marketing_lifecycle_postgres.mjs; docs/MARKETING_LIFECYCLE.md",
    "AI":"apps/backend/tests/test_ai_runtime.py; docs/AI_DELIVERY_STATUS.md",
    "OPS":"apps/backend/tests/test_ai_datasets.py; docs/AI_DATASETS.md",
    "FR-M":"apps/backend/tests/test_ai_runtime.py; docs/MARKETING_LIFECYCLE.md",
    "FR-G":"apps/backend/tests/marketing_lifecycle_postgres.mjs",
    "FR-D":"apps/backend/tests/test_operations.py",
    "FR-S":"apps/backend/tests/test_ai_runtime.py",
    "FR-O":"apps/backend/tests/test_ai_datasets.py; docs/AI_DELIVERY_STATUS.md",
}


def main():
    if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(encoding="utf-8")
    sources=sorted([*ROOT.glob('*SRS*.docx'),*(ROOT/'docs/specifications').glob('*.docx')])
    if not sources:raise ValueError('Không tìm thấy tài liệu SRS/đặc tả.')
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    output=ROOT/'docs/SRS_ACCEPTANCE.csv'
    previous={}
    if output.exists():
        with output.open(encoding='utf-8-sig',newline='') as stream:
            previous={(row['source_document'],row['id']):row for row in csv.DictReader(stream)}
    records=[];source_metadata=[]
    for source in sources:
        with ZipFile(source) as archive:root=ET.fromstring(archive.read('word/document.xml'))
        source_metadata.append({'file':str(source.relative_to(ROOT)),'sha256':hashlib.sha256(source.read_bytes()).hexdigest()})
        for tr in root.findall('.//w:tr',ns):
            cells=[' '.join(''.join(t.text or '' for t in p.findall('.//w:t',ns)) for p in cell.findall('.//w:p',ns)).strip() for cell in tr.findall('w:tc',ns)]
            records.append((source,cells))
    rows=[];seen=set()
    for source,cells in records:
        if not cells or not re.fullmatch(r'(?:FR-[MGDSO]\d{2}|[A-Z][A-Z0-9]{1,8}-\d{2})',cells[0]):continue
        identifier=cells[0];group='FR-'+identifier[3] if identifier.startswith('FR-') else identifier.split('-')[0]
        if group=='APP':continue  # Legacy crosswalk rows are not new requirements.
        key=(source.name,identifier)
        if key in seen:raise ValueError('Mã SRS bị trùng trong cùng tài liệu: '+str(key))
        seen.add(key)
        legacy_identifier=identifier if source.name.startswith('KOC.AI —') else ''
        kind={'AT':'Nghiệm thu','BR':'Quy tắc nghiệp vụ','NFR':'Phi chức năng'}.get(group,'Chức năng')
        row={'id':identifier,'kind':kind,'requirement':cells[1],
             'role':({'M':'Marketing','G':'Quản lý Marketing','D':'Quản trị doanh nghiệp','S':'Quản trị hệ thống','O':'Vận hành dữ liệu/AI'}[identifier[3]] if identifier.startswith('FR-') else cells[3] if len(cells)>=6 else cells[2] if len(cells)>=5 else ''),
             'priority':cells[2] if identifier.startswith('FR-') else cells[3] if len(cells)>=5 and cells[3] in ('B','N','C') else '',
             'acceptance_criteria':cells[4] if legacy_identifier and len(cells)>=5 else cells[5] if len(cells)>=6 else '',
             'status':'Có mã liên quan; chưa nghiệm thu riêng toàn bộ tiêu chí',
             'evidence':EVIDENCE.get(group,''),'gap':'Đối chiếu nội dung yêu cầu với kết quả thực thi cụ thể; số test tổng không thay thế nghiệm thu từng mục.',
             'owner':'Web/backend/AI','source_document':source.name}
        if legacy_identifier in {'AIX-01','AIX-03','AIX-07','AUTH-01','AUTH-02','AUTH-07','CAM-08','KOC-04','NFR-06','NFR-07','NFR-08'}:
            row.update(status='Đã kiểm thử luồng chính',gap='Giữ kiểm tra hồi quy; chưa suy ra đã nghiệm thu mọi tình huống thực tế.')
        if legacy_identifier in {'CAM-03','APR-01','APR-04','AIX-02'}:
            row.update(status='Một phần',gap='Đã có luồng/gợi ý nội dung; dự báo hiệu quả, so chuẩn và đủ thành phần Fit chưa được nghiệm thu.')
        if legacy_identifier in {'AIX-04','AIX-06','DEC-03','DEC-04','AT-12'}:
            row.update(status='Chưa nghiệm thu: thiếu model/dữ liệu dự báo',gap='Chưa có ER forecast active hoặc đủ cặp feature/outcome. Không tạo chỉ số tin cậy/sai số mô hình bằng số mô phỏng.')
        if legacy_identifier in {'DEC-01','DEC-02','DEC-07','ORG-03','ORG-04'}:
            row.update(status='Cần nghiệm thu bảng so chuẩn/bộ nhớ',gap='Kiểm tra đúng công thức, nguồn, phạm vi ngành, bật/tắt và hồ sơ thiếu dữ liệu; truy hồi embedding không thay thế toàn bộ bảng so chuẩn SRS.')
        if legacy_identifier in {'COL-04','APR-10','BR-08'}:
            row.update(status='Cần đối chiếu với quy trình duyệt đã chốt',gap='SRS yêu cầu đợt cuối luôn duyệt; phiên bản hiện tại giữ chính sách ngưỡng đã chốt trước. Không tự thay quyền/quy trình trong đợt làm báo cáo.')
        if legacy_identifier in {'ALR-08','RPT-05','BUD-08'}:
            row.update(status='Ngoài phạm vi bản SRS theo Phụ lục C',gap='Giữ ghi nhận nội bộ; tích hợp gửi ngoài/lịch tự gửi/duyệt ngân sách cấp cao là hạng mục mở của tài liệu nguồn.')
        if legacy_identifier in {'NFR-04','NFR-11'}:
            row.update(status='Chưa có bằng chứng nghiệm thu đầy đủ',gap='Cần đo hiệu năng theo tải SRS hoặc kiểm tra thêm engine trình duyệt; không suy từ các ảnh Edge hiện có.')
        if key in previous:
            for field in ('status','evidence','gap','owner'):row[field]=previous[key].get(field,row[field])
        rows.append(row)
    assert rows
    with output.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    counts=Counter(row['source_document'] for row in rows)
    (ROOT/'docs/SRS_ACCEPTANCE_SOURCES.json').write_text(json.dumps({'sources':source_metadata,'requirements_per_source':dict(counts),'key':'source_document + id; overlapping IDs across documents are not merged'},ensure_ascii=False,indent=2),encoding='utf-8')
    print({'output':str(output),'items':len(rows),'sources':dict(counts),'types':dict(Counter(row['kind'] for row in rows))})


if __name__=='__main__':main()
