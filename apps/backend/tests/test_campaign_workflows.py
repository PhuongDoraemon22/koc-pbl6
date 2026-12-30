from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.studio.campaigns import CampaignCommand, CampaignService, ERRORS
from apps.backend.tests.test_auth import PROFILE, client, headers, login


def command(action='note_add', payload=None):
    return {'action': action, 'payload': {'text': 'A note'} if payload is None else payload,
            'request_id': str(uuid4()), 'expected_updated_at': '2026-10-17T03:00:00+00:00'}


@pytest.mark.parametrize('action,payload', [
    ('note_add', {'text': ''}), ('note_add', {'text': 'x', 'company_id': str(uuid4())}),
    ('schedule', {'start_date': '2026-11-03', 'end_date': '2026-11-01'}),
    ('expense_add', {'title': 'Fee', 'spent_on': '2026-10-17', 'amount_million': -1}),
    ('expense_add', {'title': 'Fee', 'spent_on': '2026-10-17', 'amount_million': '0.001'}),
    ('targets', {'target_content_count': 0}), ('targets', {'target_content_count': 3, 'target_er': 101}),
    ('check', {'key': 'fake_ai_ready', 'done': True}), ('transition', {'status': 'approved'}),
    ('scenario_save', {'name': 'Fake prediction', 'predicted_views_min': 100000}),
    ('packet_submit', {'skip_kocs': True}), ('unknown', {}),
])
def test_invalid_command_payload(action, payload):
    with pytest.raises(ValidationError):
        CampaignCommand.model_validate(command(action, payload))


@pytest.mark.parametrize('action,payload', [
    ('note_add', {'text': ' Ghi chú tiếng Việt '}),
    ('task_save', {'title': 'Prepare', 'due_date': None}),
    ('milestone_toggle', {'id': str(uuid4()), 'done': True}),
    ('expense_add', {'title': 'Production', 'spent_on': '2026-10-17', 'amount_million': '2.35'}),
    ('targets', {'target_content_count': 3, 'target_views': 0}),
    ('check', {'key': 'utm', 'done': False}),
    ('budget_request', {'request_type': 'move_from_reserve', 'reason': 'More production', 'amount_million': 5}),
    ('packet_submit', {}), ('packet_decide', {'id': str(uuid4()), 'decision': 'approve'}),
])
def test_valid_commands_have_only_allowed_fields(action, payload):
    data = CampaignCommand.model_validate(command(action, payload))
    assert data.action == action
    assert 'company_id' not in data.payload and 'actor_id' not in data.payload


class Gateway:
    def __init__(self, error=None):
        self.client_mock = Mock()
        self.client_mock.rpc.return_value.execute.return_value = SimpleNamespace(data={'ok': True})
        if error:
            self.client_mock.rpc.return_value.execute.side_effect = error
        self.scopes = []

    @contextmanager
    def client(self, admin=False, access_token=None):
        self.scopes.append((admin, access_token))
        yield self.client_mock


def identity(role='marketing'):
    return {'profile': {**PROFILE, 'company_id': str(uuid4()), 'role': role}, 'access_token': 'caller-jwt'}


def test_command_uses_caller_jwt_not_admin_or_client_actor():
    gateway = Gateway()
    data = CampaignCommand.model_validate(command())
    result = CampaignService(gateway).command(identity(), 'campaign-id', data)
    assert result == {'ok': True} and gateway.scopes == [(False, 'caller-jwt')]
    name, args = gateway.client_mock.rpc.call_args.args
    assert name == 'campaign_command' and args['p_request'] == str(data.request_id)
    assert args['p_campaign'] == 'campaign-id' and 'p_actor_id' not in args


@pytest.mark.parametrize('marker', ERRORS)
def test_database_errors_are_sanitized_and_mapped(marker):
    error = RuntimeError(marker)
    with pytest.raises(AppError) as caught:
        CampaignService(Gateway(error)).load(identity(), str(uuid4()))
    assert caught.value.status_code == ERRORS[marker][1]
    assert caught.value.message == ERRORS[marker][0]


@pytest.mark.parametrize('code', ['PGRST202', '42P01', '42883', '42703'])
def test_missing_workflow_migration_is_actionable(code):
    error = RuntimeError('Private upstream detail')
    error.code = code
    with pytest.raises(AppError) as caught:
        CampaignService(Gateway(error)).portfolio(identity())
    assert caught.value.status_code == 503
    assert '006_campaign_workflows.sql' in caught.value.message
    assert 'Private' not in caught.value.message


@pytest.mark.parametrize('changes', [{'is_active': False}, {'company_id': None}, {'role': 'system_admin'}])
def test_reject_before_opening_client(changes):
    gateway = Gateway()
    actor = identity()
    actor['profile'].update(changes)
    with pytest.raises(AppError) as caught:
        CampaignService(gateway).portfolio(actor)
    assert caught.value.status_code == 403 and not gateway.scopes


def test_routes_auth_csrf_validation_and_service_call(client):
    campaign = str(uuid4())
    path = f'/api/v1/studio/campaigns/{campaign}/commands'
    assert client.post(path, headers=headers(client), json=command()).status_code == 401
    login(client)
    mock = Mock()
    mock.command.return_value = {'message': 'Saved'}
    mock.load.return_value = {'campaign': {'id': campaign}}
    mock.portfolio.return_value = {'total': 0}
    client.app.state.campaign_workflows = mock
    assert client.post(path, json=command()).status_code == 403
    assert client.post(path, headers=headers(client), json=command('packet_submit', {'skip': True})).status_code == 422
    mock.command.assert_not_called()
    assert client.post(path, headers=headers(client), json=command()).status_code == 200
    assert client.get(path.replace('/commands', '/workflow')).json()['campaign']['id'] == campaign
    assert client.get('/api/v1/studio/portfolio').json()['total'] == 0
