# pragma version ^0.4.0
"""Support cross-contract lender that prices collateral shares via ShareVault.sharePrice()."""

interface IShareVault:
    def sharePrice() -> uint256: view
    def balanceOf(user: address) -> uint256: view

vault: public(immutable(address))
debt: public(HashMap[address, uint256])


@deploy
def __init__(_vault: address):
    vault = _vault


@external
@payable
def fund():
    pass


@external
def borrow(amount: uint256):
    shares: uint256 = staticcall IShareVault(vault).balanceOf(msg.sender)
    price: uint256 = staticcall IShareVault(vault).sharePrice()
    max_borrow: uint256 = (shares * price) // (2 * 10**18)  # 50% LTV
    assert self.debt[msg.sender] + amount <= max_borrow, "undercollateralized"
    self.debt[msg.sender] += amount
    raw_call(msg.sender, b"", value=amount)


@external
@payable
def repay():
    assert msg.value <= self.debt[msg.sender], "overpay"
    self.debt[msg.sender] -= msg.value
