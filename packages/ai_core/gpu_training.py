"""Real CUDA fine-tuning of Vietnamese ViSoBERT, separate from CPU pilots.

Imports torch/Transformers only inside training. No credentials are embedded.
The selected checkpoint is evaluated on test once, after validation selection.
"""
import argparse
import hashlib
import json
import math
import random
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

MODEL_NAME = 'uitnlp/visobert'
MODEL_REVISION = '80164d176be1df83c1c6ded102ae222efa10d6fb'
SPLITS = ('train', 'validation', 'test')


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def read_rows(path, task, expected_labels=None):
    """Validate approved category exports or the sourced sentiment JSON."""
    from .vietnamese import normalize_text, redact_contact
    path = Path(path)
    if task == 'content_category':
        from .datasets import parse_jsonl
        dataset = parse_jsonl(path.read_bytes())
        rows = [row.export_record() for row in dataset.samples]
        source = {'kind':'approved_snapshot','id':dataset.manifest['dataset_id'],
                  'snapshot_digest':dataset.manifest['snapshot_digest'],'content_sha256':dataset.content_sha256}
    elif task == 'sentiment':
        data = json.loads(path.read_text(encoding='utf-8'))
        if data.get('task') != task or data.get('data_kind') not in ('public_research_dataset', 'reviewed_koc_comments'):
            raise ValueError('Cần dataset cảm xúc có nguồn/nhãn thật, không dùng dữ liệu tổng hợp.')
        rows = data['rows']
        source = {key:data.get(key) for key in ('data_kind','source_url','license_note','annotation','removed_duplicates','limitations')}
        source['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    else:
        raise ValueError('Unsupported GPU classification task')
    labels = sorted({row['label'] for row in rows})
    if expected_labels is not None and set(labels) != set(expected_labels):
        raise ValueError('Dataset chưa đủ toàn bộ ngành mục tiêu; không chạy model thiếu lớp rồi báo đủ ngành.')
    if task == 'sentiment' and set(labels) != {'negative','neutral','positive'}:
        raise ValueError('Cần đủ ba nhãn cảm xúc.')
    seen, groups = set(), {}
    for row in rows:
        text = normalize_text(redact_contact(row['text']))
        digest = hashlib.sha256(text.encode()).hexdigest()
        if not text or digest in seen or row['split'] not in SPLITS:
            raise ValueError('Dữ liệu rỗng/trùng hoặc split không hợp lệ.')
        seen.add(digest)
        group = row.get('koc_id') or row.get('group_id')
        if group:
            if group in groups and groups[group] != row['split']:
                raise ValueError('Rò rỉ KOC/group giữa các tập.')
            groups[group] = row['split']
    parts = {s:[row for row in rows if row['split'] == s] for s in SPLITS}
    if any(set(row['label'] for row in part) != set(labels) for part in parts.values()):
        raise ValueError('Mọi lớp phải có mặt ở train, validation và test trong lượt GPU mới.')
    if any(n < 5 for n in Counter(row['label'] for row in parts['train']).values()):
        raise ValueError('Mỗi lớp cần ít nhất năm mẫu train có nguồn.')
    return parts, labels, source


def verify_category_source(path, verifier, dataset_id):
    if verifier is None or not dataset_id:
        raise ValueError('Category training requires verification of the approved Supabase snapshot or its signed backend preflight receipt.')
    from .datasets import parse_jsonl
    return verifier.verify(parse_jsonl(Path(path).read_bytes()), dataset_id)


def train(path, output, *, task='sentiment', epochs=5, learning_rate=2e-5, expected_labels=None, verifier=None, dataset_id=None):
    import numpy as np
    import torch
    import transformers
    from safetensors.torch import load_file
    from sklearn.dummy import DummyClassifier
    from torch.utils.data import DataLoader, TensorDataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup
    from .training import evaluate
    from .vietnamese import normalize_text, redact_contact

    if 'google.colab' not in __import__('sys').modules:
        raise RuntimeError('Lượt này phải thực thi trong Google Colab; local chỉ dùng kiểm thử hợp đồng dữ liệu.')
    if not torch.cuda.is_available():
        raise RuntimeError('Chưa có GPU CUDA. Chọn Runtime → Change runtime type → T4 GPU; không chuyển ngầm sang CPU.')
    if not 1 <= epochs <= 10 or not 1e-6 <= learning_rate <= 1e-3:
        raise ValueError('Cấu hình train ngoài giới hạn.')
    random.seed(42); np.random.seed(42); torch.manual_seed(42); torch.cuda.manual_seed_all(42)
    torch.backends.cudnn.benchmark = False
    started = datetime.now(UTC).isoformat(); wall_start = time.perf_counter()
    device = torch.device('cuda')
    gpu = torch.cuda.get_device_properties(0)
    hardware = {'gpu_name':torch.cuda.get_device_name(0),'gpu_memory_bytes':gpu.total_memory,
                'cuda_version':torch.version.cuda,'torch_version':torch.__version__}
    print(json.dumps({'task':task,'hardware':hardware,'started_at':started},ensure_ascii=False),flush=True)
    parts, labels, source = read_rows(path, task, expected_labels)
    verification = verify_category_source(path, verifier, dataset_id) if task == 'content_category' else None
    # The revision is recorded before loading; every file uses this same commit.
    revision = MODEL_REVISION
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, revision=revision, use_fast=False, trust_remote_code=False)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, revision=revision, num_labels=len(labels),
        id2label=dict(enumerate(labels)),label2id={label:i for i,label in enumerate(labels)},
        trust_remote_code=False, weights_only=True).to(device)
    label_ids = {label:i for i,label in enumerate(labels)}
    y = {s:[row['label'] for row in part] for s,part in parts.items()}
    tensors = {}
    # Test tokenization is deferred until after checkpoint selection.
    def encode(split):
        texts = [normalize_text(redact_contact(row['text'])) for row in parts[split]]
        encoded = tokenizer(texts, padding='max_length',truncation=True,max_length=128,return_tensors='pt')
        targets = torch.tensor([label_ids[row['label']] for row in parts[split]],dtype=torch.long)
        tensors[split] = TensorDataset(encoded['input_ids'],encoded['attention_mask'],targets)
    encode('train'); encode('validation')
    counts = np.asarray([Counter(y['train'])[label] for label in labels],dtype=float)
    class_weights = np.sqrt(len(y['train'])/(len(labels)*counts))
    criterion = torch.nn.CrossEntropyLoss(weight=torch.tensor(class_weights,dtype=torch.float32,device=device))
    batch_size, accumulation = 16, 2
    loader = DataLoader(tensors['train'],batch_size=batch_size,shuffle=True,generator=torch.Generator().manual_seed(42))
    optimizer = torch.optim.AdamW(model.parameters(),lr=learning_rate,weight_decay=.01)
    updates_per_epoch = math.ceil(len(loader)/accumulation)
    total_updates = epochs*updates_per_epoch
    scheduler = get_linear_schedule_with_warmup(optimizer,num_warmup_steps=math.ceil(total_updates*.1),num_training_steps=total_updates)
    scaler = torch.amp.GradScaler('cuda')
    run_id = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid4().hex[:8]
    folder = Path(output)/task/run_id; folder.mkdir(parents=True,exist_ok=True)
    checkpoint = folder/'checkpoint'; checkpoint.mkdir()
    tokenizer.save_pretrained(checkpoint)
    best_score, best_epoch, no_improvement = -1.,0,0
    history = []
    def predict(split):
        model.eval(); predicted=[]; probabilities=[]
        with torch.inference_mode():
            for input_ids,attention,targets in DataLoader(tensors[split],batch_size=32):
                with torch.autocast(device_type='cuda',dtype=torch.float16):
                    logits = model(input_ids=input_ids.to(device),attention_mask=attention.to(device)).logits
                probs = logits.float().softmax(-1).cpu().numpy()
                predicted.extend(labels[int(i)] for i in probs.argmax(-1)); probabilities.extend(probs.tolist())
        return predicted,probabilities
    train_start = time.perf_counter(); torch.cuda.reset_peak_memory_stats()
    print(json.dumps({'run_id':run_id,'revision':revision,'splits':{s:dict(Counter(v)) for s,v in y.items()},'training_started':True},ensure_ascii=False),flush=True)
    for epoch in range(1,epochs+1):
        epoch_start=time.perf_counter();model.train();optimizer.zero_grad(set_to_none=True)
        running_loss=0.;steps=0
        for step,(input_ids,attention,targets) in enumerate(loader,1):
            with torch.autocast(device_type='cuda',dtype=torch.float16):
                logits=model(input_ids=input_ids.to(device),attention_mask=attention.to(device)).logits
                loss=criterion(logits.float(),targets.to(device))
            running_loss+=float(loss.detach());steps+=1
            # Scale a final incomplete accumulation group by its actual size.
            group_start=((step-1)//accumulation)*accumulation
            group_size=min(accumulation,len(loader)-group_start)
            scaler.scale(loss/group_size).backward()
            if step%accumulation==0 or step==len(loader):
                scaler.unscale_(optimizer);torch.nn.utils.clip_grad_norm_(model.parameters(),1.0)
                scaler.step(optimizer);scaler.update();scheduler.step();optimizer.zero_grad(set_to_none=True)
            if step%200==0:print(json.dumps({'epoch':epoch,'batch':step,'of':len(loader),'train_loss':running_loss/steps}),flush=True)
        predictions,_=predict('validation')
        metrics=evaluate(labels,y['validation'],predictions)
        record={'epoch':epoch,'train_loss':running_loss/max(steps,1),'validation':metrics,'duration_seconds':time.perf_counter()-epoch_start,'learning_rate_end':scheduler.get_last_lr()[0]}
        history.append(record);write_json(folder/'history.json',history)
        print(json.dumps(record,ensure_ascii=False),flush=True)
        if metrics['macro_f1']>best_score:
            best_score=metrics['macro_f1'];best_epoch=epoch;no_improvement=0
            model.save_pretrained(checkpoint,safe_serialization=True)
        else:no_improvement+=1
        if no_improvement>=2:break
    training_seconds=time.perf_counter()-train_start
    model.load_state_dict(load_file(str(checkpoint/'model.safetensors')))
    encode('test')
    dummy=DummyClassifier(strategy='most_frequent').fit(np.zeros((len(y['train']),1)),y['train'])
    evaluation={'selection':{'best_epoch':best_epoch,'selection_metric':'validation_macro_f1','refit_on_validation':False,'test_used_for_selection':False},
                'splits':{s:dict(Counter(v)) for s,v in y.items()},'history':history}
    for split in ('validation','test'):
        predictions,probabilities=predict(split)
        evaluation[split]=evaluate(labels,y[split],predictions)
        evaluation[split]['majority_baseline']=evaluate(labels,y[split],dummy.predict(np.zeros((len(y[split]),1))))
        if split=='test':
            write_json(folder/'test_predictions.json',[{'id':row['id'],'true':row['label'],'predicted':prediction,'probabilities':dict(zip(labels,probs))} for row,prediction,probs in zip(parts[split],predictions,probabilities)])
    if task == 'content_category':
        verification = verify_category_source(path, verifier, dataset_id)
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in checkpoint.iterdir() if p.is_file()}
    metadata={'runtime':'koc-ai-transformer-v1','task':task,'run_id':run_id,'trained_at':datetime.now(UTC).isoformat(),
              'algorithm':'visobert_full_finetune','artifact_schema':'koc-ai-transformer-reference-v1','training_environment':'google_colab',
              'training_device':'cuda','quality_tier':'pilot','base_model':MODEL_NAME,'base_revision':revision,'labels':labels,'datasets':[source],
              'preprocessing':'vi-social-nfc-contact-mask-v2',
              'base_model_source':'https://huggingface.co/uitnlp/visobert',
              'base_model_license_note':'Model card: research purposes only; AGPL-3.0 terms. Academic thesis use; not a commercial license grant.',
              'hyperparameters':{'seed':42,'epochs_max':epochs,'epochs_completed':len(history),'learning_rate':learning_rate,'batch_size':batch_size,
                  'gradient_accumulation_steps':accumulation,'effective_batch_size':batch_size*accumulation,'max_length':128,'optimizer':'AdamW','weight_decay':.01,
                  'warmup_ratio':.1,'gradient_clip_norm':1.,'class_weights':dict(zip(labels,class_weights.tolist())),'mixed_precision':'fp16','early_stopping_patience':2},
              'hardware':hardware,'timing':{'started_at':started,'training_seconds':training_seconds,'total_seconds':time.perf_counter()-wall_start},
              'peak_gpu_memory_bytes':torch.cuda.max_memory_allocated(),'libraries':{'transformers':transformers.__version__,'torch':torch.__version__},
              'evaluation':evaluation,'checkpoint_files_sha256':files,
              'limitations':['Model thử nghiệm; xác suất chưa được hiệu chỉnh.','UIT-VSFC khác miền bình luận KOC; kết quả trên UIT-VSFC không chứng minh chất lượng trên TikTok.'] if task=='sentiment' else ['Nhãn ngành có thể chồng lấp; xem nguồn và phân bố từng lớp.','Tách KOC giữa train/validation/test; chưa đo hiệu quả chiến dịch.']}
    if verification is not None:
        metadata['source_verification'] = verification
    write_json(folder/'metadata.json',metadata)
    print(json.dumps({'completed':True,'task':task,'run_id':run_id,'test':evaluation['test'],'model_directory':str(folder)},ensure_ascii=False),flush=True)
    return folder


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--task',choices=('sentiment','content_category'),required=True)
    parser.add_argument('--data',type=Path,required=True);parser.add_argument('--output',type=Path,default=Path('/content/koc-ai-gpu-output'))
    parser.add_argument('--epochs',type=int,default=5);parser.add_argument('--learning-rate',type=float,default=2e-5)
    parser.add_argument('--expected-labels',type=Path)
    args=parser.parse_args()
    expected=json.loads(args.expected_labels.read_text(encoding='utf-8')) if args.expected_labels else None
    train(args.data,args.output,task=args.task,epochs=args.epochs,learning_rate=args.learning_rate,expected_labels=expected)


if __name__=='__main__':main()
