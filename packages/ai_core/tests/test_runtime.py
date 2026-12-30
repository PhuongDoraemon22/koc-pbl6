import copy
import io
import itertools
import json
import zipfile

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression

from packages.ai_core.planning import content_checks, draft_brief, optimize_team
from packages.ai_core.portable import ArtifactError, export_embedding_head, export_pipeline, load_pipeline, read_bundle, write_bundle
from packages.ai_core.runtime import ModelStore
from packages.ai_core.smoke import synthetic_dataset
from packages.ai_core.suite import train_category, train_sentiment
from packages.ai_core.training import fit_and_evaluate
from packages.ai_core.vietnamese import normalize_text, redact_contact


@pytest.fixture
def artifact():
    model, _ = fit_and_evaluate(synthetic_dataset())
    return export_pipeline(model, {"task": "content_category", "run_id": "synthetic-test-model", "data_kind": "synthetic_smoke_test"}, preprocessing="caption-nfc-v1")


def test_portable_model_preserves_predictions_and_probabilities(artifact):
    expected, _ = fit_and_evaluate(synthetic_dataset())
    restored = load_pipeline(artifact)
    text = ["Chăm sóc da nhạy cảm, chọn kem chống nắng.", "Phối đồ đẹp đi làm và du lịch."]
    assert list(expected.predict(text)) == list(restored.predict(text))
    np.testing.assert_allclose(expected.predict_proba(text), restored.predict_proba(text), atol=1e-12)


@pytest.mark.parametrize("bad", ["nan", "shape", "preprocessor", "class", "vocabulary", "path"])
def test_portable_model_rejects_invalid_or_executable_configuration(artifact, bad):
    item = copy.deepcopy(artifact)
    if bad == "nan": item["classifier"]["coefficients"][0][0] = float("nan")
    if bad == "shape": item["classifier"]["intercept"] = []
    if bad == "preprocessor": item["preprocessing"] = "os.system"
    if bad == "class": item["classifier"]["classes"] = ["one"]
    if bad == "vocabulary": item["vectorizer"]["vocabulary"].append(item["vectorizer"]["vocabulary"][0])
    if bad == "path": item["metadata"]["run_id"] = "../../outside"
    with pytest.raises(ArtifactError): load_pipeline(item)


def test_bundle_integrity_and_no_pickle_loading(artifact, tmp_path):
    path = write_bundle([artifact], tmp_path / "bundle.zip")
    restored, digest = read_bundle(path.read_bytes())[0]
    assert restored == artifact and len(digest) == 64
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as z:
        z.writestr("manifest.json", '{}')
        z.writestr("../../run.py", "raise SystemExit('not executed')")
    with pytest.raises(ArtifactError): read_bundle(raw.getvalue())
    raw = io.BytesIO()
    with zipfile.ZipFile(path) as original, zipfile.ZipFile(raw, "w") as z:
        for name in original.namelist():
            z.writestr(name, original.read(name) + (b" " if name.endswith('category.json') else b""))
    with pytest.raises(ArtifactError, match="SHA-256"): read_bundle(raw.getvalue())


def test_embedding_head_roundtrip_uses_same_encoder_and_has_no_pickle(tmp_path):
    features = np.random.default_rng(42).normal(size=(12, 384))
    head = LogisticRegression().fit(features, ["A", "B"] * 6)
    artifact = export_embedding_head(head, {"task": "content_category", "run_id": "synthetic-embedding-test"})
    restored = load_pipeline(artifact)
    np.testing.assert_allclose(head.predict_proba(features), restored.predict_proba(features))
    class Encoder:
        def embeddings(self, texts): return features[:len(texts)]
    store = ModelStore(tmp_path, Encoder())
    store.install(artifact, "0" * 64)
    prediction = store.predict("content_category", "synthetic-embedding-test", ["tiếng Việt"])[0]
    assert prediction["label"] == head.predict(features[:1])[0]
    assert prediction["calibrated"] is False
    with pytest.raises(ArtifactError): store.get("content_category", "../no")


def test_vietnamese_normalization_preserves_negation_emojis_and_removes_contacts():
    assert normalize_text("KHÔNG tốt 😞\nhttps://example.org/a @tester") == "không tốt 😞 url user"
    assert "không" in normalize_text("Không")
    redacted = redact_contact("Liên hệ 0912 345 678 hoặc a@example.org @user")
    assert "example.org" not in redacted and "0912" not in redacted and "@user" not in redacted


def test_optimizer_matches_bruteforce_and_never_overspends():
    rows = [{"id": str(i), "fee_million": fee, "utility": value, "categories": [category]} for i, (fee, value, category) in enumerate(
        [(1.11, 60, 'A'), (2.23, 80, 'B'), (1.89, 70, 'B'), (3.12, 95, 'A'), (0.99, 40, 'C')])]
    result = optimize_team(rows, 5.13, max_count=3, max_fee_share=1, required_categories=['A','B'])
    feasible = [c for n in range(1,4) for c in itertools.combinations(rows,n) if sum(r['fee_million'] for r in c) <= 5.13 + 1e-9 and {'A','B'} <= {category for r in c for category in r['categories']}]
    assert result['feasible'] and result['cost_million'] <= 5.13
    assert result['objective_value'] == max(sum(r['utility'] for r in c) for c in feasible)
    assert len({r['id'] for r in result['team']}) == len(result['team'])
    missing = optimize_team([{"id": "missing", "utility": 90, "fee_million": None}], 10)
    assert not missing['feasible'] and missing['excluded']


def test_rules_show_evidence_without_automatic_approval_or_fabricated_brief():
    result = content_checks("Hiệu quả 100% cho làn da", forbidden_terms=['hiệu quả 100%'], required_terms=['thử trên vùng nhỏ'])
    assert {f['type'] for f in result['flags']} >= {'forbidden_term','missing_required','disclosure','absolute_claim'}
    assert result['requires_human_review']
    result = draft_brief({'id':'campaign','name':'Mỹ phẩm','brief':'Da nhạy cảm'})
    assert 'Da nhạy cảm' in result['text'] and 'doanh thu' not in result['text']
    assert not result['generated_by_language_model']


def test_category_rechecks_snapshot_after_training_before_artifact():
    calls=[]
    def verify():
        calls.append(True)
        return {'dataset_id':'f22582d2-27ed-41c4-8ebd-a33a5036478f','snapshot_digest':'a'*64}
    artifact = train_category(synthetic_dataset(), verify)
    assert len(calls)==2 and artifact['metadata']['quality_tier']=='pilot'
    assert 'test' in artifact['metadata']['evaluation']


def test_sentiment_requires_three_classes_and_prevents_cross_split_groups(tmp_path):
    rows=[]
    for split in ['train','validation','test']:
        for i in range(12):
            label=['negative','neutral','positive'][i%3]
            rows.append({'id':f'{split}-{i}','text':f'Câu tiếng Việt {split} {i} {label}', 'label':label,'split':split,'group_id':f'{split}-{i}'})
    data={'task':'sentiment','data_kind':'public_research_dataset','source_url':'https://example.invalid/test','license_note':'synthetic unit test only','rows':rows}
    path=tmp_path/'sentiment.json'
    path.write_text(json.dumps(data),encoding='utf-8')
    trained=train_sentiment(path)
    assert set(trained['classifier']['classes'])=={'negative','neutral','positive'}
    rows[-1]['group_id']=rows[0]['group_id']
    path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError,match='nhóm'): train_sentiment(path)
