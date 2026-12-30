"""Marketing workbench queries. Never synthesize KOC facts, AI scores or measurements."""
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from ...core.errors import AppError, supabase_error
from .service import CAMPAIGN_FIELDS, StudioService

KOC_FIELDS = ('id,display_name,platform,handle,profile_url,categories,region,follower_count,'
              'engagement_rate,avg_fee_million,audience,content_stats,risk_summary,metadata')

ORDER_COLUMNS = {
    'approval_decisions': 'decided_at',
    'approval_koc_decisions': 'decided_at',
}

# Relationship keys are resolved only from the selected tenant/campaign.
RESOURCES = (
    ('milestones', 'campaign_milestones', 'campaign_id', 'id,title,due_date,completed_at,sort_order'),
    ('scenarios', 'campaign_scenarios', 'campaign_id', 'id,name,description,estimated_cost_million,predicted_views_min,predicted_views_max,predicted_engagement_min,predicted_engagement_max,risk_level,confidence_score,explanation'),
    ('kocs', 'campaign_kocs', 'campaign_id', 'id,koc_id,group_type,fit_score,quoted_fee_million,offered_fee_million,final_fee_million,negotiation_status,contract_status,content_rights,notes'),
    ('content', 'content_items', 'campaign_id', 'id,campaign_koc_id,title,platform,brief,caption,file_url,publish_date,publish_time,published_url,status'),
    ('budgets', 'budget_requests', 'campaign_id', 'id,request_type,amount_million,reason,status,decision_reason,created_at'),
    ('approvals', 'approval_packets', 'campaign_id', 'id,packet_no,snapshot,status,current_level,submitted_at,resolved_at'),
    ('conditions', 'approval_conditions', 'campaign_id', 'id,content,status,due_date,assigned_to,report_note,reported_at'),
    ('risks', 'brand_safety_flags', 'campaign_id', 'id,koc_id,content_item_id,level,title,description,evidence,status'),
    ('actuals', 'campaign_actual_results', 'campaign_id', 'id,views,engagements,clicks,revenue_million,cost_million,source,measured_from,measured_to,created_at'),
    ('offers', 'negotiation_offers', 'campaign_koc_id', 'id,campaign_koc_id,from_party,amount_million,deliverables,deadline,note,created_at'),
    ('contracts', 'koc_contracts', 'campaign_koc_id', 'id,campaign_koc_id,status,deliverables,usage_channels,usage_months,exclusive_industry,signed_at,file_url'),
    ('payments', 'payments', 'campaign_koc_id', 'id,campaign_koc_id,label,amount_million,due_date,is_final,status,approval_required,decision_reason,paid_at'),
    ('performance', 'koc_performance_results', 'campaign_koc_id', 'id,campaign_koc_id,views,engagements,clicks,revenue_million,quality_score,note,created_at'),
    ('compliance', 'content_compliance_checks', 'content_item_id', 'id,content_item_id,status,checklist,issues,checked_at,override_reason'),
    ('questions', 'approval_questions', 'packet_id', 'id,packet_id,question,answer,answered_at,created_at'),
    ('decisions', 'approval_decisions', 'packet_id', 'id,packet_id,level,decision,reason,decided_at'),
    ('koc_decisions', 'approval_koc_decisions', 'packet_id', 'id,packet_id,campaign_koc_id,decision,reason'),
    ('sla', 'sla_records', 'packet_id', 'id,packet_id,started_at,due_at,reminder_count,closed_at'),
    ('risk_assignments', 'risk_assignments', 'risk_id', 'id,risk_id,assigned_to,due_date,status,report_note'),
)


def literal(value):
    return value.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_').replace('*', '\\*')


class WorkbenchService:
    def __init__(self, gateway):
        self.gateway = gateway

    @staticmethod
    def _plan_values(data):
        values = data.model_dump(mode='json', exclude={'request_id', 'expected_updated_at', 'preserve_allocation', 'styles'})
        planning_keys = ('product', 'industry', 'platform', 'audience_age', 'audience_gender', 'region', 'koc_percent', 'content_percent', 'content_control', 'topic')
        planning = {key: values.pop(key) for key in planning_keys}
        planning['styles'] = data.styles
        kpi = {key: values.pop(key) for key in ('target_views', 'target_engagements', 'target_content_count')}
        for key in ('target_orders', 'target_er'):
            value = values.pop(key)
            if key in data.model_fields_set:
                kpi[key] = value
        desired = values.pop('desired_koc_count')
        if 'desired_koc_count' in data.model_fields_set:
            planning['desired_koc_count'] = desired
        kpi['metrics_type'] = 'planning_targets_not_measurements'
        values.update(tone=', '.join(data.styles), reserve_budget_million=str(
            (data.total_budget_million * (100-data.koc_percent-data.content_percent) / 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)))
        return values, planning, kpi

    @staticmethod
    def _editable_campaign(client, profile, campaign_id):
        rows = client.table('campaigns').select(CAMPAIGN_FIELDS).eq('company_id', profile['company_id']).eq('id', campaign_id).limit(1).execute().data
        if not rows:
            raise AppError('Không tìm thấy chiến dịch trong doanh nghiệp của bạn.', 404)
        row = rows[0]
        if row.get('owner_id') != profile['id']:
            raise AppError('Chỉ Marketing phụ trách chiến dịch mới được sửa bản nháp này.', 403)
        if row.get('status') != 'draft':
            raise AppError('Chỉ được sửa chiến dịch đang ở trạng thái Bản nháp.', 409)
        return row

    @staticmethod
    def _check_brand(client, company, brand_id):
        if brand_id:
            rows = client.table('brands').select('id').eq('company_id', company).eq('id', str(brand_id)).limit(1).execute().data
            if not rows:
                raise AppError('Thương hiệu không thuộc doanh nghiệp của bạn.', 422)

    def draft(self, identity, campaign_id):
        profile = StudioService.authorize(identity)
        try:
            with self.gateway.client(access_token=identity['access_token']) as client:
                StudioService.company(client, profile['company_id'])
                campaign = self._editable_campaign(client, profile, campaign_id)
                brands = client.table('brands').select('id,name,industry').eq('company_id', profile['company_id']).order('name').execute().data
                return {'campaign': campaign, 'brands': brands}
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error, migration=None) from None

    def update_campaign(self, identity, campaign_id, data):
        profile = StudioService.authorize(identity)
        try:
            with self.gateway.client(access_token=identity['access_token']) as client:
                StudioService.company(client, profile['company_id'])
                current = self._editable_campaign(client, profile, campaign_id)
                version = current.get('updated_at')
                if not version or datetime.fromisoformat(version.replace('Z', '+00:00')) != data.expected_updated_at:
                    raise AppError('Chiến dịch đã có thay đổi mới. Phần bạn đang nhập chưa được lưu; hãy tải bản mới trước khi sửa tiếp.', 409)
                self._check_brand(client, profile['company_id'], data.brand_id)
                values, planning, kpi = self._plan_values(data)
                metadata = current.get('metadata') or {}
                if data.preserve_allocation:
                    if data.total_budget_million != Decimal(str(current['total_budget_million'])):
                        raise AppError('Ngân sách đã thay đổi. Cần cập nhật phân bổ ngân sách trước khi lưu.', 422)
                    values['reserve_budget_million'] = current['reserve_budget_million']
                    for key in ('koc_percent', 'content_percent'):
                        if key in (metadata.get('planning') or {}):
                            planning[key] = metadata['planning'][key]
                        else:
                            planning.pop(key, None)
                if not data.preserve_allocation and 'budget_adjustments' in metadata:
                    metadata = {**metadata, 'budget_adjustments': {**metadata['budget_adjustments'], 'reserve_released_million': 0}}
                values.update(metadata={**metadata, 'planning': {**(metadata.get('planning') or {}), **planning}},
                              kpi={**(current.get('kpi') or {}), **kpi})
                # Compare-and-swap in one UPDATE also catches changes made after the SELECT.
                result = client.table('campaigns').update(values).eq('company_id', profile['company_id']).eq('id', campaign_id).eq('owner_id', profile['id']).eq('status', 'draft').eq('updated_at', version).execute().data
                if not result:
                    raise AppError('Chiến dịch vừa được cập nhật hoặc không còn quyền sửa. Phần bạn đang nhập chưa được lưu; hãy tải bản mới.', 409)
                return {'campaign': result[0]}
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error, migration=None) from None

    def load(self, identity, campaign_id=None):
        profile = StudioService.authorize(identity)
        company = profile['company_id']
        try:
            with self.gateway.client(access_token=identity['access_token']) as client:
                StudioService.company(client, company)
                result = {'truncated': []}
                def tenant_rows(key, table, fields, filter_key=None, ids=None, cap=500):
                    if ids == []:
                        result[key] = []
                        return
                    query = client.table(table).select(fields, count='exact').eq('company_id', company)
                    if filter_key:
                        query = query.in_(filter_key, ids)
                    response = query.order(ORDER_COLUMNS.get(table, 'created_at'), desc=True).order('id').limit(cap).execute()
                    result[key] = response.data
                    if (response.count or 0) > len(response.data):
                        result['truncated'].append(key)
                tenant_rows('campaigns', 'campaigns', CAMPAIGN_FIELDS, cap=200)
                tenant_rows('brands', 'brands', 'id,name,industry,tone,avoid_keywords,brand_rules')
                tenant_rows('rules', 'rule_configs', 'id,high_approval_threshold_million,payment_approval_threshold_million,approval_sla_days,budget_warning_percent,report_export_enabled')
                tenant_rows('relationships', 'company_koc_relationships', 'id,koc_id,stage,last_contact_at,next_contact_at,notes,metadata')
                tenant_rows('memory', 'industry_memory', 'id,industry,is_enabled,campaign_count,avg_roas,avg_fee_million,effective_kocs,content_insights,last_refreshed_at')
                selected = None
                if campaign_id:
                    rows = client.table('campaigns').select(CAMPAIGN_FIELDS).eq('company_id', company).eq('id', campaign_id).limit(1).execute().data
                    if not rows:
                        raise AppError('Không tìm thấy chiến dịch trong doanh nghiệp của bạn.', 404)
                    selected = rows[0]
                    if not any(row['id'] == campaign_id for row in result['campaigns']):
                        result['campaigns'].insert(0, selected)
                elif result['campaigns']:
                    selected = next((row for row in result['campaigns'] if row['owner_id'] == profile['id']), result['campaigns'][0])
                result['campaign'] = selected
                scopes = {'campaign_id': [selected['id']] if selected else []}
                for key, table, parent, fields in RESOURCES:
                    tenant_rows(key, table, fields, parent, scopes.get(parent, []))
                    if key in ('kocs', 'content', 'approvals', 'risks'):
                        column = {'kocs': 'campaign_koc_id', 'content': 'content_item_id', 'approvals': 'packet_id', 'risks': 'risk_id'}[key]
                        scopes[column] = [row['id'] for row in result[key]]
                ids = list({row['koc_id'] for row in result['kocs'] + result['relationships']})
                result['koc_profiles'] = client.table('koc_profiles').select(KOC_FIELDS).in_('id', ids).execute().data if ids else []
                return result
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error, migration=None) from None

    def discover(self, identity, query):
        profile = StudioService.authorize(identity)
        try:
            with self.gateway.client(access_token=identity['access_token']) as client:
                StudioService.company(client, profile['company_id'])
                def filtered():
                    request = client.table('koc_profiles').select(KOC_FIELDS, count='exact')
                    if query.search.strip():
                        request = request.ilike('display_name', f'%{literal(query.search)}%')
                    if query.platform:
                        request = request.eq('platform', query.platform)
                    if query.category.strip():
                        request = request.contains('categories', [query.category.strip()])
                    if query.region.strip():
                        request = request.ilike('region', f'%{literal(query.region)}%')
                    if query.max_fee is not None:
                        request = request.lte('avg_fee_million', query.max_fee)
                    if query.min_er:
                        request = request.gte('engagement_rate', query.min_er)
                    field = {'followers': 'follower_count', 'engagement': 'engagement_rate', 'fee': 'avg_fee_million'}[query.sort]
                    return request.order(field, desc=query.sort != 'fee', nullsfirst=False).order('id')
                page = query.page
                try:
                    result = filtered().range((page-1)*12, page*12-1).execute()
                except Exception as error:
                    if str(getattr(error, 'code', '')) != 'PGRST103':
                        raise
                    count = filtered().limit(0).execute().count or 0
                    page = max(1, min(page, (count+11)//12))
                    result = filtered().range((page-1)*12, page*12-1).execute()
                return {'items': result.data, 'total': result.count or 0, 'page': page, 'page_size': 12}
        except AppError:
            raise
        except Exception as error:
            raise supabase_error(error, migration=None) from None

    def create_campaign(self, identity, data):
        profile = StudioService.authorize(identity)
        company = profile['company_id']
        try:
            with self.gateway.client(access_token=identity['access_token']) as client:
                StudioService.company(client, company)
                existing = client.table('campaigns').select(CAMPAIGN_FIELDS).eq('company_id', company).eq('id', str(data.request_id)).eq('owner_id', profile['id']).limit(1).execute().data
                if existing:
                    return {'campaign': existing[0], 'created': False}
                self._check_brand(client, company, data.brand_id)
                values, planning, kpi = self._plan_values(data)
                company_meta = client.table('companies').select('metadata').eq('id', company).limit(1).execute().data
                metadata = {'source': 'user_campaign_wizard', 'planning': planning}
                if company_meta and str(company_meta[0].get('metadata', {}).get('is_demo', '')).lower() == 'true':
                    metadata.update(is_demo=True, exclude_from_ai_training=True, purpose='business_ui_testing')
                row = {**values, 'id': str(data.request_id), 'company_id': company, 'owner_id': profile['id'],
                       'status': 'draft', 'kpi': kpi, 'metadata': metadata}
                created = client.table('campaigns').insert(row).execute().data
                if not created:
                    raise AppError('Chưa xác nhận được chiến dịch đã lưu. Hãy thử lại.', 503)
                return {'campaign': created[0], 'created': True}
        except AppError:
            raise
        except Exception as error:
            if str(getattr(error, 'code', '')) == '23505':
                raise AppError('Bản nháp này đã được gửi trước đó. Hãy cập nhật danh sách chiến dịch.', 409) from None
            raise supabase_error(error, migration=None) from None
