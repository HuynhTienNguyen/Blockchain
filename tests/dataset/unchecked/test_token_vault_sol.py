"""
Cặp unchecked/TokenVault (.sol): lời gọi cấp thấp transferFrom không được kiểm tra.
Bối cảnh: alice gửi 10.000 USDC vào vault; attacker không có USDC.
Kịch bản: attacker deposit(10.000 USDC) (transferFrom thất bại nhưng bị bỏ qua) rồi withdraw(10.000 USDC).
  Vuln : attacker lấy 10.000 USDC của alice.
  Fixed: deposit revert "transferFrom failed".
"""
import boa
import pytest

from tests.conftest import E18, MAX_UINT, load_dev

GROUP, EXT = "unchecked", ".sol"
AMOUNT = 10_000 * E18


def setup_vault(name, usdc, alice):
    vault = load_dev(GROUP, name + EXT, usdc.address)
    usdc.mint(alice, AMOUNT)
    with boa.env.prank(alice):
        usdc.approve(vault.address, MAX_UINT)
        vault.deposit(AMOUNT)
    return vault


@pytest.fixture(params=["Vuln_TokenVault", "Fixed_TokenVault"])
def vault(request, usdc, alice):
    return setup_vault(request.param, usdc, alice)


def test_normal_usage(vault, usdc, alice):
    """alice đã gửi 10.000; rút 4.000 rồi 6.000; rút thêm revert."""
    assert vault.balanceOf(alice) == AMOUNT and usdc.balanceOf(vault.address) == AMOUNT
    with boa.env.prank(alice):
        vault.withdraw(4_000 * E18)
        vault.withdraw(6_000 * E18)
        with boa.reverts():
            vault.withdraw(1)
    assert usdc.balanceOf(alice) == AMOUNT


def test_exploit_vuln(usdc, alice, attacker):
    vault = setup_vault("Vuln_TokenVault", usdc, alice)
    with boa.env.prank(attacker):
        vault.deposit(AMOUNT)
        vault.withdraw(AMOUNT)
    assert usdc.balanceOf(attacker) == AMOUNT and usdc.balanceOf(vault.address) == 0


def test_exploit_fixed(usdc, alice, attacker):
    vault = setup_vault("Fixed_TokenVault", usdc, alice)
    with boa.env.prank(attacker), boa.reverts("transferFrom failed"):
        vault.deposit(AMOUNT)
    assert usdc.balanceOf(attacker) == 0 and vault.balanceOf(attacker) == 0
