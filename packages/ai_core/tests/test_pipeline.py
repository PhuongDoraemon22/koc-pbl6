import copy
import json
import unicodedata
from pathlib import Path
from unittest.mock import Mock

import httpx
import joblib
import pytest

from packages.ai_core.__main__ import main
from packages.ai_core.datasets import DatasetError, from_export, parse_jsonl
from packages.ai_core.remote import ApprovedDatasetClient
from packages.ai_core.smoke import synthetic_dataset
from packages.ai_core.training import fit_and_evaluate, train

DATASET_ID = "f22582d2-27ed-41c4-8ebd-a33a5036478f"


@pytest.fixture
def exported():
    dataset = synthetic_dataset()
    return {
        **dataset.manifest,
        "dataset_id": DATASET_ID,
        "items": [row.export_record() for row in dataset.samples],
    }


def jsonl(value):
    manifest = {key: val for key, val in value.items() if key != "items"}
    return (
        "\n".join(
            json.dumps(row, ensure_ascii=False)
            for row in [
                {**manifest, "record_type": "manifest"},
                *[{**row, "record_type": "sample"} for row in value["items"]],
            ]
        )
        + "\n"
    ).encode("utf-8")


def test_reads_actual_export_contract_with_unicode_bom_and_escaped_newline(exported):
    exported["items"][0]["text"] += "\nMột dòng tiếng Việt khác."
    data = parse_jsonl(b"\xef\xbb\xbf" + jsonl(exported))
    assert len(data.samples) == 36 and "\n" in data.samples[0].text
    assert data.samples[0].source["raw_excluded_from_training"] is True
    assert all(
        len({row.split for row in data.samples if row.koc_id == koc}) == 1
        for koc in {row.koc_id for row in data.samples}
    )
    assert set(data.summary()["splits"]) == {"train", "validation", "test"}


def test_unicode_line_separators_in_captions_do_not_split_jsonl_records(exported):
    exported["items"][0]["text"] += " Dòng\u2028phân cách\u0085Unicode."
    assert len(parse_jsonl(jsonl(exported)).samples) == 36


@pytest.mark.parametrize(
    "problem",
    [
        "task",
        "digest",
        "label",
        "split",
        "duplicate_id",
        "duplicate_text",
        "koc_overlap",
        "empty_test",
        "single_class",
        "unknown_record",
        "extra_field",
        "revoked",
        "source",
    ],
)
def test_rejects_invalid_or_leaking_dataset(exported, problem):
    rows = exported["items"]
    if problem == "task":
        exported["task"] = "sentiment"
    elif problem == "digest":
        exported["snapshot_digest"] = "missing"
    elif problem == "label":
        rows[0]["label"] = None
    elif problem == "split":
        rows[0]["split"] = []
    elif problem == "duplicate_id":
        rows[1]["id"] = rows[0]["id"]
    elif problem == "duplicate_text":
        rows[1]["text"] = "  " + rows[0]["text"].upper() + "  "
    elif problem == "koc_overlap":
        rows[12]["koc_id"] = rows[0]["koc_id"]
    elif problem == "empty_test":
        exported["items"] = [row for row in rows if row["split"] != "test"]
    elif problem == "single_class":
        for row in rows:
            if row["split"] == "train":
                row["label"] = "Làm đẹp"
    elif problem == "unknown_record":
        payload = jsonl(exported).replace(
            b'"record_type": "sample"', b'"record_type": "manifest"', 1
        )
        with pytest.raises(DatasetError):
            parse_jsonl(payload)
        return
    elif problem == "extra_field":
        rows[0]["excluded"] = True
    elif problem == "revoked":
        exported["status"] = "revoked"
    elif problem == "source":
        rows[0]["source"]["table"] = "campaigns"
    with pytest.raises(DatasetError):
        from_export(exported)


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"[]\n",
        b"{}\n",
        b"\xff",
        b'{"record_type":"manifest","task":"content_category","task":"sentiment"}\n',
        b'{"record_type":"manifest","task":NaN}\n',
    ],
)
def test_rejects_malformed_json(content):
    with pytest.raises(DatasetError):
        parse_jsonl(content)


def test_current_server_export_must_match_all_samples_not_just_manifest(exported):
    local = from_export(exported)
    remote_value = copy.deepcopy(exported)
    requests = []

    def handler(request):
        requests.append(request)
        assert request.headers["authorization"] == "Bearer private-access-token"
        assert json.loads(request.content) == {"p_dataset": DATASET_ID}
        return httpx.Response(200, json=remote_value)

    with ApprovedDatasetClient(
        "https://project.supabase.co",
        "public-key",
        transport=httpx.MockTransport(handler),
    ) as remote:
        remote.authenticate(access_token="private-access-token")
        assert remote.verify(local, DATASET_ID)["status"] == "ready"
        remote_value["items"].reverse()
        assert (
            remote.verify(local, DATASET_ID)["content_sha256"] == local.content_sha256
        )
        remote_value["items"][0]["text"] += " Tệp đã bị thay đổi."
        with pytest.raises(DatasetError, match="không khớp"):
            remote.verify(local, DATASET_ID)
    assert len(requests) == 3


@pytest.mark.parametrize("status", [401, 403, 400, 503, 302])
def test_remote_fails_closed_without_printing_secrets_or_database_errors(
    exported, status
):
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            status, text="private database detail and password"
        )
    )
    with ApprovedDatasetClient(
        "https://project.supabase.co", "public-key", transport=transport
    ) as remote:
        remote.authenticate(access_token="private-access-token")
        with pytest.raises(DatasetError) as caught:
            remote.verify(from_export(exported), DATASET_ID)
    assert "private" not in str(caught.value) and "password" not in str(caught.value)


def test_password_authentication_uses_publishable_key_and_user_token(exported):
    def handler(request):
        assert request.headers["apikey"] == "public-key"
        if request.url.path == "/auth/v1/token":
            assert request.url.params["grant_type"] == "password"
            assert json.loads(request.content) == {
                "email": "admin@example.invalid",
                "password": "secret",
            }
            return httpx.Response(200, json={"access_token": "user-access"})
        assert request.headers["authorization"] == "Bearer user-access"
        return httpx.Response(200, json=exported)

    with ApprovedDatasetClient(
        "https://project.supabase.co",
        "public-key",
        transport=httpx.MockTransport(handler),
    ) as remote:
        remote.authenticate(email="admin@example.invalid", password="secret")
        assert (
            remote.verify(from_export(exported), DATASET_ID)["dataset_id"] == DATASET_ID
        )


def test_validation_and_test_text_never_enters_fitted_features_or_model_selection(
    exported,
):
    for row in exported["items"]:
        if row["split"] in ("validation", "test"):
            row["text"] += " zzzqqqwwwexclusive"
    first, first_metrics = fit_and_evaluate(from_export(exported))
    assert "zzz" not in first.named_steps["tfidf"].vocabulary_
    assert first.named_steps["classifier"].class_weight == "balanced"
    for row in exported["items"]:
        if row["split"] == "test":
            row["label"] = "Ngành chỉ có ở test"
    second, second_metrics = fit_and_evaluate(from_export(exported))
    assert first_metrics["selection"] == second_metrics["selection"]
    assert (
        first.named_steps["tfidf"].vocabulary_
        == second.named_steps["tfidf"].vocabulary_
    )
    assert "Ngành chỉ có ở test" in second_metrics["test"]["per_class"]
    assert second_metrics["test"]["macro_f1"] == 0


def test_unseen_classes_are_visible_in_counts_warnings_and_zero_recall(exported):
    exported["items"][-1]["label"] = "Công nghệ"
    data = from_export(exported)
    _, metrics = fit_and_evaluate(data)
    assert any("vắng trong train" in message for message in data.summary()["warnings"])
    assert metrics["test"]["per_class"]["Công nghệ"]["recall"] == 0


def test_training_checks_revocation_twice_and_saves_versioned_model_and_reports(
    tmp_path,
):
    dataset = synthetic_dataset()
    verify = Mock(return_value={"dataset_id": DATASET_ID, "status": "ready"})
    result = train(
        dataset,
        verify,
        model_root=tmp_path / "models",
        report_root=tmp_path / "reports",
    )
    assert verify.call_count == 2
    model_dir, report_dir = Path(result["model_dir"]), Path(result["report_dir"])
    artifact = joblib.load(model_dir / "model.joblib")
    report = json.loads((report_dir / "report.json").read_text(encoding="utf-8"))
    assert artifact["metadata"]["status"] == "experimental"
    assert (
        artifact["metadata"]["dataset"]["snapshot_digest"]
        == dataset.manifest["snapshot_digest"]
    )
    assert report["verification"]["before_save"]["status"] == "ready"
    assert report["metrics"]["selection"]["refit_on_validation"] is False
    assert len(report["artifact_sha256"]) == 64 and len(report["file_sha256"]) == 64
    assert "scikit-learn" in report["environment"]
    assert "Kết quả từng ngành" in (report_dir / "report.md").read_text(
        encoding="utf-8"
    )
    assert dataset.samples[0].text not in (report_dir / "report.json").read_text(
        encoding="utf-8"
    )
    other = train(
        dataset,
        verify,
        model_root=tmp_path / "models",
        report_root=tmp_path / "reports",
    )
    assert (
        other["run_id"] != result["run_id"] and (model_dir / "model.joblib").is_file()
    )


@pytest.mark.parametrize("reject_at", [1, 2])
def test_revoked_dataset_creates_no_model_or_report(tmp_path, reject_at):
    calls = 0

    def verify():
        nonlocal calls
        calls += 1
        if calls == reject_at:
            raise DatasetError("Dataset đã thu hồi.")
        return {"status": "ready"}

    with pytest.raises(DatasetError, match="thu hồi"):
        train(
            synthetic_dataset(),
            verify,
            model_root=tmp_path / "models",
            report_root=tmp_path / "reports",
        )
    assert not list(tmp_path.iterdir())


def test_cli_inspect_is_local_and_smoke_is_marked_synthetic(tmp_path, exported, capsys):
    path = tmp_path / "dataset.jsonl"
    path.write_bytes(jsonl(exported))
    assert main(["inspect", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["approval_verified_online"] is False
    assert main(["smoke-test", "--output-dir", str(tmp_path / "smoke")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["data_kind"] == "synthetic_smoke_test"
    report = json.loads(
        (Path(result["report_dir"]) / "report.json").read_text(encoding="utf-8")
    )
    assert report["verification"]["before_training"]["status"] == "synthetic_only"
    path.write_bytes(b"bad json")
    assert main(["inspect", str(path)]) == 2
    assert "Lỗi:" in capsys.readouterr().err


def test_saved_pipeline_keeps_preprocessing_for_future_inference(tmp_path):
    result = train(
        synthetic_dataset(),
        lambda: {"status": "ready", "dataset_id": DATASET_ID},
        model_root=tmp_path / "models",
        report_root=tmp_path / "reports",
    )
    artifact = joblib.load(Path(result["model_dir"]) / "model.joblib")
    model = artifact["pipeline"]
    text = "Chăm sóc da với kem dưỡng và mỹ phẩm dịu nhẹ."
    decomposed = unicodedata.normalize("NFD", text.upper()).replace(" ", "\t  ")
    assert (
        model.predict_proba([text]).tolist()
        == model.predict_proba([decomposed]).tolist()
    )


@pytest.mark.parametrize("local_file", [True, False])
def test_cli_train_with_mocked_live_approval_and_no_interactive_secrets(
    tmp_path,
    exported,
    monkeypatch,
    capsys,
    local_file,
):
    from packages.ai_core import remote as remote_module

    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.path == "/rest/v1/rpc/ai_dataset_export"
        assert request.headers["authorization"] == "Bearer test-user-token"
        return httpx.Response(200, json=exported)

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        remote_module,
        "ApprovedDatasetClient",
        lambda url, key: ApprovedDatasetClient(url, key, transport=transport),
    )
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "test-public-key")
    monkeypatch.setenv("AI_TRAINING_ACCESS_TOKEN", "test-user-token")
    args = [
        "train",
        "--env-file",
        str(tmp_path / "unused.env"),
        "--model-root",
        str(tmp_path / "models"),
        "--report-root",
        str(tmp_path / "reports"),
    ]
    if local_file:
        path = tmp_path / "dataset.jsonl"
        path.write_bytes(jsonl(exported))
        args.insert(1, str(path))
    else:
        args += ["--dataset-id", DATASET_ID]
    assert main(args) == 0
    output = capsys.readouterr()
    result = json.loads(output.out)
    assert len(calls) == (2 if local_file else 3)
    assert result["data_kind"] == "approved_snapshot"
    assert "test-user-token" not in output.out + output.err
