"""
Cặp 1: phân quyền. Một file test chạy cho CẢ HAI bản Vuln và Fixed nhờ parametrize.

Mẫu chung cho mọi file test_*.py của giai đoạn 1:
  - test_normal_usage   : người dùng tử tế dùng bình thường → CẢ HAI bản đều chạy đúng
  - test_exploit_vuln   : kịch bản tấn công trên bản Vuln → kẻ tấn công CÓ LÃI
  - test_exploit_fixed  : cùng kịch bản trên bản Fixed → revert hoặc KHÔNG có lãi
Chạy: python -m pytest -q tests/dataset/test_access.py
"""
import boa
import pytest

from tests.conftest import E18, load_dev

GROUP = "access"


@pytest.fixture(params=["Vuln_Treasury", "Fixed_Treasury"])
def treasury(request, usdc, deployer):
    """Triển khai một bản (Vuln hoặc Fixed) do deployer làm owner, nạp sẵn 50.000 USDC."""
    t = load_dev(GROUP, request.param, usdc.address)
    usdc.mint(t.address, 50_000 * E18)
    return t


@pytest.fixture
def vuln(usdc):
    """Chỉ bản Vuln (cho test_exploit_vuln)."""
    # TODO: giống fixture treasury nhưng cố định "Vuln_Treasury"
    raise NotImplementedError


@pytest.fixture
def fixed(usdc):
    # TODO: cố định "Fixed_Treasury"
    raise NotImplementedError


def test_normal_usage(treasury, usdc, deployer, alice):
    """Owner (deployer) rút toàn bộ cho alice → alice nhận 50.000 USDC, kho còn 0."""
    # TODO
    raise NotImplementedError


def test_exploit_vuln(vuln, usdc, attacker):
    """
    Kịch bản: attacker tự đặt mình làm owner rồi rút sạch.
    Gợi ý: with boa.env.prank(attacker): ...
    Khẳng định: usdc.balanceOf(attacker) tăng đúng 50.000 * E18.
    """
    # TODO
    raise NotImplementedError


def test_exploit_fixed(fixed, attacker):
    """Cùng kịch bản → setOwner phải revert. Gợi ý: with boa.reverts(): ..."""
    # TODO
    raise NotImplementedError
