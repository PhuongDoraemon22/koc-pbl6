import csv
from docx import Document
from apps.backend.scripts import build_srs_checklist


def test_requirement_ids_are_separate_between_sources_and_review_survives_regeneration(tmp_path,monkeypatch):
    (tmp_path/'docs').mkdir()
    for name,description in [('Legacy SRS.docx','Yêu cầu A'),('SRS Studio v0.1.docx','Yêu cầu B')]:
        doc=Document();table=doc.add_table(rows=1,cols=3)
        for cell,text in zip(table.rows[0].cells,['FR-M01',description,'B']):cell.text=text
        doc.save(tmp_path/name)
    monkeypatch.setattr(build_srs_checklist,'ROOT',tmp_path)
    build_srs_checklist.main();path=tmp_path/'docs/SRS_ACCEPTANCE.csv'
    with path.open(encoding='utf-8-sig') as stream:rows=list(csv.DictReader(stream))
    assert len(rows)==2 and len({r['source_document'] for r in rows})==2
    rows[0]['status']='Đã đối chiếu riêng';rows[0]['evidence']='Minh chứng A';rows[1]['status']='Còn thiếu B'
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    build_srs_checklist.main()
    with path.open(encoding='utf-8-sig') as stream:again=list(csv.DictReader(stream))
    assert [(r['source_document'],r['status'],r['evidence']) for r in again]==[(r['source_document'],r['status'],r['evidence']) for r in rows]
