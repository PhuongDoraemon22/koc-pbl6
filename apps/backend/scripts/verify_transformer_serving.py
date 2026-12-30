"""Compare installed CPU inference with every held-out Colab CUDA prediction."""
import argparse,hashlib,json,time
from pathlib import Path
from zipfile import ZipFile

from apps.backend.app.core.config import ROOT,Settings
from packages.ai_core.datasets import load_dataset
from packages.ai_core.runtime import ModelStore


def verify(bundle,dataset_path,*,expected_sha256,root):
    bundle=Path(bundle)
    with bundle.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if digest!=expected_sha256:raise ValueError('Checkpoint bundle checksum differs from Colab evidence.')
    with ZipFile(bundle) as archive:
        metadata=json.loads(archive.read('metadata.json'));expected=json.loads(archive.read('test_predictions.json'))
    dataset=load_dataset(Path(dataset_path));rows={row.id:row for row in dataset.subset('test')}
    source=metadata['datasets'][0]
    if (metadata['task']!='content_category' or source['id']!=dataset.manifest['dataset_id']
            or source['content_sha256']!=dataset.content_sha256 or source['snapshot_digest']!=dataset.manifest['snapshot_digest']):
        raise ValueError('Checkpoint and approved snapshot differ.')
    if not expected or len(expected)!=len(rows) or {row['id'] for row in expected}!=set(rows):raise ValueError('Prediction IDs do not cover the exact test split.')
    start=time.perf_counter();store=ModelStore(root)
    actual=store.predict('content_category',metadata['run_id'],[rows[row['id']].text for row in expected])
    agreement=sum(a['label']==e['predicted'] for a,e in zip(actual,expected))/len(expected)
    difference=max(abs(a['probabilities'][label]-e['probabilities'][label]) for a,e in zip(actual,expected) for label in metadata['labels'])
    if agreement!=1 or difference>=.025:raise ValueError('CPU predictions differ materially from Colab GPU output; do not deploy.')
    return {'task':'content_category','run_id':metadata['run_id'],'bundle_sha256':expected_sha256,'dataset_id':source['id'],
            'samples':len(expected),'selection':'entire original held-out test, no resampling','server_device':'cpu',
            'colab_device':metadata['hardware']['gpu_name'],'prediction_agreement':agreement,'maximum_probability_difference':difference,
            'checkpoint_verified':True,'is_new_accuracy_benchmark':False,'elapsed_seconds':time.perf_counter()-start}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle',type=Path);parser.add_argument('dataset',type=Path)
    parser.add_argument('--sha256',required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();settings=Settings.load()
    result=verify(args.bundle,args.dataset,expected_sha256=args.sha256,root=ROOT/settings.model_registry_dir)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
