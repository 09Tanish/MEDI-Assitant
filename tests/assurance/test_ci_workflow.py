"""Audit package 4: what the CI jobs divide, compare and enforce (AUD-01-009, AUD-01-012, AUD-07-005)."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from preventvital import version

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import check_release_identity  # noqa: E402
import shared_embeddings  # noqa: E402
import split_tests  # noqa: E402
import type_check  # noqa: E402

WORKFLOW = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
JOBS = dict(re.findall(r"^  ([a-z-]+):\n(.*?)(?=^  [a-z-]+:\n|\Z)", WORKFLOW.split("\njobs:\n")[1], re.M | re.S))


def test_every_test_file_runs_in_exactly_one_part():
    of = int(re.search(r"split_tests\.py \$\{\{ matrix\.part \}\}/(\d)", JOBS["test"])[1])
    assert f"part: {list(range(1, of + 1))}" in JOBS["test"]
    parts = split_tests.split(of)
    assert Counter(f for p in parts for f in p) == Counter(split_tests.files())
    assert "tests/assurance/test_ci_workflow.py" in split_tests.files()
    outside = [p for p in ROOT.glob("*/**/test_*.py") if p.parts[len(ROOT.parts)] in ("chatbot", "preventvital", "tools", "docs")]
    assert not outside, "a test outside tests/ would not run in CI"


def test_the_evaluations_keep_every_question_set_and_still_fail_on_a_missed_emergency():
    job = JOBS["ncd-eval"]
    assert "--sets development,validation,heldout,emergency,cardiac" in job
    assert "--sets heldout,safety,multilingual,fresh" in job and "--fail-on-emergency-miss" in job
    parts = JOBS["ncd-embeddings"]
    assert "part: [1, 2, 3, 4]" in parts and "--part ${{ matrix.part }}/4" in parts


def test_one_required_check_waits_for_every_job_and_no_job_may_run_long():
    needs = re.search(r"needs: \[(.*?)\]", JOBS["required"])[1].split(", ")
    assert set(needs) == set(JOBS) - {"required"}
    assert "if: always()" in JOBS["required"]
    for name, job in JOBS.items():
        assert int(re.search(r"timeout-minutes: (\d+)", job)[1]) <= 20, name


def test_the_journey_style_and_identity_checks_are_part_of_ci():
    for text in ("--target preventvital", "--target medibot", "tools/release_check.py", "patient_journey.js", "account_journey.js", "check_release_identity.py", "--build-arg GIT_COMMIT="):
        assert text in JOBS["container"]
    assert "ruff check" in JOBS["style"] and "tools/type_check.py" in JOBS["style"]
    assert "continue-on-error" not in WORKFLOW
    assert "max-complexity = 25" in (ROOT / "ruff.toml").read_text(encoding="utf-8")
    assert "tools/browser" in (ROOT / ".dockerignore").read_text(encoding="utf-8").split(), "the seeding script stays out"


# ------------------------------------------------------------------ type check
def test_a_new_type_finding_is_reported_and_an_old_one_is_not():
    out = 'a.py:3: error: Bad [arg-type]\na.py:9: error: Bad "x" [arg-type]\nb.py:1: error: No [index]\na.py:3: note: see\n'
    now = type_check.count(out)
    assert now == {("a.py", "arg-type"): 2, ("b.py", "index"): 1}
    assert type_check.worse(now, {"a.py": {"arg-type": 2}, "b.py": {"index": 1}}) == []
    assert type_check.worse(now, {"a.py": {"arg-type": 1}}) == ["a.py: 2 [arg-type], recorded 1", "b.py: 1 [index], recorded 0"]


@pytest.mark.parametrize("code, output", [(2, ""), (1, "something unexpected")])
def test_a_type_checker_that_fails_is_never_a_clean_result(monkeypatch, code, output):
    class Run:
        returncode, stdout, stderr = code, output, ""
    monkeypatch.setattr(type_check.subprocess, "run", lambda *a, **k: Run)
    assert type_check.main([]) == 2


# ------------------------------------------------------------------ release identity
SHA = "a" * 40


@pytest.mark.parametrize("name", ["preventvital", "medibot"])
def test_label_health_page_and_tag_must_agree(name):
    number, release = version.of(name)
    labels = {"org.opencontainers.image.version": version.label(name), "org.opencontainers.image.revision": SHA}
    ready = {"version": number, "release": release, "commit": SHA}

    def check(labels=labels, ready=ready, commit=SHA, tags=()):
        return check_release_identity.problems(name, labels, ready, commit, list(tags))
    assert check() == [] == check(tags=[version.tag(name)]) == check(tags=["research-demo-1.0.0"])
    assert len(check(tags=["v9.9.9"])) == 1 == len(check(tags=[f"v{version.label(name)}"])), "a tag names its application"
    assert len(check({**labels, "org.opencontainers.image.version": "0.1"})) == 1
    assert len(check(ready={**ready, "commit": None})) == 1 and len(check(commit="b" * 40)) == 2


def test_the_joint_image_is_never_a_release():
    labels = {"org.opencontainers.image.version": version.label("both"), "org.opencontainers.image.revision": SHA}
    ready = {"version": version.of("both")[0], "release": version.of("both")[1], "commit": SHA}
    assert check_release_identity.problems("both", labels, ready, SHA, []) == []
    assert check_release_identity.problems("both", labels, ready, SHA, [version.tag("medibot")]) == ["the joint image is never a release"]
    with pytest.raises(ValueError):
        version.tag("both")


def test_the_dockerfile_has_an_image_for_each_application_with_its_version():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    stages = dict(re.findall(r"^FROM base AS (\w+)\n(.*?)(?=^FROM |\Z)", text, re.M | re.S))
    assert {"preventvital", "medibot", "both"} == set(stages) and text.rstrip().endswith(stages["both"].rstrip()), "without a target: both"
    for name, stage in stages.items():
        assert f'org.opencontainers.image.version="{version.label(name)}"' in stage and "image.revision=$GIT_COMMIT" in stage
        assert (f"IMAGE_APPLICATION={name}" in stage) is (name != "both") and f"--from=files-{name} " in stage


def test_the_ready_page_names_the_commit_only_when_it_is_known(app, monkeypatch):
    from preventvital.ops import readiness
    for name in ("PREVENTVITAL_COMMIT", "RENDER_GIT_COMMIT"):
        monkeypatch.delenv(name, raising=False)
    assert readiness(app)[1]["commit"] is None
    monkeypatch.setenv("PREVENTVITAL_COMMIT", "unknown")
    assert readiness(app)[1]["commit"] is None
    monkeypatch.setenv("PREVENTVITAL_COMMIT", SHA)
    assert readiness(app)[1]["commit"] == SHA


# ------------------------------------------------------------------ shared embeddings
class Model(shared_embeddings.Embedder):
    name, dimension = "model", 2

    def __init__(self, shift=0.0):
        self.shift, self.asked = shift, []

    def embed_documents(self, texts):
        self.asked += texts
        return np.array([[len(t) + self.shift, 1.0] for t in texts], dtype=np.float32).reshape(len(texts), 2)


def _part(folder, model, texts):
    np.savez(folder / "part1.npz", model=np.array(model.name), keys=np.array([shared_embeddings.key(t) for t in texts]),
             vectors=model.embed_documents(texts), samples=np.array(texts[:1]))


def test_shared_vectors_equal_the_model_and_unknown_texts_are_computed(tmp_path):
    _part(tmp_path, Model(), ["a", "bbb"])
    real = Model()
    shared = shared_embeddings.SharedEmbedder(real, tmp_path)
    real.asked.clear()
    texts = ["bbb", "new text", "a"]
    assert (shared.embed_documents(texts) == Model().embed_documents(texts)).all()
    assert real.asked == ["new text"] and (shared.found, shared.computed) == (2, 1)
    assert (shared.embed_query("a") == Model().embed_query("a")).all() and shared.name == "model"


def test_vectors_of_another_model_are_refused(tmp_path):
    with pytest.raises(SystemExit, match="no embeddings"):
        shared_embeddings.SharedEmbedder(Model(), tmp_path)
    _part(tmp_path, Model(shift=0.5), ["a", "bbb"])
    with pytest.raises(SystemExit, match="differs from what the model gives here"):
        shared_embeddings.SharedEmbedder(Model(), tmp_path)
    other = Model()
    other.name = "other"
    with pytest.raises(SystemExit, match="was made with model, not other"):
        shared_embeddings.SharedEmbedder(other, tmp_path)


def test_recorded_type_findings_name_existing_files():
    record = json.loads((ROOT / "governance/type_findings.json").read_text(encoding="utf-8"))["findings"]
    assert all((ROOT / f).is_file() for f in record)
