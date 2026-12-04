"""
Cặp 4: thao túng nguồn giá. Dùng fixture `amm` có sẵn (100 WETH / 200.000 USDC, giá 2.000).
Bối cảnh: lending có sẵn 500.000 USDC để cho vay; attacker có 200.000 USDC vốn tự có.
Kịch bản (đã kiểm chứng trên bản Vuln):
  1. attacker swap 200.000 USDC → ≈ 49,92 WETH, giá spot bị đẩy lên ≈ 7.988
  2. depositCollateral(toàn bộ WETH vừa mua)
  3. borrow(maxBorrow(attacker))     → ≈ 319.040 USDC
  4. Lãi = USDC cuối − 200.000 ≈ 119.040 USDC (bỏ mặc tài sản thế chấp, không trả nợ)
Bản Fixed: maxBorrow tính theo giá 2.000 → chỉ vay ≈ 79.880 → lỗ ≈ 120.000.
"""
import boa
import pytest

from tests.conftest import E18, load_dev

GROUP = "oracle"

# TODO: fixture `lending` (parametrize Vuln_SpotLending / Fixed_SpotLending) với tham số weth, usdc, amm.


def run_attack(lending, amm, weth, usdc, attacker):
    """Trả về lãi/lỗ của attacker tính bằng USDC (đơn vị nhỏ nhất). Gợi ý: amm.swap(usdc.address, amount, 0)."""
    # TODO
    raise NotImplementedError


def test_normal_usage():
    """alice thế chấp 1 WETH, vay 1.000 USDC (dưới hạn mức 1.600), trả lại 1.000 → debt về 0."""
    # TODO
    raise NotImplementedError


def test_exploit_vuln():
    # TODO: assert lãi > 100_000 * E18
    raise NotImplementedError


def test_exploit_fixed():
    # TODO: assert lãi < 0
    raise NotImplementedError
