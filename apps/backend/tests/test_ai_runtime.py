from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.ai import AIAssistanceService, BriefFiltersRequest, OptimizationRequest, RecommendationRequest
from apps.backend.tests.test_auth import client as client, headers, login
from apps.backend.tests.test_campaign_workflows import identity
from packages.ai_core.portable import write_bundle
from packages.ai_core.runtime import ModelStore


class Gateway:
    def __init__(self, corpus=None):
        self.calls=[]
        self.requests=[]
        self.corpus=corpus or {'as_of':'2026-10-01T00:00:00Z','profiles':[],'total_eligible':0}
    @contextmanager
    def client(self, admin=False, access_token=None):
        self.calls.append((admin,access_token))
        yield self
    def rpc(self, name, params):
        self.requests.append((name,params))
        if name in ('ai_koc_corpus','ai_koc_corpus_filtered'): value=self.corpus
        elif name=='ai_runtime_models': value=[]
        elif name=='ai_assistance_log': value=str(uuid4())
        elif name=='ai_memory_documents': value=[]
        else: raise AssertionError(name)
        return SimpleNamespace(execute=lambda:SimpleNamespace(data=value))


class Encoder:
    model_name='synthetic-semantic-fixture'
    def status(self): return {'ready':True,'model':self.model_name}
    def similarities(self, query, documents): return [0.8 if 'da' in doc else 0.3 for doc in documents]


def test_recommendation_keeps_sources_missing_fees_and_caller_jwt(tmp_path):
    kid=str(uuid4())
    bio_only_id=str(uuid4())
    source='https://www.tiktok.com/@test/video/750000000000000001'
    gateway=Gateway({'as_of':'2026-10-01T00:00:00Z','total_eligible':2,'profiles':[
        {'id':kid,'display_name':'KOC fixture','handle':'test','categories':['Làm đẹp'],'fee_million':None,
         'posts':[{'post_key':'750000000000000001','caption':'Chăm sóc da','source_url':source,'published_at':'2026-09-01'}]},
        {'id':bio_only_id,'display_name':'Bio only fixture','handle':'bio','categories':['Làm đẹp'],'bio':'Chăm sóc da','posts':[]} ]})
    service=AIAssistanceService(gateway,ModelStore(tmp_path),Encoder())
    result=service.recommend(identity(),RecommendationRequest(brief='Chăm sóc da nhạy cảm'))
    assert result['items'][0]['evidence'][0]['source_url']==source
    assert len(result['items']) == 1 and result['items'][0]['id'] == kid
    assert result['content_coverage'] == {
        'eligible_profiles': 2, 'profiles_with_source_posts': 1,
        'profiles_without_source_posts': 1, 'source_posts_compared': 1,
        'profiles_with_known_fees': 0, 'profiles_requiring_quotes': 2,
    }
    assert result['items'][0]['fee_million'] is None and not result['is_fit_score']
    assert all(admin is False and token=='caller-jwt' for admin,token in gateway.calls)
    proposal=service.optimize(identity(),OptimizationRequest(brief='Chăm sóc da',budget_million=10))
    assert not proposal['feasible']


@pytest.mark.parametrize(('filters', 'expected'), [
    ({}, 'Thiết bị gia dụng'),
    ({'category': ''}, ''),
    ({'category': 'Thiết bị điện tử'}, 'Thiết bị điện tử'),
])
def test_discovery_respects_explicit_category_with_active_campaign(filters, expected):
    campaign = {'metadata': {'planning': {'industry': 'Gia dụng'}}}
    data = RecommendationRequest(brief='Review điện thoại', campaign_id=uuid4(), **filters)
    assert AIAssistanceService.context(data, {'campaign': campaign}) == (data.brief, expected)


def test_ai_provenance_is_returned_and_logged_without_raw_brief(tmp_path):
    class VersionedEncoder(Encoder):
        def status(self): return {'ready':True,'model':self.model_name,'fingerprint':'a'*64}
    gateway=Gateway()
    service=AIAssistanceService(gateway,ModelStore(tmp_path),VersionedEncoder())
    result=service.recommend(identity(),RecommendationRequest(brief='Brief doanh nghiệp không được sao chép vào log'))
    provenance=result['provenance']
    assert provenance['data_as_of']=='2026-10-01T00:00:00Z'
    assert provenance['model_versions']['semantic_encoder']['fingerprint']=='a'*64
    name,params=gateway.requests[-1]
    assert name=='ai_assistance_log' and params['p_models']==provenance['model_versions']
    assert params['p_summary']['data_as_of']==provenance['data_as_of']
    assert 'Brief doanh nghiệp' not in str(params)
    memory=service.memory(identity(),'Tra cứu chiến dịch')
    assert memory['provenance']['data_as_of'] and memory['provenance']['model_versions']['semantic_encoder']['name']==VersionedEncoder.model_name


@pytest.mark.parametrize('role',['marketing','marketing_manager','business_admin'])
def test_model_management_is_admin_only(tmp_path,role):
    gateway=Gateway()
    service=AIAssistanceService(gateway,ModelStore(tmp_path),Encoder())
    with pytest.raises(AppError) as caught: service.import_models(identity(role),b'not a zip')
    assert caught.value.status_code==403 and not gateway.calls


@pytest.mark.parametrize('values',[{}, {'brief':'abc'}, {'brief':'a'*6001}, {'brief':'hợp lệ','limit':False}, {'brief':'hợp lệ','company_id':str(uuid4())}])
def test_ai_requests_cannot_override_scope_or_skip_context(values):
    with pytest.raises(ValidationError): RecommendationRequest.model_validate(values)


def test_http_ai_routes_require_auth_csrf_and_admin(client,tmp_path):
    assert client.get('/api/v1/ai/models').status_code==401
    login(client)
    assert client.get('/api/v1/ai/models').status_code==403
    assert client.get('/api/v1/ai/colab').status_code==403
    assert client.post('/api/v1/ai/recommend',json={'brief':'Chăm sóc da'}).status_code==403
    assert client.post('/api/v1/ai/recommend',headers=headers(client),json={'brief':'abc'}).status_code==422
    client.app.state.auth.profile['role']='system_admin'
    response=client.get('/api/v1/ai/colab')
    assert response.status_code==200 and response.headers['content-type']=='application/zip'
    assert client.post('/api/v1/ai/models/import',headers=headers(client),files={'file':('evil.joblib',b'pickle','application/octet-stream')}).status_code==422


def test_unseen_target_industry_does_not_turn_into_zero_consistency(tmp_path):
    kid=str(uuid4())
    corpus={'as_of':'2026-10-01T00:00:00Z','total_eligible':1,'profiles':[
        {'id':kid,'display_name':'Fixture nhà bếp','handle':'fixture','categories':['Nhà bếp'],
         'posts':[{'post_key':'fixture','caption':'Nấu ăn cho gia đình','source_url':'https://example.invalid/post'}],
         'comments':[{'text':'Rất thích'}]}]}
    posts=[{'post_key':str(i),'published_at':'2026-09-20T00:00:00Z','observed_at':'2026-09-21T00:00:00Z',
            'views':10000,'likes':500,'comments':20,'shares':10,'saves':5,'source':'Synthetic unit test'} for i in range(10)]
    class AnalysisGateway(Gateway):
        def rpc(self,name,params):
            if name=='ai_runtime_models':
                value=[{'id':str(uuid4()),'task':task,'version':task+'-fixture','status':'active','manifest':{'limitations':[]}} for task in ('content_category','sentiment')]
            elif name=='koc_metric_inputs':
                value={'schema_version':1,'as_of':corpus['as_of'],'koc_id':kid,'cohort':{'industry':'Nhà bếp','tier':'10k_100k','platform':'TikTok'},
                       'members':[{'id':member,'follower_count':20000,'post_count_90d':10,'posts':posts} for member in (kid,'peer')]}
            elif name=='koc_profile_workspace':
                value={'profile_observations':[]}
            else: return super().rpc(name,params)
            return SimpleNamespace(execute=lambda:SimpleNamespace(data=value))
    class Store:
        def get(self,*args): return {},None
        def predict(self,task,version,texts):
            label='Làm đẹp' if task=='content_category' else 'positive'
            probabilities={'Làm đẹp':.8,'Thời trang':.2} if task=='content_category' else {'negative':.1,'neutral':.1,'positive':.8}
            return [{'label':label,'probabilities':probabilities} for _ in texts]
    service=AIAssistanceService(AnalysisGateway(corpus),Store(),Encoder())
    result=service.analyze(identity(),kid,RecommendationRequest(brief='Nấu ăn cho gia đình',category='Nhà bếp'))
    assert result['components']['unsupported_target_category'] is True
    assert result['components']['consistency'] is None
    assert result['metrics']['scores']['pp'] is None
    assert result['metrics']['scores']['ces'] is not None
    assert result['data_coverage']['posts_with_source'] == 1
    assert result['data_coverage']['comments_with_text'] == 1
    assert result['score_reasons']['pp'] and 'ngoài bộ nhãn model' in result['score_reasons']['pp']
    assert 'PF' in result['score_reasons']['fit']


def test_category_and_platform_reach_sql_before_the_bounded_corpus(tmp_path):
    gateway=Gateway();service=AIAssistanceService(gateway,ModelStore(tmp_path),Encoder())
    service.recommend(identity(),RecommendationRequest(brief='Review mỹ phẩm',category='Mỹ phẩm',platform='TikTok'))
    name,params=gateway.requests[0]
    assert name=='ai_koc_corpus_filtered' and params['p_category']=='Mỹ phẩm' and params['p_platform']=='TikTok'
    assert params['p_limit']==100 and all(not admin and token=='caller-jwt' for admin,token in gateway.calls)
    with pytest.raises(ValidationError):RecommendationRequest(brief='Review mỹ phẩm',platform='https://evil.invalid')


def test_brief_extraction_logs_rule_version_without_business_text(tmp_path):
    gateway=Gateway();service=AIAssistanceService(gateway,ModelStore(tmp_path),Encoder())
    result=service.brief_filters(identity(),BriefFiltersRequest(brief='Mỹ phẩm TikTok, ngân sách 50 triệu đồng'))
    assert result['suggested_filters']['category']=='Mỹ phẩm'
    name,params=gateway.requests[-1]
    assert name=='ai_assistance_log' and params['p_summary']['mode']=='brief_filters'
    assert '50 triệu' not in str(params) and result['provenance']['rule_versions']['brief_filters']
    with pytest.raises(AppError) as error:service.brief_filters(identity('system_admin'),BriefFiltersRequest(brief='Mỹ phẩm TikTok'))
    assert error.value.status_code==403


def test_campaign_summary_only_reads_the_callers_authorized_workspace(tmp_path):
    cid=str(uuid4())
    class ReportGateway(Gateway):
        def rpc(self,name,params):
            if name=='manual_workspace':
                self.requests.append((name,params))
                return SimpleNamespace(execute=lambda:SimpleNamespace(data={'campaign':{'id':cid,'name':'Fixture','status':'draft'},'actuals':[]}))
            return super().rpc(name,params)
    gateway=ReportGateway();service=AIAssistanceService(gateway,ModelStore(tmp_path),Encoder())
    result=service.campaign_report(identity(),cid)
    assert gateway.requests[0]==('manual_workspace',{'p_campaign':cid})
    assert not result['evidence'] and not result['used_llm']
    assert all(not admin and token=='caller-jwt' for admin,token in gateway.calls)
    assert gateway.requests[-1][1]['p_summary']['mode']=='campaign_report'


@pytest.mark.parametrize('role',['marketing','marketing_manager','business_admin'])
def test_decision_summary_roles_read_scoped_sources_and_log_counts_only(tmp_path,role):
    from apps.backend.app.modules.studio.ai import DecisionContext
    cid=uuid4()
    class DecisionGateway(Gateway):
        def rpc(self,name,params):
            if name=='manual_workspace':
                self.requests.append((name,params))
                return SimpleNamespace(execute=lambda:SimpleNamespace(data={'campaign':{'id':str(cid),'name':'Private brief'},'actuals':[]}))
            return super().rpc(name,params)
    gateway=DecisionGateway();service=AIAssistanceService(gateway,ModelStore(tmp_path),Encoder())
    result=service.decision_report(identity(role),DecisionContext(campaign_id=cid,section='approval'))
    assert result['requires_review'] and not result['evidence']
    assert gateway.requests[0]==('manual_workspace',{'p_campaign':str(cid)})
    assert all(not admin and token=='caller-jwt' for admin,token in gateway.calls)
    assert 'Private brief' not in str(gateway.requests[-1])
    assert gateway.requests[-1][1]['p_summary']['section']=='approval'


def test_decision_endpoint_requires_auth_csrf_and_no_tenant_override(client):
    endpoint='/api/v1/ai/reports/decision';body={'campaign_id':str(uuid4()),'section':'approval'}
    assert client.post(endpoint,json=body).status_code==403
    client.get('/auth/login')
    assert client.post(endpoint,headers=headers(client),json=body).status_code==401
    login(client)
    assert client.post(endpoint,json=body).status_code==403
    assert client.post(endpoint,headers=headers(client),json={**body,'company_id':str(uuid4())}).status_code==422
