# RQ3 v2 source and tool baseline lock

**Status:** Stage 2 source and tool baseline is pinned and committed with this snapshot. The five-sample evaluation protocol is a draft and must not be run yet.

**Selection and engine baseline commit:** `f5da68838dfddffe2106938363d69262c6ebd86f`.

## Locked material

- `cohort_selection_v2.json` and `ground_truth_v2.json` identify five `role=sample` challenges and their `criteria_id` values. `cohort_lock_v2.json` pins their digests, the DVDF upstream revision `64fddf9f96de2782f8868898d68673acb295119c`, and the upstream source/test hashes.
- Hashes of local text artifacts are computed after CRLF-to-LF normalization so a Windows checkout and the committed Git blobs have the same digest. Upstream source/test hashes in the lock retain their raw upstream byte definition.
- `source_manifest_v2.json` records the local SHA-256 of every file in `rq3/dataset/`, the upstream source hashes for each selected sample, exact submodule gitlinks, and the two required mainnet fork block numbers. The bundle includes pinned Solidity dependencies and licenses. All 17 local heldout Solidity files compile with the installed `solc 0.8.25`; compilation is not a ground-truth or runtime validation.
- `environment_lock_v2.json` pins Python, `configs/requirements-lock.txt`, and installed compiler binary hashes. `engine_source_lock_v2.json` pins the current 39-file code baseline. Stage 3 harness and runner changes will require a new final engine lock before evaluation.
- `evaluation_protocol_v2.draft.json` records the intended sample mapping and comparison budget, with null `dataset_version`, `dataset_manifest_sha256` and `engine_commit_ref` to prevent this draft from being mistaken for a runnable frozen protocol. The active `rq3/evaluation_protocol.json` remains the historical v1 protocol.

Run `python rq3/cohort/check_stage2_lock.py` to verify the local source bundle, upstream evidence when available, compiler/dependency environment, code baseline, and draft references. `python rq3/cohort/source_bundle_v2.py` checks the source manifest alone.

## Remaining gates

The repository-wide `dataset/manifest.json` cannot yet include these samples: its `freeze` command requires the dataset compiler check and normal/exploit label tests for every `role=sample`. Stage 3 must move the selected source into the main dataset with labels, create reproducible clean worlds and negative controls, and freeze a new manifest. Curvy Puppet and Puppet V3 additionally require offline reproduction of their pinned mainnet fork states. Only after those gates pass should the final engine commit and active protocol be frozen and the S/D/G evaluation run.

DVDF remains an educational challenge suite, including its two production-contract forks. This snapshot does not support a claim of discovering a historical production exploit.
