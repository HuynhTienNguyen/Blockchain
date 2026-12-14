# pragma version ^0.4.0
"""Offline Euler EToken/donateToReserves/Liquidation model from block 16817995 snapshot."""

interface IERC20:
    def transfer(to: address, amount: uint256) -> bool: nonpayable
    def transferFrom(sender: address, to: address, amount: uint256) -> bool: nonpayable

dai: public(immutable(address))
e_bal: public(HashMap[address, uint256])
d_bal: public(HashMap[address, uint256])
total_e: public(uint256)
total_underlying: public(uint256)
reserves: public(uint256)


@deploy
def __init__(_dai: address, _initial_deposits: uint256, _owner: address):
    dai = _dai
    self.e_bal[_owner] = _initial_deposits
    self.total_e = _initial_deposits
    self.total_underlying = _initial_deposits


@external
@view
def exchangeRate() -> uint256:
    if self.total_e == 0:
        return 10**18
    return (self.total_underlying * 10**18) // self.total_e


@external
def deposit(amount: uint256):
    assert amount > 0, "zero"
    e_mint: uint256 = (amount * self.total_e) // self.total_underlying
    assert extcall IERC20(dai).transferFrom(msg.sender, self, amount), "transferFrom"
    self.e_bal[msg.sender] += e_mint
    self.total_e += e_mint
    self.total_underlying += amount


@external
def mintBorrow(amount: uint256):
    assert amount > 0, "zero"
    # Leveraged mint: adds e_bal and d_bal; 90% collateral factor -> max d_bal <= 9 * e_val / 10
    e_mint: uint256 = (amount * self.total_e) // self.total_underlying
    new_e: uint256 = self.e_bal[msg.sender] + e_mint
    new_d: uint256 = self.d_bal[msg.sender] + amount
    e_val: uint256 = (new_e * self.total_underlying) // self.total_e
    assert new_d * 10 <= e_val * 9, "insufficient collateral"
    self.e_bal[msg.sender] = new_e
    self.d_bal[msg.sender] = new_d
    self.total_e += e_mint
    self.total_underlying += amount


@external
def donateToReserves(e_amount: uint256):
    assert self.e_bal[msg.sender] >= e_amount and e_amount > 0, "insufficient eDAI"
    # BUG: missing checkLiquidity(msg.sender) allows intentionally making account underwater
    self.e_bal[msg.sender] -= e_amount
    self.total_e -= e_amount
    self.reserves += e_amount


@external
def liquidate(violator: address, repay_amount: uint256):
    assert repay_amount > 0 and repay_amount <= self.d_bal[violator], "bad repay"
    e_val: uint256 = (self.e_bal[violator] * self.total_underlying) // self.total_e
    assert self.d_bal[violator] * 10 > e_val * 9, "account healthy"
    # 20% liquidation bonus -> seize eDAI worth 1.2x repay_amount (capped by violator's e_bal)
    seize_val: uint256 = (repay_amount * 12) // 10
    seize_e: uint256 = (seize_val * self.total_e) // self.total_underlying
    if seize_e > self.e_bal[violator]:
        seize_e = self.e_bal[violator]
    self.d_bal[violator] -= repay_amount
    self.e_bal[violator] -= seize_e
    self.e_bal[msg.sender] += seize_e
    self.d_bal[msg.sender] += repay_amount


@external
def withdraw(e_amount: uint256):
    assert self.e_bal[msg.sender] >= e_amount and e_amount > 0, "insufficient eDAI"
    out: uint256 = (e_amount * self.total_underlying) // self.total_e
    rem_e: uint256 = self.e_bal[msg.sender] - e_amount
    rem_val: uint256 = (rem_e * self.total_underlying) // self.total_e
    assert self.d_bal[msg.sender] * 10 <= rem_val * 9, "underwater"
    self.e_bal[msg.sender] = rem_e
    self.total_e -= e_amount
    self.total_underlying -= out
    assert extcall IERC20(dai).transfer(msg.sender, out), "transfer"
