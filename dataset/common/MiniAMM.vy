# pragma version 0.4.3
"""
@title MiniAMM – pool x·y = k kiểu Uniswap V2 (rút gọn)
@notice Pool 2 token, phí 0,3%. `getSpotPrice` trả giá spot = reserve1/reserve0,
        đây CHÍNH LÀ nguồn giá dễ bị thao túng mà các contract "ngây thơ" ở tập dev sẽ dùng.
"""
from ethereum.ercs import IERC20

token0: public(IERC20)
token1: public(IERC20)
reserve0: public(uint256)
reserve1: public(uint256)

# LP share: ghi sổ nội bộ (không phát hành thành ERC-20 cho gọn)
totalSupply: public(uint256)
balanceOf: public(HashMap[address, uint256])

FEE_NUM: constant(uint256) = 997
FEE_DEN: constant(uint256) = 1000
MINIMUM_LIQUIDITY: constant(uint256) = 1000

event Swap:
    sender: indexed(address)
    tokenIn: indexed(address)
    amountIn: uint256
    amountOut: uint256


@deploy
def __init__(_token0: IERC20, _token1: IERC20):
    self.token0 = _token0
    self.token1 = _token1


@external
@nonreentrant
def addLiquidity(_amount0: uint256, _amount1: uint256) -> uint256:
    """
    @notice Nạp 2 token, nhận LP share.
            Lần đầu: share = sqrt(a0*a1) - MINIMUM_LIQUIDITY (khoá vĩnh viễn 1000 share chống inflation).
            Các lần sau: share = min theo tỉ lệ của từng token (nạp lệch tỉ lệ thì phần dư coi như tặng pool).
    """
    shares: uint256 = 0
    if self.totalSupply == 0:
        shares = isqrt(_amount0 * _amount1)
        assert shares > MINIMUM_LIQUIDITY, "init liquidity too small"
        shares -= MINIMUM_LIQUIDITY
        self.totalSupply = MINIMUM_LIQUIDITY
        self.balanceOf[empty(address)] = MINIMUM_LIQUIDITY
    else:
        shares = min(_amount0 * self.totalSupply // self.reserve0,
                     _amount1 * self.totalSupply // self.reserve1)
    assert shares > 0, "zero shares"

    # Effects trước, Interactions sau (CEI)
    self.totalSupply += shares
    self.balanceOf[msg.sender] += shares
    self.reserve0 += _amount0
    self.reserve1 += _amount1

    assert extcall self.token0.transferFrom(msg.sender, self, _amount0)
    assert extcall self.token1.transferFrom(msg.sender, self, _amount1)
    return shares


@external
@nonreentrant
def removeLiquidity(_shares: uint256) -> (uint256, uint256):
    """@notice Đốt share, nhận lại 2 token theo tỉ lệ (làm tròn xuống, có lợi cho pool)."""
    amount0: uint256 = _shares * self.reserve0 // self.totalSupply
    amount1: uint256 = _shares * self.reserve1 // self.totalSupply

    self.balanceOf[msg.sender] -= _shares
    self.totalSupply -= _shares
    self.reserve0 -= amount0
    self.reserve1 -= amount1

    assert extcall self.token0.transfer(msg.sender, amount0)
    assert extcall self.token1.transfer(msg.sender, amount1)
    return (amount0, amount1)


@view
@internal
def _getAmountOut(_amountIn: uint256, _reserveIn: uint256, _reserveOut: uint256) -> uint256:
    amount_in_with_fee: uint256 = _amountIn * FEE_NUM
    return (_reserveOut * amount_in_with_fee) // (_reserveIn * FEE_DEN + amount_in_with_fee)


@view
@external
def getAmountOut(_tokenIn: address, _amountIn: uint256) -> uint256:
    if _tokenIn == self.token0.address:
        return self._getAmountOut(_amountIn, self.reserve0, self.reserve1)
    assert _tokenIn == self.token1.address, "bad token"
    return self._getAmountOut(_amountIn, self.reserve1, self.reserve0)


@external
@nonreentrant
def swap(_tokenIn: address, _amountIn: uint256, _minOut: uint256) -> uint256:
    """
    @notice Đổi `_amountIn` token vào lấy token còn lại.
    @param _minOut chặn slippage / sandwich: revert nếu nhận ít hơn.
    """
    assert _amountIn > 0, "zero in"
    zero_for_one: bool = _tokenIn == self.token0.address
    assert zero_for_one or _tokenIn == self.token1.address, "bad token"

    amount_out: uint256 = 0
    if zero_for_one:
        amount_out = self._getAmountOut(_amountIn, self.reserve0, self.reserve1)
        assert amount_out >= _minOut, "slippage"
        self.reserve0 += _amountIn
        self.reserve1 -= amount_out
        assert extcall self.token0.transferFrom(msg.sender, self, _amountIn)
        assert extcall self.token1.transfer(msg.sender, amount_out)
    else:
        amount_out = self._getAmountOut(_amountIn, self.reserve1, self.reserve0)
        assert amount_out >= _minOut, "slippage"
        self.reserve1 += _amountIn
        self.reserve0 -= amount_out
        assert extcall self.token1.transferFrom(msg.sender, self, _amountIn)
        assert extcall self.token0.transfer(msg.sender, amount_out)

    log Swap(sender=msg.sender, tokenIn=_tokenIn, amountIn=_amountIn, amountOut=amount_out)
    return amount_out


@view
@external
def getSpotPrice() -> uint256:
    """@notice Giá token0 tính theo token1, nhân 1e18. KHÔNG an toàn để làm oracle."""
    return self.reserve1 * 10**18 // self.reserve0
