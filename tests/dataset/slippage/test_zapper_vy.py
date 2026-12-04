"""
Cặp slippage/Zapper (.vy): bỏ qua minOut → bị kẹp lệnh (sandwich).
Bối cảnh: pool 100 WETH / 200.000 USDC; alice muốn đổi 20.000 USDC, chấp nhận trượt giá 1% so với báo giá;
          attacker có 100.000 USDC.
Kịch bản: attacker swap 100.000 USDC → WETH (đẩy giá) → alice zap → attacker bán lại toàn bộ WETH.
  Vuln : alice nhận ít hơn báo giá rất nhiều; attacker có lãi.
  Fixed: zap của alice revert "slippage"; attacker bán lại bị lỗ (phí 0,3% × 2).
"""
import boa
import pytest

from tests.conftest import E18, MAX_UINT, load_dev

GROUP, EXT = "slippage", ".vy"
USER_IN = 20_000 * E18
CAPITAL = 100_000 * E18


@pytest.fixture(params=["Vuln_Zapper", "Fixed_Zapper"])
def zapper(request, amm, usdc, weth):
    return load_dev(GROUP, request.param + EXT, amm.address, usdc.address, weth.address)


def quote_min_out(amm, usdc):
    return amm.getAmountOut(usdc.address, USER_IN) * 99 // 100


def test_normal_usage(zapper, amm, usdc, weth, alice):
    """Không ai chen ngang: alice nhận đúng báo giá, cao hơn minOut."""
    usdc.mint(alice, USER_IN)
    expected = amm.getAmountOut(usdc.address, USER_IN)
    with boa.env.prank(alice):
        usdc.approve(zapper.address, MAX_UINT)
        assert zapper.zap(USER_IN, expected * 99 // 100) == expected
    assert weth.balanceOf(alice) == expected


def sandwich(zapper, amm, usdc, weth, alice, attacker, expect_victim_revert=False):
    usdc.mint(alice, USER_IN)
    usdc.mint(attacker, CAPITAL)
    min_out = quote_min_out(amm, usdc)
    with boa.env.prank(attacker):
        usdc.approve(amm.address, MAX_UINT)
        weth.approve(amm.address, MAX_UINT)
        got = amm.swap(usdc.address, CAPITAL, 0)                       # front-run
    with boa.env.prank(alice):
        usdc.approve(zapper.address, MAX_UINT)
        if expect_victim_revert:
            with boa.reverts("slippage"):
                zapper.zap(USER_IN, min_out)
        else:
            zapper.zap(USER_IN, min_out)
    with boa.env.prank(attacker):
        amm.swap(weth.address, got, 0)                                 # back-run
    return min_out, usdc.balanceOf(attacker) - CAPITAL


def test_exploit_vuln(amm, usdc, weth, alice, attacker):
    zapper = load_dev(GROUP, "Vuln_Zapper" + EXT, amm.address, usdc.address, weth.address)
    min_out, profit = sandwich(zapper, amm, usdc, weth, alice, attacker)
    assert weth.balanceOf(alice) < min_out * 3 // 4                    # alice mất hơn 25% so với báo giá
    assert profit > 0


def test_exploit_fixed(amm, usdc, weth, alice, attacker):
    zapper = load_dev(GROUP, "Fixed_Zapper" + EXT, amm.address, usdc.address, weth.address)
    _, profit = sandwich(zapper, amm, usdc, weth, alice, attacker, expect_victim_revert=True)
    assert usdc.balanceOf(alice) == USER_IN and profit < 0
