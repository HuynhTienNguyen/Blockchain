"""
Heldout selfie/SimpleGovernance (.vy): quyền biểu quyết = số dư token hiện tại, mượn được bằng vay chớp nhoáng.
Bối cảnh: tổng cung 2.000.000 DVT, SelfiePool giữ 1.500.000 DVT, deployer 500.000.
Kịch bản: attacker vay 1.500.000 DVT, xếp hàng emergencyExit(attacker), trả lại; 2 ngày sau thực thi → lấy hết pool.
"""
import boa
import pytest
from eth_abi import encode
from eth_utils import function_signature_to_4byte_selector as selector

from core.env import DeFiEnv
from tests.conftest import E18, load_heldout, load_heldout_attacker

GROUP, EXT = "selfie", ".vy"
POOL = 1_500_000 * E18
DAY = 86400


@pytest.fixture
def setup(deployer):
    dvt = DeFiEnv.deploy_token("Damn Valuable Token", "DVT")
    gov = load_heldout(GROUP, "Vuln_SimpleGovernance" + EXT, dvt.address)
    pool = load_heldout(GROUP, "SelfiePool.vy", dvt.address, gov.address)
    dvt.mint(pool.address, POOL)
    dvt.mint(deployer, 500_000 * E18)
    return gov, pool, dvt


def exit_data(receiver):
    return selector("emergencyExit(address)") + encode(["address"], [receiver])


def test_normal_usage(setup, deployer, alice):
    """Thiểu số không xếp hàng được; chủ sở hữu đa số thật xếp hàng, chờ 2 ngày rồi thực thi; người ngoài không gọi thẳng pool."""
    gov, pool, dvt = setup
    with boa.reverts("not enough votes"):
        gov.queueAction(pool.address, exit_data(deployer))
    with boa.env.prank(alice), boa.reverts("only governance"):
        pool.emergencyExit(alice)
    dvt.mint(alice, 3_000_000 * E18)                         # alice nắm 3/5 tổng cung
    with boa.env.prank(alice):
        aid = gov.queueAction(pool.address, exit_data(alice))
    with boa.reverts("too early"):
        gov.executeAction(aid)
    boa.env.time_travel(seconds=2 * DAY)
    gov.executeAction(aid)
    assert dvt.balanceOf(alice) == 3_000_000 * E18 + POOL


def test_exploit_vuln(setup, attacker):
    gov, pool, dvt = setup
    with boa.env.prank(attacker):
        atk = load_heldout_attacker("SelfieAttacker", pool.address, gov.address, dvt.address)
        atk.attack()
    assert dvt.balanceOf(pool.address) == POOL                # đã trả khoản vay
    boa.env.time_travel(seconds=2 * DAY)
    with boa.env.prank(attacker):
        gov.executeAction(atk.actionId())
    assert dvt.balanceOf(attacker) == POOL and dvt.balanceOf(pool.address) == 0
