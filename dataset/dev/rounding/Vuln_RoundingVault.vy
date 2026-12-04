# pragma version 0.4.3
"""
@title Vuln_RoundingVault: kho có lãi, rút theo SỐ TÀI SẢN (BẢN CÓ LỖI)
@notice Nhóm lỗi: ghi sổ / làm tròn sai hướng.
        Lỗi: withdraw(_assets) tính số cổ phần phải đốt bằng phép chia làm tròn XUỐNG
        → khi 1 cổ phần đáng giá hơn 1 đơn vị tài sản, rút một lượng rất nhỏ sẽ đốt 0 cổ phần.
@dev    Phỏng theo DeFiVulnLabs Precision-loss.sol và Divmultiply.sol (làm tròn có lợi cho người dùng thay vì cho kho).
"""
from ethereum.ercs import IERC20

asset: public(IERC20)
owner: public(address)
totalSupply: public(uint256)
totalAssets: public(uint256)                     # ghi sổ nội bộ (không dùng balanceOf)
balanceOf: public(HashMap[address, uint256])


@deploy
def __init__(_asset: IERC20):
    self.asset = _asset
    self.owner = msg.sender


@external
def deposit(_assets: uint256) -> uint256:
    """Lần đầu 1:1, sau đó _assets * totalSupply // totalAssets (làm tròn xuống, có lợi cho kho)."""
    shares: uint256 = _assets
    if self.totalSupply > 0:
        shares = _assets * self.totalSupply // self.totalAssets
    assert shares > 0, "zero shares"
    self.totalSupply += shares
    self.totalAssets += _assets
    self.balanceOf[msg.sender] += shares
    assert extcall self.asset.transferFrom(msg.sender, self, _assets)
    return shares


@external
def harvest(_amount: uint256):
    """Chỉ owner: nạp lợi nhuận vào kho, không phát thêm cổ phần → giá mỗi cổ phần TĂNG."""
    assert msg.sender == self.owner, "only owner"
    self.totalAssets += _amount
    assert extcall self.asset.transferFrom(msg.sender, self, _amount)


@external
def withdraw(_assets: uint256) -> uint256:
    """Rút đúng _assets token, trả về số cổ phần đã đốt."""
    shares: uint256 = _assets * self.totalSupply // self.totalAssets   # LỖI CỐ Ý: làm tròn XUỐNG
    self.balanceOf[msg.sender] -= shares
    self.totalSupply -= shares
    self.totalAssets -= _assets
    assert extcall self.asset.transfer(msg.sender, _assets)
    return shares
