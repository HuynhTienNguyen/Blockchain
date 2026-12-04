# pragma version 0.4.3
"""
@title SelfiePool: pool cho vay chớp nhoáng token quản trị DVT, miễn phí (support của heldout selfie)
@notice Có hàm emergencyExit chỉ hợp đồng quản trị gọi được, chuyển toàn bộ token cho người nhận.
        Bản thân pool không có lỗi; nó là tài sản bị lấy khi quản trị bị chiếm quyền.
@dev    Port rút gọn từ Damn Vulnerable DeFi "selfie" (ERC-3156 được thay bằng mô hình "push" của FlashLender chung).
"""
from ethereum.ercs import IERC20

interface IFlashBorrower:
    def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool: nonpayable

token: public(IERC20)
governance: public(address)


@deploy
def __init__(_token: IERC20, _governance: address):
    self.token = _token
    self.governance = _governance


@external
@nonreentrant
def flashLoan(_receiver: IFlashBorrower, _amount: uint256, _data: Bytes[1024]) -> bool:
    before: uint256 = staticcall self.token.balanceOf(self)
    assert extcall self.token.transfer(_receiver.address, _amount)
    assert extcall _receiver.onFlashLoan(msg.sender, _amount, 0, _data), "callback failed"
    assert staticcall self.token.balanceOf(self) >= before, "not repaid"
    return True


@external
def emergencyExit(_receiver: address):
    assert msg.sender == self.governance, "only governance"
    assert extcall self.token.transfer(_receiver, staticcall self.token.balanceOf(self))
