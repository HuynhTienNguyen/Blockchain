# pragma version 0.4.3
"""
@title Vuln_FeeVault: kho gửi token ERC20 bất kỳ (BẢN CÓ LỖI)
@notice Nhóm lỗi: ghép nối (composability) với token không chuẩn + số học ghi sổ.
        Lỗi: deposit ghi có đúng _amount mà người dùng truyền vào. Với token thu phí khi chuyển (fee-on-transfer),
        vault thực nhận ít hơn → tổng số dư ghi sổ lớn hơn số token đang giữ; người rút trước lấy cả phần của
        người rút sau, người cuối cùng không rút được.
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
    assert extcall self.token.transferFrom(msg.sender, self, _amount)
    credited: uint256 = _amount                  # LỖI CỐ Ý: giả định nhận đủ _amount
    self.balanceOf[msg.sender] += credited
    self.totalDeposits += credited
    return credited


@external
def withdraw(_amount: uint256):
    self.balanceOf[msg.sender] -= _amount
    self.totalDeposits -= _amount
    assert extcall self.token.transfer(msg.sender, _amount)
