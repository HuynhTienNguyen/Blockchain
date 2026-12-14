# pragma version 0.4.3
"""Ordinary flash borrower used to exercise a vault's normal loan path."""
from ethereum.ercs import IERC20

token: public(IERC20)
lender: public(address)

@deploy
def __init__(_token: IERC20, _lender: address):
    self.token = _token
    self.lender = _lender

@external
def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool:
    assert msg.sender == self.lender, "only lender"
    assert extcall self.token.transfer(self.lender, _amount + _fee)
    return True
