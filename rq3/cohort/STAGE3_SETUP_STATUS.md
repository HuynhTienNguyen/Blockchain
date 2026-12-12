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
