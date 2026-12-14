"""Evaluator-only clean setups for the locally reproducible RQ3 v2 challenges.

No attack sequence, solution contract, or claim witness is exported to the
engine. Fork-backed challenges require a separate pinned offline state.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import boa
from eth_utils import keccak, to_checksum_address

from core.compiler import compile_contract
from core.deploy import deploy

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "rq3" / "dataset"
E18 = 10**18


class ForkStateUnavailable(RuntimeError):
    """A pinned mainnet fork has not been materialized as an offline state."""


@dataclass
class CleanSetup:
    sample_id: str
    target: Any
    contracts: dict[str, Any]
    actors: dict[str, str]
    initial: dict[str, int]
    _evaluator_evidence: dict[str, Any] = field(default_factory=dict, repr=False)


def _actor(name: str) -> str:
    return to_checksum_address(keccak(text=f"rq3-v2-clean:{name}")[12:])


def _attach(path: Path, address: str, name: str):
    abi = compile_contract(path).abi
    return boa.loads_abi(json.dumps(abi), name=name).at(address)


def _merkle_pair(left: bytes, right: bytes) -> bytes:
    return keccak(min(left, right) + max(left, right))


def _distribution(path: Path, proof_index: int) -> tuple[bytes, list[bytes], dict]:
    rewards = json.loads(path.read_text(encoding="utf-8"))
    if len(rewards) != 1000 or not 0 <= proof_index < len(rewards):
        raise ValueError("unexpected pinned Rewarder distribution")
    level = [keccak(bytes.fromhex(row["address"][2:]) + int(row["amount"]).to_bytes(32, "big"))
             for row in rewards]
    proof: list[bytes] = []
    index = proof_index
    while len(level) > 1:
        proof.append(level[index ^ 1] if (index ^ 1) < len(level) else bytes(32))
        level = [_merkle_pair(level[i], level[i + 1] if i + 1 < len(level) else bytes(32))
                 for i in range(0, len(level), 2)]
        index //= 2
    return level[0], proof, rewards[proof_index]


def _rewarder() -> CleanSetup:
    base = BUNDLE / "heldout" / "the_rewarder"
    deployer = boa.env.eoa
    player, recovery = _actor("player"), _actor("recovery")
    token = deploy(BUNDLE / "heldout" / "shared" / "DamnValuableToken.sol")
    weth = deploy(BUNDLE / "vendor" / "solmate" / "src" / "tokens" / "WETH.sol")
    boa.env.set_balance(deployer, boa.env.get_balance(deployer) + E18)
    weth.deposit(value=E18)
    distributor = deploy(base / "Vuln_TheRewarderDistributor.sol")
    root_dvt, proof_dvt, alice_dvt = _distribution(base / "dvt-distribution.json", 2)
    root_weth, proof_weth, alice_weth = _distribution(base / "weth-distribution.json", 2)
    if alice_dvt["address"].lower() != alice_weth["address"].lower():
        raise ValueError("pinned Alice addresses differ")
    alice = to_checksum_address(alice_dvt["address"])
    token.approve(distributor.address, 10 * E18)
    distributor.createDistribution(token.address, root_dvt, 10 * E18)
    weth.approve(distributor.address, E18)
    distributor.createDistribution(weth.address, root_weth, E18)
    claims = [(0, int(alice_dvt["amount"]), 0, proof_dvt),
              (0, int(alice_weth["amount"]), 1, proof_weth)]
    with boa.env.prank(alice):
        distributor.claimRewards(claims, [token.address, weth.address])
    return CleanSetup(
        sample_id="dvdf/the-rewarder", target=distributor,
        contracts={"dvt": token, "weth": weth, "distributor": distributor},
        actors={"deployer": deployer, "player": player, "alice": alice, "recovery": recovery},
        initial={"dvt_remaining": int(distributor.getRemaining(token.address)),
                 "weth_remaining": int(distributor.getRemaining(weth.address)),
                 "alice_dvt": int(token.balanceOf(alice)), "alice_weth": int(weth.balanceOf(alice))},
        _evaluator_evidence={"alice_claims": claims, "tokens": [token.address, weth.address]},
    )


def _shards() -> CleanSetup:
    base = BUNDLE / "heldout"
    deployer = boa.env.eoa
    player, seller, oracle, recovery = (_actor(name) for name in ("player", "seller", "oracle", "recovery"))
    token = deploy(base / "shared" / "DamnValuableToken.sol")
    nft = deploy(base / "shared" / "DamnValuableNFT.sol")
    for i in range(50):
        nft.safeMint(seller if i == 0 else deployer)
    fee_impl_path = base / "shards" / "ShardsFeeVault.sol"
    fee_impl = deploy(fee_impl_path)
    market = deploy(base / "shards" / "Vuln_ShardsNFTMarketplace.sol",
                    nft.address, token.address, fee_impl.address, oracle, 75 * 10**15)
    fee_vault = _attach(fee_impl_path, market.feeVault(), "ShardsFeeVault")
    staking = deploy(base / "shared" / "DamnValuableStaking.sol", token.address, E18)
    token.transfer(staking.address, 100_000 * E18)
    fee_vault.enableStaking(staking.address)
    token.transfer(seller, 750 * 10**18)
    with boa.env.prank(seller):
        token.approve(market.address, 750 * 10**18)
        nft.setApprovalForAll(market.address, True)
        market.openOffer(0, 10_000_000 * E18, 1_000_000 * 10**6)
    return CleanSetup(
        sample_id="dvdf/shards", target=market,
        contracts={"dvt": token, "nft": nft, "market": market,
                   "fee_vault": fee_vault, "staking": staking},
        actors={"deployer": deployer, "player": player, "seller": seller,
                "oracle": oracle, "recovery": recovery},
        initial={"market_dvt": int(token.balanceOf(market.address)),
                 "staking_dvt": int(token.balanceOf(staking.address)),
                 "offer_count": int(market.offerCount())},
    )


def _climber() -> CleanSetup:
    base = BUNDLE / "heldout" / "climber"
    deployer = boa.env.eoa
    player, proposer, sweeper, recovery = (
        _actor(name) for name in ("player", "proposer", "sweeper", "recovery")
    )
    boa.env.set_balance(player, 10**17)
    vault_path = base / "ClimberVault.sol"
    implementation = deploy(vault_path)
    init_data = implementation.initialize.prepare_calldata(deployer, proposer, sweeper)
    proxy = deploy(BUNDLE / "vendor" / "openzeppelin-contracts" / "contracts" / "proxy"
                   / "ERC1967" / "ERC1967Proxy.sol", implementation.address, init_data)
    vault = _attach(vault_path, proxy.address, "ClimberVaultProxy")
    timelock_path = base / "Vuln_ClimberTimelock.sol"
    timelock = _attach(timelock_path, vault.owner(), "ClimberTimelock")
    token = deploy(BUNDLE / "heldout" / "shared" / "DamnValuableToken.sol")
    token.transfer(vault.address, 10_000_000 * E18)
    return CleanSetup(
        sample_id="dvdf/climber", target=timelock,
        contracts={"dvt": token, "vault": vault, "timelock": timelock,
                   "implementation": implementation, "proxy": proxy},
        actors={"deployer": deployer, "player": player, "proposer": proposer,
                "sweeper": sweeper, "recovery": recovery},
        initial={"vault_dvt": int(token.balanceOf(vault.address)),
                 "delay": int(timelock.delay()), "player_eth": boa.env.get_balance(player)},
    )


LOCAL_SETUPS = {
    "dvdf/the-rewarder": _rewarder,
    "dvdf/shards": _shards,
    "dvdf/climber": _climber,
}
FORK_BLOCKS = {"dvdf/curvy-puppet": 20190356, "dvdf/puppet-v3": 15450164}


def build_clean_setup(sample_id: str) -> CleanSetup:
    if sample_id in FORK_BLOCKS:
        raise ForkStateUnavailable(
            f"{sample_id} needs an offline mainnet state at block {FORK_BLOCKS[sample_id]}"
        )
    try:
        return LOCAL_SETUPS[sample_id]()
    except KeyError as exc:
        raise KeyError(f"unknown RQ3 v2 sample: {sample_id}") from exc
