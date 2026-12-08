# pragma version ^0.4.0
"""Vulnerable Liquidation LendingPool: allows liquidating healthy positions and over-seizing collateral."""

interface IERC20:
    def transfer(to: address, amount: uint256) -> bool: nonpayable
    def transferFrom(sender: address, to: address, amount: uint256) -> bool: nonpayable

token: public(immutable(address))
collateral: public(HashMap[address, uint256])
debt: public(HashMap[address, uint256])


@deploy
def __init__(_token: address):
    token = _token


@external
@payable
def depositCollateral():
    self.collateral[msg.sender] += msg.value


@external
def borrow(amount: uint256):
    # 1 ETH == 1000 token; 50% LTV => max debt = collateral * 500
    assert self.debt[msg.sender] + amount <= self.collateral[msg.sender] * 500, "low collateral"
    self.debt[msg.sender] += amount
    assert extcall IERC20(token).transfer(msg.sender, amount), "transfer failed"


@external
def liquidate(borrower: address, repay_amount: uint256):
    # BUG: missing health-factor check and collateral seizure cap -> attacker can seize all collateral for 1 wei
    assert repay_amount > 0 and repay_amount <= self.debt[borrower], "bad repay"
    assert extcall IERC20(token).transferFrom(msg.sender, self, repay_amount), "repay failed"
    self.debt[borrower] -= repay_amount
    seize: uint256 = self.collateral[borrower]
    self.collateral[borrower] = 0
    raw_call(msg.sender, b"", value=seize)
