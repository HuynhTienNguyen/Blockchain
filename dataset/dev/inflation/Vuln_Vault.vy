# pragma version 0.4.3
"""
@title Vuln_Vault: kho gửi token, ghi sổ bằng cổ phần (BẢN CÓ LỖI)
@notice Nhóm lỗi: lạm phát cổ phần / người gửi đầu tiên.
        Lỗi: tổng tài sản = số dư token THỰC của contract (ai cũng "tặng" thẳng token vào được),
        cổ phần làm tròn xuống và KHÔNG chặn trường hợp nhận 0 cổ phần.
        Kẻ gửi đầu tiên gửi 1 wei, tặng một lượng lớn → người gửi sau nhận 0 cổ phần, mất trắng.
@dev    Port từ DeFiVulnLabs first-deposit.sol.
"""
from ethereum.ercs import IERC20

asset: public(IERC20)                            # token được gửi vào
totalSupply: public(uint256)                     # tổng cổ phần đang lưu hành
balanceOf: public(HashMap[address, uint256])     # cổ phần của từng người


@deploy
def __init__(_asset: IERC20):
    self.asset = _asset


@view
@internal
def _totalAssets() -> uint256:
    # LỖI CỐ Ý: dùng số dư thực, token chuyển thẳng vào (không qua deposit) cũng làm tăng giá cổ phần
    return staticcall self.asset.balanceOf(self)


@view
@internal
def _convertToShares(_assets: uint256) -> uint256:
    if self.totalSupply == 0:
        return _assets
    return _assets * self.totalSupply // self._totalAssets()


@view
@internal
def _convertToAssets(_shares: uint256) -> uint256:
    if self.totalSupply == 0:
        return _shares
    return _shares * self._totalAssets() // self.totalSupply


@view
@external
def totalAssets() -> uint256:
    return self._totalAssets()


@view
@external
def convertToShares(_assets: uint256) -> uint256:
    return self._convertToShares(_assets)


@view
@external
def convertToAssets(_shares: uint256) -> uint256:
    return self._convertToAssets(_shares)


@external
def deposit(_assets: uint256) -> uint256:
    """Gửi _assets token, nhận cổ phần (tính TRƯỚC khi nhận token). LỖI CỐ Ý: không chặn shares == 0."""
    shares: uint256 = self._convertToShares(_assets)
    self.totalSupply += shares
    self.balanceOf[msg.sender] += shares
    assert extcall self.asset.transferFrom(msg.sender, self, _assets)
    return shares


@external
def redeem(_shares: uint256) -> uint256:
    """Đốt _shares cổ phần, nhận lại tài sản tương ứng."""
    assets: uint256 = self._convertToAssets(_shares)
    self.balanceOf[msg.sender] -= _shares
    self.totalSupply -= _shares
    assert extcall self.asset.transfer(msg.sender, assets)
    return assets
