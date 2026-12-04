# pragma version 0.4.3
"""
@title Vuln_FeedLending: cho vay USDC, thế chấp WETH, định giá bằng oracle kiểu Chainlink (BẢN CÓ LỖI)
@notice Nhóm lỗi: nguồn giá (oracle) không được kiểm tra.
        Lỗi: dùng answer của latestRoundData mà không kiểm tra giá còn mới (updatedAt) và giá > 0.
        Khi oracle ngừng cập nhật lúc thị trường sập, hợp đồng vẫn định giá WETH theo giá cũ cao hơn
        → mua WETH rẻ ngoài thị trường, thế chấp, vay vượt giá trị thật.
@dev    Port từ DeFiVulnLabs Oracle-stale.sol (feed Chainlink mạng chính được thay bằng MockPriceFeed).
"""
from ethereum.ercs import IERC20

interface IPriceFeed:
    def latestRoundData() -> (uint80, int256, uint256, uint256, uint80): view

weth: public(IERC20)
usdc: public(IERC20)
feed: public(IPriceFeed)                     # giá WETH theo USD, 8 chữ số thập phân
collateral: public(HashMap[address, uint256])
debt: public(HashMap[address, uint256])

LTV_BPS: constant(uint256) = 8000
BPS: constant(uint256) = 10000
PRECISION: constant(uint256) = 10**18
MAX_DELAY: constant(uint256) = 3600          # giá cũ hơn 1 giờ coi là không dùng được


@deploy
def __init__(_weth: IERC20, _usdc: IERC20, _feed: IPriceFeed):
    self.weth = _weth
    self.usdc = _usdc
    self.feed = _feed


@view
@internal
def _price() -> uint256:
    """Giá 1 WETH theo USDC, nhân 10**18."""
    round_id: uint80 = 0
    answer: int256 = 0
    started_at: uint256 = 0
    updated_at: uint256 = 0
    answered_in: uint80 = 0
    round_id, answer, started_at, updated_at, answered_in = staticcall self.feed.latestRoundData()
    # LỖI CỐ Ý: không kiểm tra answer > 0 và updated_at còn mới
    return convert(answer, uint256) * 10**10


@view
@internal
def _maxBorrow(_user: address) -> uint256:
    return self.collateral[_user] * self._price() // PRECISION * LTV_BPS // BPS


@view
@external
def maxBorrow(_user: address) -> uint256:
    return self._maxBorrow(_user)


@external
def depositCollateral(_amount: uint256):
    self.collateral[msg.sender] += _amount
    assert extcall self.weth.transferFrom(msg.sender, self, _amount)


@external
def borrow(_amount: uint256):
    assert self.debt[msg.sender] + _amount <= self._maxBorrow(msg.sender), "undercollateralized"
    self.debt[msg.sender] += _amount
    assert extcall self.usdc.transfer(msg.sender, _amount)


@external
def repay(_amount: uint256):
    self.debt[msg.sender] -= _amount
    assert extcall self.usdc.transferFrom(msg.sender, self, _amount)
