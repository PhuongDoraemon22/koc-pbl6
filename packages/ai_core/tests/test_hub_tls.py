import ssl
from types import SimpleNamespace
from packages.ai_core.suite import configure_hub_tls


def test_hub_requests_api_uses_validated_os_ssl_context():
    captured={}
    hub=SimpleNamespace(configure_http_backend=lambda **kwargs:captured.update(kwargs))
    configure_hub_tls(hub)
    with captured['backend_factory']() as session:
        context=session.get_adapter('https://huggingface.co').poolmanager.connection_pool_kw['ssl_context']
        assert isinstance(context,ssl.SSLContext) and context.check_hostname and context.verify_mode==ssl.CERT_REQUIRED
        assert session.verify is True


def test_hub_httpx_api_keeps_tls_verification(monkeypatch):
    captured={};hub=SimpleNamespace(set_client_factory=lambda factory:captured.update(factory=factory))
    monkeypatch.setattr('packages.ai_core.suite.httpx.Client',lambda **kwargs:kwargs)
    configure_hub_tls(hub);settings=captured['factory']()
    assert settings['verify'].verify_mode==ssl.CERT_REQUIRED and settings['verify'].check_hostname
