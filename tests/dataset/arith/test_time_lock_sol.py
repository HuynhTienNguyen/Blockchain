"""
Cặp arith/TimeLock (.sol, Solidity 0.7.6): tràn số làm vô hiệu khoá thời gian.
Bối cảnh: attacker gửi 1 ETH, bị khoá 1 tuần.
Kịch bản: attacker gọi increaseLockTime(2^256 − lockTime) → lockTime tràn về 0 → withdraw ngay.
  Vuln : attacker rút được 1 ETH ngay lập tức (phá bất biến "khoá tối thiểu 1 tuần").
  Fixed: increaseLockTime revert "overflow".
"""
import boa
import pytest

from tests.conftest import E18, load_dev

GROUP, EXT = "arith", ".sol"
WEEK = 7 * 86400


@pytest.fixture(params=["Vuln_TimeLock", "Fixed_TimeLock"])
def timelock(request):
    return load_dev(GROUP, request.param + EXT)


def test_normal_usage(timelock, alice):
    """alice gửi 1 ETH; rút sớm revert; gia hạn 1 ngày; sau 8 ngày rút được."""
    boa.env.set_balance(alice, E18)
    with boa.env.prank(alice):
        timelock.deposit(value=E18)
        with boa.reverts("Lock time not expired"):
            timelock.withdraw()
        timelock.increaseLockTime(86400)
        boa.env.time_travel(seconds=WEEK + 86400 + 1)
        timelock.withdraw()
    assert boa.env.get_balance(alice) == E18


def overflow_and_withdraw(timelock, attacker):
    boa.env.set_balance(attacker, E18)
    with boa.env.prank(attacker):
        timelock.deposit(value=E18)
        timelock.increaseLockTime(2**256 - timelock.lockTime(attacker))
        timelock.withdraw()


def test_exploit_vuln(attacker):
    timelock = load_dev(GROUP, "Vuln_TimeLock" + EXT)
    overflow_and_withdraw(timelock, attacker)
    assert boa.env.get_balance(attacker) == E18 and timelock.lockTime(attacker) == 0


def test_exploit_fixed(attacker):
    timelock = load_dev(GROUP, "Fixed_TimeLock" + EXT)
    with boa.reverts("overflow"):
        overflow_and_withdraw(timelock, attacker)
