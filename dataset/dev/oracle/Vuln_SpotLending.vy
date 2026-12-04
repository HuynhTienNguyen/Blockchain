# pragma version 0.4.3
"""
@title Vuln_SpotLending: cho vay USDC, thế chấp WETH (BẢN CÓ LỖI)
@notice Nhóm lỗi: phụ thuộc / thao túng nguồn giá.
        Lỗi cần cài: định giá tài sản thế chấp bằng GIÁ SPOT của MiniAMM
        (ai có đủ vốn đều đẩy được giá này lên trong một giao dịch).
@dev    Nguồn gốc và kịch bản tấn công: dataset/README.md, nhóm `oracle`.
"""
from ethereum.ercs import IERC20

interface IAMM:
    def getSpotPrice() -> uint256: view      # USDC cho 1 WETH, nhân 10**18

weth: public(IERC20)                         # tài sản thế chấp
usdc: public(IERC20)                         # tài sản cho vay
amm: public(IAMM)                            # nguồn giá (chính là chỗ lỗi)
collateral: public(HashMap[address, uint256])
debt: public(HashMap[address, uint256])

LTV_BPS: constant(uint256) = 8000            # được vay tối đa 80% giá trị thế chấp
BPS: constant(uint256) = 10000
PRECISION: constant(uint256) = 10**18


@deploy
def __init__(_weth: IERC20, _usdc: IERC20, _amm: IAMM):
    # TODO
    pass


@view
@internal
def _price() -> uint256:
    """LỖI CỐ Ý: return staticcall self.amm.getSpotPrice()."""
    # TODO
    return 0


@view
@external
def maxBorrow(_user: address) -> uint256:
    """
    Hạn mức vay = collateral * giá // PRECISION * LTV_BPS // BPS.
    (Chưa trừ nợ hiện tại; borrow sẽ so debt + amount với hạn mức.)
    Gợi ý: viết @internal _maxBorrow để borrow dùng lại.
    """
    # TODO
    return 0


@external
def depositCollateral(_amount: uint256):
    """Ghi tăng collateral rồi transferFrom WETH từ người gọi vào contract."""
    # TODO
    pass


@external
def borrow(_amount: uint256):
    """assert debt + _amount <= hạn mức, "undercollateralized"; tăng debt; transfer USDC cho người gọi."""
    # TODO
    pass


@external
def repay(_amount: uint256):
    """Trả nợ: transferFrom USDC vào, giảm debt."""
    # TODO
    pass
