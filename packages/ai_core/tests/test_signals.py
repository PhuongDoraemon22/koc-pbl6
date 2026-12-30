"""Meaning and evidence checks; all comments below are synthetic fixtures."""
import pytest
from packages.ai_core.signals import purchase_signal,comment_signals,content_risks


@pytest.mark.parametrize('text,label',[
 ('Cho em xin link mua với ạ','purchase_question'),
 ('Giá bao nhiêu tiền vậy chị?','purchase_question'),
 ('Chưa mua, cho mình xin link nhé','purchase_question'),
 ('Mình không mua đâu','declined_interest'),
 ('Không định mua sản phẩm này','declined_interest'),
 ('Mình đã mua rồi, dùng ổn','past_purchase_statement'),
 ('Có ai đã mua chưa vậy?','no_clear_signal'),
 ('Mình sẽ mua thử một chiếc','stated_interest'),
 ('Chưa nhận hàng nên chưa đánh giá','no_clear_signal'),
 ('Video rất đẹp, chúc bạn vui','no_clear_signal'),
])
def test_commerce_signals_distinguish_questions_negation_and_self_report(text,label):
    result=purchase_signal(text)
    assert result['label']==label and result['calibrated_probability'] is None


def test_comment_signals_preserve_missing_sources_and_redact_contacts():
    result=comment_signals([{'text':'Xin link nhé, số của mình 0912345678','post_key':'test'}])
    assert result['sample_count']==1 and not result['is_conversion_rate'] and not result['is_trained_intent_model']
    assert result['examples'][0]['source_url'] is None and '0912345678' not in result['examples'][0]['text']


def test_duplicate_risk_requires_enough_observations_and_never_concludes_fraud():
    rows=[{'text':'Bình luận fixture lặp','source_url':'https://example.invalid/post'} for _ in range(20)]
    assert not content_risks([],rows[:4])['flags']
    result=content_risks([],rows);flag=result['flags'][0]
    assert flag['severity']=='high' and flag['value']==pytest.approx(.95)
    assert flag['evidence'][0]['source_url']=='https://example.invalid/post'
    assert not flag['is_fraud_conclusion'] and not result['automatically_persisted']


def test_brand_risk_keeps_the_exact_observation_source():
    result=content_risks([{'caption':'Sản phẩm có hiệu quả 100% nhé','source_url':'https://example.invalid/source','post_key':'original'}],[])
    assert result['flags'][0]['type']=='absolute_claim'
    assert result['flags'][0]['evidence'][0]['post_key']=='original'
    assert result['requires_human_review'] is True
