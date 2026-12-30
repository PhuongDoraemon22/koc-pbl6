from fastapi.testclient import TestClient

from apps.backend.app.core import assets
from apps.backend.app.core.config import Settings
from apps.backend.app.main import create_app


def test_asset_version_changes_when_content_changes(tmp_path, monkeypatch):
    stylesheet = tmp_path / "static" / "css" / "public.css"
    stylesheet.parent.mkdir(parents=True)
    stylesheet.write_text("body { color: black; }", encoding="utf-8")
    monkeypatch.setattr(assets, "WEB_ROOT", tmp_path)

    first = assets.asset_url("css/public.css")
    assert assets.asset_url("css/public.css") == first
    stylesheet.write_text("body { color: white; }", encoding="utf-8")
    assert assets.asset_url("css/public.css") != first


def test_public_pages_use_current_asset_versions():
    with TestClient(create_app(Settings(session_secret="test-assets-only-secret"))) as client:
        for path in ("/", "/auth/login", "/auth/register"):
            response = client.get(path)
            assert response.status_code == 200
            assert assets.asset_url("css/studio.css") in response.text
            assert assets.asset_url("css/public.css") in response.text
            assert "marketing-v4" not in response.text
            assert response.headers["cache-control"] == "no-store"


def test_static_assets_revalidate_with_etag():
    with TestClient(create_app(Settings(session_secret="test-assets-only-secret"))) as client:
        url = assets.asset_url("css/public.css")
        response = client.get(url)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache"
        cached = client.get(url, headers={"If-None-Match": response.headers["etag"]})
        assert cached.status_code == 304
        assert cached.headers["cache-control"] == "no-cache"
