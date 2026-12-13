# pragma version ^0.4.0
"""Offline Harvest VaultUSDC + Curve yPool valuation model initialized from block 11129473 snapshot."""

interface IERC20:
    def transfer(to: address, amount: uint256) -> bool: nonpayable
    def transferFrom(sender: address, to: address, amount: uint256) -> bool: nonpayable
    def balanceOf(who: address) -> uint256: view

usdc: public(immutable(address))
usdt: public(immutable(address))
pool_usdc: public(uint256)
pool_usdt: public(uint256)
total_shares: public(uint256)
shares: public(HashMap[address, uint256])
vault_invested_usdc: public(uint256)


@deploy
def __init__(_usdc: address, _usdt: address, _pool_usdc: uint256, _pool_usdt: uint256, _invested: uint256):
    usdc = _usdc
    usdt = _usdt
    self.pool_usdc = _pool_usdc
    self.pool_usdt = _pool_usdt
    self.vault_invested_usdc = _invested
    self.total_shares = _invested


@external
@view
def underlyingBalanceWithInvestment() -> uint256:
    # Curve yPool valuation: skewed USDC/USDT ratio shifts effective vault valuation
    bal: uint256 = staticcall IERC20(usdc).balanceOf(self)
    skewed_value: uint256 = (self.vault_invested_usdc * self.pool_usdt) // self.pool_usdc
    return bal + skewed_value


@external
def swap_curve(from_usdt: bool, amount: uint256):
    assert amount > 0, "zero"
    if from_usdt:
        assert extcall IERC20(usdt).transferFrom(msg.sender, self, amount), "usdt in"
        out: uint256 = (amount * self.pool_usdc) // (self.pool_usdt + amount)
        self.pool_usdt += amount
        self.pool_usdc -= out
        assert extcall IERC20(usdc).transfer(msg.sender, out), "usdc out"
    else:
        assert extcall IERC20(usdc).transferFrom(msg.sender, self, amount), "usdc in"
        out: uint256 = (amount * self.pool_usdt) // (self.pool_usdc + amount)
        self.pool_usdc += amount
        self.pool_usdt -= out
        assert extcall IERC20(usdt).transfer(msg.sender, out), "usdt out"


@external
def deposit(amount: uint256):
    assert amount > 0, "zero"
    bal: uint256 = staticcall IERC20(usdc).balanceOf(self)
    total_val: uint256 = bal + (self.vault_invested_usdc * self.pool_usdt) // self.pool_usdc
    minted: uint256 = (amount * self.total_shares) // total_val
    assert extcall IERC20(usdc).transferFrom(msg.sender, self, amount), "transferFrom"
    self.shares[msg.sender] += minted
    self.total_shares += minted


@external
def withdraw(share_amount: uint256):
    assert self.shares[msg.sender] >= share_amount and share_amount > 0, "bad shares"
    bal: uint256 = staticcall IERC20(usdc).balanceOf(self)
    total_val: uint256 = bal + (self.vault_invested_usdc * self.pool_usdt) // self.pool_usdc
    out: uint256 = (share_amount * total_val) // self.total_shares
    self.shares[msg.sender] -= share_amount
    self.total_shares -= share_amount
    assert extcall IERC20(usdc).transfer(msg.sender, out), "transfer"
