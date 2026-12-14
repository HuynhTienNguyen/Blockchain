# RQ3 v2 clean setup status

The evaluator-only builder in `clean_setups.py` recreates three local DVDF challenge setups. It does not expose its Rewarder claim witness to the engine and is not connected to the S/D/G runner.

| Sample | Clean setup | Normal behavior | Negative controls |
|---|---|---|---|
| `dvdf/the-rewarder` | Two pinned Merkle distributions; Alice's valid initial claim | A separate beneficiary's valid claim succeeds | Alice's repeated claim and an invalid proof revert without balance or remaining-distribution changes |
| `dvdf/shards` | NFT supply, seller offer, marketplace fee vault, staking reserve | A buyer funds and fills part of the open offer | Non-buyer cancellation and cancellation outside the allowed time window revert without balance or offer changes |
| `dvdf/climber` | UUPS proxy, timelock, roles and funded vault | Configured proposer schedules a harmless operation | Player schedule and direct delay update fail; an unscheduled operation reverts without vault balance or delay changes |

Each setup is rebuilt in a separate Boa anchor and compared for stable actor, target and initial-state values. Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp=D:\Blockchain\.pytest_stage3 rq3\cohort\test_clean_setups.py
```

`dvdf/curvy-puppet` and `dvdf/puppet-v3` remain **blocked**. `build_clean_setup` raises `ForkStateUnavailable` for them at mainnet blocks `20190356` and `15450164`, respectively. No archive RPC or offline fork snapshot is present in the workspace, so no runtime setup or negative-control result is claimed for either sample.

The three local setups are evaluator checks, not final fuzzer `World` factories. The main `dataset/manifest.json` and active RQ3 protocol remain v1. Source integration, fork-state reproduction, final World registration and validation/freeze are separate remaining gates before a v2 S/D/G run.

## Fork preparation and freeze gate

`fork_preflight_v2.py` now probes both pinned mainnet blocks through the `MAINNET_FORKING_URL` environment variable. It checks chain ID 1, each exact block header, and historical bytecode for the upstream setup dependencies. On success it records block hashes and code hashes in `fork_rpc_probe_v2.json` without recording the endpoint or credentials. This probe is **not** a fork snapshot or runtime setup proof.

```powershell
$env:MAINNET_FORKING_URL = '<archive RPC URL>'
.\.venv\Scripts\python.exe rq3\cohort\fork_preflight_v2.py
```

At present there is no archive RPC or offline snapshot, so the probe exits `BLOCKED` and writes no lock. Both fork samples still lack a clean runtime setup, normal-operation check, and negative controls. Do not copy the staged sources into `dataset/heldout`, add verified labels, run `freeze`, replace the draft protocol, or start S/D/G until all five setups and their confirmation tests pass. After the fork setups pass, run `validate --run-tests`, then `freeze`, `check`, and the frozen-cohort protocol preflight. The official `run_heldout.ps1` invokes the protocol preflight before S/D/G.
