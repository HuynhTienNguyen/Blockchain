"""Production admission requires actual pinned files and rejects hash drift."""

from __future__ import annotations

import hashlib

from rq3.realworld import check_admission


def test_admission_verifies_local_source_snapshot_and_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(check_admission, "ROOT", tmp_path)
    monkeypatch.setattr(check_admission, "_repo_revision", lambda path: "a" * 40)
    (tmp_path / "source.sol").write_bytes(b"pinned source")
    (tmp_path / "state.bin").write_bytes(b"historical state")
    (tmp_path / "review.json").write_bytes(b"reviewed evidence")
    digest = lambda name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
    case = {
        "role": "production_incident_candidate", "chain_id": 1,
        "first_party_evidence": "https://example.org/postmortem",
        "reference_transaction": "0x" + "1" * 64,
        "source_revision": "a" * 40, "source_root": ".",
        "source_files_sha256": {"source.sol": digest("source.sol")},
        "deployment_bytecode_match": {"verified": True, "evidence_ref": "review.json"},
        "preincident_block": 100, "preincident_block_hash": "0x" + "b" * 64,
        "state_snapshot_path": "state.bin", "state_snapshot_sha256": digest("state.bin"),
        "verification": {name: {"passed": True, "evidence_ref": "review.json"}
                         for name in ("clean_setup", "normal_behavior", "negative_control",
                                      "reference_effect", "three_fresh_replays")},
    }
    assert check_admission.missing_evidence(case) == []
    case["source_files_sha256"]["source.sol"] = "0" * 64
    assert "local source files matching SHA-256 map" in check_admission.missing_evidence(case)
    case["source_files_sha256"]["source.sol"] = digest("source.sol")
    case["state_snapshot_sha256"] = "0" * 64
    assert "local historical state snapshot matching SHA-256" in check_admission.missing_evidence(case)
