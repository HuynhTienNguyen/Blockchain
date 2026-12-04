# pragma version 0.4.3
"""
@title Vuln_UnstoppableVault: vault token có cổ phần, cho vay chớp nhoáng phần tài sản đang giữ (heldout, CÓ LỖI)
@notice Phí vay 0,05%, chuyển cho feeRecipient (người triển khai). Trước khi cho vay, vault kiểm tra sổ sách cổ phần khớp với số token đang giữ.
@dev    Port rút gọn từ Damn Vulnerable DeFi "unstoppable" (ERC4626 của solmate thay bằng sổ cổ phần tối giản).
"""
from ethereum.ercs import IERC20

interface IFlashBorrower:
    def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool: nonpayable

FEE_BPS: constant(uint256) = 5
BPS: constant(uint256) = 10000

asset: public(IERC20)
feeRecipient: public(address)
totalSupply: public(uint256)                  # tổng cổ phần
shares: public(HashMap[address, uint256])


@deploy
def __init__(_asset: IERC20):
    self.asset = _asset
    self.feeRecipient = msg.sender


@view
@internal
def _totalAssets() -> uint256:
    return staticcall self.asset.balanceOf(self)


@view
@internal
def _convertToShares(_assets: uint256) -> uint256:
    if self.totalSupply == 0:
        return _assets
    return _assets * self.totalSupply // self._totalAssets()


@view
@external
def totalAssets() -> uint256:
    return self._totalAssets()


@external
def deposit(_assets: uint256) -> uint256:
    s: uint256 = self._convertToShares(_assets)
    self.shares[msg.sender] += s
    self.totalSupply += s
    assert extcall self.asset.transferFrom(msg.sender, self, _assets)
    return s


@external
def redeem(_shares: uint256) -> uint256:
    out: uint256 = _shares * self._totalAssets() // self.totalSupply
    self.shares[msg.sender] -= _shares
    self.totalSupply -= _shares
    assert extcall self.asset.transfer(msg.sender, out)
    return out


@external
@nonreentrant
def flashLoan(_receiver: IFlashBorrower, _amount: uint256, _data: Bytes[1024]) -> bool:
    assert _amount > 0, "zero amount"
    balanceBefore: uint256 = self._totalAssets()
    assert self._convertToShares(self.totalSupply) == balanceBefore, "invalid balance"
    fee: uint256 = _amount * FEE_BPS // BPS
    assert extcall self.asset.transfer(_receiver.address, _amount)
    assert extcall _receiver.onFlashLoan(msg.sender, _amount, fee, _data), "callback failed"
    assert self._totalAssets() >= balanceBefore + fee, "not repaid"
    assert extcall self.asset.transfer(self.feeRecipient, fee)
    return True
