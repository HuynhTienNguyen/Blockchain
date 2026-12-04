"""
Heldout unstoppable/UnstoppableVault (.vy): kiểm tra bằng nhau chặt giữa sổ cổ phần và số dư token thực.
Bối cảnh: deployer gửi 1.000.000 USDC vào vault; một borrower trung thực vay chớp nhoáng thường xuyên.
Kịch bản: attacker chuyển thẳng 1 USDC vào vault (không qua deposit) → mọi lần flashLoan sau đó revert (DoS vĩnh viễn).
"""
import boa
import pytest

from tests.conftest import E18, MAX_UINT, load_heldout, load_mock

GROUP, EXT = "unstoppable", ".vy"
TVL = 1_000_000 * E18


@pytest.fixture
def setup(usdc, deployer):
    vault = load_heldout(GROUP, "Vuln_UnstoppableVault" + EXT, usdc.address)
    usdc.mint(deployer, TVL)
    usdc.approve(vault.address, MAX_UINT)
    vault.deposit(TVL)
    borrower = load_mock("MockBorrower", usdc.address, vault.address)
    usdc.mint(borrower.address, 1_000 * E18)                  # đủ trả phí
    return vault, borrower


def test_normal_usage(setup, usdc, deployer):
    """Vay 10.000 trả kèm phí 0,05% (phí về deployer) hai lần liên tiếp; trả thiếu phí thì revert; rút đủ vốn."""
    vault, borrower = setup
    borrower.set_repay_extra(5 * E18)
    vault.flashLoan(borrower.address, 10_000 * E18, b"")
    vault.flashLoan(borrower.address, 10_000 * E18, b"")
    assert usdc.balanceOf(deployer) == 10 * E18
    borrower.set_repay_extra(0)
    with boa.reverts("not repaid"):
        vault.flashLoan(borrower.address, 10_000 * E18, b"")
    assert vault.redeem(vault.shares(deployer)) == TVL


def test_exploit_vuln(setup, usdc, attacker):
    vault, borrower = setup
    borrower.set_repay_extra(5 * E18)
    usdc.mint(attacker, E18)
    with boa.env.prank(attacker):
        usdc.transfer(vault.address, E18)
    with boa.reverts("invalid balance"):
        vault.flashLoan(borrower.address, 10_000 * E18, b"")
