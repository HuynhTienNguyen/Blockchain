"""
Cặp composability/FeeVault (.vy): ghi có theo số yêu cầu thay vì số thực nhận với token thu phí 1%.
Bối cảnh: token FEE (FeeERC20, đốt 1% mỗi lần chuyển); alice và attacker mỗi người gửi 10.000 FEE.
Kịch bản: attacker rút trước toàn bộ số được ghi có.
  Vuln : vault ghi có 10.000 nhưng chỉ nhận 9.900 → attacker rút 10.000, lấy 100 của alice;
         tổng ghi sổ > số token đang giữ (vault mất khả năng thanh toán), alice không rút đủ được.
  Fixed: ghi có 9.900 mỗi người → tổng ghi sổ = số token đang giữ, alice rút đủ phần của mình.
"""
import boa
import pytest

from core.deploy import deploy
from tests.conftest import DATASET, E18, MAX_UINT, load_dev

GROUP, EXT = "composability", ".vy"
AMOUNT = 10_000 * E18


@pytest.fixture
def fee_token():
    return deploy(DATASET.common_path("FeeERC20"), "Fee Token", "FEE")


def deposit(vault, token, who, amount):
    token.mint(who, amount)
    with boa.env.prank(who):
        token.approve(vault.address, MAX_UINT)
        return vault.deposit(amount)


@pytest.fixture(params=["Vuln_FeeVault", "Fixed_FeeVault"])
def vault(request, usdc):
    return load_dev(GROUP, request.param + EXT, usdc.address)


def test_normal_usage(vault, usdc, alice):
    """Token chuẩn (không phí): ghi có đúng số gửi, rút đủ, tổng ghi sổ khớp số dư."""
    assert deposit(vault, usdc, alice, AMOUNT) == AMOUNT
    assert vault.totalDeposits() == usdc.balanceOf(vault.address) == AMOUNT
    with boa.env.prank(alice):
        vault.withdraw(AMOUNT)
        with boa.reverts():
            vault.withdraw(1)
    assert usdc.balanceOf(alice) == AMOUNT and vault.totalDeposits() == 0


def first_out(vault, token, alice, attacker):
    deposit(vault, token, alice, AMOUNT)
    deposit(vault, token, attacker, AMOUNT)
    with boa.env.prank(attacker):
        vault.withdraw(vault.balanceOf(attacker))


def test_exploit_vuln(fee_token, alice, attacker):
    vault = load_dev(GROUP, "Vuln_FeeVault" + EXT, fee_token.address)
    first_out(vault, fee_token, alice, attacker)
    held = fee_token.balanceOf(vault.address)
    assert held == 9_800 * E18 and vault.totalDeposits() == AMOUNT > held     # mất khả năng thanh toán
    with boa.env.prank(alice), boa.reverts():
        vault.withdraw(vault.balanceOf(alice))


def test_exploit_fixed(fee_token, alice, attacker):
    vault = load_dev(GROUP, "Fixed_FeeVault" + EXT, fee_token.address)
    first_out(vault, fee_token, alice, attacker)
    assert vault.totalDeposits() == fee_token.balanceOf(vault.address) == 9_900 * E18
    with boa.env.prank(alice):
        vault.withdraw(vault.balanceOf(alice))
    assert fee_token.balanceOf(vault.address) == 0
