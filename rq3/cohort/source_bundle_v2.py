"""Build or verify the staged RQ3 source bundle without opening the cohort."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COHORT = ROOT / "rq3" / "cohort"
BUNDLE = ROOT / "rq3" / "dataset"
MANIFEST = COHORT / "source_manifest_v2.json"

# These gitlinks are part of the pinned DVDF upstream revision. Missing submodules
# remain a setup gate; recording a revision does not claim they are installed.
GITLINKS = {
    "forge-std": "3b20d60d14b343ee4f908cb8079495c07f5e8981",
    "openzeppelin-contracts": "acd4ff74de833399287ed6b31b4debf6b2b35527",
    "openzeppelin-contracts-upgradeable": "3d5fa5c24c411112bab47bec25cfa9ad0af0e6e8",
    "solady": "77b41d04aa0aa80d6c455d8c9a379ae067ab4c98",
    "solmate": "97bdb2003b70382996a79a406813f76417b1cf90",
    "permit2": "cc56ad0f3439c502c246fc5cfcc3db92bb8b7219",
    "v3-core": "6562c52e8f75f0c10f9deaf44861847585fc8129",
    "v3-periphery": "b325bb0905d922ae61fcc7df85ee802e8df5e96c",
}

PRIMARY = {
    "dvdf/the-rewarder": "heldout/the_rewarder/Vuln_TheRewarderDistributor.sol",
    "dvdf/shards": "heldout/shards/Vuln_ShardsNFTMarketplace.sol",
    "dvdf/climber": "heldout/climber/Vuln_ClimberTimelock.sol",
    "dvdf/curvy-puppet": "heldout/curvy_puppet/CurvyPuppetLending.sol",
    "dvdf/puppet-v3": "heldout/puppet_v3/PuppetV3Pool.sol",
}


def sha256_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def expected_manifest() -> dict:
    selection = json.loads((COHORT / "cohort_selection_v2.json").read_text(encoding="utf-8"))
    ground_truth = json.loads((COHORT / "ground_truth_v2.json").read_text(encoding="utf-8"))
    upstream_lock = json.loads((COHORT / "cohort_lock_v2.json").read_text(encoding="utf-8"))
    upstream_hashes = upstream_lock["sha256"]["upstream_files"]
    criteria = {item["sample_id"]: item["criteria_id"] for item in ground_truth["criteria"]}
    selected = {item["sample_id"]: item for item in selection["selected_samples"]}
    if set(selected) != set(criteria) or set(selected) != set(PRIMARY):
        raise ValueError("selection, criteria and primary source IDs differ")
    files = {
        path.relative_to(BUNDLE).as_posix(): sha256_lf(path)
        for path in sorted(BUNDLE.rglob("*"))
        if path.is_file()
    }
    if not files:
        raise ValueError("RQ3 source bundle is empty")
    samples = []
    for sample_id, local_path in sorted(PRIMARY.items()):
        if local_path not in files:
            raise ValueError(f"missing primary source: {local_path}")
        samples.append({
            "sample_id": sample_id,
            "role": selected[sample_id]["role"],
            "criteria_id": criteria[sample_id],
            "local_primary_source": local_path,
            "local_primary_sha256_lf": files[local_path],
            "upstream_sources_sha256": {
                path: upstream_hashes[path] for path in selected[sample_id]["source_paths"]
            },
        })
    return {
        "schema_version": 1,
        "cohort_id": selection["cohort_id"],
        "status": "staged_source_bundle_not_dataset_frozen_or_runnable",
        "upstream_revision": selection["upstream_revision"],
        "hash_mode": "sha256 of bytes with CRLF normalized to LF",
        "upstream_submodule_gitlinks": GITLINKS,
        "fork_blocks": {"dvdf/curvy-puppet": 20190356, "dvdf/puppet-v3": 15450164},
        "samples": samples,
        "local_files_sha256_lf": dict(sorted(files.items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the deterministic source manifest")
    args = parser.parse_args()
    expected = expected_manifest()
    if args.write:
        MANIFEST.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    actual = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if actual != expected:
        raise SystemExit("source manifest differs from local bundle or cohort selection")
    print(f"OK: {len(expected['samples'])} samples, {len(expected['local_files_sha256_lf'])} local files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
