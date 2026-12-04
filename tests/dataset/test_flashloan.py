"""
Cặp 5: tấn công có vay chớp nhoáng. Dùng fixture `lender` có sẵn (1.000.000 USDC, phí 0,09%).
Bối cảnh: deployer nạp quỹ thưởng 10.000 USDC và tự gửi 10.000 USDC.
Kịch bản: attacker (không có vốn) triển khai FlashRewardAttacker, gọi attack(1_000_000 * E18).
  Vuln : attacker chiếm ≈ 99% quỹ thưởng, trừ phí vay 900 → lãi ≈ 9.000,99 USDC.
  Fixed: claim revert "too early" → cả giao dịch revert.
"""
import boa
import pytest

from tests.conftest import E18, load_attacker, load_dev

GROUP = "flashloan"

# TODO: fixture `pool` (parametrize Vuln_RewardPool / Fixed_RewardPool) + bối cảnh ở trên.
# Gợi ý triển khai contract tấn công dưới quyền attacker để owner = attacker:
#   with boa.env.prank(attacker):
#       bot = load_attacker("FlashRewardAttacker", usdc.address, pool.address, lender.address)


def test_normal_usage():
    """
    alice gửi 10.000, sang block sau (boa.env.time_travel(blocks=1)) thì claim
    → nhận phần thưởng theo tỉ lệ; rồi withdraw đủ tiền gốc. Phải chạy được trên CẢ HAI bản.
    """
    # TODO
    raise NotImplementedError


def test_exploit_vuln():
    # TODO: assert usdc.balanceOf(attacker) > 8_000 * E18
    raise NotImplementedError


def test_exploit_fixed():
    # TODO
    raise NotImplementedError
