# pragma version 0.4.3
"""
@title VaultLender: cho vay USDC, dùng số dư ETH trong vault làm thế chấp
@notice Contract này KHÔNG có lỗi riêng: nó là "nạn nhân" đọc trạng thái cũ của vault.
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
    # TODO
    pass


@external
def borrow(_amount: uint256):
    """
    assert chưa có nợ; hạn mức = staticcall vault.balanceOf(msg.sender) * ETH_PRICE * LTV_BPS // BPS;
    assert _amount <= hạn mức, "undercollateralized"; ghi debt; extcall vault.setLock(msg.sender, True);
    transfer USDC cho người vay.
    """
    # TODO
    pass


@external
def repay():
    """Trả TOÀN BỘ nợ: xoá debt, mở khoá (setLock False), transferFrom USDC về lender."""
    # TODO
    pass
