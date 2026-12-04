# pragma version 0.4.3
"""
@title Fixed_FeeVault: bản ĐÃ SỬA của Vuln_FeeVault
@notice Nhóm lỗi: ghép nối (composability) với token không chuẩn + số học ghi sổ.
        Sửa: ghi có theo số token THỰC nhận (chênh lệch số dư trước/sau khi chuyển).
@dev    Port từ DeFiVulnLabs fee-on-transfer.sol (token STA mạng chính được thay bằng dataset/common/FeeERC20.vy).
"""
from ethereum.ercs import IERC20

token: public(IERC20)
balanceOf: public(HashMap[address, uint256])
totalDeposits: public(uint256)


@deploy
def __init__(_token: IERC20):
    self.token = _token


@external
def deposit(_amount: uint256) -> uint256:
    """Gửi _amount token; trả về số được ghi có."""
    before: uint256 = staticcall self.token.balanceOf(self)
    assert extcall self.token.transferFrom(msg.sender, self, _amount)
    credited: uint256 = staticcall self.token.balanceOf(self) - before  # FIX: ghi có số thực nhận
    self.balanceOf[msg.sender] += credited
    self.totalDeposits += credited
    return credited


@external
def withdraw(_amount: uint256):
    self.balanceOf[msg.sender] -= _amount
    self.totalDeposits -= _amount
    assert extcall self.token.transfer(msg.sender, _amount)
