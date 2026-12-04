"""Test các contract dùng chung: ERC20, MiniAMM, FlashLender."""
import boa
import pytest

from tests.conftest import E18, load_mock


def amount_out(dx, x, y):
    """Công thức Uniswap V2 tính tay (phí 0,3%) để đối chiếu với contract."""
    return y * dx * 997 // (x * 1000 + dx * 997)


# ---------- ERC20 ----------
def test_erc20_transfer_from_needs_allowance(weth, alice, attacker):
    weth.mint(alice, 10 * E18)
    with boa.env.prank(attacker), boa.reverts():
        weth.transferFrom(alice, attacker, 1)
    with boa.env.prank(alice):
        weth.approve(attacker, 5 * E18)
    with boa.env.prank(attacker):
        weth.transferFrom(alice, attacker, 5 * E18)
    assert weth.balanceOf(attacker) == 5 * E18
    assert weth.allowance(alice, attacker) == 0


def test_erc20_only_owner_mints(weth, attacker):
    with boa.env.prank(attacker), boa.reverts("only owner"):
        weth.mint(attacker, 1)


# ---------- MiniAMM ----------
def test_amm_initial_state(amm):
    assert amm.reserve0() == 100 * E18
    assert amm.reserve1() == 200_000 * E18
    assert amm.getSpotPrice() == 2_000 * E18


def test_amm_swap_matches_formula(amm, weth, usdc, alice):
    usdc.mint(alice, 10_000 * E18)
    expected = amount_out(10_000 * E18, 200_000 * E18, 100 * E18)
    with boa.env.prank(alice):
        usdc.approve(amm.address, 2**256 - 1)
        got = amm.swap(usdc.address, 10_000 * E18, 0)
    assert got == expected == weth.balanceOf(alice)
    # Bất biến: k không giảm (phí làm k tăng)
    assert amm.reserve0() * amm.reserve1() >= 100 * E18 * 200_000 * E18


def test_amm_slippage_protection(amm, usdc, alice):
    usdc.mint(alice, 10_000 * E18)
    quote = amm.getAmountOut(usdc.address, 10_000 * E18)
    with boa.env.prank(alice):
        usdc.approve(amm.address, 2**256 - 1)
        with boa.reverts("slippage"):
            amm.swap(usdc.address, 10_000 * E18, quote + 1)


def test_amm_large_swap_moves_spot_price(amm, usdc, attacker):
    """Nền của tấn công oracle: swap 200.000 USDC đẩy giá spot từ 2.000 lên ~8.000."""
    usdc.mint(attacker, 200_000 * E18)
    with boa.env.prank(attacker):
        usdc.approve(amm.address, 2**256 - 1)
        amm.swap(usdc.address, 200_000 * E18, 0)
    assert amm.getSpotPrice() > 7_900 * E18


def test_amm_remove_liquidity_roundtrip(amm, weth, usdc, deployer):
    shares = amm.balanceOf(deployer)
    a0, a1 = amm.removeLiquidity(shares)
    # Nhận lại gần đủ (trừ 1000 share khoá vĩnh viễn)
    assert a0 > 99 * E18 and a1 > 199_000 * E18
    assert weth.balanceOf(deployer) == a0


# ---------- FlashLender ----------
def test_flash_loan_repaid(lender, usdc):
    borrower = load_mock("MockBorrower", usdc.address, lender.address)
    amount = 500_000 * E18
    fee = lender.flashFee(amount)
    usdc.mint(borrower.address, fee)          # người vay tự có tiền phí
    borrower.set_repay_extra(fee)
    lender.flashLoan(borrower.address, amount, b"")
    assert borrower.last_amount() == amount
    assert usdc.balanceOf(lender.address) == 1_000_000 * E18 + fee


def test_flash_loan_not_repaid_reverts(lender, usdc):
    borrower = load_mock("MockBorrower", usdc.address, lender.address)
    borrower.set_repay_extra(0)               # trả thiếu phí
    with boa.reverts("flash loan not repaid"):
        lender.flashLoan(borrower.address, 500_000 * E18, b"")
    # Tính nguyên tử: không có gì thay đổi
    assert usdc.balanceOf(lender.address) == 1_000_000 * E18


def test_flash_fee_rounds_up(lender):
    assert lender.flashFee(1) == 1            # 1 * 9 / 10000 làm tròn lên = 1
    assert lender.flashFee(10_000) == 9


# ---------- FeeERC20 ----------
def test_fee_token_burns_one_percent(alice, attacker):
    from tests.conftest import DATASET
    from core.deploy import deploy
    fee_token = deploy(DATASET.common_path("FeeERC20"), "Fee Token", "FEE")
    fee_token.mint(alice, 1_000 * E18)
    with boa.env.prank(alice):
        fee_token.transfer(attacker, 100 * E18)
    assert fee_token.balanceOf(attacker) == 99 * E18
    assert fee_token.balanceOf(alice) == 900 * E18
    assert fee_token.totalSupply() == 999 * E18


# ---------- MockPriceFeed ----------
def test_price_feed_round_data(attacker):
    from tests.conftest import DATASET
    from core.deploy import deploy
    feed = deploy(DATASET.common_path("MockPriceFeed"), 2_000 * 10**8)
    rid, answer, _, updated, _ = feed.latestRoundData()
    assert (rid, answer, updated) == (1, 2_000 * 10**8, boa.env.evm.patch.timestamp)
    boa.env.time_travel(seconds=3600)
    feed.setPrice(1_500 * 10**8)
    _, answer, _, updated, _ = feed.latestRoundData()
    assert answer == 1_500 * 10**8 and updated == boa.env.evm.patch.timestamp
    feed.setRoundData(1_800 * 10**8, 12345)
    assert feed.latestRoundData()[3] == 12345
    with boa.env.prank(attacker), boa.reverts("only owner"):
        feed.setPrice(1)
