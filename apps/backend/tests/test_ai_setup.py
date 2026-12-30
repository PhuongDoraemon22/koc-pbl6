import json

import httpx
import pytest

from apps.backend.app.core.config import Settings
from apps.backend.scripts import setup_ai


@pytest.fixture
def configured(monkeypatch):
    settings = Settings(supabase_url='https://project.supabase.co',publishable_key='public-test-key',secret_key='private-test-secret')
    monkeypatch.setattr(setup_ai.Settings,'load',lambda:settings)
    monkeypatch.setattr(setup_ai,'dotenv_values',lambda path:{'DATABASE_URL':'postgresql://postgres:password@db.your-project.supabase.co/postgres'})
    for name in ('DATABASE_URL','AI_TRAINING_ACCESS_TOKEN','AI_TRAINING_EMAIL','AI_TRAINING_PASSWORD'):
        monkeypatch.delenv(name,raising=False)
    return settings


def api_transport(status=200,code='PGRST202'):
    def handler(request):
        if request.url.path.endswith('/koc_profiles'):
            return httpx.Response(200,json=[{'id':'fixture'}])
        assert request.url.path.endswith('/rpc/ai_runtime_models')
        assert request.headers['Authorization']=='Bearer caller-admin-token'
        return httpx.Response(status,json=[] if status==200 else {'code':code})
    return httpx.MockTransport(handler)


def test_existing_api_migration_does_not_require_database_url(configured,monkeypatch,capsys):
    def forbidden(_): raise AssertionError('Must not open PostgreSQL when API is ready')
    monkeypatch.setattr(setup_ai,'apply_database_migration',forbidden)
    assert setup_ai.main(['--apply'],access_token='caller-admin-token',transport=api_transport())==0
    result=json.loads(capsys.readouterr().out)
    assert result['ready'] and result['supabase_api_connected'] and not result['applied']
    assert 'private-test-secret' not in json.dumps(result)


def test_missing_sql_function_is_not_reported_as_bad_supabase_configuration(configured,capsys):
    assert setup_ai.main(['--apply'],access_token='caller-admin-token',transport=api_transport(404))==2
    result=json.loads(capsys.readouterr().out)
    assert result['supabase_api_connected'] is True
    assert result['ai_migration_ready'] is False and result['next_step']=='supabase_sql_editor'
    assert result['runtime_error_code']=='PGRST202'


def test_no_admin_session_reports_unknown_migration_not_missing(configured):
    result=setup_ai.check_supabase_api(configured,transport=api_transport())
    assert result['supabase_api_connected'] is True and result['ai_migration_ready'] is None


def test_forbidden_admin_rpc_is_not_treated_as_missing_migration(configured):
    result=setup_ai.check_supabase_api(configured,access_token='caller-admin-token',transport=api_transport(403,'42501'))
    assert result['supabase_api_connected'] and result['ai_migration_ready'] is None
    assert result['runtime_error_code']=='42501'


def test_network_failure_does_not_request_database_credentials(configured):
    def fail(request): raise httpx.ConnectError('private connection detail',request=request)
    result=setup_ai.check_supabase_api(configured,transport=httpx.MockTransport(fail))
    assert not result['supabase_api_connected'] and result['ai_migration_ready'] is None
    assert 'private connection detail' not in result['message']


def test_direct_postgres_apply_remains_optional(configured,monkeypatch,capsys):
    monkeypatch.setattr(setup_ai,'dotenv_values',lambda path:{'DATABASE_URL':'postgresql://postgres:test-db-password@db.example.invalid/postgres'})
    calls=[]
    monkeypatch.setattr(setup_ai,'apply_database_migration',lambda dsn:calls.append(dsn) or True)
    assert setup_ai.main(['--apply'],access_token='caller-admin-token',transport=api_transport(404))==0
    result=json.loads(capsys.readouterr().out)
    assert result['applied'] and len(calls)==1
    assert 'test-db-password' not in json.dumps(result)
