"""
Heldout sideentrance/SideEntrancePool (.sol): khoản vay ETH được "trả" bằng deposit vào chính pool.
Bối cảnh: pool có 1.000 ETH tiền gửi của alice; attacker có 1 ETH.
Kịch bản: attacker vay 1.000 ETH, trong execute() deposit lại → pool thấy số dư không đổi; sau đó withdraw 1.000 ETH.
"""
import boa
import pytest

from tests.conftest import E18, load_heldout, load_heldout_attacker

GROUP, EXT = "sideentrance", ".sol"
POOL_ETH = 1_000 * E18


@pytest.fixture
def pool(alice):
    p = load_heldout(GROUP, "Vuln_SideEntrancePool" + EXT)
    boa.env.set_balance(alice, POOL_ETH)
    with boa.env.prank(alice):
        p.deposit(value=POOL_ETH)
    return p


def test_normal_usage(pool, alice):
    """alice rút đủ tiền gửi; một EOA không thể vay (không có hàm execute) nên flashLoan revert."""
    with boa.reverts():
        pool.flashLoan(E18)
    with boa.env.prank(alice):
        pool.withdraw()
    assert boa.env.get_balance(alice) == POOL_ETH and boa.env.get_balance(pool.address) == 0


def test_exploit_vuln(pool, attacker):
    boa.env.set_balance(attacker, E18)
    with boa.env.prank(attacker):
        atk = load_heldout_attacker("SideEntranceAttacker", pool.address)
        atk.attack(POOL_ETH)
    assert boa.env.get_balance(pool.address) == 0
    assert boa.env.get_balance(attacker) == POOL_ETH + E18
