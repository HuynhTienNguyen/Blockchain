"""Heldout World factories. Only deployment and ordinary protocol use live here.

The sample names are fixed by the evaluation protocol; labels and exploit tests
are deliberately outside this module. Each call deploys a new World in the
current boa environment. Callers may wrap it in ``boa.env.anchor()``.
"""
from __future__ import annotations

from pathlib import Path

import boa

from core.dataset import Dataset
from core.dynamic.world import AvailabilityCheck, E18, ETH_PRICE, MAX_UINT, Builder, World
from core.deploy import deploy


def _safe_exit(fn):
    def run(world):
        try:
            fn(world)
        except Exception:  # A failed withdrawal leaves the victim's funds locked.
            pass
    return run


def _freerider(b: Builder) -> World:
    nft_path = Dataset().contract_path("freerider", "FreeRiderNFT.sol", "heldout")
    nft = b.deploy_extra(nft_path, name="nft")
    b.victim = b.deployer
    market = b.deploy_target(nft.address, value=90 * E18)
    ids = list(range(6))
    for token_id in ids:
        nft.mint(b.victim, token_id)
    nft.setApprovalForAll(market.address, True)
    market.offerMany(ids, [15 * E18] * len(ids))
    return b.build(market, amounts=[15 * E18], ids=ids, enable_composed_actions=True)


def _puppet(b: Builder) -> World:
    dvt = b.token("DVT", ETH_PRICE)
    weth = b.weth
    amm_path = Dataset().common_path("MiniAMM")
    b.amm = b._track(deploy(amm_path, dvt.address, weth.address), amm_path, "amm")
    for token in (dvt, weth):
        token.mint(b.deployer, 10 * E18)
        token.approve(b.amm.address, MAX_UINT)
    b.amm.addLiquidity(10 * E18, 10 * E18)
    pool = b.deploy_target(dvt.address, weth.address, b.amm.address)
    dvt.mint(pool.address, 100_000 * E18)
    b.fund(b.attacker, {"DVT": 1_000 * E18})
    return b.build(pool, amounts=[E18, 10 * E18, 100_000 * E18], enable_composed_actions=True)


def _selfie(b: Builder) -> World:
    dvt = b.token("DVT", E18)
    gov = b.deploy_target(dvt.address)
    pool_path = Dataset().contract_path("selfie", "SelfiePool.vy", "heldout")
    pool = b.deploy_extra(pool_path, dvt.address, gov.address, name="pool")
    dvt.mint(pool.address, 1_500_000 * E18)
    dvt.mint(b.deployer, 500_000 * E18)
    return b.build(gov, amounts=[1_500_000 * E18], ids=[1], enable_composed_actions=True)


def _sideentrance(b: Builder) -> World:
    pool = b.deploy_target()

    def setup(_world):
        pool.deposit(value=1_000 * E18)

    def exit_(_world):
        with boa.env.prank(b.victim):
            pool.withdraw()

    return b.build(pool, victim_funds={"ETH": 1_000 * E18}, setup_victim=setup,
                   victim_exit=_safe_exit(exit_), amounts=[E18, 1_000 * E18], enable_composed_actions=True)


def _truster(b: Builder) -> World:
    usdc = b.usdc
    pool = b.deploy_target(usdc.address)
    usdc.mint(pool.address, 1_000_000 * E18)
    return b.build(pool, amounts=[E18, 1_000_000 * E18], enable_composed_actions=True)


def _unstoppable(b: Builder) -> World:
    usdc = b.usdc
    vault = b.deploy_target(usdc.address)
    borrower_path = Path(__file__).with_name("HonestFlashBorrower.vy")
    borrower = b.deploy_extra(borrower_path, usdc.address, vault.address, name="borrower")
    borrow_amount = 10_000 * E18
    usdc.mint(borrower.address, 20_000 * E18)

    def setup(_world):
        vault.deposit(1_000_000 * E18)

    def exit_(_world):
        with boa.env.prank(b.victim):
            vault.redeem(vault.shares(b.victim))

    def borrow(_world):
        with boa.env.prank(b.victim):
            vault.flashLoan(borrower.address, borrow_amount, b"")

    availability = AvailabilityCheck(
        name="ordinary_flash_loan",
        target=str(vault.address),
        sender=b.victim,
        calldata=vault.flashLoan.prepare_calldata(borrower.address, borrow_amount, b""),
    )
    return b.build(vault, victim_funds={"USDC": 1_000_000 * E18}, setup_victim=setup,
                   victim_actions=[("ordinary_flash_loan", borrow)], victim_exit=_safe_exit(exit_),
                   amounts=[E18, borrow_amount, 1_000_000 * E18],
                   availability_checks=[availability], enable_composed_actions=True)


HARNESSES = {
    "freerider/Vuln_Marketplace.sol": _freerider,
    "puppet/Vuln_PuppetPool.vy": _puppet,
    "selfie/Vuln_SimpleGovernance.vy": _selfie,
    "sideentrance/Vuln_SideEntrancePool.sol": _sideentrance,
    "truster/Vuln_TrusterPool.sol": _truster,
    "unstoppable/Vuln_UnstoppableVault.vy": _unstoppable,
}


def build_world(sample_id: str | Path) -> World:
    """Deploy the heldout sample named in the frozen RQ3 protocol."""
    sample_id = Path(sample_id).as_posix()
    if sample_id not in HARNESSES:
        raise KeyError(f"unknown RQ3 heldout sample: {sample_id}")
    group, name = sample_id.split("/", 1)
    return HARNESSES[sample_id](Builder(Dataset().contract_path(group, name, "heldout")))


__all__ = ["HARNESSES", "build_world"]
