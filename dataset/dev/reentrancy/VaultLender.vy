# pragma version 0.4.3
"""
@title VaultLender: cho vay USDC, dùng số dư ETH trong vault làm thế chấp
@notice Contract support, KHÔNG có lỗi riêng: nó là "nạn nhân" đọc trạng thái cũ của vault.
        Dùng chung cho cả Vuln_EthVault và Fixed_EthVault (không có bản Fixed riêng).
        Giá cố định 1 ETH = 2.000 USDC, được vay tối đa 50%. Mỗi người chỉ có 1 khoản vay.
"""
from ethereum.ercs import IERC20

interface IVault:
    def balanceOf(_user: address) -> uint256: view
    def setLock(_user: address, _value: bool): nonpayable

usdc: public(IERC20)
vault: public(IVault)
debt: public(HashMap[address, uint256])

ETH_PRICE: constant(uint256) = 2000          # USDC cho 1 ETH (cả hai đều 18 chữ số thập phân)
LTV_BPS: constant(uint256) = 5000
BPS: constant(uint256) = 10000


@deploy
def __init__(_usdc: IERC20, _vault: IVault):
    self.usdc = _usdc
    self.vault = _vault


@external
def borrow(_amount: uint256):
    assert self.debt[msg.sender] == 0, "has debt"
    limit: uint256 = staticcall self.vault.balanceOf(msg.sender) * ETH_PRICE * LTV_BPS // BPS
    assert _amount <= limit, "undercollateralized"
    self.debt[msg.sender] = _amount
    extcall self.vault.setLock(msg.sender, True)
    assert extcall self.usdc.transfer(msg.sender, _amount)


@external
def repay():
    """Trả TOÀN BỘ nợ rồi mở khoá số dư trong vault."""
    amount: uint256 = self.debt[msg.sender]
    self.debt[msg.sender] = 0
    extcall self.vault.setLock(msg.sender, False)
    assert extcall self.usdc.transferFrom(msg.sender, self, amount)
