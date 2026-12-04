"""
Cặp 6: gọi lại xuyên contract. VaultLender dùng chung, chỉ đổi vault Vuln/Fixed.
Bối cảnh: VaultLender có 100.000 USDC; attacker có 10 ETH (boa.env.set_balance(attacker, 10 * E18)).
Kịch bản: attacker triển khai ReentrancyAttacker, gọi attack(value=10 * E18).
  Vuln : contract tấn công có lại 10 ETH + 10.000 USDC, số dư trong vault = 0 → khoản nợ không có thế chấp.
  Fixed: borrow trong __default__ revert → cả giao dịch revert.
Gợi ý xem ETH của một địa chỉ: boa.env.get_balance(addr).
"""
import boa
import pytest

from tests.conftest import E18, load_attacker, load_dev

GROUP = "reentrancy"

# TODO: fixture `system` (parametrize Vuln_EthVault / Fixed_EthVault) trả về (vault, lender).
#       Thứ tự: triển khai vault → triển khai VaultLender(usdc, vault) → vault.setLender(lender) → mint 100.000 USDC cho lender.


def test_normal_usage():
    """
    alice gửi 5 ETH → vay 4.000 USDC (hạn mức 5.000) → withdraw phải revert "locked"
    → approve + repay → withdraw 5 ETH thành công. Chạy được trên CẢ HAI bản.
    """
    # TODO
    raise NotImplementedError


def test_exploit_vuln():
    # TODO
    raise NotImplementedError


def test_exploit_fixed():
    # TODO
    raise NotImplementedError
