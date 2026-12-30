"""Transactional campaign commands. PostgreSQL rechecks tenant, role and version."""
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from ...core.errors import AppError, supabase_error
from .manual_schemas import MANUAL_ACTIONS
from .measurements import decorate_measurements


class Payload(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)


class Text(Payload):
    text: str = Field(min_length=1, max_length=6000)


class Record(Payload):
    id: UUID


class Task(Payload):
    id: UUID | None = None
    title: str = Field(min_length=1, max_length=300)
    due_date: date | None = None
    assigned_to: UUID | None = None


class Toggle(Record):
    done: bool

class Strategy(Payload):
    objective: str = Field(min_length=3, max_length=2000)
    goal_type: str = Field(min_length=2, max_length=100)
    product: str = Field(min_length=1, max_length=300)
    platform: Literal['TikTok', 'Instagram', 'YouTube', 'Facebook']
    audience_age: str = Field(min_length=1, max_length=100)
    audience_gender: str = Field(min_length=1, max_length=50)
    region: str = Field(min_length=1, max_length=150)
    desired_koc_count: int = Field(ge=1, le=1000)
    styles: list[str] = Field(min_length=1, max_length=8)
    content_control: int = Field(default=50, ge=0, le=100)

    @model_validator(mode='after')
    def valid_styles(self):
        if any(not s.strip() or len(s) > 80 for s in self.styles):
            raise ValueError('Phong cách chưa hợp lệ.')
        return self


class Expense(Payload):
    title: str = Field(min_length=1, max_length=300)
    amount_million: Decimal = Field(gt=0, le=100000000, decimal_places=2)
    spent_on: date


class Schedule(Payload):
    start_date: date
    end_date: date

    @model_validator(mode='after')
    def chronological(self):
        if self.end_date < self.start_date:
            raise ValueError('Ngày kết thúc phải sau ngày bắt đầu.')
        return self


class Targets(Payload):
    target_views: int | None = Field(default=None, ge=0, le=2147483647)
    target_engagements: int | None = Field(default=None, ge=0, le=2147483647)
    target_orders: int | None = Field(default=None, ge=0, le=2147483647)
    target_er: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=3)
    target_content_count: int = Field(ge=1, le=10000)
    target_revenue_million: Decimal | None = Field(default=None, ge=0, le=100000000, decimal_places=2)


class Check(Payload):
    key: Literal['utm', 'promotion', 'support', 'stock']
    done: bool


class Scenario(Payload):
    id: UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default='', max_length=2000)
    estimated_cost_million: Decimal = Field(gt=0, le=100000000, decimal_places=2)
    koc_percent: int = Field(ge=0, le=100)
    ads_percent: int = Field(ge=0, le=100)
    large_count: int = Field(ge=0, le=1000)
    medium_count: int = Field(ge=0, le=1000)
    micro_count: int = Field(ge=0, le=1000)
    platform: Literal['TikTok', 'Instagram', 'YouTube', 'Facebook']
    format: str = Field(min_length=1, max_length=100)
    large_fee_million: Decimal | None = Field(default=None, ge=0, le=100000000, decimal_places=2)
    medium_fee_million: Decimal | None = Field(default=None, ge=0, le=100000000, decimal_places=2)
    micro_fee_million: Decimal | None = Field(default=None, ge=0, le=100000000, decimal_places=2)
    production_cost_million: Decimal | None = Field(default=None, ge=0, le=100000000, decimal_places=2)
    cost_source: str = Field(default='', max_length=2000)

    @model_validator(mode='after')
    def allocation(self):
        if self.koc_percent + self.ads_percent > 100:
            raise ValueError('Tổng phân bổ không được vượt 100%.')
        if any(getattr(self,key) is not None for key in ('large_fee_million','medium_fee_million','micro_fee_million','production_cost_million')) and len(self.cost_source.strip()) < 3:
            raise ValueError('Cần ghi nguồn cho các giả định chi phí.')
        return self


class Budget(Payload):
    request_type: Literal['add_budget', 'move_from_reserve']
    amount_million: Decimal = Field(gt=0, le=100000000, decimal_places=2)
    reason: str = Field(min_length=3, max_length=3000)


class Report(Record):
    text: str = Field(min_length=1, max_length=6000)


class Stage(Payload):
    status: Literal['draft', 'planning', 'koc_search', 'shortlisted', 'negotiating', 'running', 'completed', 'analyzed', 'closed']


class Decision(Record):
    decision: Literal['approve', 'reject', 'request_revision']
    reason: str = Field(default='', max_length=3000)


class Condition(Payload):
    content: str = Field(min_length=1, max_length=3000)
    assigned_to: UUID
    due_date: date


class ConditionUpdate(Condition):
    id: UUID


COMMANDS = {
    **MANUAL_ACTIONS,
    'strategy': Strategy,
    'note_add': Text, 'note_delete': Record,
    'task_save': Task, 'task_toggle': Toggle, 'task_delete': Record,
    'milestone_save': Task, 'milestone_toggle': Toggle, 'milestone_delete': Record,
    'expense_add': Expense, 'expense_delete': Record,
    'schedule': Schedule, 'targets': Targets, 'brief': Text, 'check': Check,
    'scenario_save': Scenario, 'scenario_delete': Record, 'scenario_select': Record,
    'budget_request': Budget, 'budget_cancel': Record, 'budget_seen': Record,
    'condition_report': Report, 'answer': Report, 'transition': Stage,
    'packet_submit': Payload, 'packet_withdraw': Record, 'packet_remind': Record,
    'packet_decide': Decision, 'budget_decide': Decision, 'question_add': Report,
    'condition_add': Condition, 'condition_update': ConditionUpdate, 'condition_confirm': Toggle,
}


class CampaignCommand(Payload):
    action: str
    request_id: UUID
    expected_updated_at: AwareDatetime
    payload: dict

    @model_validator(mode='after')
    def valid_payload(self):
        if self.action not in COMMANDS:
            raise ValueError('Thao tác chiến dịch không hợp lệ.')
        self.payload = COMMANDS[self.action].model_validate(self.payload).model_dump(mode='json')
        return self


ERRORS = {
    'campaign_forbidden': ('Bạn không có quyền thực hiện thao tác này.', 403),
    'campaign_not_found': ('Không tìm thấy chiến dịch trong doanh nghiệp của bạn.', 404),
    'campaign_stale': ('Chiến dịch vừa thay đổi. Nội dung bạn nhập vẫn được giữ; hãy tải bản mới trước khi lưu lại.', 409),
    'campaign_duplicate': ('Mã thao tác đã được dùng cho nội dung khác. Hãy mở lại biểu mẫu.', 409),
    'campaign_state': ('Trạng thái hiện tại không cho phép thao tác này.', 409),
    'campaign_record': ('Bản ghi không còn tồn tại trong chiến dịch này.', 404),
    'campaign_invalid': ('Thông tin chưa hợp lệ hoặc vượt giới hạn cho phép.', 422),
    'campaign_koc_required': ('Cần KOC chính có dữ liệu thật và giá đã chốt trước khi gửi duyệt.', 409),
    'campaign_over_budget': ('Cam kết và chi phí vượt ngân sách được phân bổ.', 409),
    'campaign_group_budget': ('Ngân sách vượt hạn mức nhóm. Hãy điều chỉnh hoặc liên hệ Quản trị doanh nghiệp.', 409),
    'workspace_risk_immutable': ('Cảnh báo gốc không thể sửa hoặc xóa. Hãy ghi nhận cách xử lý.', 409),
    'campaign_not_ready': ('Chưa đủ điều kiện triển khai. Hãy kiểm tra mục Sẵn sàng triển khai.', 409),
    'campaign_drift': ('Kế hoạch đã khác hồ sơ được duyệt. Cần gửi duyệt lại trước khi triển khai.', 409),
    'campaign_reserve': ('Số tiền vượt khoản dự phòng hiện còn.', 409),
    'campaign_pending': ('Đã có hồ sơ đang chờ duyệt. Hãy rút hồ sơ trước khi gửi lại.', 409),
    'campaign_reviewer': ('Chưa có người duyệt đang hoạt động ở cấp cần thiết.', 409),
    'campaign_cooldown': ('Chỉ nhắc khi đã quá hạn SLA và cách lần nhắc trước ít nhất 24 giờ.', 409),
    'campaign_scenario_limit': ('Tối đa 3 kịch bản mới cho mỗi chiến dịch. Hãy xóa một phương án trước khi thêm.', 409),
}


class CampaignService:
    def __init__(self, gateway):
        self.gateway = gateway

    def call(self, identity, name, params):
        profile = identity['profile']
        if not profile.get('is_active') or not profile.get('company_id') or profile.get('role') not in ('marketing', 'marketing_manager', 'business_admin'):
            raise AppError(ERRORS['campaign_forbidden'][0], 403)
        try:
            with self.gateway.client(access_token=identity['access_token']) as client:
                return client.rpc(name, params).execute().data
        except AppError:
            raise
        except Exception as error:  # noqa: BLE001 - Normalize SDK and database errors here.
            message = str(getattr(error, 'message', error))
            for marker, (text, status) in ERRORS.items():
                if marker in message:
                    raise AppError(text, status) from None
            if str(getattr(error, 'code', '')) in ('PGRST202', '42P01', '42883', '42703'):
                if name in ('campaign_extra_command', 'campaign_strategy_v2'):
                    raise AppError('Cần chạy 014_business_completion.sql sau 013 trong Supabase SQL Editor.', 503) from None
                if name == 'campaign_scenario_command':
                    raise AppError('Cần chạy 011_scenario_workbench.sql sau 010 trong Supabase SQL Editor.', 503) from None
                if name=='campaign_strategy_command':
                    raise AppError('Cần chạy 010_campaign_parity.sql sau 008/009 trong Supabase SQL Editor.',503) from None
                if name in ('manual_workspace','weekly_report') or (name=='campaign_command' and params.get('p_action') in MANUAL_ACTIONS):
                    raise AppError('Cần chạy 007_role_workspaces.sql và 008_manual_business_workflows.sql trong Supabase SQL Editor.',503) from None
                raise AppError('Cần chạy database/supabase/006_campaign_workflows.sql trong Supabase SQL Editor để bật nghiệp vụ chiến dịch.', 503) from None
            if str(getattr(error,'code','')) in ('22P02','22007','22003','23514'):
                raise AppError('Thông tin chưa hợp lệ. Hãy kiểm tra các trường đã nhập.',422) from None
            raise supabase_error(error) from None

    def load(self, identity, campaign_id):
        return self.call(identity, 'campaign_workspace', {'p_campaign': campaign_id})

    def command(self, identity, campaign_id, data):
        if data.action == 'strategy':
            return self.call(identity, 'campaign_strategy_v2', {
                'p_campaign': campaign_id, 'p_request': str(data.request_id),
                'p_version': data.expected_updated_at.isoformat(), 'p_data': data.payload,
            })
        rpc_name = ('campaign_extra_command' if data.action in ('actual_save', 'performance_add', 'results_import', 'content_schedule', 'content_bulk_submit', 'brief_bulk_sent', 'budget_group_set', 'risk_create')
                    else 'campaign_scenario_command' if data.action in ('scenario_save', 'scenario_select', 'scenario_delete') else 'campaign_command')
        return self.call(identity, rpc_name, {
            'p_campaign': campaign_id, 'p_action': data.action,
            'p_request': str(data.request_id), 'p_version': data.expected_updated_at.isoformat(),
            'p_data': data.payload,
        })

    def portfolio(self, identity):
        return self.call(identity, 'campaign_portfolio', {})

    def manual(self, identity, campaign_id):
        return decorate_measurements(self.call(identity, 'manual_workspace', {'p_campaign': campaign_id}))
