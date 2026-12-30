"""Local-only ViSoBERT inference from explicitly installed safetensors.

Web requests cannot supply paths, download weights, enable remote code, or load
pickle. Large checkpoints are installed separately by the operator CLI.
"""
import hashlib
import json
import re
import threading
from pathlib import Path

import numpy as np

from .portable import ArtifactError,SAFE_ID
from .vietnamese import normalize_text,redact_contact

SCHEMA='koc-ai-transformer-reference-v1'
CHECKPOINT_FILES={'config.json','model.safetensors','special_tokens_map.json','tokenizer_config.json','sentencepiece.bpe.model'}


class TransformerClassifier:
    def __init__(self,artifact):
        try:
            metadata=artifact['metadata'];labels=metadata['labels'];files=artifact['checkpoint_files']
            if artifact.get('schema')!=SCHEMA or metadata.get('base_model')!='uitnlp/visobert' or metadata.get('base_revision')!='80164d176be1df83c1c6ded102ae222efa10d6fb':
                raise ArtifactError('Checkpoint Transformer chưa được hỗ trợ.')
            if metadata.get('task') not in ('sentiment','content_category') or not SAFE_ID.fullmatch(metadata['run_id']):
                raise ArtifactError('Tác vụ/phiên bản Transformer không hợp lệ.')
            if metadata.get('preprocessing')!='vi-social-nfc-contact-mask-v2' or not isinstance(labels,list) or not 2<=len(labels)<=30 or len(set(labels))!=len(labels) or any(not isinstance(x,str) or not 1<=len(x)<=100 for x in labels):
                raise ArtifactError('Bộ nhãn hoặc chuẩn hóa Transformer không hợp lệ.')
            if metadata['task']=='sentiment' and set(labels)!={'negative','neutral','positive'}:
                raise ArtifactError('Model cảm xúc cần đủ ba lớp.')
            if not isinstance(files,dict) or set(files)!=CHECKPOINT_FILES or any(not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value) for value in files.values()):
                raise ArtifactError('Danh sách/checksum checkpoint Transformer không hợp lệ.')
        except (KeyError,TypeError,AttributeError):
            raise ArtifactError('Artifact Transformer thiếu thông tin.') from None
        self.metadata=metadata;self.files=files;self.classes_=np.asarray(labels)
        self.root=None;self.directory=None;self._fingerprint=None;self._model=None;self._tokenizer=None;self._lock=threading.RLock()

    def bind(self,root):
        self.root=Path(root).resolve()
        self.directory=self.root/'transformers'/self.metadata['task']/self.metadata['run_id']
        self.ensure_ready()
        return self

    def ensure_ready(self):
        if self.root is None or self.directory is None or not self.directory.resolve().is_relative_to(self.root):
            raise ArtifactError('Chưa chỉ định kho checkpoint trên máy chủ.')
        fingerprint=[]
        for name in sorted(self.files):
            path=self.directory/name
            if not path.is_file() or not path.resolve().is_relative_to(self.directory.resolve()):
                raise ArtifactError('Thiếu checkpoint Transformer local; chạy lệnh cài model GPU trên máy chủ.')
            stat=path.stat();limit=600*1024*1024 if name=='model.safetensors' else 5*1024*1024
            if not 0<stat.st_size<=limit:raise ArtifactError('Kích thước checkpoint Transformer không hợp lệ.')
            fingerprint.append((name,stat.st_size,stat.st_mtime_ns))
        fingerprint=tuple(fingerprint)
        if fingerprint!=self._fingerprint:
            for name in self.files:
                digest=hashlib.sha256()
                with (self.directory/name).open('rb') as stream:
                    for part in iter(lambda:stream.read(1024*1024),b''):digest.update(part)
                if digest.hexdigest()!=self.files[name]:raise ArtifactError('Checksum checkpoint Transformer không khớp.')
            config=json.loads((self.directory/'config.json').read_text(encoding='utf-8'))
            expected={'model_type':'xlm-roberta','architectures':['XLMRobertaForSequenceClassification'],'hidden_size':768,'num_hidden_layers':12,
                      'num_attention_heads':12,'intermediate_size':3072,'vocab_size':15004,'max_position_embeddings':514}
            if any(config.get(key)!=value for key,value in expected.items()) or config.get('auto_map') or config.get('id2label')!={str(i):str(label) for i,label in enumerate(self.classes_)}:
                raise ArtifactError('Kiến trúc checkpoint không khớp model đã hỗ trợ.')
            self._fingerprint=fingerprint
        return True

    def _load(self):
        with self._lock:
            self.ensure_ready()
            if self._model is None:
                try:
                    import torch
                    import transformers.utils.import_utils as transformer_import_utils
                    # This service only uses text models. Skip the optional vision
                    # integration so an unrelated/mismatched torchvision build cannot
                    # abort CPU XLM-R inference during model import.
                    if getattr(transformer_import_utils, "_torchvision_available", False):
                        transformer_import_utils._torchvision_available = False
                    from transformers import XLMRobertaForSequenceClassification,XLMRobertaTokenizer
                except ImportError:
                    raise ArtifactError('Thiếu thư viện suy luận model GPU; cài requirements-transformer.txt trên máy chủ.') from None
                torch.set_num_threads(2)
                self._tokenizer=XLMRobertaTokenizer.from_pretrained(str(self.directory),local_files_only=True)
                self._model=XLMRobertaForSequenceClassification.from_pretrained(str(self.directory),local_files_only=True,use_safetensors=True,attn_implementation='eager')
                self._model.eval()

    def predict_proba(self,texts):
        texts=list(texts)
        if not texts:return np.empty((0,len(self.classes_)))
        self._load()
        import torch
        result=[]
        with self._lock,torch.inference_mode():
            for start in range(0,len(texts),16):
                values=[normalize_text(redact_contact(value)) for value in texts[start:start+16]]
                inputs=self._tokenizer(values,padding='max_length',max_length=128,truncation=True,return_tensors='pt')
                result.extend(self._model(**inputs).logits.float().softmax(-1).cpu().numpy())
        return np.asarray(result)
