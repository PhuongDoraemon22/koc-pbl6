"""Verify downloaded experiments and publish metadata only for the thesis."""
import hashlib,json
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from apps.backend.scripts.build_ai_report import ROOT,verify_metrics
from packages.ai_core.datasets import load_dataset


def main():
    specifications=[
        ('sentiment_gpu','colab-gpu','koc-ai-gpu-report.from-colab.json','koc-ai-gpu-sentiment.from-colab.zip','7f933a47addc7e9968fc564d12d2391f619f1c4a4dfd2b9f65b769e8b3c3ba3f'),
        ('category_visobert_v1','colab-gpu-19','koc-ai-category-19-report.from-colab.json','koc-ai-category-19-model.from-colab.zip','cc0c1caec124631ed277efc1dad31804f35533d7138e401d23bce57c26dd60a5'),
        ('category_e5_v1','colab-gpu-19','koc-ai-category-19-comparison-report.from-colab.json','koc-ai-category-19-comparison.from-colab.zip','aea52a1e3d1a047bb3520e2c575053237df3336aad180c513f41933d9c65de61'),
        ('category_visobert_v2','colab-gpu-19-v2','koc-ai-category-19-v2-report.from-colab.json','koc-ai-category-19-v2-model.from-colab.zip','a31819aa6b7156abeba2cfb55c29e79aa71f40a653dc78ddf0cb956b834cf352'),
        ('category_tfidf_v2','colab-gpu-19-v2','koc-ai-category-19-v2-comparison-report.from-colab.json','koc-ai-category-19-v2-comparison.from-colab.zip',None),
    ]
    has_v3=(ROOT/'data/reports/ai-category-v3-deployment.json').exists()
    if has_v3:
        specifications.extend([
            ('category_visobert_v3','colab-gpu-19-v3','koc-ai-category-19-v3-report.from-colab.json','koc-ai-category-19-v3-model.from-colab.zip','cea3d8bcf5356732b23615ca66deeb4d0179d267b53ba0da922b3afb2b16dd3e'),
            ('category_tfidf_v3','colab-gpu-19-v3','koc-ai-category-19-v3-comparison-report.from-colab.json','koc-ai-category-19-v3-comparison.from-colab.zip','1d0fad31271caac6055aeef416c7d64f8ccd47e6a763cc87dc51e1851dae773d'),
        ])
    has_v4=has_v3 and (ROOT/'test-results/colab-gpu-19-v4/koc-ai-category-19-v4-model.from-colab.zip').exists()
    if has_v4:
        specifications.extend([
            ('category_visobert_v4','colab-gpu-19-v4','koc-ai-category-19-v4-report.from-colab.json','koc-ai-category-19-v4-model.from-colab.zip','09d17aae01744b09b729b8a0f48cb4daa3eb0ef040381f1ef1feeb1c7b318051'),
            ('category_tfidf_v4','colab-gpu-19-v4','koc-ai-category-19-v4-comparison-report.from-colab.json','koc-ai-category-19-v4-comparison.from-colab.zip','c9534f326ddfb3bf6b192d64ee816e26ca932359773db8b536f9dce9c48f9ed3'),
        ])
    for version,baseline,expected in [
        ('v5','e5','b91f2689eed5a2add707c12001faacee8873f19d9689230095474abd20195392'),
        ('v6','e5',None),
    ]:
        folder=f'colab-gpu-19-{version}';prefix=f'koc-ai-category-19-{version}'
        if not (ROOT/'test-results'/folder/(prefix+'-model.from-colab.zip')).exists():continue
        observed=ROOT/'.local'/f'colab-{version}-observed.json'
        hashes=json.loads(observed.read_text(encoding='utf-8'))['observed_colab_bundle_hashes']
        baseline_metadata=json.loads((ROOT/'test-results'/folder/f'{prefix}-comparison-report.from-colab.json').read_text(encoding='utf-8'))
        baseline='e5' if baseline_metadata['algorithm']=='frozen_multilingual_e5_logistic_head' else 'tfidf'
        for kind,key in [('model','visobert'),('comparison',baseline)]:
            bundle=ROOT/'test-results'/folder/f'{prefix}-{kind}.from-colab.zip'
            digest=hashlib.sha256(bundle.read_bytes()).hexdigest()
            if digest not in hashes:raise ValueError(f'{version} {kind}: hash absent from observed Colab output')
            if kind=='model' and expected and digest!=expected:raise ValueError('Unexpected GPU bundle')
            specifications.append((f'category_{key}_{version}',folder,
                f'{prefix}-'+('report' if kind=='model' else 'comparison-report')+'.from-colab.json',bundle.name,digest))
    experiments={}
    for key,folder,report_name,bundle_name,expected in specifications:
        folder=ROOT/'test-results'/folder;report=folder/report_name;bundle=folder/bundle_name
        metadata=json.loads(report.read_text(encoding='utf-8'));digest=hashlib.sha256(bundle.read_bytes()).hexdigest()
        if expected and digest!=expected:raise ValueError('Downloaded bundle differs from observed Colab checksum: '+key)
        with ZipFile(bundle) as archive:
            bundled=json.loads(archive.read('metadata.json')) if 'metadata.json' in archive.namelist() else json.loads(archive.read('content_category.json'))['metadata']
        if bundled!=metadata:raise ValueError('Report differs from bundled metadata: '+key)
        for split in ('validation','test'):
            verify_metrics(metadata['evaluation'][split])
            if 'majority_baseline' in metadata['evaluation'][split]:verify_metrics(metadata['evaluation'][split]['majority_baseline'])
        experiments[key]={'metadata':metadata,'bundle':str(bundle.relative_to(ROOT)),'bundle_sha256':digest,
                          'report_sha256':hashlib.sha256(report.read_bytes()).hexdigest(),'bundle_metadata_verified':True}
    # Colab's large V6 model bundles were generated and hashed in the live
    # notebook, while browser download of multiple files was blocked. Keep the
    # downloaded reports and observed runtime hashes as report-only evidence;
    # never mark these bundles as downloaded or deployable.
    folder=ROOT/'test-results/colab-gpu-19-v6';prefix='koc-ai-category-19-v6'
    model_report=folder/(prefix+'-report.from-colab.json')
    comparison_report=folder/(prefix+'-comparison-report.from-colab.json')
    if model_report.exists() and comparison_report.exists():
        observed=json.loads((ROOT/'.local/colab-v6-observed.json').read_text(encoding='utf-8'))
        hashes=observed['observed_colab_bundle_hashes']
        if len(hashes)!=2:raise ValueError('Expected two Colab output hashes, in the order emitted by the V6 training then comparison cells.')
        comparison=json.loads(comparison_report.read_text(encoding='utf-8'))
        baseline_key='category_e5_v6' if comparison['algorithm']=='frozen_multilingual_e5_logistic_head' else 'category_tfidf_v6'
        for key,path,digest in [('category_visobert_v6',model_report,hashes[0]),
                                (baseline_key,comparison_report,hashes[1])]:
            metadata=json.loads(path.read_text(encoding='utf-8'))
            for split in ('validation','test'):verify_metrics(metadata['evaluation'][split])
            experiments[key]={'metadata':metadata,'bundle':None,'bundle_sha256':digest,
                'report_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'bundle_metadata_verified':False,'colab_report_and_output_hash_observed':True,
                'deployment_artifact_downloaded':False}
    # Colab corrected the device description of the winning CPU TF-IDF
    # baseline. Verify all fitted arrays stayed identical to its first ZIP.
    folder=ROOT/'test-results/colab-gpu-19-v2'
    initial=folder/'koc-ai-category-19-v2-comparison.initial.zip'
    if hashlib.sha256(initial.read_bytes()).hexdigest()!='72404a4a6ffb6e70ba1eedac58e859846c735be2371be65485432cd92322af94':raise ValueError('Initial comparison checksum changed.')
    with ZipFile(initial) as archive:before=json.loads(archive.read('content_category.json'))
    with ZipFile(ROOT/experiments['category_tfidf_v2']['bundle']) as archive:after=json.loads(archive.read('content_category.json'))
    before.pop('metadata');after.pop('metadata')
    if before!=after:raise ValueError('Device reporting correction changed fitted arrays.')
    first=load_dataset(ROOT/'test-results/colab-gpu-19/approved-category-19.jsonl')
    second=load_dataset(folder/'approved-category-19.jsonl')
    for split in ('validation','test'):
        if {(r.koc_id,r.label,r.text) for r in first.subset(split)}!={(r.koc_id,r.label,r.text) for r in second.subset(split)}:
            raise ValueError('The held-out samples were changed between v1 and v2.')
    def report(name):return json.loads((ROOT/'data/reports'/name).read_text(encoding='utf-8'))
    result={'experiments':experiments,'dataset':report('ai-multisector-v2-approved.json'),
            'selection':report('ai-multisector-v2-selection.json'),'deployment':report('ai-category-v2-deployment.json'),
            'serving_verification':report('ai-category-v2-serving-verification.json'),
            'temporal_inventory':report('ai-seven-day-post-inventory.json'),
            'holdout_samples_and_creators_unchanged':True,'test_is_development_benchmark':True,
            'baseline_device_correction_kept_fitted_arrays':True,
            'privacy':'Metadata only. No corpus text, comments, contact fields, account credentials, signing private key or model weights.'}
    result['notebook_evidence']=report('ai-v2-notebook-evidence.json')
    result['live_verification']={name:report(filename) for name,filename in [
        ('business_http','ai-features-live-http.json'),('gpu_workflow_http','ai-gpu-workflow-live-http.json'),('browser','ai-features-live-ui.json')]}
    regression=ROOT/('test-results/ai-regression-20261220.xml' if has_v3 else 'test-results/ai-regression-20261216.xml')
    monitoring_qa=ROOT/'data/reports/ai-monitoring-live-qa.json'
    if monitoring_qa.exists():
        result['monitoring_live_verification']=report(monitoring_qa.name)
        regression=ROOT/'test-results/ai-monitoring-regression-20261220.xml'
    product_qa=ROOT/'data/reports/ai-marketing-product-live-qa.json'
    if product_qa.exists():
        product=report(product_qa.name)
        if product['page_errors'] or not product['real_supabase'] or not product['real_local_models'] or product['content_published']:
            raise ValueError('Product verification did not satisfy the live demo acceptance checks.')
        generated=[row for row in product['checks'] if row.get('kind') in ('caption','video_script')]
        if len(generated)!=2 or not all(row['actual_local_generation'] and row['edited_text_persisted'] and row['not_published'] for row in generated):
            raise ValueError('Both generated drafts must be edited and saved through the real web flow.')
        result['product_live_verification']={key:product[key] for key in (
            'checked_at','real_supabase','real_local_models','only_labelled_demo_campaign_modified',
            'content_published','checks','page_errors','writer','edited_draft_brand_check')}
        regression=ROOT/'test-results/ai-product-regression-20261225.xml'
    suites=ET.parse(regression).getroot().findall('testsuite')
    result['software_regression']={key:sum(int(s.get(key,0)) for s in suites) for key in ('tests','failures','errors','skipped')}
    result['software_regression']['scope']='apps/backend/tests and packages/ai_core/tests; software tests, not model accuracy'
    result['software_regression']['junit_path']=str(regression.relative_to(ROOT))
    if result['software_regression']['failures'] or result['software_regression']['errors']:raise ValueError('Regression suite is not clean.')
    if (ROOT/'data/reports/ai-multisector-v3-approved.json').exists():
        selection=report('ai-multisector-v3-selection.json')
        pending=load_dataset(ROOT/'test-results/colab-gpu-19-v3/approved-category-19.jsonl')
        for split in ('validation','test'):
            if {(r.koc_id,r.label,r.text) for r in pending.subset(split)}!={(r.koc_id,r.label,r.text) for r in second.subset(split)}:
                raise ValueError('Next iteration changed the development holdout.')
        result['next_iteration']={'approved_dataset':report('ai-multisector-v3-approved.json'),
            'selection':{key:value for key,value in selection.items() if key!='added'},
            'trained':False,'active_model_unchanged':True,
            'retraining_browser_fixture':report('ai-retraining-browser-fixture.json'),
            'retraining_live_readiness':report('ai-retraining-live-readiness.json'),
            'free_collection':[]}
        for batch in ('next','targeted'):
            rows=report(f'ai-free-expansion-{batch}.json')
            result['next_iteration']['free_collection'].append({'batch':batch,'attempted_urls':len(rows),
                'primary_responses_accepted':sum(r['status_code']==200 for r in rows),
                'previewable':sum(r['status']=='pending_review' for r in rows),'paid_provider_used':False})
    if has_v3:
        result['current_iteration']={'version':'v3','dataset':report('ai-multisector-v3-approved.json'),
            'selection':{k:v for k,v in report('ai-multisector-v3-selection.json').items() if k!='added'},
            'deployment':report('ai-category-v3-deployment.json'),'serving_verification':report('ai-category-v3-serving-verification.json'),
            'notebook_evidence':report('ai-v3-notebook-evidence.json'),'retraining_completed':report('ai-v3-retraining-completed.json'),
            'retraining_live_http':report('ai-retraining-live-http.json'),'roles_live_ui':report('ai-role-flow-live-ui.json'),
            'features_live_http':report('ai-features-live-http.json')}
        result['next_iteration']={'version':'v4','dataset':report('ai-multisector-v4-approved.json'),
            'selection':{k:v for k,v in report('ai-multisector-v4-selection.json').items() if k!='added'},'trained':False,
            'free_imports_20261220':{name:{'committed':sum(r['decision']=='commit' for r in report(f'ai-20261220-{name}-imports.json')),
                'cancelled':sum(r['decision']=='cancel' for r in report(f'ai-20261220-{name}-imports.json'))} for name in ('footwear','health')}}
    if has_v4:
        pending=load_dataset(ROOT/'test-results/colab-gpu-19-v4/approved-category-19.jsonl')
        for split in ('validation','test'):
            if {(r.koc_id,r.label,r.text) for r in pending.subset(split)}!={(r.koc_id,r.label,r.text) for r in second.subset(split)}:
                raise ValueError('V4 changed the development holdout.')
        result['trained_candidate_iteration']={**result['next_iteration'],'trained':True,
            'active':False,'cpu_serving_equivalence_verified':False,
            'activation_note':'Colab artifacts verified; v3 remains active pending CPU serving/source checks and an explicit activation decision.'}
        if (ROOT/'data/reports/ai-multisector-v5-approved.json').exists():
            next_data=load_dataset(ROOT/'test-results/colab-gpu-19-v5/approved-category-19.jsonl')
            for split in ('validation','test'):
                if {(r.koc_id,r.label,r.text) for r in next_data.subset(split)}!={(r.koc_id,r.label,r.text) for r in pending.subset(split)}:
                    raise ValueError('V5 changed the development holdout.')
            result['next_iteration']={'version':'v5','dataset':report('ai-multisector-v5-approved.json'),
                'selection':{k:v for k,v in report('ai-multisector-v5-selection.json').items() if k!='added'},
                'trained':False,'active_model_unchanged':True}
    # The serving model and latest collected dataset have independent lifecycles.
    # Preserve every run, including unsuccessful candidates, and verify all holdouts.
    iterations=[]
    for version in ('v1','v2','v3','v4','v5','v6'):
        dataset_file=ROOT/'data/reports'/f'ai-multisector-{version}-approved.json'
        if not dataset_file.exists():continue
        suffix='' if version=='v1' else '-'+version
        corpus=load_dataset(ROOT/f'test-results/colab-gpu-19{suffix}/approved-category-19.jsonl')
        for split in ('validation','test'):
            if {(r.koc_id,r.label,r.text) for r in corpus.subset(split)}!={(r.koc_id,r.label,r.text) for r in second.subset(split)}:
                raise ValueError(f'{version} changed the development holdout')
        key='category_visobert_'+version
        selection=ROOT/'data/reports'/f'ai-multisector-{version}-selection.json'
        iterations.append({'version':version,'dataset':report(dataset_file.name),'trained':key in experiments,
            'experiment_key':key if key in experiments else None,
            'selection':{k:v for k,v in report(selection.name).items() if k!='added'} if selection.exists() else {}})
    deployed=[]
    for iteration in iterations:
        path=ROOT/'data/reports'/f'ai-category-{iteration["version"]}-deployment.json'
        if path.exists():deployed.append((report(path.name).get('deployed_at',''),iteration,report(path.name)))
    _,active,deployment=max(deployed,key=lambda item:item[0])
    verification=report(f'ai-category-{active["version"]}-serving-verification.json')
    if verification['run_id']!=experiments[active['experiment_key']]['metadata']['run_id'] or verification['prediction_agreement']!=1 or not deployment.get('sources_verified',True):
        raise ValueError('Active serving evidence is inconsistent')
    result['active_category_key']=active['experiment_key']
    result['iterations']=[dict(row,active=row['version']==active['version']) for row in iterations]
    result['historical_iteration_v3']=result.get('current_iteration',{})
    result['current_iteration']={**active,'deployment':deployment,'serving_verification':verification,
        'roles_live_ui':report('ai-role-flow-live-ui.json')}
    result['latest_iteration']=iterations[-1]
    result['next_iteration']=dict(iterations[-1],active_model_unchanged=iterations[-1]['version']!=active['version'])
    result.pop('trained_candidate_iteration',None)
    for key,filename in [('v16_product_live_verification','ai-v16-product-live-qa.json'),
                         ('numeric_input_live_verification','number-inputs-live-qa.json')]:
        proof=report(filename)
        if proof['page_errors']:raise ValueError('Browser verification contains errors')
        result[key]=proof
    result['source_enrichment_20261225']={'new_reviewed_captions':22,'expired_train_rows_excluded':1,
        'paid_collection_used':False,'holdout_rows_changed':0,
        'language_audit':report('ai-vietnamese-caption-audit-reviewed-20261225.json')}
    regression=ROOT/'test-results/ai-v16-regression-20261225.xml'
    suites=ET.parse(regression).getroot().findall('testsuite')
    counts={key:sum(int(s.get(key,0)) for s in suites) for key in ('tests','failures','errors','skipped')}
    if counts['failures'] or counts['errors']:raise ValueError('Current regression suite is not clean')
    result['software_regression']={**counts,'scope':'apps/backend/tests and packages/ai_core/tests; software tests, not model accuracy',
        'junit_path':str(regression.relative_to(ROOT))}
    path=ROOT/'docs/reports/ai/experiments_19_industries.json'
    path.write_bytes(json.dumps(result,ensure_ascii=False,indent=2).encode('utf-8'))
    print(json.dumps({'experiments_verified':len(experiments),'holdouts_unchanged':True,'metadata_export':str(path)},indent=2))


if __name__=='__main__':main()
