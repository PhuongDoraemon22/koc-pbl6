import pytest

from packages.ai_core.portable import ArtifactError,load_pipeline
from packages.ai_core.transformer_runtime import CHECKPOINT_FILES,SCHEMA


def reference():
    return {'schema':SCHEMA,'metadata':{'task':'sentiment','run_id':'safe-v1','base_model':'uitnlp/visobert',
             'base_revision':'80164d176be1df83c1c6ded102ae222efa10d6fb','preprocessing':'vi-social-nfc-contact-mask-v2',
             'labels':['negative','neutral','positive']},'checkpoint_files':{name:'a'*64 for name in CHECKPOINT_FILES}}


def test_reference_without_local_files_cannot_trigger_model_download(tmp_path):
    model=load_pipeline(reference())
    with pytest.raises(ArtifactError,match='checkpoint Transformer local'):model.bind(tmp_path)


@pytest.mark.parametrize('change',['arbitrary_model','path_traversal','bad_labels','unsafe_version'])
def test_transformer_reference_rejects_untrusted_models_and_paths(change):
    artifact=reference()
    if change=='arbitrary_model':artifact['metadata']['base_model']='untrusted/execute-remote-code'
    elif change=='path_traversal':artifact['checkpoint_files']['../../private.json']='a'*64
    elif change=='bad_labels':artifact['metadata']['labels']=['negative','positive']
    else:artifact['metadata']['run_id']='../../private'
    with pytest.raises(ArtifactError):load_pipeline(artifact)
