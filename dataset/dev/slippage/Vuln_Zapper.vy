# pragma version 0.4.3
"""
@title Vuln_Zapper: đổi USDC lấy WETH qua MiniAMM thay cho người dùng (BẢN CÓ LỖI)
@notice Nhóm lỗi: kinh tế (trượt giá / sandwich) + ghép nối với AMM.
        Lỗi: zap nhận tham số _minOut của người dùng nhưng gọi swap với minOut = 0, nên người dùng không được
        bảo vệ trượt giá → kẻ tấn công đẩy giá trước (front-run), người dùng mua giá cao, kẻ tấn công bán lại (back-run).
@dev    Port từ DeFiVulnLabs Slippage-deadline.sol (router Uniswap mạng chính được thay bằng MiniAMM).
"""
from ethereum.ercs import IERC20

interface IAMM:
    def swap(_tokenIn: address, _amountIn: uint256, _minOut: uint256) -> uint256: nonpayable

amm: public(IAMM)
usdc: public(IERC20)
weth: public(IERC20)


@deploy
def __init__(_amm: IAMM, _usdc: IERC20, _weth: IERC20):
    self.amm = _amm
    self.usdc = _usdc
    self.weth = _weth


@external
def zap(_usdcAmount: uint256, _minOut: uint256) -> uint256:
    """Lấy _usdcAmount USDC của người gọi, đổi sang WETH, gửi WETH cho người gọi. Trả về số WETH nhận được."""
    assert extcall self.usdc.transferFrom(msg.sender, self, _usdcAmount)
    assert extcall self.usdc.approve(self.amm.address, _usdcAmount)
    out: uint256 = extcall self.amm.swap(self.usdc.address, _usdcAmount, 0)   # LỖI CỐ Ý: bỏ qua _minOut
    assert extcall self.weth.transfer(msg.sender, out)
    return out
