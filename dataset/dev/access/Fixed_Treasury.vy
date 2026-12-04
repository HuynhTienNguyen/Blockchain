# pragma version 0.4.3
"""
@title Fixed_Treasury: bản ĐÃ SỬA của Vuln_Treasury
@notice Nhóm lỗi: phân quyền (lỗi ngôn ngữ/EVM cổ điển, nhóm đối chứng).
        Sửa: setOwner chỉ owner hiện tại gọi được.
@dev    Port từ DeFiVulnLabs Visibility.sol (ownerGame.changeOwner), thêm token để có hậu quả tài chính.
"""
from ethereum.ercs import IERC20

token: public(IERC20)       # token mà kho bạc đang giữ
owner: public(address)      # người duy nhất được rút tiền

event OwnerChanged:
    old: indexed(address)
    new: indexed(address)

event Withdrawn:
    to: indexed(address)
    amount: uint256


@deploy
def __init__(_token: IERC20):
    self.token = _token
    self.owner = msg.sender


@external
def setOwner(_newOwner: address):
    """Đổi chủ sở hữu (chỉ owner)."""
    assert msg.sender == self.owner, "only owner"  # FIX: kiểm tra quyền trước khi đổi owner
    log OwnerChanged(old=self.owner, new=_newOwner)
    self.owner = _newOwner


@external
def withdrawAll(_to: address):
    """Chỉ owner: chuyển toàn bộ số dư token của kho bạc cho _to."""
    assert msg.sender == self.owner, "only owner"
    amount: uint256 = staticcall self.token.balanceOf(self)
    assert extcall self.token.transfer(_to, amount)
    log Withdrawn(to=_to, amount=amount)
