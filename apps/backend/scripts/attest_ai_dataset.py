"""Verify an approved snapshot locally; sign a short-lived Colab training receipt.

Only the receipt and public key are copied to the upload folder. Admin login
and the signing private key stay on this machine. Deployment still verifies
the snapshot's current status separately.
"""
import argparse,base64,json
from datetime import UTC,datetime,timedelta
from getpass import getpass
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from apps.backend.app.core.config import ROOT,Settings
from packages.ai_core.attestation import canonical
from packages.ai_core.datasets import load_dataset
from packages.ai_core.remote import ApprovedDatasetClient


def attest(dataset_path,output,*,account_file=None,key_path=None,access_token=None):
    dataset_path,output=Path(dataset_path),Path(output)
    dataset=load_dataset(dataset_path);dataset_id=dataset.manifest['dataset_id']
    settings=Settings.load()
    email=password=None
    if access_token:
        if account_file:raise ValueError('Use only the caller token or an explicit local account file.')
    elif account_file:
        accounts=json.loads(Path(account_file).read_text(encoding='utf-8'))['accounts']
        admin=next(a for a in accounts if a['role']=='system_admin')
        email,password=admin['email'],admin['password']
    else:
        email=getpass('Email Admin (local only): ')
        password=getpass('Admin password (local only): ')
    try:
        with ApprovedDatasetClient(settings.supabase_url,settings.publishable_key) as client:
            if access_token:client.authenticate(access_token=access_token)
            else:client.authenticate(email=email,password=password)
            verification=client.verify(dataset,dataset_id)
    finally:
        email=password=None
    key_path=Path(key_path or ROOT/'.local/ai-training-attestation-key.pem').resolve()
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    if key_path.is_relative_to(output):
        raise ValueError('The signing private key must stay outside the upload directory.')
    if key_path.exists():
        key=serialization.load_pem_private_key(key_path.read_bytes(),password=None)
        if not isinstance(key,Ed25519PrivateKey):raise ValueError('Expected an Ed25519 signing key.')
    else:
        key_path.parent.mkdir(parents=True,exist_ok=True);key=Ed25519PrivateKey.generate()
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    now=datetime.now(UTC)
    payload={'schema':'koc-ai-training-approval-v1','task':'content_category','dataset_id':dataset_id,
        'snapshot_digest':dataset.manifest['snapshot_digest'],'content_sha256':dataset.content_sha256,
        'file_sha256':dataset.file_sha256,'issued_at':now.isoformat(),'expires_at':(now+timedelta(hours=1)).isoformat()}
    receipt={'payload':payload,'signature':base64.b64encode(key.sign(canonical(payload))).decode()}
    public={'public_key':base64.b64encode(key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).decode()}
    (output/'training-approval.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'approval-public-key.json').write_text(json.dumps(public,indent=2),encoding='utf-8')
    return {'dataset_id':dataset_id,'live_preflight_verified':verification['status']=='ready',
        'expires_at':payload['expires_at'],'account_credentials_uploaded':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset',type=Path);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--account-file',type=Path,help='Explicit local account file; never included in uploads.')
    parser.add_argument('--key-path',type=Path)
    args=parser.parse_args();print(json.dumps(attest(args.dataset,args.output,account_file=args.account_file,key_path=args.key_path),indent=2))

if __name__=='__main__':main()
