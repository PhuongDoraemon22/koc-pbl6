"""Human-controlled retraining requests; never starts a compute job."""
from typing import Literal
from uuid import UUID
from pydantic import AwareDatetime,Field,model_validator
from ...core.errors import AppError
from .operations import OperationsService,Payload

Task=Literal['content_category','sentiment','er_forecast']
State=Literal['','requested','in_review','training','completed','rejected','cancelled']


class RetrainingQuery(Payload):
    page:int=Field(default=1,ge=1,le=10000)
    status:State=''


class RetrainingCreate(Payload):
    request_id:UUID
    task:Task
    reason:str=Field(min_length=10,max_length=2000)
    campaign_id:UUID|None=None
    actual_id:UUID|None=None

    @model_validator(mode='after')
    def actual_context(self):
        if self.actual_id and not self.campaign_id:raise ValueError('Bản đo cần đi cùng chiến dịch.')
        return self


class RetrainingCommand(Payload):
    request_id:UUID
    expected_updated_at:AwareDatetime
    status:Literal['in_review','training','completed','rejected','cancelled']
    note:str=Field(default='',max_length=2000)
    dataset_id:UUID|None=None
    new_model_id:UUID|None=None

    @model_validator(mode='after')
    def completion(self):
        if self.status in ('completed','rejected') and len(self.note)<10:raise ValueError('Cần ghi lý do hoặc kết quả ít nhất 10 ký tự.')
        if self.status=='completed' and not self.new_model_id:raise ValueError('Cần model mới đã đăng ký để hoàn tất.')
        if self.status!='training' and self.dataset_id:raise ValueError('Chỉ gắn dataset khi chuyển sang đang huấn luyện.')
        if self.status!='completed' and self.new_model_id:raise ValueError('Chỉ gắn model mới khi hoàn tất.')
        return self


class RetrainingService(OperationsService):
    def __init__(self,gateway,ai):super().__init__(gateway);self.ai=ai

    @staticmethod
    def authorize(identity,*,create=False,review=False):
        profile=identity['profile'];role=profile.get('role')
        allowed={'system_admin'} if review else {'marketing','marketing_manager'} if create else {'system_admin','marketing','marketing_manager','business_admin'}
        if not profile.get('is_active') or role not in allowed or (role!='system_admin' and not profile.get('company_id')):
            raise AppError('Bạn không có quyền thực hiện thao tác yêu cầu huấn luyện lại.',403)

    def catalog(self,identity,query):
        self.authorize(identity)
        return self.rpc(identity,'ai_retraining_list',{'p_query':query.model_dump()})

    def create(self,identity,data):
        self.authorize(identity,create=True)
        return self.rpc(identity,'ai_retraining_create',{'p_request':str(data.request_id),'p_data':data.model_dump(mode='json',exclude={'request_id'})})

    def command(self,identity,record_id,data):
        self.authorize(identity,review=data.status!='cancelled')
        if data.status=='completed':
            model=next((m for m in self.ai.models(identity,admin=True) if m['id']==str(data.new_model_id)),None)
            if model is None or model.get('local_ready') is not True or model.get('sources_ready') is not True:
                raise AppError('Model chưa sẵn sàng trên máy chủ hoặc nguồn không còn được duyệt. Hãy kiểm tra Model & Colab.',409)
        return self.rpc(identity,'ai_retraining_command',{'p_record':str(record_id),'p_request':str(data.request_id),
            'p_version':data.expected_updated_at.isoformat(),'p_data':data.model_dump(mode='json',exclude={'request_id','expected_updated_at'})})
