"""Explainable Vietnamese commerce signals; not a trained conversion model.

Rules identify what a comment says, not whether a sale or fraud occurred.
Risk flags retain source evidence and never change a business decision.
"""
import re
from collections import Counter
from .planning import content_checks
from .vietnamese import fold,normalize_text,redact_contact

SIGNAL_VERSION='vi-commerce-signals-v1'
RISK_VERSION='observed-content-risk-v1'
INTENT_NAMES={'declined_interest':'Không thể hiện nhu cầu mua','past_purchase_statement':'Tự nói đã mua',
 'purchase_question':'Hỏi mua, giá hoặc đường dẫn','stated_interest':'Bày tỏ ý muốn mua','no_clear_signal':'Chưa có dấu hiệu rõ'}

_DECLINED=re.compile(r'\b(?:khong|ko|k|hong)\s+(?:muon\s+|dinh\s+|can\s+)?mua\b|\bchua muon mua\b|\bdung mua\b|\bkhong co nhu cau\b')
_PAST=re.compile(r'\b(?:da mua|mua roi|da dat hang|da nhan hang|chot roi)\b')
_EXPERIENCE_QUESTION=re.compile(r'\b(?:ai|co ai)\b.{0,25}\b(?:da mua|mua roi|dung roi)\b.{0,20}\b(?:chua|khong|ko)\b')
_BUY_QUESTION=re.compile(r'\b(?:xin link|cho (?:minh|em|tui|toi) (?:xin )?link|mua o dau|dat o dau|gia bao nhieu|bao nhieu tien|bao nhieu vay|bn tien|co ship|link san pham|xin gia)\b')
_INTEREST=re.compile(r'\b(?:se mua|muon mua|dinh mua|muon dat|xin chot|chot don|cho (?:em|minh|tui|toi) (?:mot|1) (?:cai|bo|chiec))\b')


def purchase_signal(text):
    normalized=fold(text)
    for kind,pattern in (('declined_interest',_DECLINED),('purchase_question',_BUY_QUESTION)):
        match=pattern.search(normalized)
        if match:return {'label':kind,'matched_normalized_phrase':match.group(),'method':SIGNAL_VERSION,'calibrated_probability':None}
    if not _EXPERIENCE_QUESTION.search(normalized):
        match=_PAST.search(normalized)
        if match:return {'label':'past_purchase_statement','matched_normalized_phrase':match.group(),'method':SIGNAL_VERSION,'calibrated_probability':None}
    match=_INTEREST.search(normalized)
    return {'label':'stated_interest' if match else 'no_clear_signal',
            'matched_normalized_phrase':match.group() if match else None,'method':SIGNAL_VERSION,'calibrated_probability':None}


def comment_signals(comments):
    rows=[row for row in comments[:100] if isinstance(row.get('text'),str) and row['text'].strip()]
    counts=Counter();examples=[];per_label=Counter()
    for row in rows:
        signal=purchase_signal(row['text']);label=signal['label'];counts[label]+=1
        if label!='no_clear_signal' and per_label[label]<2:
            examples.append({'label':label,'text':redact_contact(row['text'])[:220],
                'source_url':row.get('source_url'),'post_key':row.get('post_key'),
                'matched_normalized_phrase':signal['matched_normalized_phrase']})
            per_label[label]+=1
    total=len(rows);unique=len({normalize_text(row['text']) for row in rows})
    return {'method':SIGNAL_VERSION,'sample_count':total,'counts':dict(counts),'label_names':INTENT_NAMES,
            'duplicate_comment_ratio':1-unique/total if total else None,'examples':examples,
            'is_conversion_rate':False,'is_trained_intent_model':False,'scope':'collected_comment_sample',
            'limitations':['Dấu hiệu ngôn ngữ không xác nhận giao dịch hoặc ý định mua thực tế.','Mẫu bình luận đã thu thập không đại diện toàn bộ khán giả.']}


def content_risks(posts,comments,*,forbidden_terms=()):
    flags=[];signals=comment_signals(comments);n=signals['sample_count'];ratio=signals['duplicate_comment_ratio']
    if n>=20 and ratio is not None and ratio>.25:
        seen=set();evidence=[]
        for row in comments[:100]:
            text=normalize_text(row.get('text'))
            if text and text in seen and len(evidence)<3:
                evidence.append({'text':redact_contact(row['text'])[:180],'source_url':row.get('source_url'),'post_key':row.get('post_key')})
            seen.add(text)
        flags.append({'type':'repeated_comment_text','severity':'high' if ratio>.4 else 'review',
            'message':f'{round(ratio*100,1)}% bình luận trong mẫu lặp nội dung; cần đọc và đối chiếu nguồn.',
            'value':ratio,'sample_count':n,'evidence':evidence,'is_fraud_conclusion':False})
    by_type={}
    for post in posts[:50]:
        text=post.get('caption') or ''
        for flag in content_checks(text,forbidden_terms=forbidden_terms,require_disclosure=False)['flags']:
            key=flag['type'];entry=by_type.setdefault(key,{'type':key,'severity':'review','message':flag['message'],'evidence':[],'is_fraud_conclusion':False})
            if len(entry['evidence'])<3:
                entry['evidence'].append({'text':redact_contact(text)[:220],'source_url':post.get('source_url'),
                    'post_key':post.get('post_key'),'matched_term':flag.get('term')})
    flags.extend(by_type.values())
    return {'method':RISK_VERSION,'flags':flags,'requires_human_review':True,'automatically_persisted':False,
        'scope':'observed_content_and_comment_sample','comment_sample_count':n,'post_sample_count':min(len(posts),50),
        'limitations':['Không kết luận tài khoản gian lận từ bình luận trùng.','Chưa đủ chuỗi quan sát để kiểm tra tăng trưởng người theo dõi bất thường.']}
