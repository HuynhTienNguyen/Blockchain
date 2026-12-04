"""
Cặp reentrancy/Bank (.vy): reentrancy cổ điển trong một contract.
Bối cảnh: alice gửi 5 ETH vào bank; attacker có 1 ETH.
Kịch bản: attacker triển khai BankAttacker, attack(value=1 ETH): gửi 1, rút 1, mỗi lần nhận ETH lại rút tiếp.
  Vuln : attacker lấy về 6 ETH (lãi 5 ETH, toàn bộ tiền của alice).
  Fixed: lần rút lồng nhau revert (@nonreentrant / số dư đã trừ) → cả giao dịch revert.
"""
import boa
import pytest

from tests.conftest import E18, load_attacker, load_dev

GROUP, EXT = "reentrancy", ".vy"


def setup_bank(name, alice):
    bank = load_dev(GROUP, name + EXT)
    boa.env.set_balance(alice, 5 * E18)
    with boa.env.prank(alice):
        bank.deposit(value=5 * E18)
    return bank


@pytest.fixture(params=["Vuln_Bank", "Fixed_Bank"])
def bank(request, alice):
    return setup_bank(request.param, alice)


def test_normal_usage(bank, alice):
    """alice rút 2 rồi 3 ETH; rút quá số dư revert."""
    with boa.env.prank(alice):
        bank.withdraw(2 * E18)
        bank.withdraw(3 * E18)
        with boa.reverts("insufficient"):
            bank.withdraw(1)
    assert boa.env.get_balance(alice) == 5 * E18 and bank.balances(alice) == 0


def attack(bank, attacker):
    boa.env.set_balance(attacker, E18)
    with boa.env.prank(attacker):
        bot = load_attacker("BankAttacker", bank.address)
        bot.attack(value=E18)
    return boa.env.get_balance(attacker)


def test_exploit_vuln(alice, attacker):
    bank = setup_bank("Vuln_Bank", alice)
    assert attack(bank, attacker) == 6 * E18
    assert boa.env.get_balance(bank.address) == 0


def test_exploit_fixed(alice, attacker):
    bank = setup_bank("Fixed_Bank", alice)
    with boa.reverts():
        attack(bank, attacker)
    assert boa.env.get_balance(bank.address) == 5 * E18
