# pragma version ^0.4.0
"""Vulnerable ShareVault: sends ETH before burning shares, enabling cross-contract read-only reentrancy."""

shares: public(HashMap[address, uint256])
total_shares: public(uint256)


@external
@payable
def deposit():
    assert msg.value > 0, "zero"
    minted: uint256 = msg.value
    if self.total_shares > 0:
        bal_before: uint256 = self.balance - msg.value
        minted = (msg.value * self.total_shares) // bal_before
    self.shares[msg.sender] += minted
    self.total_shares += minted


@external
@view
def balanceOf(user: address) -> uint256:
    return self.shares[user]


@external
@view
def sharePrice() -> uint256:
    if self.total_shares == 0:
        return 10**18
    return (self.balance * 10**18) // self.total_shares


@external
def withdraw(share_amount: uint256):
    assert self.shares[msg.sender] >= share_amount, "insufficient"
    eth_out: uint256 = (share_amount * self.balance) // self.total_shares
    # BUG: external call before state update lets CollateralBank read inflated sharePrice()
    raw_call(msg.sender, b"", value=eth_out)
    self.shares[msg.sender] -= share_amount
    self.total_shares -= share_amount
