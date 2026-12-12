"""Verify the staged RQ3 cohort, source, dependency and engine baseline locks."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from source_bundle_v2 import COHORT, ROOT, expected_manifest, sha256_lf

sys.path.insert(0, str(ROOT))
from rq3.check_protocol import current_environment_lock  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name: str) -> dict:
    return json.loads((COHORT / name).read_text(encoding="utf-8"))


def main() -> int:
    selection = read("cohort_selection_v2.json")
    ground_truth = read("ground_truth_v2.json")
    lock = read("cohort_lock_v2.json")
    source = read("source_manifest_v2.json")
    engine = read("engine_source_lock_v2.json")
    environment = read("environment_lock_v2.json")
    draft = read("evaluation_protocol_v2.draft.json")

    for name in ("cohort_selection_v2.json", "ground_truth_v2.json"):
        assert sha256_lf(COHORT / name) == lock["sha256"][name], name
    assert source == expected_manifest(), "source bundle differs from manifest"
    for name, key in (
        ("source_manifest_v2.json", "source_manifest_sha256"),
        ("environment_lock_v2.json", "environment_lock_sha256"),
        ("engine_source_lock_v2.json", "engine_source_lock_sha256"),
    ):
        assert sha256_lf(COHORT / name) == lock["stage2"][key], name

    paths = sorted(set(
        p for pattern in ("core/**/*.py", "rq3/*.py", "shared/**/*.py")
        for p in ROOT.glob(pattern) if p.is_file()
    ))
    files = {p.relative_to(ROOT).as_posix(): sha256_lf(p) for p in paths}
    assert files == engine["files_sha256_lf"], "engine source files changed"
    digest = hashlib.sha256("\n".join(f"{k}:{v}" for k, v in files.items()).encode()).hexdigest()
    assert digest == engine["source_tree_sha256"], "engine tree digest differs"
    assert current_environment_lock() == environment, "active compiler/Python/dependency lock differs"

    upstream = ROOT / "dataset" / "upstream" / "dvdf"
    if upstream.exists():
        for name, expected in lock["sha256"]["upstream_files"].items():
            assert sha256(upstream / name) == expected, name

    ids = {s["sample_id"] for s in selection["selected_samples"]}
    assert ids == {s["sample_id"] for s in source["samples"]}
    assert ids == {c["sample_id"] for c in ground_truth["criteria"]}
    assert ids == set(draft["logical_sample_ids"])
    assert draft["protocol_id"] == selection["cohort_id"]
    assert draft["cohort_selection_sha256"] == sha256_lf(COHORT / "cohort_selection_v2.json")
    assert draft["cohort_manifest_sha256"] == sha256_lf(COHORT / "source_manifest_v2.json")
    assert draft["ground_truth_sha256"] == sha256_lf(COHORT / "ground_truth_v2.json")
    assert draft["cohort_lock_sha256"] == sha256_lf(COHORT / "cohort_lock_v2.json")
    assert draft["engine_source_tree_sha256"] == digest
    assert draft["environment_lock"] == environment
    assert draft["dataset_version"] is None and draft["dataset_manifest_sha256"] is None
    reference = lock["stage2"]["selection_snapshot_commit"]
    assert len(reference) == 40 and all(c in "0123456789abcdef" for c in reference)
    assert draft["cohort_selection_ref"] == draft["engine_commit_ref"] == reference
    committed_selection = subprocess.check_output(
        ["git", "show", f"{reference}:rq3/cohort/cohort_selection_v2.json"], cwd=ROOT
    )
    assert hashlib.sha256(committed_selection).hexdigest() == lock["sha256"]["cohort_selection_v2.json"]
    print(f"OK: {len(ids)} samples, {len(source['local_files_sha256_lf'])} source files, "
          f"{len(files)} engine files; protocol remains draft")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
