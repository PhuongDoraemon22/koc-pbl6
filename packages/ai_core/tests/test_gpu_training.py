import json

import pytest

from packages.ai_core.gpu_training import read_rows


def sourced_data(tmp_path):
    rows=[]
    for split,n in [('train',5),('validation',1),('test',1)]:
        for label in ('negative','neutral','positive'):
            for index in range(n):
                rows.append({'id':f'{split}-{label}-{index}','text':f'Bình luận tiếng Việt {split} {label} {index}',
                             'label':label,'split':split,'group_id':f'{split}-{label}-{index}'})
    data={'task':'sentiment','data_kind':'public_research_dataset','source_url':'https://example.invalid/research','rows':rows}
    path=tmp_path/'sentiment.json';path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    return path,data


def test_gpu_contract_rejects_missing_target_industry(tmp_path):
    path,_=sourced_data(tmp_path)
    with pytest.raises(ValueError,match='toàn bộ ngành'):
        read_rows(path,'sentiment',expected_labels=['negative','neutral','positive','missing'])


@pytest.mark.parametrize('problem',['cross_group','normalized_duplicate','missing_test_class'])
def test_gpu_contract_blocks_leakage_and_incomplete_splits(tmp_path,problem):
    path,data=sourced_data(tmp_path)
    if problem=='cross_group':data['rows'][-1]['group_id']=data['rows'][0]['group_id']
    elif problem=='normalized_duplicate':data['rows'][-1]['text']=data['rows'][0]['text'].upper()
    else:data['rows']=[r for r in data['rows'] if not(r['split']=='test' and r['label']=='neutral')]
    path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError):read_rows(path,'sentiment')


def test_gpu_contract_counts_real_rows_and_keeps_original_splits(tmp_path):
    path,_=sourced_data(tmp_path)
    parts,labels,source=read_rows(path,'sentiment')
    assert [len(parts[s]) for s in ('train','validation','test')]==[15,3,3]
    assert labels==['negative','neutral','positive'] and len(source['sha256'])==64
