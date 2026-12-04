# pragma version 0.4.3
"""
@title Fixed_Vault: bản ĐÃ SỬA của Vuln_Vault
@notice Nhóm lỗi: lạm phát cổ phần / người gửi đầu tiên.
        Sửa: ghi sổ tổng tài sản nội bộ (token tặng thẳng không làm đổi giá cổ phần) và chặn shares == 0.
@dev    Port từ DeFiVulnLabs first-deposit.sol.
"""
from ethereum.ercs import IERC20

asset: public(IERC20)                            # token được gửi vào
totalSupply: public(uint256)                     # tổng cổ phần đang lưu hành
balanceOf: public(HashMap[address, uint256])     # cổ phần của từng người
managedAssets: uint256                           # FIX: tổng tài sản ghi sổ nội bộ (không public để giữ nguyên ABI)


@deploy
def __init__(_asset: IERC20):
    self.asset = _asset


@view
@internal
def _totalAssets() -> uint256:
    return self.managedAssets  # FIX: không đọc số dư thực của contract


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
    """Gửi _assets token, nhận cổ phần (tính TRƯỚC khi nhận token)."""
    shares: uint256 = self._convertToShares(_assets)
    assert shares > 0, "zero shares"  # FIX: không cho nhận 0 cổ phần
    self.managedAssets += _assets
    self.totalSupply += shares
    self.balanceOf[msg.sender] += shares
    assert extcall self.asset.transferFrom(msg.sender, self, _assets)
    return shares


@external
def redeem(_shares: uint256) -> uint256:
    """Đốt _shares cổ phần, nhận lại tài sản tương ứng."""
    assets: uint256 = self._convertToAssets(_shares)
    self.managedAssets -= assets
    self.balanceOf[msg.sender] -= _shares
    self.totalSupply -= _shares
    assert extcall self.asset.transfer(msg.sender, assets)
    return assets
