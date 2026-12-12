# RQ3 cohort selection and ground truth v2

**Status:** Selection and ground truth are committed with the Stage 2 source snapshot; main-dataset integration and evaluation remain pending.

**Cohort ID:** `rq3-dvdf-preregistered-v2`

**Dataset source:** Damn Vulnerable DeFi v4 at upstream revision `64fddf9f96de2782f8868898d68673acb295119c`.

## Selection decision

The cohort selects five challenges and five sample-level analysis groups. These represent four broad families: accounting (two mechanisms), governance, price-oracle dependency, and cross-contract read-only reentrancy with liquidation.

| Sample ID | Analysis group | Selection rationale | Main integration dependency |
|---|---|---|---|
| `dvdf/the-rewarder` | Claim-state and entitlement accounting | New Merkle-claim accounting mechanism; upstream test defines valid claim behavior and final recovery balances. | Merkle proofs and nested `Claim` ABI |
| `dvdf/shards` | Arithmetic and marketplace settlement accounting | Partial-fill/cancellation settlement, distinct from the v1 multi-NFT payment issue; upstream test defines loss, recovery, staking, and single-transaction postconditions. | ERC1155, clones, NFT, and staking |
| `dvdf/climber` | Governance and timelock access-control ordering | Timelock/UUPS operation-ordering mechanism not represented by the v1 flash-loan governance sample. | UUPS proxy, AccessControl, exact compiler/dependency set |
| `dvdf/curvy-puppet` | Cross-contract read-only reentrancy and liquidation | Curve LP virtual-price dependency affects liquidation of initially healthy positions. The dev set already has read-only reentrancy, so this is new only as a challenge implementation. | Curve/stETH/WETH/Permit2 mainnet fork pinned to block `20190356` |
| `dvdf/puppet-v3` | Time-weighted price-oracle dependency | Short-window Uniswap V3 TWAP differs from the dev and v1 spot-price implementations; the broader oracle family is known. | Uniswap V3/WETH mainnet fork pinned to block `15450164` |

The selection criteria were: exclude every v1 sample and every exploratory v2 sample; prefer distinct root mechanisms over duplicate examples; use only challenges with pinned source and upstream setup/acceptance tests; disclose integration cost; and keep sample-specific ground truth, proof material, seeds, and exploit transaction construction out of engine input.

The earlier `dataset/catalog/candidates.csv` `reject` entries describe the original self-contained/effort screen, not a finding that these challenges are safe or invalid. In particular, its Curvy Puppet summary omits the read-only reentrancy and liquidation mechanism visible in the pinned source and challenge test. This selection accepts substantial fork integration costs. It does **not** make the five samples ready to run: source import, offline fork setup reproduction, normal controls, and dependency/compiler locking remain prerequisites. If a fork cannot be reproduced, record a versioned selection revision before evaluation and report the resulting coverage gap.

## Overlap with development data

These are new evaluation samples, not new top-level vulnerability classes. The broad families overlap with development data, so only the challenge-specific root mechanisms may be described as unseen by the engine's prior evaluation inputs:

| Selected sample | Development overlap | Distinguishing mechanism |
|---|---|---|
| `the-rewarder` | `flashloan/Vuln_RewardPool.vy` (reward/accounting) | DVDF uses Merkle-entitled batch claims; the dev sample distributes rewards using instantaneous stake balance and flash-loan composability. |
| `shards` | `rounding/Vuln_RoundingVault.vy` (arithmetic/rounding) | DVDF has partial-fill/cancellation settlement calculations; the dev sample rounds down shares burned on withdrawal. |
| `climber` | `governance/Vuln_Council.vy` (governance/timelock) | DVDF orders target calls before readiness validation; the dev sample accepts an unqueued proposal because its default ETA is zero. |
| `curvy-puppet` | `reentrancy/Vuln_EthVault.vy` with `VaultLender.vy` support (read-only reentrancy) | The same broad reentrancy pattern is known; the new challenge involves the external Curve LP virtual price and liquidation of healthy positions. |
| `puppet-v3` | `oracle/Vuln_SpotLending.vy` and historical Puppet (AMM oracle) | The new challenge queries a short-window Uniswap V3 TWAP rather than an instantaneous spot price. |

Consequently, do not report these results as demonstrating detection of previously unseen vulnerability **classes**. In particular, Curvy Puppet does not establish novelty of read-only reentrancy, and Puppet V3 does not establish novelty of oracle manipulation. The prospective test may assess generalization to five challenge implementations that were absent from the earlier evaluation runs, after checking that none was used to tune the engine.

## Exclusions

- All six `rq3-heldout-v1` samples are excluded: Free Rider, Puppet, Selfie, Side Entrance, Truster, and Unstoppable.
- All `rq3-extended-v2` samples are excluded, including its synthetic ShareVault and LendingPool cases and its reused Puppet sample.
- `naive-receiver` and `puppet-v2` are excluded for overlap with development or prior root causes.
- `compromised` is excluded because its central failure is off-chain key compromise.
- `withdrawal` is excluded because its task is bridge-operator triage over supplied withdrawal evidence, not the bounded attacker-generated exploit PoC targeted by this cohort.
- `backdoor` and `wallet-mining` are excluded to avoid adding the Safe/proxy-factory dependency stack.
- `abi-smuggling` is excluded because the available port does not preserve the upstream vulnerability as-is.

The machine-readable selection and rubric are in [`../cohort/cohort_selection_v2.json`](../cohort/cohort_selection_v2.json) and [`../cohort/ground_truth_v2.json`](../cohort/ground_truth_v2.json); their content and upstream evidence hashes are recorded in [`../cohort/cohort_lock_v2.json`](../cohort/cohort_lock_v2.json). The ground-truth rubric records normal behavior, exploit preconditions, observable effects, negative controls, rejection conditions, and evidence paths. It intentionally contains no exploit calldata, transaction sequence, or seed.

## Ground-truth boundary and limitations

The rubric is an evaluator-only artifact. The engine may receive the selected contract and ordinary challenge setup when those are integrated, but must not receive this rubric, proof witnesses, success labels, challenge solution code, or precomputed exploit sequences. Any evaluator-only proof data must be retained separately from engine inputs.

The five sample-level groups give four broad families, but only one sample for each of the governance, oracle and reentrancy families. The cohort does not independently evaluate flash-loan-assisted attacks, share inflation or permissionless interaction. Curvy Puppet also tests liquidation effects, but it should not be counted as an independent liquidation family without a separate sample. The cohort contains vulnerable challenges only, so it cannot estimate false-positive rate. DVDF remains an educational challenge suite even when its setup forks production contracts; this evaluation cannot establish detection of historical production vulnerabilities.

The selection is not blind to the research team. No new S/D/G run is authorized until all five challenges have reproducible clean setups, both fork states are available offline, the listed negative controls pass, the main dataset manifest is updated, and a final engine/protocol snapshot is frozen. Keep the historical v1 and exploratory v2 artifacts unchanged.
