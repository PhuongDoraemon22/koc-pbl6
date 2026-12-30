import base64
from datetime import UTC,datetime,timedelta
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from packages.ai_core.attestation import SignedSnapshotVerifier,canonical
from packages.ai_core.datasets import Dataset,DatasetError,Sample


def approval(*,issued=None,expires=None):
    dataset=Dataset({'name':'Fixture only','version':'v1','task':'content_category','snapshot_digest':'a'*64},
                    (Sample(str(uuid4()),'Caption giả lập chỉ cho unit test','Ngành A','train',str(uuid4()),{}),),'b'*64)
    now=datetime.now(UTC);key=Ed25519PrivateKey.generate()
    payload={'schema':'koc-ai-training-approval-v1','task':'content_category','dataset_id':str(uuid4()),
             'snapshot_digest':dataset.manifest['snapshot_digest'],'content_sha256':dataset.content_sha256,
             'file_sha256':dataset.file_sha256,'issued_at':(issued or now-timedelta(seconds=5)).isoformat(),
             'expires_at':(expires or now+timedelta(minutes=30)).isoformat()}
    receipt={'payload':payload,'signature':base64.b64encode(key.sign(canonical(payload))).decode()}
    public=base64.b64encode(key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).decode()
    return dataset,receipt,public


def test_attestation_records_offline_scope_without_claiming_live_colab_access():
    data,receipt,public=approval()
    result=SignedSnapshotVerifier(receipt,public).verify(data,receipt['payload']['dataset_id'])
    assert result['method']=='signed_backend_preflight_not_live_colab_query'
    assert result['deployment_requires_live_reverification'] is True


def test_attestation_rejects_tampered_approval_signature():
    _,receipt,public=approval();receipt['payload']['snapshot_digest']='f'*64
    with pytest.raises(DatasetError,match='Invalid signed'):SignedSnapshotVerifier(receipt,public)


@pytest.mark.parametrize('case',['expired','future','too_long'])
def test_signed_but_stale_future_or_unbounded_approval_is_rejected(case):
    now=datetime.now(UTC)
    issued,expires={'expired':(now-timedelta(hours=1),now-timedelta(seconds=1)),
                    'future':(now+timedelta(minutes=2),now+timedelta(minutes=30)),
                    'too_long':(now-timedelta(minutes=1),now+timedelta(hours=3))}[case]
    data,receipt,public=approval(issued=issued,expires=expires)
    with pytest.raises(DatasetError,match='expired or invalid'):SignedSnapshotVerifier(receipt,public).verify(data,receipt['payload']['dataset_id'])


def test_approval_cannot_be_reused_for_another_dataset_or_file():
    data,receipt,public=approval();verifier=SignedSnapshotVerifier(receipt,public)
    with pytest.raises(DatasetError,match='differs'):verifier.verify(data,str(uuid4()))
    changed=Dataset(data.manifest,data.samples,'c'*64)
    with pytest.raises(DatasetError,match='differs'):verifier.verify(changed,receipt['payload']['dataset_id'])


def test_approval_is_not_changed_by_mutating_a_previously_verified_input():
    data,receipt,public=approval();identifier=receipt['payload']['dataset_id']
    verifier=SignedSnapshotVerifier(receipt,public)
    receipt['payload']['dataset_id']=str(uuid4())
    exposed=verifier.payload;exposed['content_sha256']='0'*64
    assert verifier.verify(data,identifier)['status']=='attested_file_matches'
