# RQ3 production incident extension — candidate stage

This registry is separate from the DVDF challenge cohort. It contains four **known historical Ethereum mainnet incidents**, each documented by the affected project. They are production incidents, not confirmed evaluation samples or new vulnerabilities discovered by the engine.

| Candidate | Primary mechanism | First-party incident evidence |
|---|---|---|
| Harvest, 2020 | External Curve valuation influences vault shares; flash-loan-assisted | [Harvest postmortem](https://medium.com/harvest-finance/harvest-flashloan-economic-attack-post-mortem-3cf900d65217) |
| C.R.E.A.M./AMP, 2021 | Token callback reaches lending accounting before debt update | [C.R.E.A.M. postmortem](https://medium.com/cream-finance/c-r-e-a-m-finance-post-mortem-amp-exploit-6ceb20a630c5) |
| Beanstalk, 2022 | Temporary voting power changes an on-chain governance outcome | [Beanstalk incident statement](https://bean.money/blog/beanstalk-governance-exploit) |
| Euler V1, 2023 | Reserve/health accounting and liquidation | [Euler retrospective](https://www.euler.finance/blog/war-peace-behind-the-scenes-of-eulers-240m-exploit-recovery) |

The machine-readable [candidate registry](candidate_incidents_v1.json) records the proposed consequence and negative control for each. Mechanism tags are descriptive and overlap; one incident is one analysis unit. These four cases cover price-oracle dependency, flash-loan-assisted interaction, accounting/liquidation, governance, and cross-contract reentrancy. They do not cover every DeFi vulnerability family. The public postmortems and reference transactions are **ground truth for curation**, not inputs to the engine.

For Euler V1, five relevant source files are pinned by SHA-256 at [revision `dfaa7788b17ac7c2a826a3ed242d7181998a778f`](https://github.com/euler-legacy-xyz/euler-contracts/commit/dfaa7788b17ac7c2a826a3ed242d7181998a778f), dated before the incident. The local checkout is under ignored `dataset/upstream/euler-legacy-contracts`. Recreate it by cloning that repository to the same path and checking out the pinned revision. This identifies a candidate source snapshot; it has **not** been matched to the deployed runtime bytecode. Source revisions and hashes for the other three cases are still pending.

## Admission before evaluation

Run `python rq3/realworld/check_admission.py`. It fails while any candidate lacks a pinned source revision and local source hashes, evidence matching source to historical deployed bytecode, a reference transaction and pre-incident block/hash, an offline state snapshot with matching hash, and recorded clean setup, normal behavior, negative control, reference effect and three fresh replays. Its file/hash checks establish provenance; a reviewer must still inspect the bytecode comparison and effect evidence. No candidate currently passes.

After admission, freeze a **new** production protocol with a separate manifest, source hashes, incident state hashes, criteria IDs, engine commit and seeds/budget before S/D/G. The engine must receive only contract/interface state and normal action affordances; transaction traces, postmortems, labels and expected effects stay with the evaluator. A public incident may already be in model training or developer knowledge, so describe results as transfer to historical production incidents, not blind discovery of an unknown vulnerability. Keep the DVDF cohort and its blocked fork status unchanged.

For a false-positive estimate, add independently verified safe deployments or patched versions as a separate `role=negative_control` stratum, with matching setup and source/deployment evidence. Report safe-control alert rates separately from incident recall. If no safe controls are admitted, do not report FPR. A negative result on an incident is interpretable only when the historical setup and baseline behavior passed; timeout and tool error remain separate outcomes.

The current repository has no historical state source for the earlier two DVDF forks or these four production incidents. The candidate registry therefore expands the evidence plan and case selection, **not** the measured answer to the real-world research question.
