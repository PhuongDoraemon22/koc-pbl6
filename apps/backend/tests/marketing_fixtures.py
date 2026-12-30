"""Synthetic browser fixtures only. Never exported to Supabase or an AI dataset."""
from copy import deepcopy
from datetime import datetime, timezone
import time
from uuid import uuid4

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.workbench import RESOURCES, WorkbenchService
from apps.backend.app.modules.studio.service import StudioService


class FakeWorkbench:
    def __init__(self, studio):
        self.studio = studio
        self.created = []
        self.updated = []
        self.fail_update = False
        self.update_delay = 0
        self.fail = False
        self.kocs = [{'id': str(uuid4()), 'display_name': name, 'platform': 'TikTok', 'handle': '@qa',
                      'categories': ['Sáng tạo'], 'region': 'Việt Nam', 'follower_count': 1000+i,
                      'engagement_rate': 3.2, 'avg_fee_million': 5, 'profile_url': 'javascript:alert(1)',
                      'audience': {'source': 'browser_fixture_only'}, 'content_stats': {}, 'risk_summary': {}, 'metadata': {}}
                     for i, name in enumerate(['KOC kiểm thử A', 'KOC kiểm thử B', '<img src=x onerror=alert(1)>'])]
        self.link = str(uuid4())

    def load(self, identity, campaign_id=None):
        StudioService.authorize(identity)
        if self.fail:
            raise AppError('Không kết nối được dữ liệu thử nghiệm.', 503)
        row = next((item for item in self.studio.rows if item['id'] == campaign_id), None) if campaign_id else next(iter(self.studio.rows), None)
        if campaign_id and not row:
            raise AppError('Không tìm thấy chiến dịch trong doanh nghiệp của bạn.', 404)
        result = {key: [] for key, *_ in RESOURCES}
        result.update(campaign=deepcopy(row), campaigns=deepcopy(self.studio.rows),
                      brands=[{**self.studio.brands[0], 'tone': 'Chân thật', 'avoid_keywords': ['khẳng định tuyệt đối'], 'brand_rules': {}}],
                      rules=[{'approval_sla_days': 2, 'high_approval_threshold_million': 45, 'report_export_enabled': True}],
                      relationships=[{'id': 'crm', 'koc_id': self.kocs[0]['id'], 'stage': 'contacted', 'notes': 'Ghi chú QA', 'last_contact_at': None, 'next_contact_at': None}],
                      memory=[], koc_profiles=deepcopy(self.kocs), truncated=[])
        if row:
            detail = self.studio.campaign_detail(identity, row['id'])
            result.update({key: detail[key] for key in ('milestones', 'content', 'budgets', 'approvals', 'conditions')})
            result['kocs'] = [{'id': self.link, 'koc_id': self.kocs[0]['id'], 'group_type': 'main', 'final_fee_million': None, 'fit_score': None, 'negotiation_status': 'quoted', 'contract_status': 'draft'}]
            result['scenarios'] = [{'id':'scenario', 'name':'Phương án QA', 'description':'Kế hoạch kiểm thử', 'estimated_cost_million':20, 'risk_level':'medium', 'predicted_views_min':None, 'predicted_views_max':None, 'predicted_engagement_min':None, 'predicted_engagement_max':None, 'confidence_score':None}]
            result['approvals'][0]['snapshot'] = {'source':'browser_fixture_only'}
            result['contracts'] = [{'id':'contract', 'campaign_koc_id':self.link, 'status':'draft', 'deliverables':'Video QA', 'usage_channels':['TikTok'], 'usage_months':3, 'exclusive_industry':False}]
            result['payments'] = [{'id':'payment', 'campaign_koc_id':self.link, 'label':'Đợt QA', 'amount_million':3, 'status':'planned'}]
        return result

    def discover(self, identity, query):
        StudioService.authorize(identity)
        items = [row for row in self.kocs if query.search.lower() in row['display_name'].lower()]
        return {'items':deepcopy(items), 'total':len(items), 'page':1, 'page_size':12}

    def create_campaign(self, identity, data):
        StudioService.authorize(identity)
        values, planning, kpi = WorkbenchService._plan_values(data)
        row = {**values, 'id':str(data.request_id), 'owner_id':identity['profile']['id'], 'status':'draft', 'created_at':self.studio.today.isoformat(), 'updated_at':datetime.now(timezone.utc).isoformat(), 'kpi':kpi, 'metadata':{'planning':planning, 'source':'browser_fixture_only'}}
        self.studio.rows.insert(0, row)
        self.created.append(row)
        return {'campaign':row, 'created':True}

    def _draft_row(self, identity, campaign_id):
        StudioService.authorize(identity)
        row = next((item for item in self.studio.rows if item['id'] == campaign_id), None)
        if not row:
            raise AppError('Không tìm thấy chiến dịch trong doanh nghiệp của bạn.', 404)
        if row['owner_id'] != identity['profile']['id']:
            raise AppError('Chỉ Marketing phụ trách chiến dịch mới được sửa bản nháp này.', 403)
        if row['status'] != 'draft':
            raise AppError('Chỉ được sửa chiến dịch đang ở trạng thái Bản nháp.', 409)
        return row

    def draft(self, identity, campaign_id):
        row = self._draft_row(identity, campaign_id)
        return {'campaign':deepcopy(row), 'brands':deepcopy(self.studio.brands)}

    def update_campaign(self, identity, campaign_id, data):
        row = self._draft_row(identity, campaign_id)
        if self.update_delay:
            time.sleep(self.update_delay)
        if self.fail_update:
            raise AppError('Không kết nối được dữ liệu thử nghiệm.', 503)
        if datetime.fromisoformat(row['updated_at']) != data.expected_updated_at:
            raise AppError('Chiến dịch đã có thay đổi mới. Phần bạn đang nhập chưa được lưu; hãy tải bản mới trước khi sửa tiếp.', 409)
        values, planning, kpi = WorkbenchService._plan_values(data)
        if data.preserve_allocation:
            if float(data.total_budget_million) != float(row['total_budget_million']):
                raise AppError('Ngân sách đã thay đổi. Cần cập nhật phân bổ ngân sách trước khi lưu.', 422)
            values['reserve_budget_million'] = row['reserve_budget_million']
            for key in ('koc_percent', 'content_percent'):
                if key in row.get('metadata', {}).get('planning', {}):
                    planning[key] = row['metadata']['planning'][key]
                else:
                    planning.pop(key, None)
        row.update(**values, metadata={**row.get('metadata',{}), 'planning':{**row.get('metadata',{}).get('planning',{}), **planning}}, kpi={**row.get('kpi',{}), **kpi}, updated_at=datetime.now(timezone.utc).isoformat())
        self.updated.append(campaign_id)
        return {'campaign':deepcopy(row)}
