"""Source-bound Vietnamese campaign summaries; never invent missing outcomes."""
import math
from datetime import date

from .vietnamese import redact_contact

VERSION='campaign-source-template-v1'
FIELDS={'views':'Lượt xem','engagements':'Tương tác','clicks':'Lượt nhấp',
        'orders':'Đơn hàng','cost_million':'Chi phí (triệu đồng)',
        'revenue_million':'Doanh thu đã nhập (triệu đồng)'}


def _number(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)):return None
    return value if math.isfinite(value) and value>=0 else None


def _day(value):
    try:return date.fromisoformat(str(value))
    except (TypeError,ValueError):return None


def summarize_campaign(workspace,*,today=None):
    today=today or date.today()
    campaign=workspace['campaign'];cid=str(campaign['id'])
    evidence=[];excluded=0;seen=set()
    approved=[p for p in workspace.get('approvals',[]) if p.get('status')=='approved' and isinstance(p.get('snapshot'),dict)]
    baseline=max(approved,key=lambda p:p.get('packet_no',0),default=None)
    snap=(baseline or {}).get('snapshot') or {}
    scenario=snap.get('scenario') or {};approved_campaign=snap.get('campaign') or {}
    for row in workspace.get('actuals',[]):
        start,end=_day(row.get('measured_from')),_day(row.get('measured_to'))
        key=str(row.get('id') or '')
        if (not key or key in seen or str(row.get('campaign_id',cid))!=cid or not str(row.get('source') or '').strip()
                or not start or not end or not start<=end<=today):
            excluded+=1;continue
        seen.add(key)
        values={k:_number(row.get(k)) for k in FIELDS}
        item={'id':key,'source':redact_contact(str(row['source']))[:1000],
              'measured_from':start.isoformat(),'measured_to':end.isoformat(),'values':values,
              'source_kind':'operator_entered_campaign_measurement','independently_verified':False,'deviations':[]}
        # Compare only to the frozen approved scenario and its exact period.
        # Current draft scenarios or partial windows cannot become that baseline.
        exact_period=(start==_day(approved_campaign.get('start_date')) and end==_day(approved_campaign.get('end_date')))
        if baseline and exact_period:
            for field,prefix in (('views','predicted_views'),('engagements','predicted_engagement')):
                low,high=_number(scenario.get(prefix+'_min')),_number(scenario.get(prefix+'_max'))
                if values[field] is not None and low is not None and high is not None and low<=high:
                    item['deviations'].append({'metric':field,'actual':values[field],'lower':low,'upper':high,
                        'position':'below' if values[field]<low else 'above' if values[field]>high else 'within',
                        'approval_id':baseline['id'],'scenario_id':scenario.get('id'),
                        'is_ai_forecast':False,'baseline_kind':'approved_scenario_record'})
        item['baseline_period_matches']=exact_period if baseline else False
        evidence.append(item)
    evidence.sort(key=lambda r:(r['measured_to'],r['id']),reverse=True)
    title=redact_contact(str(campaign.get('name') or 'Chiến dịch'))[:300]
    lines=[f'Chiến dịch: {title}',f'Trạng thái đã lưu: {campaign.get("status", "chưa có")}.',
           f'Có {len(evidence)} bản đo có nguồn và kỳ đo hợp lệ.']
    if (campaign.get('metadata') or {}).get('is_demo'):lines.append('Dữ liệu minh họa; không dùng làm kết quả triển khai thật.')
    for row in evidence:
        facts='; '.join(f'{label}: {row["values"][key]:,}' for key,label in FIELDS.items() if row['values'][key] is not None)
        lines.append(f'[{row["id"]}] {row["measured_from"]} → {row["measured_to"]}: {facts or "Chưa có số liệu hợp lệ"}. Nguồn: {row["source"]}.')
    if not evidence:lines.append('Chưa đủ số liệu thực tế để kết luận hiệu quả.')
    lines.append('Các bản đo được trình bày riêng; chưa cộng gộp vì kỳ đo có thể chồng lặp.')
    return {'campaign_id':cid,'title':title,'text':'\n'.join(lines),'method':'controlled_source_template',
            'rule_version':VERSION,'used_llm':False,'evidence':evidence,'excluded_measurements':excluded,
            'baseline':{'approval_id':baseline['id'],'packet_no':baseline.get('packet_no'),
                        'scenario_id':scenario.get('id')} if baseline else None,
            'is_demo':bool((campaign.get('metadata') or {}).get('is_demo')),
            'requires_review':True,'automatically_persisted':False,
            'limitations':['Số liệu do người phụ trách nhập có nguồn; chưa được xác minh độc lập.',
                           'Dữ liệu thiếu được giữ trống; số 0 chỉ xuất hiện khi bản đo lưu số 0.',
                           'Đối chiếu khoảng kịch bản đã duyệt không xác nhận đó là dự báo AI.',
                           'Chỉ đối chiếu độ lệch khi kỳ đo khớp kỳ chiến dịch trong snapshot đã duyệt.']}
