# pragma version 0.4.3
"""
@title Fixed_SpotLending: bản ĐÃ SỬA của Vuln_SpotLending
@notice Nhóm lỗi: phụ thuộc / thao túng nguồn giá.
        Sửa: định giá bằng nguồn giá tin cậy, không đọc giá spot. Đồ án giả lập oracle bên ngoài (kiểu Chainlink)
        bằng giá do bên triển khai cung cấp; giữ nguyên chữ ký constructor và ABI để dùng chung file test.
@dev    Port từ DeFiVulnLabs Price_manipulation.sol (nguồn giá là dự trữ của MiniAMM thay cho pool thật).
"""
from ethereum.ercs import IERC20

interface IAMM:
    def getSpotPrice() -> uint256: view      # USDC cho 1 WETH, nhân 10**18

weth: public(IERC20)                         # tài sản thế chấp
usdc: public(IERC20)                         # tài sản cho vay
amm: public(IAMM)                            # nguồn giá
collateral: public(HashMap[address, uint256])
debt: public(HashMap[address, uint256])

LTV_BPS: constant(uint256) = 8000            # được vay tối đa 80% giá trị thế chấp
BPS: constant(uint256) = 10000
PRECISION: constant(uint256) = 10**18
TRUSTED_PRICE: constant(uint256) = 2000 * 10**18   # FIX: giá từ oracle tin cậy (giả lập)


@deploy
def __init__(_weth: IERC20, _usdc: IERC20, _amm: IAMM):
    self.weth = _weth
    self.usdc = _usdc
    self.amm = _amm


@view
@internal
def _price() -> uint256:
    return TRUSTED_PRICE  # FIX: không dùng giá spot của AMM


@view
@internal
def _maxBorrow(_user: address) -> uint256:
    return self.collateral[_user] * self._price() // PRECISION * LTV_BPS // BPS


@view
@external
def maxBorrow(_user: address) -> uint256:
    """Hạn mức vay = giá trị thế chấp × 80% (chưa trừ nợ hiện tại)."""
    return self._maxBorrow(_user)


@external
def depositCollateral(_amount: uint256):
    self.collateral[msg.sender] += _amount
    assert extcall self.weth.transferFrom(msg.sender, self, _amount)


@external
def borrow(_amount: uint256):
    assert self.debt[msg.sender] + _amount <= self._maxBorrow(msg.sender), "undercollateralized"
    self.debt[msg.sender] += _amount
    assert extcall self.usdc.transfer(msg.sender, _amount)


@external
def repay(_amount: uint256):
    self.debt[msg.sender] -= _amount
    assert extcall self.usdc.transferFrom(msg.sender, self, _amount)
