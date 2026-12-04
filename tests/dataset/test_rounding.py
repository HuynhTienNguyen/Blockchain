"""
Cặp 3: làm tròn sai hướng. Theo mẫu trong test_access.py.
Bối cảnh (đã kiểm chứng): deployer deposit 1.000 USDC, rồi harvest 2.000 USDC
  → 1 cổ phần = 3 đơn vị tài sản (tính theo đơn vị nhỏ nhất).
Kịch bản: attacker KHÔNG có cổ phần nào, gọi withdraw(2) 50 lần.
  Vuln : mỗi lần đốt 2 * S // (3 * S) = 0 cổ phần → attacker lấy được 100 đơn vị (wei) miễn phí.
  Fixed: lần đầu đã phải đốt 1 cổ phần → attacker có 0 cổ phần → revert (trừ tràn dưới).
"""
import boa
import pytest

from tests.conftest import E18, load_dev

GROUP = "rounding"

# TODO: fixture `vault` (parametrize), có sẵn bối cảnh deposit 1.000 + harvest 2.000.


def test_normal_usage():
    """Người gửi tử tế rút một lượng lớn (ví dụ 300 * E18) → số cổ phần bị đốt đúng = 100 * E18 (cả 2 bản)."""
    # TODO
    raise NotImplementedError


def test_exploit_vuln():
    """Khẳng định: usdc của attacker tăng 100 và vault.balanceOf(attacker) vẫn = 0."""
    # TODO
    raise NotImplementedError


def test_exploit_fixed():
    # TODO: with boa.reverts(): vault.withdraw(2) dưới quyền attacker
    raise NotImplementedError
