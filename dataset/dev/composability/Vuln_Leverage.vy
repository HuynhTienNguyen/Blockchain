# pragma version 0.4.3
"""
@title Vuln_Leverage: chiến lược tự động dùng vay chớp nhoáng của FlashLender, chia lợi nhuận qua callback (BẢN CÓ LỖI)
@notice Nhóm lỗi: ghép nối giao thức (callback) + liên contract + thiếu kiểm tra quyền.
        Luồng đúng: owner gọi run → FlashLender cho vay → gọi lại onFlashLoan → chiến lược chi trả `payout`
        cho `recipient` (mã hoá trong _data) → trả nợ lender.
        Lỗi: onFlashLoan không kiểm tra người gọi là lender và khoản vay do chính contract này khởi tạo. Ai cũng gọi
        lender.flashLoan(receiver = contract này, data = (mình, toàn bộ quỹ)) → contract chi quỹ cho kẻ tấn công.
@dev    Port từ DeFiVulnLabs Flashloan-flaw.sol (thiếu kiểm tra initiator), dùng dataset/common/FlashLender.vy.
"""
from ethereum.ercs import IERC20

interface IFlashLender:
    def flashLoan(_receiver: address, _amount: uint256, _data: Bytes[1024]) -> bool: nonpayable

token: public(IERC20)
lender: public(IFlashLender)
owner: public(address)


@deploy
def __init__(_token: IERC20, _lender: IFlashLender):
    self.token = _token
    self.lender = _lender
    self.owner = msg.sender


@external
def run(_loanAmount: uint256, _recipient: address, _payout: uint256):
    """Chỉ owner: chạy một vòng chiến lược với khoản vay _loanAmount, chi _payout cho _recipient."""
    assert msg.sender == self.owner, "only owner"
    extcall self.lender.flashLoan(self, _loanAmount, abi_encode(_recipient, _payout))


@external
def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool:
    # LỖI CỐ Ý: không kiểm tra msg.sender == lender và _initiator == self
    recipient: address = empty(address)
    payout: uint256 = 0
    recipient, payout = abi_decode(_data, (address, uint256))
    if payout > 0:
        assert extcall self.token.transfer(recipient, payout)
    assert extcall self.token.transfer(self.lender.address, _amount + _fee)
    return True
