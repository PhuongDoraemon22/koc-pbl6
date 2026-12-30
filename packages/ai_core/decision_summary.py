"""Factual Vietnamese decision support from the caller's campaign workspace."""
from collections import Counter
from .campaign_report import _number
from .vietnamese import redact_contact

VERSION='decision-source-template-v1'


def summarize_decision(workspace,section):
    if section not in ('negotiation','approval'):raise ValueError('Unknown decision section')
    campaign=workspace['campaign'];cid=str(campaign['id']);evidence=[];excluded=0
    def text(value,limit=800):return redact_contact(str(value or ''))[:limit]
    def source(kind,row,facts,*,snapshot=False):
        nonlocal excluded
        if not row.get('id') or str(row.get('campaign_id',cid))!=cid:
            excluded+=1;return
        evidence.append({'kind':kind,'id':str(row['id']),'facts':facts,'frozen_snapshot':snapshot,
                         'updated_at':row.get('updated_at') or row.get('created_at'),
                         'url':f'#/campaign/packets?campaign={cid}' if section=='approval' else f'#/collaboration/negotiation?campaign={cid}'})
    title=text(campaign.get('name') or 'Chiến dịch',300)
    lines=[f'Chiến dịch: {title}.']
    if section=='negotiation':
        members={str(row['id']):row for row in workspace.get('kocs',[]) if row.get('id') and str(row.get('campaign_id',cid))==cid}
        seen=set()
        for offer in sorted(workspace.get('offers',[]),key=lambda row:(str(row.get('created_at') or ''),str(row.get('id') or ''))):
            member=members.get(str(offer.get('campaign_koc_id')))
            if not member or str(offer.get('id')) in seen:excluded+=1;continue
            seen.add(str(offer.get('id')))
            amount=_number(offer.get('amount_million'))
            facts={'campaign_koc_id':str(member['id']),'name':text(member.get('display_name'),200),
                   'from_party':text(offer.get('from_party'),50),'amount_million':amount,
                   'deliverables':text(offer.get('deliverables')),'deadline':offer.get('deadline'),
                   'note':text(offer.get('note'))}
            source('negotiation_offer',offer,facts)
            price=f'{amount:g} triệu đồng' if amount is not None else 'chưa có giá hợp lệ'
            lines.append(f'[{offer["id"]}] {facts["name"] or "KOC"}: bên {facts["from_party"] or "chưa xác định"}, {price}; yêu cầu: {facts["deliverables"] or "chưa ghi"}; hạn: {facts["deadline"] or "chưa ghi"}.')
        for member in members.values():
            facts={'name':text(member.get('display_name'),200),'quoted_fee_million':_number(member.get('quoted_fee_million')),
                   'offered_fee_million':_number(member.get('offered_fee_million')),'final_fee_million':_number(member.get('final_fee_million')),
                   'negotiation_status':text(member.get('negotiation_status'),100)}
            source('campaign_koc',member,facts)
            if facts['final_fee_million'] is not None:
                lines.append(f'[{member["id"]}] Giá chốt đã lưu của {facts["name"] or "KOC"}: {facts["final_fee_million"]:g} triệu đồng; chưa xác nhận đã ký hoặc thanh toán.')
        if not evidence:lines.append('Chưa có KOC hoặc lịch sử thương lượng để tổng hợp.')
        lines.append('Các vòng thương lượng được giữ riêng; không cộng các offer thành chi phí đã chốt.')
    else:
        packets=[row for row in workspace.get('approvals',[]) if row.get('id') and str(row.get('campaign_id',cid))==cid and isinstance(row.get('snapshot'),dict)]
        packet=max(packets,key=lambda row:row.get('packet_no') or 0,default=None)
        if packet:
            snap=packet['snapshot'];plan=snap.get('campaign') or {};scenario=snap.get('scenario') or {}
            facts={'packet_no':packet.get('packet_no'),'status':text(packet.get('status'),100),
                   'total_budget_million':_number(plan.get('total_budget_million')),
                   'scenario_name':text(scenario.get('name'),200),'estimated_cost_million':_number(scenario.get('estimated_cost_million')),
                   'snapshot_koc_count':len(snap.get('kocs') or []),'submitted_at':packet.get('submitted_at')}
            source('approval_packet',packet,facts,snapshot=True)
            lines.append(f'[{packet["id"]}] Hồ sơ số {facts["packet_no"]}, trạng thái đã lưu: {facts["status"]}; {facts["snapshot_koc_count"]} KOC trong snapshot.')
            if facts['total_budget_million'] is not None:lines.append(f'Ngân sách trong hồ sơ: {facts["total_budget_million"]:g} triệu đồng.')
            if facts['estimated_cost_million'] is not None:lines.append(f'Kịch bản trong hồ sơ: {facts["scenario_name"] or "chưa đặt tên"}, dự toán {facts["estimated_cost_million"]:g} triệu đồng; chưa phải chi phí thực tế.')
            for key,kind in (('decisions','approval_decision'),('questions','approval_question'),('conditions','approval_condition')):
                for row in workspace.get(key,[]):
                    if str(row.get('packet_id'))!=str(packet['id']):continue
                    facts={k:text(row.get(k)) for k in ('decision','reason','question','answer','content','status') if row.get(k) is not None}
                    source(kind,row,facts)
                    if kind=='approval_question' and not row.get('answer'):lines.append(f'[{row["id"]}] Câu hỏi chưa có trả lời: {text(row.get("question"))}')
                    if kind=='approval_condition':lines.append(f'[{row["id"]}] Điều kiện đã lưu ({text(row.get("status"))}): {text(row.get("content"))}')
        else:lines.append('Chưa có snapshot hồ sơ duyệt; chưa có cơ sở tóm tắt quyết định đã gửi.')
        risks=[row for row in workspace.get('risks',[]) if row.get('status') not in ('resolved','dismissed')]
        for row in risks:source('current_risk',row,{'title':text(row.get('title')),'level':text(row.get('level'),50),'status':text(row.get('status'),100),'evidence':text(row.get('evidence'))})
        lines.append(f'Có {sum(row["kind"]=="current_risk" for row in evidence)} rủi ro hiện tại cần đối chiếu; đây là dữ liệu đang lưu, không tự coi thuộc snapshot hồ sơ.')
        lines.append('Người có thẩm quyền xem nguồn và quyết định; bản tóm tắt không khuyến nghị tự động duyệt hoặc từ chối.')
    return {'campaign_id':cid,'section':section,'title':title,'text':'\n'.join(lines),'evidence':evidence,
            'counts':dict(Counter(row['kind'] for row in evidence)),'excluded_records':excluded,
            'method':'controlled_source_template','rule_version':VERSION,'used_llm':False,'requires_review':True,
            'automatically_persisted':False,'is_demo':bool((campaign.get('metadata') or {}).get('is_demo')),
            'limitations':['Thông tin do người dùng nhập và chưa được xác minh độc lập.',
                           'Phân biệt snapshot hồ sơ với dữ liệu hiện tại; số liệu thiếu giữ trống.',
                           'Không xác nhận tính pháp lý của hợp đồng hoặc tự chuyển bước phê duyệt.']}
