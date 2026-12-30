"""Reviewable campaign teams, including the stage before quotes exist."""
from decimal import Decimal,InvalidOperation
from math import isfinite

VERSION='campaign_teams_vi_v1'

def _fee(row):
    if row.get('fee_million') is None:return None
    try:
        value=Decimal(str(row['fee_million']))
        return value if value.is_finite() and value>=0 else None
    except (InvalidOperation,ValueError):return None

def _tier(row):
    value=row.get('follower_count')
    if value is None or isinstance(value,bool):return 3
    try:value=float(value)
    except (ValueError,TypeError):return 3
    if not isfinite(value) or value<0:return 3
    return 0 if value<100000 else 1 if value<300000 else 2

def campaign_teams(candidates,budget_million,*,max_count=5,min_count=1,max_fee_share=.4,required_categories=(),optimized=None):
    budget=Decimal(str(budget_million))
    if not budget.is_finite() or budget<=0 or not 1<=min_count<=max_count<=20 or not 0<max_fee_share<=1:
        raise ValueError('Ngân sách, tỷ trọng phí hoặc số lượng KOC chưa hợp lệ.')
    pool=[];seen=set()
    for row in candidates:
        identifier=str(row.get('id') or '')
        try:utility=float(row.get('utility',0))
        except (ValueError,TypeError):continue
        if not identifier or identifier in seen or not isfinite(utility) or not 0<utility<=100:continue
        if row.get('fee_million') is not None and _fee(row) is None:continue
        seen.add(identifier);pool.append(row)
    ranked=sorted(pool,key=lambda r:(-float(r['utility']),str(r['id'])))
    quote_known=[r for r in ranked if _fee(r) is not None]
    orderings=[('content','Ưu tiên nội dung','Ưu tiên các hồ sơ có nội dung quan sát gần brief nhất.',ranked)]
    buckets=[[r for r in ranked if _tier(r)==tier] for tier in range(4)]
    diversified=[bucket[index] for index in range(max((len(b) for b in buckets),default=0)) for bucket in buckets if index<len(bucket)]
    orderings.append(('diverse','Đa dạng tầm cỡ','Kết hợp các nhóm quy mô KOC; cần kiểm tra khán giả trùng nhau.',diversified))
    if len(quote_known)>=min_count:
        orderings.append(('cost','Ưu tiên chi phí đã ghi nhận','Sắp xếp phí tham khảo đã có; cần xác nhận giá và điều kiện.',sorted(quote_known,key=lambda r:(_fee(r),-float(r['utility']),str(r['id'])))))
    else:
        orderings.append(('micro','Ưu tiên KOC quy mô nhỏ','Ưu tiên nhóm dưới 100.000 người theo dõi, không suy đoán phí rẻ hơn.',sorted(ranked,key=lambda r:(_tier(r),-float(r['utility']),str(r['id'])))))
    alternatives=[];teams=set()
    def add(identifier,title,description,rows):
        if len(rows)<min_count or not set(required_categories).issubset({label for row in rows for label in row.get('categories',[])}):return
        key=tuple(sorted(str(row['id']) for row in rows))
        if key in teams:return
        teams.add(key)
        fees=[_fee(row) for row in rows];known=[fee for fee in fees if fee is not None]
        missing=len(fees)-len(known);cost=sum(known,Decimal(0));followers=[row.get('follower_count') for row in rows]
        total_followers=sum(followers) if all(isinstance(v,(int,float)) and not isinstance(v,bool) and isfinite(v) and v>=0 for v in followers) else None
        alternatives.append({'id':identifier,'title':title,'description':description,'team':rows,
            'feasible':not missing and cost<=budget,'quote_required':bool(missing),'state':'needs_quotes' if missing else 'recorded_costs',
            'cost_million':None if missing else float(cost),'known_cost_million':float(cost) if known else None,
            'missing_quotes':missing,'known_quotes':len(known),'budget_million':float(budget),
            'remaining_million':None if missing else float(budget-cost),'total_profile_followers':total_followers,
            'is_unique_reach':False,'is_performance_forecast':False,'requires_review':True,'automatically_persisted':False})
    if optimized and optimized.get('feasible'):
        add('optimized','Tối ưu trong ngân sách đã biết','Tối ưu tổng mức tương đồng nội dung, dùng phí đã ghi nhận.',optimized['team'])
    for identifier,title,description,order in orderings:
        selected=[];known_cost=Decimal(0)
        for row in order:
            fee=_fee(row)
            if fee is not None and (fee>budget*Decimal(str(max_fee_share)) or known_cost+fee>budget):continue
            selected.append(row)
            if fee is not None:known_cost+=fee
            if len(selected)==max_count:break
        add(identifier,title,description,selected)
        if len(alternatives)==3:break
    return {'alternatives':alternatives,'suggestion_version':VERSION,'quote_missing_profiles':sum(_fee(row) is None for row in pool),
        'eligible_profiles':len(pool),'requires_review':True,'automatically_persisted':False,
        'limitations':['Đội hình thiếu phí phục vụ shortlist/hỏi báo giá, chưa xác nhận đáp ứng ngân sách.',
            'Tổng lượt theo dõi không phải khán giả duy nhất, lượt xem hoặc hiệu quả dự báo.',
            'Mức tương đồng do encoder cục bộ cung cấp; chọn đội hình là thuật toán có ràng buộc.']}
