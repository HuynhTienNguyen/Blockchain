# pragma version 0.4.3
"""
@title MockBorrower – người vay flash loan dùng trong test
@notice `repay_extra` = số token trả thêm ngoài `amount` (đặt bằng fee để trả đúng, nhỏ hơn fee để thử revert).
"""
from ethereum.ercs import IERC20

token: public(IERC20)
lender: public(address)
repay_extra: public(uint256)
last_amount: public(uint256)


@deploy
def __init__(_token: IERC20, _lender: address):
    self.token = _token
    self.lender = _lender


@external
def set_repay_extra(_extra: uint256):
    self.repay_extra = _extra


@external
def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool:
    assert msg.sender == self.lender, "only lender"
    self.last_amount = _amount
    assert extcall self.token.transfer(self.lender, _amount + self.repay_extra)
    return True
