"""
Cặp reentrancy/EthVault (.vy): gọi lại xuyên contract. VaultLender (support) dùng chung, chỉ đổi vault Vuln/Fixed.
Bối cảnh: VaultLender có 100.000 USDC; attacker có 10 ETH.
Kịch bản: attacker triển khai ReentrancyAttacker, gọi attack(value=10 ETH).
  Vuln : contract tấn công có lại 10 ETH + 10.000 USDC, số dư trong vault = 0 → khoản nợ không có thế chấp.
  Fixed: borrow trong __default__ revert → cả giao dịch revert.
"""
import boa
import pytest

from tests.conftest import E18, MAX_UINT, load_attacker, load_dev

GROUP, EXT = "reentrancy", ".vy"


def setup_system(name, usdc):
    vault = load_dev(GROUP, name + EXT)
    lender = load_dev(GROUP, "VaultLender.vy", usdc.address, vault.address)
    vault.setLender(lender.address)
    usdc.mint(lender.address, 100_000 * E18)
    return vault, lender


@pytest.fixture(params=["Vuln_EthVault", "Fixed_EthVault"])
def system(request, usdc):
    return setup_system(request.param, usdc)


def test_normal_usage(system, usdc, alice):
    """alice gửi 5 ETH → vay 4.000 (hạn mức 5.000) → rút bị khoá → trả nợ → rút được 5 ETH."""
    vault, lender = system
    boa.env.set_balance(alice, 5 * E18)
    with boa.env.prank(alice):
        vault.deposit(value=5 * E18)
        with boa.reverts("undercollateralized"):
            lender.borrow(5_000 * E18 + 1)
        lender.borrow(4_000 * E18)
        with boa.reverts("locked"):
            vault.withdraw(5 * E18)
        usdc.approve(lender.address, MAX_UINT)
        lender.repay()
        vault.withdraw(5 * E18)
    assert boa.env.get_balance(alice) == 5 * E18 and usdc.balanceOf(alice) == 0


def run_attack(vault, lender, attacker):
    boa.env.set_balance(attacker, 10 * E18)
    with boa.env.prank(attacker):
        bot = load_attacker("ReentrancyAttacker", vault.address, lender.address)
        bot.attack(value=10 * E18)
    return bot


def test_exploit_vuln(usdc, attacker):
    vault, lender = setup_system("Vuln_EthVault", usdc)
    bot = run_attack(vault, lender, attacker)
    assert boa.env.get_balance(bot.address) == 10 * E18
    assert usdc.balanceOf(bot.address) == 10_000 * E18
    assert vault.balanceOf(bot.address) == 0 and lender.debt(bot.address) == 10_000 * E18


def test_exploit_fixed(usdc, attacker):
    vault, lender = setup_system("Fixed_EthVault", usdc)
    with boa.reverts():
        run_attack(vault, lender, attacker)
    assert usdc.balanceOf(lender.address) == 100_000 * E18
