# pragma version 0.4.3
"""
@title Vuln_RewardPool: gửi token để nhận phần thưởng (BẢN CÓ LỖI)
@notice Nhóm lỗi: tấn công có vay chớp nhoáng.
        Lỗi cần cài: phần thưởng chia theo số dư gửi TẠI THỜI ĐIỂM claim
        → vay chớp nhoáng thật nhiều, gửi, claim, rút, trả nợ, tất cả trong 1 giao dịch.
@dev    Nguồn gốc và kịch bản tấn công: dataset/README.md, nhóm `flashloan`.
"""
from ethereum.ercs import IERC20

token: public(IERC20)                        # vừa là token gửi, vừa là token thưởng (USDC)
stake: public(HashMap[address, uint256])     # số token mỗi người đang gửi
totalStaked: public(uint256)
rewardPot: public(uint256)                   # quỹ thưởng còn lại (tách khỏi tiền gửi)
claimed: public(HashMap[address, bool])      # mỗi địa chỉ chỉ claim 1 lần


@deploy
def __init__(_token: IERC20):
    # TODO
    pass


@external
def fundRewards(_amount: uint256):
    """Ai cũng nạp được quỹ thưởng: rewardPot += _amount; transferFrom."""
    # TODO
    pass


@external
def deposit(_amount: uint256):
    """Tăng stake và totalStaked; transferFrom."""
    # TODO
    pass


@external
def withdraw(_amount: uint256):
    """Giảm stake và totalStaked; transfer trả lại."""
    # TODO
    pass


@external
def claim() -> uint256:
    """
    Nhận thưởng = rewardPot * stake[msg.sender] // totalStaked. Trả về số thưởng.
    assert chưa claim; đánh dấu claimed; trừ rewardPot; transfer.
    LỖI CỐ Ý: dùng stake ngay lúc này, không quan tâm đã gửi từ bao giờ.
    """
    # TODO
    return 0
