from __future__ import annotations

from rq3.check_protocol import validate_protocol


def _new_protocol() -> tuple[dict, dict, str]:
    environment = {
        "python_version": "3.12.13",
        "requirements_lock_sha256": "1" * 64,
        "solc_sha256": {"0.8.28": "2" * 64},
    }
    cfg = {
        "schema_version": 1,
        "protocol_id": "rq3-heldout-next",
        "dataset_version": "new-dataset-version",
        "split": "heldout",
        "sample_ids": ["new-vault/Vuln_Vault.vy", "new-lender/Vuln_Lender.sol"],
        "modes": ["S", "D", "G"],
        "dynamic_seeds": [17],
        "budget_sequences_per_seed": 250,
        "max_top_level_actions_per_sequence": 10,
        "run_timeout_seconds": 300,
        "replay_fresh_world_attempts": 3,
        "primary_unit": "sample",
        "primary_detection": "validated_poc",
        "backend": "titanoboa",
        "cohort_selection_ref": "pre-registered-cohort-record",
        "cohort_manifest_sha256": "3" * 64,
        "ground_truth_sha256": "4" * 64,
        "dataset_manifest_sha256": "5" * 64,
        "environment_lock": environment,
    }
    return cfg, environment, "5" * 64


def test_accepts_configured_cohort_size_and_frozen_environment():
    cfg, environment, manifest_hash = _new_protocol()

    errors = validate_protocol(
        cfg,
        "new-dataset-version",
        cfg["sample_ids"],
        10,
        require_frozen_cohort=True,
        local_environment=environment,
        dataset_manifest_sha256=manifest_hash,
    )

    assert errors == []


def test_rejects_mismatched_sample_list():
    cfg, environment, manifest_hash = _new_protocol()

    errors = validate_protocol(
        cfg,
        "new-dataset-version",
        [cfg["sample_ids"][0]],
        10,
        require_frozen_cohort=True,
        local_environment=environment,
        dataset_manifest_sha256=manifest_hash,
    )

    assert any("sample list differs" in error for error in errors)


def test_blocks_historical_cohort_as_new_evaluation():
    cfg, environment, manifest_hash = _new_protocol()
    cfg["protocol_id"] = "rq3-heldout-v1"
    cfg["dataset_version"] = "961130b4b17c"
    cfg["sample_ids"] = ["freerider/Vuln_Marketplace.sol"]

    errors = validate_protocol(
        cfg,
        "961130b4b17c",
        cfg["sample_ids"],
        10,
        require_frozen_cohort=True,
        local_environment=environment,
        dataset_manifest_sha256=manifest_hash,
    )

    assert any("historical" in error for error in errors)
    assert any("exposed" in error for error in errors)
