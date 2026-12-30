"""Install a reviewed GPU checkpoint safely, then produce its small registry ZIP.

Does not authenticate or activate; deploy_ai_models handles those separately.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
from zipfile import ZipFile

from apps.backend.app.core.config import ROOT,Settings
from packages.ai_core.portable import write_bundle,json_bytes
from packages.ai_core.runtime import ModelStore
from packages.ai_core.transformer_runtime import CHECKPOINT_FILES,TransformerClassifier,SCHEMA


def install(bundle,root,*,expected_sha256):
    bundle=Path(bundle);root=Path(root).resolve()
    with bundle.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if digest!=expected_sha256:raise ValueError('ZIP differs from the observed Colab checksum')
    with ZipFile(bundle) as archive:
        names=set(archive.namelist())
        expected={'metadata.json','history.json','test_predictions.json'}|{'checkpoint/'+name for name in CHECKPOINT_FILES}
        if names!=expected or len(names)!=len(archive.infolist()) or sum(i.file_size for i in archive.infolist())>650*1024*1024:
            raise ValueError('Unexpected files or excessive uncompressed GPU checkpoint size')
        for info in archive.infolist():
            if (info.external_attr>>16)&0o170000==0o120000:raise ValueError('Symlink in checkpoint archive')
        original=json.loads(archive.read('metadata.json'))
        if original.get('training_environment')!='google_colab' or original.get('training_device')!='cuda' or original.get('quality_tier')!='pilot':
            raise ValueError('Expected an observed Colab CUDA pilot experiment')
        source_kind=original['datasets'][0].get('kind') or original['datasets'][0].get('data_kind')
        if source_kind not in ('approved_snapshot','public_research_dataset'):raise ValueError('Unsupported training source kind')
        metadata={**original,'runtime':'koc-ai-v1','data_kind':source_kind,
                  'datasets':[{**source,'kind':source.get('kind') or source.get('data_kind')} for source in original['datasets']],
                  'gpu_bundle_sha256':digest,'source_experiment_runtime':original['runtime']}
        artifact={'schema':SCHEMA,'metadata':metadata,'checkpoint_files':original['checkpoint_files_sha256']}
        checked=TransformerClassifier(artifact)
        directory=root/'transformers'/metadata['task']/metadata['run_id']
        if not directory.resolve().is_relative_to(root):raise ValueError('Unsafe checkpoint directory')
        if directory.exists():checked.bind(root)
        else:
            temporary=directory.with_name(directory.name+'.installing')
            if temporary.exists():raise ValueError('Incomplete previous install; inspect before retrying')
            temporary.mkdir(parents=True)
            try:
                for name,expected_digest in artifact['checkpoint_files'].items():
                    hasher=hashlib.sha256()
                    with archive.open('checkpoint/'+name) as source,(temporary/name).open('wb') as target:
                        for part in iter(lambda:source.read(1024*1024),b''):hasher.update(part);target.write(part)
                    if hasher.hexdigest()!=expected_digest:raise ValueError('Colab file hash mismatch: '+name)
                for attempt in range(3):
                    try:temporary.rename(directory);break
                    except PermissionError:
                        if attempt==2:raise
                        time.sleep(.2)
                checked.bind(root)
            except Exception:
                # Preserve an incomplete directory for inspection; never delete
                # a path computed from an untrusted archive as an error handler.
                raise
        ModelStore(root).install(artifact,hashlib.sha256(json_bytes(artifact)).hexdigest())
        destination=bundle.with_name('koc-ai-gpu-registry.zip')
        write_bundle([artifact],destination)
        return {'registry_bundle':str(destination),'checkpoint_directory':str(directory),'run_id':metadata['run_id'],'gpu_bundle_sha256':digest,
                'test_accuracy':metadata['evaluation']['test']['accuracy'],'test_macro_f1':metadata['evaluation']['test']['macro_f1']}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('bundle',type=Path);parser.add_argument('--sha256',required=True)
    args=parser.parse_args();settings=Settings.load()
    print(json.dumps(install(args.bundle,ROOT/settings.model_registry_dir,expected_sha256=args.sha256),ensure_ascii=False,indent=2))
