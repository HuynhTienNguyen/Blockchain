"""
Cặp 2: lạm phát cổ phần / người gửi đầu tiên. Theo mẫu trong test_access.py.
Số liệu kịch bản (đã kiểm chứng): attacker và alice mỗi người có 10.000 USDC.
  Vuln : alice nhận 0 cổ phần, attacker lãi 10.000 USDC.
  Fixed: alice nhận > 0 cổ phần (hoặc deposit revert "zero shares"); attacker KHÔNG có lãi.
"""
import boa
import pytest

from tests.conftest import E18, load_dev

GROUP = "inflation"


# TODO: fixture `vault` (parametrize Vuln_Vault / Fixed_Vault), `vuln`, `fixed`.
#       Nhớ mint 10.000 USDC cho attacker và alice (có thể làm trong fixture riêng `funded`).


def run_attack(vault, usdc, attacker, alice):
    """
    Thực hiện kịch bản, trả về LÃI/LỖ của attacker (số nguyên, có thể âm).
      1. attacker approve, deposit(1)               → 1 cổ phần
      2. attacker usdc.transfer(vault, 10_000 * E18) → "tặng" thẳng, không qua deposit
      3. alice approve, deposit(10_000 * E18)       → bao nhiêu cổ phần?
      4. attacker redeem(toàn bộ cổ phần của mình)
    Gợi ý: ghi số dư attacker trước bước 1, trừ đi sau bước 4.
    Bản Fixed có thể revert ở bước 3: khi đó hãy dùng boa.reverts trong test, không phải trong hàm này.
    """
    # TODO
    raise NotImplementedError


def test_normal_usage():
    """Hai người gửi 1.000 và 3.000 → cổ phần tỉ lệ 1:3; redeem hết → nhận lại đúng số đã gửi."""
    # TODO
    raise NotImplementedError


def test_exploit_vuln():
    # TODO: assert lãi == 10_000 * E18 (hoặc > 0) và cổ phần của alice == 0
    raise NotImplementedError


def test_exploit_fixed():
    # TODO: assert lãi <= 0 (hoặc bước 3 revert)
    raise NotImplementedError
