import copy
import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from packages.ai_core.forecasting import ERForecastModel, train_forecast
from packages.ai_core.portable import read_bundle, write_bundle


def dataset():
    rows=[]
    start=datetime(2024,1,1,tzinfo=UTC)
    for i in range(150):
        as_of=start+timedelta(days=i*2)
        er=1+(i%15)*.2
        rows.append({'koc_id':f'creator-{i%5}','feature_as_of':as_of.isoformat(),
                     'features_observed_at':(as_of-timedelta(hours=1)).isoformat(),
                     'outcome_as_of':(as_of+timedelta(days=7)).isoformat(),
                     'historical_er_percent':er,'historical_views_median':10000+i*50,
                     'historical_post_count':15,'last_post_age_days':2,'target_er_percent':er*1.2+.1,
                     'is_demo':False,'source_url':f'https://example.invalid/synthetic-forecast-{i}'})
    return {'task':'er_forecast','data_kind':'public_research_dataset','source_url':'https://example.invalid/forecast-fixture',
            'license_note':'Synthetic unit test only, never deploy or report as real model quality.','rows':rows}


def test_forecast_is_chronological_purged_compares_baseline_and_roundtrips(tmp_path):
    data=dataset(); path=tmp_path/'er.json'
    path.write_text(json.dumps(data),encoding='utf-8')
    artifact=train_forecast(path)
    evaluation=artifact['metadata']['evaluation']
    assert evaluation['split']['method']=='chronological_purged_7d'
    assert evaluation['split']['train']+evaluation['split']['validation']+evaluation['split']['test']<150
    assert 'historical_baseline' in evaluation['test']
    model=ERForecastModel(artifact)
    values=model.predict(data['rows'][:4])
    assert np.isfinite(values).all() and (values>=0).all()
    bundle=write_bundle([artifact],tmp_path/'er.zip')
    restored,_=read_bundle(bundle.read_bytes())[0]
    np.testing.assert_allclose(ERForecastModel(restored).predict(data['rows'][:4]),values)


@pytest.mark.parametrize('problem',['future_feature','wrong_horizon','demo','duplicate','no_source','too_few'])
def test_forecast_rejects_leakage_fake_or_insufficient_outcomes(tmp_path,problem):
    data=dataset()
    row=data['rows'][0]
    if problem=='future_feature': row['features_observed_at']=row['outcome_as_of']
    if problem=='wrong_horizon': row['outcome_as_of']=row['feature_as_of']
    if problem=='demo': row['is_demo']=True
    if problem=='duplicate': data['rows'].append(copy.deepcopy(row))
    if problem=='no_source': row['source_url']=''
    if problem=='too_few': data['rows']=data['rows'][:20]
    path=tmp_path/'er.json'; path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError): train_forecast(path)


def test_model_selection_does_not_depend_on_test_targets(tmp_path):
    data=dataset(); path=tmp_path/'er.json'
    path.write_text(json.dumps(data),encoding='utf-8')
    original=train_forecast(path)
    for row in data['rows'][128:]: row['target_er_percent']=500
    path.write_text(json.dumps(data),encoding='utf-8')
    changed=train_forecast(path)
    assert original['metadata']['evaluation']['selection']==changed['metadata']['evaluation']['selection']
