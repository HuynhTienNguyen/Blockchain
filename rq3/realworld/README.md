# RQ3 production incident extension — candidate stage

This registry is separate from the DVDF challenge cohort. It contains four **known historical Ethereum mainnet incidents**, each documented by the affected project. They are production incidents, not confirmed evaluation samples or new vulnerabilities discovered by the engine.

The [versioned scope lock](scope_v1.json) fixes **four primary groups** and one incident per group before any production S/D/G run. Its digest covers case identities, group assignments, first-party references, reference transactions, evaluator criteria and the selection/replacement rules. `python rq3/realworld/check_scope.py` checks for drift. Source revisions and historical-state evidence may be added to the registry without changing the selection; a change to the selected cases, their rubric or the rules requires a new scope version before evaluation. This is a local file lock; it has not been committed or published.

| Candidate | Primary mechanism | First-party incident evidence |
|---|---|---|
| Harvest, 2020 | External Curve valuation influences vault shares; flash-loan-assisted | [Harvest postmortem](https://medium.com/harvest-finance/harvest-flashloan-economic-attack-post-mortem-3cf900d65217) |
| C.R.E.A.M./AMP, 2021 | Token callback reaches lending accounting before debt update | [C.R.E.A.M. postmortem](https://medium.com/cream-finance/c-r-e-a-m-finance-post-mortem-amp-exploit-6ceb20a630c5) |
| Beanstalk, 2022 | Temporary voting power changes an on-chain governance outcome | [Beanstalk incident statement](https://bean.money/blog/beanstalk-governance-exploit) |
| Euler V1, 2023 | Reserve/health accounting and liquidation | [Euler retrospective](https://www.euler.finance/blog/war-peace-behind-the-scenes-of-eulers-240m-exploit-recovery) |

The machine-readable [candidate registry](candidate_incidents_v1.json) records the proposed consequence and negative control for each. Mechanism tags are descriptive and overlap; one incident is one analysis unit. These four cases cover price-oracle dependency, flash-loan-assisted interaction, accounting/liquidation, governance, and cross-contract reentrancy. They do not cover every DeFi vulnerability family. The public postmortems and reference transactions are **ground truth for curation**, not inputs to the engine.

Flash-loan assistance and liquidation are secondary tags here; they do not create extra sample counts or independent recall estimates. Share inflation/first-depositor and permissionless interaction are excluded as primary groups until a separately admissible production case and failure criterion are available. With one case per primary group, report outcomes case by case rather than generalizing a group-level rate.

All four cases now have candidate repository revisions and SHA-256 hashes for mechanism-relevant source files in the registry:

| Case | Candidate source revision | Local ignored checkout |
|---|---|---|
| Harvest | [`4d711897bd5c0f4fca66457d615ec363666292dd`](https://github.com/harvest-finance/harvest/commit/4d711897bd5c0f4fca66457d615ec363666292dd) | `dataset/upstream/harvest-production` |
| C.R.E.A.M. | [`23214f681bb947cfd0e34303356dac17664a054a`](https://github.com/CreamFi/compound-protocol/commit/23214f681bb947cfd0e34303356dac17664a054a) | `dataset/upstream/cream-production` |
| Beanstalk | [`f5e69b76cd83e8c1c3291bbfe366a4e88a2761d6`](https://github.com/BeanstalkFarms/Beanstalk/commit/f5e69b76cd83e8c1c3291bbfe366a4e88a2761d6) | `dataset/upstream/beanstalk-production` |
| Euler V1 | [`dfaa7788b17ac7c2a826a3ed242d7181998a778f`](https://github.com/euler-legacy-xyz/euler-contracts/commit/dfaa7788b17ac7c2a826a3ed242d7181998a778f) | `dataset/upstream/euler-legacy-contracts` |

These are **candidate source snapshots**, selected before each incident. The hashed file lists are partial and have not been matched to the historical deployed runtime bytecode, proxy implementations or external dependencies. Recreate each ignored checkout by cloning the linked repository at the listed path and checking out the exact revision. `check_admission.py` verifies local checkout HEAD and the listed file hashes; its bytecode and state gates remain separate.

## Admission before evaluation

Run `python rq3/realworld/check_admission.py`. It fails while any candidate lacks a pinned source revision and local source hashes, evidence matching source to historical deployed bytecode, a reference transaction and pre-incident block/hash, an offline state snapshot with matching hash, and recorded clean setup, normal behavior, negative control, reference effect and three fresh replays. Its file/hash checks establish provenance; a reviewer must still inspect the bytecode comparison and effect evidence. No candidate currently passes.

After admission, freeze a **new** production protocol with a separate manifest, source hashes, incident state hashes, criteria IDs, engine commit and seeds/budget before S/D/G. The engine must receive only contract/interface state and normal action affordances; transaction traces, postmortems, labels and expected effects stay with the evaluator. A public incident may already be in model training or developer knowledge, so describe results as transfer to historical production incidents, not blind discovery of an unknown vulnerability. Keep the DVDF cohort and its blocked fork status unchanged.

When a historical RPC becomes available, set `REALWORLD_RPC_URL` locally and run `python rq3/realworld/probe_chain_history.py`. The probe checks each reference transaction and records the preceding block hash without storing the endpoint. Its output is **history metadata only**: it does not establish archive-state availability, deployed-bytecode equivalence, a snapshot or a successful setup. The current workspace has no configured endpoint; public keyless endpoints tried during preparation did not provide all four historical transaction responses.

For a false-positive estimate, add independently verified safe deployments or patched versions as a separate `role=negative_control` stratum, with matching setup and source/deployment evidence. Report safe-control alert rates separately from incident recall. If no safe controls are admitted, do not report FPR. A negative result on an incident is interpretable only when the historical setup and baseline behavior passed; timeout and tool error remain separate outcomes.

The current repository has no historical state source for the earlier two DVDF forks or these four production incidents. The candidate registry therefore expands the evidence plan and case selection, **not** the measured answer to the real-world research question.
