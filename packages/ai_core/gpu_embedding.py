"""Frozen E5 feature extraction on Colab CUDA, with the serving chunk policy.

Only the Logistic Regression head is fitted. This is not encoder fine-tuning.
Before deployment, compare the exported probe vectors against the pinned ONNX
serving encoder; a declared serving fingerprint alone is not that comparison.
"""
import numpy as np
from .vietnamese import chunks,normalize_text

MODEL='intfloat/multilingual-e5-small'
REVISION='614241f622f53c4eeff9890bdc4f31cfecc418b3'


class CudaE5Encoder:
    model_name=MODEL

    def __init__(self,serving_fingerprint):
        import torch
        from transformers import AutoModel,AutoTokenizer
        if 'google.colab' not in __import__('sys').modules or not torch.cuda.is_available():
            raise RuntimeError('This feature-extraction experiment requires Google Colab CUDA.')
        self.torch=torch;self.fingerprint=serving_fingerprint
        self.tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
        self.model=AutoModel.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,weights_only=True,attn_implementation='eager').to('cuda').eval()
        for parameter in self.model.parameters():parameter.requires_grad_(False)
        self.cache={}

    def embeddings(self,texts):
        missing=list(dict.fromkeys(normalize_text(t) for t in texts if normalize_text(t) not in self.cache))
        pieces=[];groups=[]
        for text in missing:
            group=chunks(text,limit=8) or [''];groups.append((text,len(group)));pieces.extend('query: '+p for p in group)
        vectors=[]
        with self.torch.inference_mode():
            for start in range(0,len(pieces),16):
                encoded=self.tokenizer(pieces[start:start+16],padding=True,truncation=True,max_length=512,return_tensors='pt').to('cuda')
                hidden=self.model(**encoded).last_hidden_state
                mask=encoded['attention_mask'].unsqueeze(-1)
                mean=(hidden*mask).sum(1)/mask.sum(1)
                vectors.extend(self.torch.nn.functional.normalize(mean,p=2,dim=1).cpu().numpy())
        index=0
        for text,n in groups:
            vector=np.mean(vectors[index:index+n],axis=0);index+=n
            self.cache[text]=vector/max(float(np.linalg.norm(vector)),1e-9)
        return np.asarray([self.cache[normalize_text(t)] for t in texts])

    def status(self):return {'ready':True,'fingerprint':self.fingerprint,'feature_runtime':'pytorch_cuda','serving_runtime':'fastembed_onnx_requires_probe_verification'}
