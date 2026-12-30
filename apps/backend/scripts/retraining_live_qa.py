"""Verify deployed retraining RPCs through local HTTP; keep explicit QA audit rows."""
import json
from datetime import UTC,datetime
from pathlib import Path
from uuid import uuid4
import httpx


def main():
    accounts=json.loads(Path('.local/demo_accounts.json').read_text(encoding='utf-8'))['accounts']
    clients={};base='http://127.0.0.1:8000';evidence={'checked_at':datetime.now(UTC).isoformat(),'real_supabase':True,'checks':[],'qa_audit_rows_retained':True}
    def request(role,path,body=None):
        if role not in clients:
            client=clients[role]=httpx.Client(base_url=base,timeout=90,trust_env=False)
            client.get('/auth/login');account=next(a for a in accounts if a['role']==role)
            response=client.post('/api/v1/auth/login',headers={'origin':base,'x-csrf-token':client.cookies['koc_csrf']},json={'email':account['email'],'password':account['password']})
            assert response.status_code==200,'Role login failed: '+role
        client=clients[role];headers={'origin':base,'x-csrf-token':client.cookies['koc_csrf']}
        return client.get(path) if body is None else client.post(path,headers=headers,json=body)
    endpoint='/api/v1/ai/retraining';created=[]
    try:
        for role in ('system_admin','marketing','marketing_manager','business_admin'):
            response=request(role,endpoint);assert response.status_code==200,f'{role}: queue not deployed ({response.status_code})'
            evidence['checks'].append(role+': live scoped list')
        task=next((task for task in ('sentiment','er_forecast','content_category') if not any(r['task']==task and r['campaign_id'] is None and r['status'] in ('requested','in_review','training') for r in request('system_admin',endpoint).json()['items'])),None)
        assert task,'All general-data tasks already have pending requests; no QA writes performed.'
        payload={'request_id':str(uuid4()),'task':task,'reason':'[QA nghiệm thu] Kiểm tra luồng yêu cầu dữ liệu; không yêu cầu huấn luyện thực hoặc thay model.'}
        response=request('marketing',endpoint,payload);assert response.status_code==200,'Create failed'
        row=response.json();created.append(row['id'])
        replay=request('marketing',endpoint,payload);assert replay.status_code==200 and replay.json()['id']==row['id']
        command={'request_id':str(uuid4()),'expected_updated_at':row['updated_at'],'status':'in_review','note':'[QA nghiệm thu] Admin đối chiếu yêu cầu; không khởi chạy compute.'}
        assert request('marketing',endpoint+'/'+row['id']+'/commands',command).status_code==403
        response=request('system_admin',endpoint+'/'+row['id']+'/commands',command);assert response.status_code==200
        reviewed=response.json()
        stale={**command,'request_id':str(uuid4()),'status':'rejected','note':'[QA nghiệm thu] Xác minh chặn phiên bản đã cũ.'}
        assert request('system_admin',endpoint+'/'+row['id']+'/commands',stale).status_code==409
        rejected={**stale,'request_id':str(uuid4()),'expected_updated_at':reviewed['updated_at'],'note':'[QA nghiệm thu] Kết thúc kiểm tra luồng; không có nhu cầu train thật, không thay model hoặc dữ liệu chiến dịch.'}
        response=request('system_admin',endpoint+'/'+row['id']+'/commands',rejected);assert response.status_code==200 and response.json()['status']=='rejected'
        assert request('system_admin',endpoint+'/'+row['id']+'/commands',rejected).status_code==200
        final=request('marketing',endpoint).json();item=next(r for r in final['items'] if r['id']==row['id'])
        assert len(item['history'])==3 and item['status']=='rejected'
        evidence['checks']+=['Marketing create/replay; cannot review','Admin triage; stale version rejected; rejection replay stable','Requester sees terminal status and three audit steps; no compute or activation']
        evidence['qa_request_ids']=created;evidence['live_deployed']=True
        Path('data/reports/ai-retraining-live-http.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(evidence,ensure_ascii=False,indent=2))
    finally:
        for client in clients.values():client.close()


if __name__=='__main__':main()
