# pragma version 0.4.3
"""
@title Vuln_Exchange: quầy bán WETH lấy USDC giá cố định (BẢN CÓ LỖI)
@notice Nhóm lỗi: không kiểm tra kết quả lời gọi cấp thấp.
        Lỗi: buy thu USDC bằng raw_call(..., revert_on_failure=False) rồi BỎ QUA cờ thành công.
        Khi người mua không có USDC, transferFrom revert nhưng lỗi bị nuốt mất → quầy vẫn giao WETH.
@dev    Tự thiết kế, ý tưởng từ DeFiVulnLabs Returnvalue.sol / UnsafeCall.sol, viết theo cách gọi cấp thấp của Vyper.
"""
from ethereum.ercs import IERC20

weth: public(IERC20)
usdc: public(IERC20)
owner: public(address)

PRICE: constant(uint256) = 2000              # USDC cho 1 WETH (cùng 18 chữ số thập phân)


@deploy
def __init__(_weth: IERC20, _usdc: IERC20):
    self.weth = _weth
    self.usdc = _usdc
    self.owner = msg.sender


@external
def buy(_wethAmount: uint256):
    """Trả _wethAmount * 2000 USDC, nhận _wethAmount WETH."""
    cost: uint256 = _wethAmount * PRICE
    success: bool = False
    response: Bytes[32] = b""
    success, response = raw_call(
        self.usdc.address,
        abi_encode(msg.sender, self, cost, method_id=method_id("transferFrom(address,address,uint256)")),
        max_outsize=32,
        revert_on_failure=False,
    )
    # LỖI CỐ Ý: không kiểm tra success / response
    assert extcall self.weth.transfer(msg.sender, _wethAmount)


@external
def collect():
    """Chỉ owner: rút USDC đã bán được."""
    assert msg.sender == self.owner, "only owner"
    assert extcall self.usdc.transfer(self.owner, staticcall self.usdc.balanceOf(self))
