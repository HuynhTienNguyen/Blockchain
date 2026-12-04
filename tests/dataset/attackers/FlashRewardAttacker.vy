# pragma version 0.4.3
"""
@title FlashRewardAttacker: contract tấn công cặp 5 (RewardPool)
@notice Cần contract vì FlashLender gọi ngược lại hàm onFlashLoan của người vay;
        một tài khoản thường (EOA) không có code nên không nhận được lời gọi này.
@dev    Interface IFlashBorrower nằm trong dataset/common/FlashLender.vy: chữ ký onFlashLoan phải khớp từng kiểu.
"""
from ethereum.ercs import IERC20

interface IRewardPool:
    def deposit(_amount: uint256): nonpayable
    def withdraw(_amount: uint256): nonpayable
    def claim() -> uint256: nonpayable

interface IFlashLender:
    def flashLoan(_receiver: address, _amount: uint256, _data: Bytes[1024]): nonpayable

token: IERC20
pool: IRewardPool
lender: IFlashLender
owner: address


@deploy
def __init__(_token: IERC20, _pool: IRewardPool, _lender: IFlashLender):
    """Lưu 3 địa chỉ; owner = msg.sender (người nhận lợi nhuận)."""
    # TODO
    pass


@external
def attack(_amount: uint256):
    """Gọi lender.flashLoan(self, _amount, b""); xong thì chuyển toàn bộ token còn lại cho owner."""
    # TODO
    pass


@external
def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool:
    """
    Lender gọi hàm này sau khi đã chuyển _amount token cho contract.
    Các bước: approve pool → deposit → claim → withdraw → trả lender (_amount + _fee) → return True.
    (Câu hỏi tự kiểm tra: nên kiểm tra msg.sender == lender ở đây không? Vì sao?)
    """
    # TODO
    return True
