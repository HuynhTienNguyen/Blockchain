# pragma version 0.4.3
"""
@title FlashLender – cho vay chớp nhoáng 1 loại token
@notice Chuyển token cho người vay, gọi callback `onFlashLoan`, rồi kiểm tra
        số dư cuối >= số dư đầu + phí. Không trả đủ thì revert toàn bộ giao dịch.
        Mô hình "push": người vay tự chuyển trả token trong callback.
"""
from ethereum.ercs import IERC20

interface IFlashBorrower:
    def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool: nonpayable

token: public(IERC20)
FEE_BPS: constant(uint256) = 9          # 0,09% giống Aave V2
BPS: constant(uint256) = 10000

event FlashLoan:
    receiver: indexed(address)
    amount: uint256
    fee: uint256


@deploy
def __init__(_token: IERC20):
    self.token = _token


@view
@external
def flashFee(_amount: uint256) -> uint256:
    return self._fee(_amount)


@view
@internal
def _fee(_amount: uint256) -> uint256:
    # Nhân trước, chia sau; làm tròn LÊN để có lợi cho lender
    return (_amount * FEE_BPS + BPS - 1) // BPS


@external
@nonreentrant
def flashLoan(_receiver: IFlashBorrower, _amount: uint256, _data: Bytes[1024]) -> bool:
    fee: uint256 = self._fee(_amount)
    balance_before: uint256 = staticcall self.token.balanceOf(self)
    assert balance_before >= _amount, "not enough liquidity"

    assert extcall self.token.transfer(_receiver.address, _amount)
    assert extcall _receiver.onFlashLoan(msg.sender, _amount, fee, _data), "callback failed"

    # Kiểm tra cuối: tính nguyên tử bảo đảm hoặc trả đủ, hoặc không có gì xảy ra
    assert staticcall self.token.balanceOf(self) >= balance_before + fee, "flash loan not repaid"
    log FlashLoan(receiver=_receiver.address, amount=_amount, fee=fee)
    return True
