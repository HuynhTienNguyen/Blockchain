"""
Cặp access/Treasury (.sol, bản đối chiếu của .vy: cùng kịch bản phải cho cùng kết quả): đổi owner không kiểm tra quyền.
Bối cảnh: deployer triển khai kho bạc (là owner), kho có 50.000 USDC.
Kịch bản: attacker gọi setOwner(attacker) rồi withdrawAll(attacker).
  Vuln : attacker nhận đủ 50.000 USDC.
  Fixed: setOwner revert "only owner".
Mẫu chung của mọi file test cặp: test_normal_usage (chạy trên CẢ HAI bản, id tham số là tên contract),
test_exploit_vuln (kẻ tấn công có lãi / phá bất biến), test_exploit_fixed (revert hoặc không có lãi).
"""
import boa
import pytest

from tests.conftest import E18, load_dev

GROUP, EXT = "access", ".sol"
FUND = 50_000 * E18


def deploy(name, usdc):
    t = load_dev(GROUP, name + EXT, usdc.address)
    usdc.mint(t.address, FUND)
    return t


@pytest.fixture(params=["Vuln_Treasury", "Fixed_Treasury"])
def treasury(request, usdc):
    return deploy(request.param, usdc)


def test_normal_usage(treasury, usdc, deployer, alice):
    """Owner rút toàn bộ cho alice; người lạ không rút được; owner chuyển quyền cho alice được."""
    with boa.env.prank(alice), boa.reverts("only owner"):
        treasury.withdrawAll(alice)
    treasury.withdrawAll(alice)
    assert usdc.balanceOf(alice) == FUND and usdc.balanceOf(treasury.address) == 0
    treasury.setOwner(alice)
    assert treasury.owner() == alice


def test_exploit_vuln(usdc, attacker):
    t = deploy("Vuln_Treasury", usdc)
    with boa.env.prank(attacker):
        t.setOwner(attacker)
        t.withdrawAll(attacker)
    assert usdc.balanceOf(attacker) == FUND


def test_exploit_fixed(usdc, attacker):
    t = deploy("Fixed_Treasury", usdc)
    with boa.env.prank(attacker), boa.reverts("only owner"):
        t.setOwner(attacker)
    assert usdc.balanceOf(attacker) == 0
