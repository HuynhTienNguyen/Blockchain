# pragma version 0.4.3
"""
@title ReentrancyAttacker: contract tấn công cặp 6 (EthVault + VaultLender)
@notice Khi vault gửi ETH bằng raw_call với dữ liệu rỗng, hàm __default__ của contract này chạy.
        Lúc đó vault CHƯA trừ số dư → gọi lender.borrow để vay bằng số dư cũ.
"""

interface IEthVault:
    def deposit(): payable
    def withdraw(_amount: uint256): nonpayable

interface IVaultLender:
    def borrow(_amount: uint256): nonpayable

vault: IEthVault
lender: IVaultLender
amount: uint256          # số ETH đã gửi (để tính số USDC sẽ vay trong __default__)


@deploy
def __init__(_vault: IEthVault, _lender: IVaultLender):
    # TODO
    pass


@external
@payable
def attack():
    """Gửi msg.value vào vault (extcall ... deposit(value=msg.value)), ghi lại amount, rồi withdraw toàn bộ."""
    # TODO
    pass


@external
@payable
def __default__():
    """
    Chạy khi nhận ETH. Gọi lender.borrow(hạn mức tối đa) dựa trên self.amount.
    Hạn mức = amount * 2000 * 5000 // 10000. (Bản Fixed: vault đã trừ số dư → borrow revert → cả giao dịch revert.)
    """
    # TODO
    pass
