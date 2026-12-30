"""Frozen model forecasts and source-matched weekly monitoring; no training jobs."""
import logging
import threading
from datetime import UTC,datetime
from uuid import UUID
from pydantic import AwareDatetime,Field
from ...core.errors import AppError
from .operations import OperationsService,Payload
from .retraining import RetrainingService

logger=logging.getLogger(__name__)


class MonitoringPolicy(Payload):
    request_id:UUID
    company_id:UUID
    expected_updated_at:AwareDatetime|None=None
    deviation_threshold:float=Field(default=.09,ge=.01,le=1,allow_inf_nan=False,strict=True)
    mape_threshold:float=Field(default=.10,ge=.01,le=1,allow_inf_nan=False,strict=True)
    coverage_threshold:float=Field(default=.70,ge=.1,le=.99,allow_inf_nan=False,strict=True)
    min_weekly_samples:int=Field(default=5,ge=1,le=1000,strict=True)


class MonitoringService(OperationsService):
    def catalog(self,identity,company_id=None):
        RetrainingService.authorize(identity)
        return self.rpc(identity,'ai_monitoring_list',{'p_company':str(company_id) if company_id else None})

    def policy(self,identity,data):
        RetrainingService.authorize(identity,review=True)
        return self.rpc(identity,'ai_monitoring_policy_save',{'p_request':str(data.request_id),'p_company':str(data.company_id),
            'p_version':data.expected_updated_at.isoformat() if data.expected_updated_at else None,
            'p_data':data.model_dump(mode='json',exclude={'request_id','company_id','expected_updated_at'})})

    def private(self,name,params):
        try:
            with self.gateway.client(admin=True) as client:return client.rpc(name,params).execute().data
        except AppError:raise
        except Exception as error:
            code=str(getattr(error,'code',''))
            if code in ('PGRST202','42P01','42883','42703'):
                raise AppError('Cần chạy 027_ai_monitoring.sql sau 026 trong Supabase SQL Editor.',503) from None
            raise AppError('Chưa cập nhật được theo dõi dự báo; nguồn hoặc kỳ đo chưa hợp lệ.',409) from None

    def tick(self,identity=None):
        if identity is not None:RetrainingService.authorize(identity,review=True)
        return self.private('ai_monitoring_tick',{})

    def capture(self,identity,event_id,campaign,rows):
        if (campaign.get('metadata') or {}).get('is_demo'):
            return {'state':'excluded_demo','recorded':0}
        if not rows:return {'state':'no_eligible_model_forecast','recorded':0}
        from datetime import date
        from zoneinfo import ZoneInfo
        try:
            start=date.fromisoformat(campaign['start_date']);end=date.fromisoformat(campaign['end_date'])
        except (KeyError,TypeError,ValueError):return {'state':'missing_campaign_period','recorded':0}
        if (end-start).days!=6 or start<=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date():
            return {'state':'requires_future_exact_seven_day_campaign','recorded':0}
        result=self.private('ai_monitoring_record',{'p_actor':identity['profile']['id'],'p_event':str(event_id),'p_rows':rows})
        return {'state':'frozen_model_forecast',**result}


class MonitoringRunner:
    """One bounded database reconciliation per five minutes, no scraping/compute."""
    def __init__(self,service,interval_seconds=300):
        self.service=service;self.interval=interval_seconds;self.event=threading.Event();self.thread=None
        self.last_result=None;self.last_error=None;self.last_attempt_at=None;self.last_success_at=None

    def status(self):
        running=bool(self.thread and self.thread.is_alive())
        return {'running':running,'state':'stopped' if not running else 'error' if self.last_error else 'ready' if self.last_success_at else 'waiting',
            'last_attempt_at':self.last_attempt_at,'last_success_at':self.last_success_at,'interval_seconds':self.interval}

    def run_once(self):
        self.last_attempt_at=datetime.now(UTC).isoformat()
        try:
            self.last_result=self.service.tick();self.last_error=None;self.last_success_at=datetime.now(UTC).isoformat()
        except Exception as error:
            self.last_error=type(error).__name__
            logger.warning('AI monitoring reconciliation unavailable (%s)',self.last_error)

    def start(self):
        if self.thread and self.thread.is_alive():return
        self.event.clear()
        def loop():
            while not self.event.is_set():
                self.run_once()
                if self.event.wait(self.interval):break
        self.thread=threading.Thread(target=loop,name='ai-monitoring',daemon=True);self.thread.start()

    def stop(self):
        self.event.set()
        if self.thread:self.thread.join(timeout=30)
