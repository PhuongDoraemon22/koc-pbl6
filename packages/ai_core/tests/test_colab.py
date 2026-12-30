import json
import sys
import types
import zipfile
from pathlib import Path

import httpx

from packages.ai_core.colab import NOTEBOOK, ROOT, SOURCE_FILES, build_bundle
from packages.ai_core.remote import ApprovedDatasetClient
from packages.ai_core.smoke import synthetic_dataset


def test_bundle_includes_only_ai_code_and_not_local_configuration(tmp_path):
    output = build_bundle(tmp_path)
    with zipfile.ZipFile(output["source_bundle"]) as archive:
        assert set(archive.namelist()) == set(SOURCE_FILES)
        assert not any(
            name.endswith((".env", ".jsonl", ".joblib")) for name in archive.namelist()
        )
    assert Path(output["notebook"]).read_bytes() == (ROOT / NOTEBOOK).read_bytes()


def test_notebook_cells_run_with_synthetic_upload_mock_approval_and_download(
    tmp_path,
    monkeypatch,
):
    from packages.ai_core import remote as remote_module

    output = build_bundle(tmp_path / "upload")
    dataset = synthetic_dataset()
    dataset_id = "f22582d2-27ed-41c4-8ebd-a33a5036478f"
    exported = {
        **dataset.manifest,
        "dataset_id": dataset_id,
        "items": [row.export_record() for row in dataset.samples],
    }
    rows = [
        {key: val for key, val in exported.items() if key != "items"},
        *[{**row, "record_type": "sample"} for row in exported["items"]],
    ]
    content = (
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n"
    ).encode("utf-8")
    uploads = {
        "ai-core-colab.zip": Path(output["source_bundle"]).read_bytes(),
        "dataset.jsonl": content,
    }
    downloads, requests = [], []
    google, colab = types.ModuleType("google"), types.ModuleType("google.colab")
    colab.files = types.SimpleNamespace(
        upload=lambda: uploads.copy(), download=downloads.append
    )
    secrets = {
        "SUPABASE_URL": "https://project.supabase.co",
        "SUPABASE_PUBLISHABLE_KEY": "test-public-key",
        "AI_TRAINING_ACCESS_TOKEN": "notebook-private-token-for-test",
    }
    colab.userdata = types.SimpleNamespace(
        get=secrets.__getitem__,
        SecretNotFoundError=KeyError,
        NotebookAccessError=PermissionError,
    )
    google.colab = colab
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.colab", colab)
    ipython = types.ModuleType("IPython")
    display = types.ModuleType("IPython.display")
    display.Markdown, display.display = lambda text: text, lambda text: None
    ipython.display = display
    monkeypatch.setitem(sys.modules, "IPython", ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", display)

    def handler(request):
        requests.append(request)
        assert request.url.path == "/rest/v1/rpc/ai_dataset_export"
        assert (
            request.headers["authorization"] == "Bearer notebook-private-token-for-test"
        )
        return httpx.Response(200, json=exported)

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        remote_module,
        "ApprovedDatasetClient",
        lambda url, key: ApprovedDatasetClient(url, key, transport=transport),
    )
    monkeypatch.setattr("tempfile.mkdtemp", lambda **kwargs: str(tmp_path / "runtime"))
    monkeypatch.syspath_prepend(str(ROOT))
    notebook = json.loads((ROOT / NOTEBOOK).read_text(encoding="utf-8"))
    scope = {}
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == [] and cell["execution_count"] is None
            compiled = compile("".join(cell["source"]), f"colab:{cell['id']}", "exec")
            if cell["id"] != "install":
                # Only repository-owned notebook cells; network and Colab UI are mocked.
                exec(compiled, scope)  # noqa: S102
    assert len(requests) == 2 and len(downloads) == 1
    with zipfile.ZipFile(downloads[0]) as archive:
        names = archive.namelist()
        assert "requirements-trained.txt" in names
        assert any(name.endswith("model.joblib") for name in names)
        assert any(name.endswith("report.md") for name in names)
        assert not any(name.endswith((".env", ".jsonl")) for name in names)
        assert not any(
            b"notebook-private-token-for-test" in archive.read(name) for name in names
        )
