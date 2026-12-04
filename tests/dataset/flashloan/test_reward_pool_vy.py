"""
Cặp flashloan/RewardPool (.vy): chia thưởng theo số dư tức thời + vay chớp nhoáng.
Bối cảnh: FlashLender có 1.000.000 USDC (phí 0,09%); deployer nạp quỹ thưởng 10.000 USDC và tự gửi 10.000 USDC.
Kịch bản: attacker (không có vốn) triển khai FlashRewardAttacker, gọi attack(1.000.000 USDC).
  Vuln : attacker chiếm ≈ 99% quỹ thưởng, trừ phí vay 900 → lãi ≈ 9.000,99 USDC.
  Fixed: claim revert "too early" → cả giao dịch revert, attacker không có gì.
"""
import boa
import pytest

from tests.conftest import E18, MAX_UINT, load_attacker, load_dev

GROUP, EXT = "flashloan", ".vy"
LOAN = 1_000_000 * E18


def setup_pool(name, usdc, deployer):
    pool = load_dev(GROUP, name + EXT, usdc.address)
    usdc.mint(deployer, 20_000 * E18)
    usdc.approve(pool.address, MAX_UINT)
    pool.fundRewards(10_000 * E18)
    pool.deposit(10_000 * E18)
    return pool


@pytest.fixture(params=["Vuln_RewardPool", "Fixed_RewardPool"])
def pool(request, usdc, deployer):
    return setup_pool(request.param, usdc, deployer)


def test_normal_usage(pool, usdc, deployer, alice):
    """
    alice gửi bằng deployer; sang block sau cả hai claim. Mỗi lần claim chia trên quỹ CÒN LẠI:
    deployer nhận 10.000 × 1/2 = 5.000, alice nhận 5.000 × 1/2 = 2.500. Claim lần 2 revert; rút lại vốn.
    """
    usdc.mint(alice, 10_000 * E18)
    with boa.env.prank(alice):
        usdc.approve(pool.address, MAX_UINT)
        pool.deposit(10_000 * E18)
    boa.env.time_travel(blocks=1)
    assert pool.claim() == 5_000 * E18
    with boa.env.prank(alice):
        assert pool.claim() == 2_500 * E18
        with boa.reverts("already claimed"):
            pool.claim()
        pool.withdraw(10_000 * E18)
    assert usdc.balanceOf(alice) == 12_500 * E18


def test_exploit_vuln(usdc, deployer, lender, attacker):
    pool = setup_pool("Vuln_RewardPool", usdc, deployer)
    with boa.env.prank(attacker):
        bot = load_attacker("FlashRewardAttacker", usdc.address, pool.address, lender.address)
        bot.attack(LOAN)
    profit = usdc.balanceOf(attacker)
    assert 9_000 * E18 < profit < 9_001 * E18


def test_exploit_fixed(usdc, deployer, lender, attacker):
    pool = setup_pool("Fixed_RewardPool", usdc, deployer)
    with boa.env.prank(attacker):
        bot = load_attacker("FlashRewardAttacker", usdc.address, pool.address, lender.address)
        with boa.reverts():
            bot.attack(LOAN)
    assert usdc.balanceOf(attacker) == 0 and pool.rewardPot() == 10_000 * E18
