# pragma version ^0.4.0
"""Offline C.R.E.A.M. crAMP + Comptroller callback reentrancy model from block 13124590 snapshot."""

interface IERC20:
    def transfer(to: address, amount: uint256) -> bool: nonpayable
    def transferFrom(sender: address, to: address, amount: uint256) -> bool: nonpayable

amp: public(immutable(address))
collateral: public(HashMap[address, uint256])
borrows: public(HashMap[address, uint256])
collateral_factor_bps: public(constant(uint256)) = 5000  # 50%


@deploy
def __init__(_amp: address):
    amp = _amp


@external
@payable
def supplyCollateral():
    self.collateral[msg.sender] += msg.value


@external
def borrow(amount: uint256, with_callback: bool):
    # Max borrow = 50% of ETH collateral (1 ETH == 1000 AMP units for normalized World)
    max_borrow: uint256 = (self.collateral[msg.sender] * 1000 * collateral_factor_bps) // 10_000
    assert self.borrows[msg.sender] + amount <= max_borrow, "insufficient collateral"
    if with_callback:
        # BUG: callback executes before borrows[msg.sender] is updated -> stale debt check
        raw_call(msg.sender, b"")
    self.borrows[msg.sender] += amount
    assert extcall IERC20(amp).transfer(msg.sender, amount), "transfer failed"


@external
def repay(amount: uint256):
    assert amount <= self.borrows[msg.sender], "overpay"
    assert extcall IERC20(amp).transferFrom(msg.sender, self, amount), "transferFrom failed"
    self.borrows[msg.sender] -= amount
