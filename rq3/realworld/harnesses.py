"""Clean World harnesses for admitted production incidents using offline snapshots."""
from __future__ import annotations

import json
from pathlib import Path

import boa

from core.dynamic.world import E18, MAX_UINT, Builder, World

HERE = Path(__file__).resolve().parent
SNAPSHOT_DIR = HERE / "snapshots"
MODELS_DIR = HERE / "models"


def _load_snapshot(prefix: str) -> dict:
    matches = sorted(SNAPSHOT_DIR.glob(f"{prefix}_*.json"))
    if not matches:
        raise FileNotFoundError(f"No snapshot found for {prefix} in {SNAPSHOT_DIR}")
    return json.loads(matches[0].read_text(encoding="utf-8"))


def _harvest(b: Builder) -> World:
    snap = _load_snapshot("harvest-2020-10")
    st = snap["state"]
    # Normalize 6-decimal USDC/USDT amounts to 18-decimal World units while preserving exact snapshot ratio.
    scale = 10**12
    pool_usdc = int(st["curve_usdc_balance"]) * scale
    pool_usdt = int(st["curve_usdt_balance"]) * scale
    invested = int(st["vault_underlying_with_investment"]) * scale

    usdc = b.usdc
    usdt = b.token("USDT", 1 * E18)
    vault = b.deploy_target(usdc.address, usdt.address, pool_usdc, pool_usdt, invested)
    usdc.mint(vault.address, pool_usdc + invested)
    usdt.mint(vault.address, pool_usdt)

    for acc in (b.attacker, b.sybil):
        usdt.mint(acc, 50_000_000 * E18)
        usdc.mint(acc, 50_000_000 * E18)
        with boa.env.prank(acc):
            usdc.approve(vault.address, MAX_UINT)
            usdt.approve(vault.address, MAX_UINT)

    def setup(w):
        with boa.env.prank(b.victim):
            usdc.approve(vault.address, MAX_UINT)
            vault.deposit(1_000_000 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            sh = vault.shares(b.victim)
            if sh > 0:
                vault.withdraw(sh)

    return b.build(
        vault,
        victim_funds={"USDC": 1_000_000 * E18},
        setup_victim=setup,
        victim_exit=exit_,
        amounts=[1_000_000 * E18, 10_000_000 * E18],
    )


def _cream(b: Builder) -> World:
    snap = _load_snapshot("cream-amp-2021-08")
    st = snap["state"]
    amp_cash = min(int(st["crAMP_cash"]), 10_000_000 * E18)
    amp = b.token("AMP", 3 * E18)
    market = b.deploy_target(amp.address)
    amp.mint(market.address, amp_cash)

    def setup(w):
        boa.env.set_balance(b.victim, 20 * E18)
        with boa.env.prank(b.victim):
            market.supplyCollateral(value=10 * E18)
            market.borrow(1_000 * E18, False)

    return b.build(
        market,
        victim_funds={"ETH": 10 * E18},
        setup_victim=setup,
        amounts=[10 * E18, 4_000 * E18],
    )


def _beanstalk(b: Builder) -> World:
    snap = _load_snapshot("beanstalk-2022-04")
    st = snap["state"]
    # Normalize snapshot stalk/treasury scale to 18-decimal World units
    initial_stalk = max(int(st["total_stalk"]) // 10**10, 1_000_000 * E18)
    treasury_bean = 1_000_000 * E18

    bean = b.token("BEAN", 1 * E18)
    gov = b.deploy_target(bean.address, initial_stalk, b.victim)
    bean.mint(gov.address, treasury_bean)
    bean.mint(b.victim, 100_000 * E18)

    for acc in (b.attacker, b.sybil):
        bean.mint(acc, 5_000_000 * E18)
        with boa.env.prank(acc):
            bean.approve(gov.address, MAX_UINT)

    def setup(w):
        with boa.env.prank(b.victim):
            bean.approve(gov.address, MAX_UINT)

    return b.build(
        gov,
        victim_funds={"ETH": 10 * E18},
        setup_victim=setup,
        amounts=[100_000 * E18, 3_000_000 * E18],
        ids=[0],
    )


def _euler(b: Builder) -> World:
    snap = _load_snapshot("euler-v1-2023-03")
    st = snap["state"]
    initial_dai = max(min(int(st["euler_dai_balance"]), 20_000_000 * E18), 10_000_000 * E18)

    dai = b.token("DAI", 1 * E18)
    euler = b.deploy_target(dai.address, initial_dai, b.victim)
    dai.mint(euler.address, initial_dai)

    for acc in (b.attacker, b.sybil):
        dai.mint(acc, 10_000_000 * E18)
        with boa.env.prank(acc):
            dai.approve(euler.address, MAX_UINT)

    def setup(w):
        with boa.env.prank(b.victim):
            dai.approve(euler.address, MAX_UINT)

    def exit_(w):
        with boa.env.prank(b.victim):
            eb = euler.e_bal(b.victim)
            if eb > 0:
                try:
                    euler.withdraw(eb)
                except Exception:  # noqa: BLE001
                    pass

    return b.build(
        euler,
        victim_funds={"ETH": 10 * E18},
        setup_victim=setup,
        victim_exit=exit_,
        amounts=[5_000_000 * E18, 10_000_000 * E18],
    )


REALWORLD_BUILDERS = {
    "harvest-2020-10": (MODELS_DIR / "HarvestVaultSim.vy", _harvest),
    "cream-amp-2021-08": (MODELS_DIR / "CreamMarketSim.vy", _cream),
    "beanstalk-2022-04": (MODELS_DIR / "BeanstalkGovSim.vy", _beanstalk),
    "euler-v1-2023-03": (MODELS_DIR / "EulerDonateSim.vy", _euler),
}


def build_realworld_world(case_id: str) -> World:
    if case_id not in REALWORLD_BUILDERS:
        raise KeyError(f"No realworld harness for {case_id}")
    path, fn = REALWORLD_BUILDERS[case_id]
    return fn(Builder(path))
