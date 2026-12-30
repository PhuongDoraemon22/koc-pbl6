from types import SimpleNamespace
from uuid import uuid4
import pytest
from pydantic import ValidationError
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.ai import AIAssistanceService,ContentGenerateRequest,RecommendationRequest
from apps.backend.tests.test_ai_runtime import Gateway,Encoder
from apps.backend.tests.test_campaign_workflows import identity
from packages.ai_core.content_writer import messages,clean_draft,replace_shotlist_scene,shotlist_quality,shotlist_scenes,unsupported_claim_flags


class Writer:
    def status(self):return {'ready':True,'loaded':True}
    def generate(self,campaign,brand,data,creator=None,**kwargs):
        self.seen=(campaign,brand,data,creator)
        self.extra=kwargs
        text='Bản nháp thử nghiệm nhắc tới từ cấm. #QuangCao'
        if kwargs.get('scene_number') is not None:
            n=kwargs['scene_number'];seconds=kwargs['scene_duration_seconds']
            text='\n'.join([f'Cảnh {n} — Thay đổi theo brief.','Mục tiêu: Làm rõ lợi ích đã được ghi trong brief.',
                'Hình ảnh: Quay sản phẩm trong bối cảnh sử dụng.','Hành động của KOC: Thực hiện thao tác trong brief.',
                'Góc quay: Cận cảnh chuyển sang trung cảnh.','Thoại/voice-over: Chỉ nói thông tin đã được xác nhận.',
                'Chữ trên màn hình: Tên sản phẩm.','Thời lượng: '+str(seconds)+' giây',
                'Sản phẩm xuất hiện: Sản phẩm chính.','CTA: Xem thêm thông tin.','Ghi chú sản xuất: Ánh sáng rõ.'])
        return {'text':text,'kind':data.kind,'platform':data.platform,
            'revision':'test-fixture-only','prompt_version':'prompt-fixture','generated_by_language_model':True}


def test_generated_draft_keeps_tenant_scope_brand_checks_and_requires_explicit_save():
    cid=str(uuid4());corpus={'as_of':'2026-12-21T00:00:00Z','profiles':[],
        'campaign':{'id':cid,'name':'Chiến dịch thử','brief':'Thông tin sản phẩm đã xác nhận'},
        'brand':{'name':'Thương hiệu','avoid_keywords':['từ cấm']}}
    gateway=Gateway(corpus);service=AIAssistanceService(gateway,None,Encoder());service.writer=Writer()
    result=service.generate_content(identity(),ContentGenerateRequest(campaign_id=cid,kind='video_script'))
    assert result['requires_review']
    assert not result['automatically_persisted'] and result['source_campaign_id']==cid
    assert any(f['type']=='forbidden_term' for f in result['checks']['flags'])
    assert all(not admin and token=='caller-jwt' for admin,token in gateway.calls)
    assert gateway.requests[0][1]['p_campaign']==cid
    assert gateway.requests[-1][1]['p_summary']['mode']=='generate_draft'
    assert 'Bản nháp thử nghiệm' not in str(gateway.requests[-1])


def test_koc_specific_shotlist_uses_recent_source_captions_and_returns_clickable_evidence():
    cid=str(uuid4());kid=str(uuid4());source='https://www.tiktok.com/@creator/video/750000000000000002'
    corpus={'as_of':'2026-12-21T00:00:00Z','profiles':[{'id':kid,'display_name':'KOC thử','handle':'creator',
        'platform':'TikTok','categories':['Mỹ phẩm'],'posts':[{'post_key':'750000000000000002',
        'caption':'Một ngày dùng thử kem dưỡng, quay cận chất kem và chia sẻ cảm nhận.','source_url':source,
        'published_at':'2026-12-20'}]}],
        'campaign':{'id':cid,'name':'Chiến dịch thử','brief':'Kem dưỡng, không nêu công dụng chưa xác nhận'},
        'brand':{'name':'Thương hiệu','avoid_keywords':[]}}
    service=AIAssistanceService(Gateway(corpus),None,Encoder());service.writer=Writer()
    result=service.generate_content(identity(),ContentGenerateRequest(campaign_id=cid,koc_id=kid,kind='video_script'))
    assert service.writer.seen[3]['handle']=='creator'
    assert service.writer.seen[3]['sample_captions']==['Một ngày dùng thử kem dưỡng, quay cận chất kem và chia sẻ cảm nhận.']
    assert result['creator_reference']['evidence'][0]['source_url']==source
    assert result['shotlist_quality']['state']=='needs_review'
    assert result['automatically_persisted'] is False


def test_koc_specific_shotlist_rejects_profile_without_source_linked_content():
    cid=str(uuid4());kid=str(uuid4())
    corpus={'as_of':'2026-12-21T00:00:00Z','profiles':[{'id':kid,'display_name':'KOC trống','posts':[]}],
        'campaign':{'id':cid,'name':'Chiến dịch thử','brief':'Sản phẩm đã xác nhận'},'brand':{}}
    service=AIAssistanceService(Gateway(corpus),None,Encoder());service.writer=Writer()
    with pytest.raises(AppError) as caught:
        service.generate_content(identity(),ContentGenerateRequest(campaign_id=cid,koc_id=kid,kind='video_script'))
    assert caught.value.status_code==422 and not hasattr(service.writer,'seen')


def test_shotlist_scene_can_be_regenerated_without_changing_total_duration():
    cid=str(uuid4());durations=[8,12,10]
    fields=lambda seconds:[
        'Mục tiêu: Mở đầu.','Hình ảnh: Sản phẩm rõ.','Hành động của KOC: Cầm sản phẩm.',
        'Góc quay: Cận cảnh.','Thoại/voice-over: Đây là sản phẩm.','Chữ trên màn hình: Tên sản phẩm.',
        f'Thời lượng: {seconds} giây','Sản phẩm xuất hiện: Sản phẩm chính.','CTA: Tìm hiểu thêm.',
        'Ghi chú sản xuất: Ánh sáng tự nhiên.']
    existing='\n\n'.join('\n'.join([f'Cảnh {i} — Cảnh cũ',*fields(seconds)]) for i,seconds in enumerate(durations,1))
    service=AIAssistanceService(Gateway({'as_of':'now','profiles':[],
        'campaign':{'id':cid,'name':'Chiến dịch thử','brief':'Sản phẩm đã xác nhận'},'brand':{}}),None,Encoder())
    service.writer=Writer()
    result=service.generate_content(identity(),ContentGenerateRequest(campaign_id=cid,kind='video_script',
        scene_number=2,shotlist_text=existing,duration_seconds=30))
    assert service.writer.extra['scene_number']==2
    assert service.writer.extra['scene_duration_seconds']==12
    assert result['shotlist_quality']['state']=='complete'
    assert result['shotlist_quality']['scene_duration_total_seconds']==30
    assert 'Cảnh 2 — Thay đổi theo brief.' in result['text']
    assert 'Cảnh 1 — Cảnh cũ' in result['text'] and 'Cảnh 3 — Cảnh cũ' in result['text']


def test_scene_regeneration_requires_a_complete_source_shotlist():
    cid=str(uuid4());service=AIAssistanceService(Gateway({'as_of':'now','profiles':[],
        'campaign':{'name':'Chiến dịch','brief':'Sản phẩm rõ'},'brand':{}}),None,Encoder())
    service.writer=Writer()
    with pytest.raises(AppError) as caught:
        service.generate_content(identity(),ContentGenerateRequest(campaign_id=cid,kind='video_script',scene_number=1,
            shotlist_text='Cảnh 1 — Chưa đủ cảnh',duration_seconds=30))
    assert caught.value.status_code==422 and not hasattr(service.writer,'seen')


def test_missing_brief_blocks_generation_before_model_or_log():
    service=AIAssistanceService(Gateway({'as_of':'now','profiles':[],'campaign':{'name':'Thiếu brief'}}),None,None)
    service.writer=Writer()
    with pytest.raises(AppError) as caught:service.generate_content(identity(),ContentGenerateRequest(campaign_id=uuid4()))
    assert caught.value.status_code==422 and not hasattr(service.writer,'seen')


@pytest.mark.parametrize('extra',[{'company_id':str(uuid4())},{'duration_seconds':22},{'kind':'publish'},
    {'required_terms':['x']*16},{'instruction':'x'*1201}])
def test_generation_request_cannot_override_scope_or_publish(extra):
    with pytest.raises(ValidationError):ContentGenerateRequest(campaign_id=uuid4(),**extra)


def test_writer_prompt_excludes_internal_ids_budget_and_credentials():
    request=ContentGenerateRequest(campaign_id=uuid4(),instruction='Viết mở đầu gần gũi')
    prompt=str(messages({'name':'Chiến dịch','brief':'Túi vải','company_id':'private-id','owner_id':'private-owner',
        'total_budget_million':999,'password':'secret'}, {'name':'Túi Mộc'},request,
        {'display_name':'KOC A','handle':'creator','platform':'TikTok','categories':['Túi'],
         'sample_captions':['Chia sẻ cách chọn túi đi làm.']}))
    assert 'Túi vải' in prompt and 'Túi Mộc' in prompt
    assert 'KOC A' in prompt and 'Chia sẻ cách chọn túi đi làm.' in prompt
    assert all(value not in prompt for value in ('private-id','private-owner','999','secret'))


def test_recommendation_fee_filter_excludes_unknown_without_inventing_a_price():
    profiles=[]
    for fee in (None,0,2,8):
        kid=str(uuid4())
        profiles.append({'id':kid,'display_name':str(fee),'fee_million':fee,'bio':'Nội dung review sản phẩm',
                         'posts':[{'post_key':kid,'caption':'Review sản phẩm thực tế','source_url':f'https://example.invalid/{kid}'}]})
    profiles.append({'id':str(uuid4()),'display_name':'Bio only','fee_million':1,'bio':'Review sản phẩm','posts':[]})
    service=AIAssistanceService(Gateway({'profiles':profiles,'as_of':'2026-12-21T00:00:00Z'}),None,Encoder())
    result=service.recommend(identity(),RecommendationRequest(brief='Review sản phẩm',max_fee_million=2))
    assert {r['fee_million'] for r in result['items']}=={0,2}
    assert result['unknown_fees_excluded']==1


@pytest.mark.parametrize('text',["Okay, let's tackle the user's request.",'<think>Phân tích chưa kết thúc',
    'This is only an English analysis of a caption request.'])
def test_reasoning_or_non_vietnamese_output_is_not_returned_as_a_draft(text):
    with pytest.raises(ValueError):clean_draft(text)


def test_generated_product_claims_need_source_and_do_not_confuse_vietnamese_accents():
    assert not unsupported_claim_flags('Bên mình giới thiệu túi vải màu xanh.','Túi vải màu xanh.')
    flags=unsupported_claim_flags('Túi vải bền, gọn nhẹ, chống thấm nước.','Túi vải gọn nhẹ.')
    assert {row['term'] for row in flags}=={'bền','chống thấm nước'}


def test_shotlist_quality_requires_three_structured_scenes_and_exact_total_duration():
    fields=['Mục tiêu: Thu hút người xem.','Hình ảnh: Sản phẩm trên bàn.','Hành động của KOC: Cầm sản phẩm.',
        'Góc quay: Cận cảnh.','Thoại/voice-over: Đây là sản phẩm.','Chữ trên màn hình: Tên sản phẩm.',
        'Thời lượng: 10 giây','Sản phẩm xuất hiện: Sản phẩm chính.','CTA: Tìm hiểu thêm.',
        'Ghi chú sản xuất: Ánh sáng tự nhiên.']
    complete='\n\n'.join(f'Cảnh {i} — Giới thiệu\n'+'\n'.join(fields) for i in range(1,4))
    assert shotlist_quality(complete,30)['state']=='complete'
    invalid=shotlist_quality(complete.replace('Thời lượng: 10 giây','Thời lượng: 8 giây',1),30)
    assert invalid['state']=='needs_review' and invalid['scene_duration_total_seconds']==28
    missing_one_scene_field=shotlist_quality(complete.replace('Góc quay: Cận cảnh.\n','',1),30)
    assert missing_one_scene_field['state']=='needs_review'
    replacement=shotlist_scenes(complete)[1]['text'].replace('Cảnh 2 — Giới thiệu','Cảnh 2 — Mới')
    merged=replace_shotlist_scene(complete,2,replacement)
    assert 'Cảnh 2 — Mới' in merged
