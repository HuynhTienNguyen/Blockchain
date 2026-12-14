"""Read-only preflight for an RQ3 evaluation protocol."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(__file__).with_name("evaluation_protocol.json")
REQUIREMENTS_LOCK = ROOT / "configs" / "requirements-lock.txt"
SOLC_DIR = ROOT / ".solc"

HISTORICAL_PROTOCOL_IDS = frozenset({"rq3-heldout-v1", "rq3-extended-v2"})
HISTORICAL_DATASET_VERSIONS = frozenset({"961130b4b17c", "rq3-extended-v2"})
HISTORICAL_SAMPLE_IDS = frozenset(
    {
        "freerider/Vuln_Marketplace.sol",
        "puppet/Vuln_PuppetPool.vy",
        "selfie/Vuln_SimpleGovernance.vy",
        "sideentrance/Vuln_SideEntrancePool.sol",
        "truster/Vuln_TrusterPool.sol",
        "unstoppable/Vuln_UnstoppableVault.vy",
    }
)

sys.path.insert(0, str(ROOT))

from core.dataset import Dataset  # noqa: E402
from core.dynamic.fuzzer import MAX_LEN  # noqa: E402


def validate_protocol(
    cfg: Any,
    manifest_dataset_version: str,
    dataset_sample_ids: list[str],
    max_actions: int,
    *,
    require_frozen_cohort: bool = False,
    local_environment: dict[str, Any] | None = None,
    dataset_manifest_sha256: str | None = None,
) -> list[str]:
    if not isinstance(cfg, dict):
        return ["protocol config must be a JSON object"]

    errors: list[str] = []
    protocol_id = cfg.get("protocol_id")
    dataset_version = cfg.get("dataset_version")
    split = cfg.get("split")

    if not isinstance(protocol_id, str) or not protocol_id.strip():
        errors.append("protocol_id must be a non-empty string")
    if not isinstance(split, str) or not split.strip():
        errors.append("split must be a non-empty string")
    if dataset_version != manifest_dataset_version:
        errors.append("dataset_version does not match the dataset manifest")

    configured_samples = cfg.get("sample_ids")
    if (
        not isinstance(configured_samples, list)
        or not configured_samples
        or any(not isinstance(sample, str) or not sample for sample in configured_samples)
    ):
        errors.append("sample_ids must be a non-empty list of paths")
    else:
        if len(configured_samples) != len(set(configured_samples)):
            errors.append("sample_ids contains duplicates")
        if sorted(configured_samples) != sorted(dataset_sample_ids):
            errors.append(
                f"sample list differs from manifest: actual={dataset_sample_ids}, "
                f"expected={sorted(configured_samples)}"
            )
        if require_frozen_cohort and HISTORICAL_SAMPLE_IDS.intersection(configured_samples):
            errors.append("new cohort includes samples exposed in rq3-heldout-v1")

    modes = cfg.get("modes")
    if (
        not isinstance(modes, list)
        or not modes
        or any(not isinstance(mode, str) or mode not in {"S", "D", "G"} for mode in modes)
        or len(modes) != len(set(modes))
    ):
        errors.append("modes must be a unique, non-empty subset of S, D, G")

    seeds = cfg.get("dynamic_seeds")
    if (
        not isinstance(seeds, list)
        or any(type(seed) is not int or seed < 0 for seed in seeds)
        or len(seeds) != len(set(seeds))
    ):
        errors.append("dynamic_seeds must be a list of unique non-negative integers")
    elif isinstance(modes, list) and set(modes).intersection({"D", "G"}) and not seeds:
        errors.append("dynamic modes require at least one seed")

    positive_int_fields = (
        "budget_sequences_per_seed",
        "max_top_level_actions_per_sequence",
        "run_timeout_seconds",
        "replay_fresh_world_attempts",
    )
    for field in positive_int_fields:
        value = cfg.get(field)
        if type(value) is not int or value <= 0:
            errors.append(f"{field} must be a positive integer")
    configured_max_actions = cfg.get("max_top_level_actions_per_sequence")
    if type(configured_max_actions) is int and configured_max_actions != max_actions:
        errors.append(f"MAX_LEN={max_actions} differs from protocol limit {configured_max_actions}")

    if cfg.get("primary_unit") != "sample":
        errors.append("primary_unit must be sample")
    if cfg.get("primary_detection") != "validated_poc":
        errors.append("primary_detection must be validated_poc")

    if require_frozen_cohort:
        if isinstance(protocol_id, str) and protocol_id in HISTORICAL_PROTOCOL_IDS:
            errors.append(f"{protocol_id} is historical and cannot be run as a new evaluation")
        if isinstance(dataset_version, str) and dataset_version in HISTORICAL_DATASET_VERSIONS:
            errors.append(f"{dataset_version} is a historical dataset version")
        if not isinstance(cfg.get("cohort_selection_ref"), str) or not cfg["cohort_selection_ref"].strip():
            errors.append("cohort_selection_ref is required for a pre-registered new cohort")
        for field in ("cohort_manifest_sha256", "ground_truth_sha256", "dataset_manifest_sha256"):
            value = cfg.get(field)
            if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
                errors.append(f"{field} must be a lowercase SHA-256 digest")
        if (
            dataset_manifest_sha256 is not None
            and cfg.get("dataset_manifest_sha256") != dataset_manifest_sha256
        ):
            errors.append("dataset_manifest_sha256 differs from dataset/manifest.json")

        environment_lock = cfg.get("environment_lock")
        if not isinstance(environment_lock, dict):
            errors.append("environment_lock is required for a new frozen-cohort protocol")
        elif local_environment is not None and environment_lock != local_environment:
            errors.append("environment_lock differs from the active Python/requirements/solc environment")

    return errors


def current_environment_lock() -> dict[str, Any]:
    import solcx
    from solcx.install import get_executable

    compiler_hashes: dict[str, str] = {}
    for version in solcx.get_installed_solc_versions(solcx_binary_path=str(SOLC_DIR)):
        executable = Path(get_executable(version, solcx_binary_path=str(SOLC_DIR)))
        compiler_hashes[str(version)] = hashlib.sha256(executable.read_bytes()).hexdigest()

    return {
        "python_version": platform.python_version(),
        "requirements_lock_sha256": hashlib.sha256(REQUIREMENTS_LOCK.read_bytes()).hexdigest(),
        "solc_sha256": dict(sorted(compiler_hashes.items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-clean",
        action="store_true",
        help="fail if Git has staged, modified or untracked files",
    )
    parser.add_argument(
        "--require-frozen-cohort",
        action="store_true",
        help="require a pre-registered cohort and environment locks; reject historical cohorts",
    )
    args = parser.parse_args()

    raw = CONFIG.read_bytes()
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid protocol JSON: {exc}", file=sys.stderr)
        return 1

    ds = Dataset()
    manifest = ds.check_ready()
    split = cfg.get("split") if isinstance(cfg, dict) else None
    entries = ds.entries(split if isinstance(split, str) else None)
    samples = sorted(entry.file for entry in entries if entry.role == "sample")
    manifest_sha256 = hashlib.sha256((ds.root / "manifest.json").read_bytes()).hexdigest()
    environment_lock = current_environment_lock() if args.require_frozen_cohort else None
    errors = validate_protocol(
        cfg,
        manifest["dataset_version"],
        samples,
        MAX_LEN,
        require_frozen_cohort=args.require_frozen_cohort,
        local_environment=environment_lock,
        dataset_manifest_sha256=manifest_sha256,
    )

    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    dirty = bool(status)
    if args.require_clean and dirty:
        errors.append("Git worktree is not clean; commit the evaluation implementation before the main heldout run")

    print(f"protocol_id: {cfg.get('protocol_id') if isinstance(cfg, dict) else 'invalid'}")
    print(f"protocol_sha256: {hashlib.sha256(raw).hexdigest()}")
    print(f"dataset_version: {manifest['dataset_version']}")
    print(f"dataset_manifest_sha256: {manifest_sha256}")
    print(f"samples: {len(samples)}")
    print(f"HEAD: {head}")
    print(f"git_dirty: {str(dirty).lower()}")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
