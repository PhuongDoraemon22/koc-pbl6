"""Campaign brief filters must use brief-domain evidence, not caption labels."""
import pytest
from apps.backend.app.modules.studio.ai import AIAssistanceService,BriefFiltersRequest
from apps.backend.tests.test_ai_runtime import Gateway,Encoder
from apps.backend.tests.test_campaign_workflows import identity
from packages.ai_core.portable import ArtifactError

class Classifier:
    def __init__(self,label='Mỹ phẩm',error=False):self.label=label;self.error=error;self.inputs=[]
    def predict(self,task,version,texts):
        self.inputs.append((task,version,texts))
        if self.error:raise ArtifactError('Fixture missing artifact')
        return [{'label':self.label,'probability':.91,'probabilities':{self.label:.91},'calibrated':False,'model_version':version}]

@pytest.mark.parametrize('brief,expected',[
    ('Không cần mỹ phẩm, ưu tiên vợt cầu lông cho người mới tập','Thể thao'),
    ('Tìm người review kem chống nắng trên TikTok','Mỹ phẩm'),
])
def test_brief_filters_ignore_caption_classifier_and_use_vietnamese_evidence(brief,expected):
    gateway=Gateway();store=Classifier('Mỹ phẩm');service=AIAssistanceService(gateway,store,Encoder())
    service.active_models=lambda caller:{'content_category':{'version':'fixture-trained-category'}}
    result=service.brief_filters(identity(),BriefFiltersRequest(brief=brief))
    assert result['suggested_filters']['category']==expected
    assert result['category_model_suggestion'] is None
    assert store.inputs==[]
    assert result['provenance']['model_versions']=={}
    assert brief not in str(gateway.requests[-1])

def test_unavailable_classifier_preserves_explicit_vietnamese_filters():
    gateway=Gateway();service=AIAssistanceService(gateway,Classifier(error=True),Encoder())
    service.active_models=lambda caller:{'content_category':{'version':'fixture-unavailable'}}
    result=service.brief_filters(identity(),BriefFiltersRequest(brief='KOC mỹ phẩm trên TikTok'))
    assert result['suggested_filters']=={'category':'Mỹ phẩm','platform':'TikTok'}
    assert result['category_model_suggestion'] is None
    assert result['provenance']['model_versions']=={}

@pytest.mark.parametrize('brief,expected',[('Thời trang nữ phong cách công sở trên TikTok',['Thời trang nữ']),
    ('Quần áo nam basic, không cần đồ nữ',['Quần áo nam']),
    ('Review thực phẩm bổ sung vitamin cho người lớn',['Sức khỏe']),
    ('Giày chạy bộ và đồ tập gym',['Giày dép','Thể thao'])])
def test_brief_filter_specific_categories_do_not_add_broad_duplicates(brief,expected):
    from packages.ai_core.brief import extract_brief
    assert [row['value'] for row in extract_brief(brief)['category_candidates']]==expected
