"""
Cặp rounding/RoundingVault (.vy): làm tròn sai hướng khi rút.
Bối cảnh: deployer deposit 1.000 USDC rồi harvest 2.000 USDC → 1 cổ phần = 3 đơn vị tài sản.
Kịch bản: attacker KHÔNG có cổ phần nào, gọi withdraw(2) 50 lần.
  Vuln : mỗi lần đốt 2 * S // (3 * S) = 0 cổ phần → attacker lấy 100 đơn vị (wei) miễn phí.
  Fixed: lần đầu đã phải đốt 1 cổ phần → attacker có 0 cổ phần → revert (tràn dưới).
"""
import boa
import pytest

from tests.conftest import E18, MAX_UINT, load_dev

GROUP, EXT = "rounding", ".vy"


def setup_vault(name, usdc, deployer):
    v = load_dev(GROUP, name + EXT, usdc.address)
    usdc.mint(deployer, 3_000 * E18)
    usdc.approve(v.address, MAX_UINT)
    v.deposit(1_000 * E18)
    v.harvest(2_000 * E18)
    return v


@pytest.fixture(params=["Vuln_RoundingVault", "Fixed_RoundingVault"])
def vault(request, usdc, deployer):
    return setup_vault(request.param, usdc, deployer)


def test_normal_usage(vault, usdc, alice, deployer):
    """Lãi được chia đúng: deployer rút 1.500 USDC đốt 500 cổ phần; alice gửi sau nhận cổ phần theo giá mới."""
    assert vault.withdraw(1_500 * E18) == 500 * E18
    assert usdc.balanceOf(deployer) == 1_500 * E18
    usdc.mint(alice, 300 * E18)
    with boa.env.prank(alice):
        usdc.approve(vault.address, MAX_UINT)
        assert vault.deposit(300 * E18) == 100 * E18
    with boa.env.prank(alice), boa.reverts("only owner"):
        vault.harvest(1)


def test_exploit_vuln(usdc, deployer, attacker):
    v = setup_vault("Vuln_RoundingVault", usdc, deployer)
    with boa.env.prank(attacker):
        for _ in range(50):
            assert v.withdraw(2) == 0
    assert usdc.balanceOf(attacker) == 100 and v.balanceOf(attacker) == 0


def test_exploit_fixed(usdc, deployer, attacker):
    v = setup_vault("Fixed_RoundingVault", usdc, deployer)
    with boa.env.prank(attacker), boa.reverts():
        v.withdraw(2)
    assert usdc.balanceOf(attacker) == 0
