"""Install verified public GGUF weights and the official Windows CPU runtime."""
import hashlib,json,os,subprocess,zipfile
from pathlib import Path
from apps.backend.app.core.config import ROOT

MODEL='unsloth/Qwen3-4B-Instruct-2507-GGUF'
REVISION='a06e946bb6b655725eafa393f4a9745d460374c9'
WEIGHTS='Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
WEIGHTS_SHA='3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597'
RUNTIME_TAG='b13708'
RUNTIME_SHA='5c2bda405827d5008c9ad68ef8bedfe6f562dd5f79974b495f0dbd98ff09da2b'


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def download(url,path,expected):
    if path.exists() and digest(path)==expected:return
    partial=path.with_suffix(path.suffix+'.part')
    subprocess.run(['curl.exe','--fail','--location','--silent','--show-error','--connect-timeout','20','--max-time','900',
        '--output',str(partial),url],check=True,timeout=920)
    if digest(partial)!=expected:raise ValueError('Official artifact checksum mismatch')
    partial.replace(path)


def main():
    if os.name!='nt':raise RuntimeError('This installer targets the project Windows CPU server.')
    folder=ROOT/'data/models/writer/local';folder.mkdir(parents=True,exist_ok=True)
    runtime=folder/'runtime';runtime.mkdir(exist_ok=True)
    archive=folder/'llama-runtime.zip'
    download(f'https://github.com/ggml-org/llama.cpp/releases/download/{RUNTIME_TAG}/llama-{RUNTIME_TAG}-bin-win-cpu-x64.zip',archive,RUNTIME_SHA)
    paths=[]
    with zipfile.ZipFile(archive) as zipped:
        if sum(i.file_size for i in zipped.infolist())>300*1024*1024:raise ValueError('Unexpected CPU runtime size')
        for entry in zipped.infolist():
            if entry.filename.lower().endswith('.exe') and Path(entry.filename).name!='llama-completion.exe':continue
            target=(runtime/entry.filename).resolve()
            if not target.is_relative_to(runtime.resolve()) or (entry.external_attr>>16)&0o170000==0o120000:raise ValueError('Unsafe runtime member')
            if entry.is_dir():target.mkdir(parents=True,exist_ok=True);continue
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(zipped.read(entry));paths.append(target)
    executable=next(p for p in paths if p.name=='llama-completion.exe')
    weights=folder/WEIGHTS
    download(f'https://huggingface.co/{MODEL}/resolve/{REVISION}/{WEIGHTS}',weights,WEIGHTS_SHA)
    manifest={'model':MODEL,'revision':REVISION,'runtime':'llama.cpp','runtime_version':RUNTIME_TAG,'mode':'completion','quantization':'Q4_K_M',
        'runtime_archive_sha256':RUNTIME_SHA,'executable':executable.relative_to(folder).as_posix(),'weights':WEIGHTS,
        'files_sha256':{p.relative_to(folder).as_posix():digest(p) for p in [*paths,weights]},
        'license':'Apache-2.0','fine_tuned_by_project':False,'source_url':f'https://huggingface.co/{MODEL}'}
    (folder/'ready.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({'model':MODEL,'revision':REVISION,'runtime':RUNTIME_TAG,'quantization':'Q4_K_M','ready':True,'credentials_sent':False}))


if __name__=='__main__':main()
