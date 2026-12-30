"""Verify a short-lived backend approval receipt without account credentials.

The public verification key is pinned in the project-generated notebook. This
proves the uploaded file matches the backend preflight check; it is not a live
Supabase query. Deployment must independently recheck dataset revocation.
"""
import base64,json
from datetime import UTC,datetime,timedelta
from .datasets import DatasetError


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


class SignedSnapshotVerifier:
    def __enter__(self):return self
    def __exit__(self,*args):pass

    def __init__(self,receipt,public_key):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
        try:
            self._signed_payload=canonical(receipt['payload'])
            Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key,validate=True)).verify(
                base64.b64decode(receipt['signature'],validate=True),self._signed_payload)
        except (ValueError,KeyError,TypeError,InvalidSignature):
            raise DatasetError('Invalid signed training approval receipt.') from None

    @property
    def payload(self):
        # Callers cannot change the checked claim by mutating the input dict or
        # a returned object after signature verification.
        return json.loads(self._signed_payload)

    def verify(self,dataset,dataset_id):
        value=self.payload
        try:
            issued=datetime.fromisoformat(value['issued_at']);expires=datetime.fromisoformat(value['expires_at'])
            if issued.tzinfo is None or expires.tzinfo is None:raise ValueError
            now=datetime.now(UTC)
            if not issued-timedelta(seconds=30)<=now<=expires or not timedelta(0)<expires-issued<=timedelta(hours=2):raise ValueError
        except (KeyError,ValueError,TypeError):
            raise DatasetError('Training approval receipt has expired or invalid timestamps.') from None
        if value.get('schema')!='koc-ai-training-approval-v1' or value.get('task')!='content_category':
            raise DatasetError('Unexpected training approval scope.')
        expected={'dataset_id':str(dataset_id),'snapshot_digest':dataset.manifest.get('snapshot_digest'),
                  'content_sha256':dataset.content_sha256,'file_sha256':dataset.file_sha256}
        if any(value.get(k)!=v for k,v in expected.items()):raise DatasetError('Uploaded dataset differs from the approved preflight file.')
        return {**expected,'status':'attested_file_matches','method':'signed_backend_preflight_not_live_colab_query',
                'backend_checked_at':value['issued_at'],'verified_at':now.isoformat(),'expires_at':value['expires_at'],
                'deployment_requires_live_reverification':True}
