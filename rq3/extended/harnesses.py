"""World factories for Priority 6 extended evaluation (rq3-extended-v2)."""
from __future__ import annotations

from pathlib import Path

import boa

from core.dynamic.world import E18, Builder, World
from rq3.harnesses import build_world as build_v1_world

EXT_DIR = Path(__file__).resolve().parent
CONTRACTS_DIR = EXT_DIR / "contracts"


def _share_vault(b: Builder, filename: str) -> World:
    vault = b.deploy_target()
    bank = b.deploy_extra(CONTRACTS_DIR / "CollateralBank.vy", vault.address, name="bank")
    boa.env.set_balance(bank.address, 20 * E18)

    def setup(w):
        with boa.env.prank(b.victim):
            vault.deposit(value=10 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            sh = vault.balanceOf(b.victim)
            if sh > 0:
                vault.withdraw(sh)

    return b.build(
        vault,
        victim_funds={"ETH": 10 * E18},
        setup_victim=setup,
        victim_exit=exit_,
        amounts=[5 * E18, 10 * E18],
    )


def _lending_pool(b: Builder, filename: str) -> World:
    usdc = b.usdc
    pool = b.deploy_target(usdc.address)
    usdc.mint(pool.address, 50_000 * E18)

    def setup(w):
        with boa.env.prank(b.victim):
            pool.depositCollateral(value=10 * E18)
            pool.borrow(2_000 * E18)

    return b.build(
        pool,
        victim_funds={"ETH": 10 * E18},
        setup_victim=setup,
        amounts=[1, 100 * E18, 2_000 * E18],
    )


EXTENDED_BUILDERS = {
    "cross_reentrancy/Vuln_ShareVault.vy": lambda b: _share_vault(b, "Vuln_ShareVault.vy"),
    "cross_reentrancy/Fixed_ShareVault.vy": lambda b: _share_vault(b, "Fixed_ShareVault.vy"),
    "liquidation/Vuln_LendingPool.vy": lambda b: _lending_pool(b, "Vuln_LendingPool.vy"),
    "liquidation/Fixed_LendingPool.vy": lambda b: _lending_pool(b, "Fixed_LendingPool.vy"),
}


def contract_path_for(sample_id: str) -> Path:
    if sample_id in EXTENDED_BUILDERS:
        return CONTRACTS_DIR / Path(sample_id).name
    from core.dataset import Dataset

    return Dataset().contract_path(*Path(sample_id).parts, split="heldout")


def build_extended_world(sample_id: str) -> World:
    if sample_id == "puppet/Vuln_PuppetPool.vy":
        return build_v1_world(sample_id)
    if sample_id not in EXTENDED_BUILDERS:
        raise KeyError(f"Unknown extended sample_id: {sample_id}")
    path = CONTRACTS_DIR / Path(sample_id).name
    return EXTENDED_BUILDERS[sample_id](Builder(path))
