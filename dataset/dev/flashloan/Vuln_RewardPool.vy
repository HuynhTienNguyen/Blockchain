# pragma version 0.4.3
"""
@title Vuln_RewardPool: gửi token để nhận phần thưởng (BẢN CÓ LỖI)
@notice Nhóm lỗi: tấn công có vay chớp nhoáng (kinh tế + ghép nối giao thức).
        Lỗi: phần thưởng chia theo số dư gửi TẠI THỜI ĐIỂM claim, không quan tâm đã gửi bao lâu
        → vay chớp nhoáng thật nhiều, gửi, claim, rút, trả nợ, tất cả trong 1 giao dịch.
@dev    Tự thiết kế, lấy ý tưởng phần vay chớp nhoáng của DeFiVulnLabs Price_manipulation.sol.
"""
from ethereum.ercs import IERC20

token: public(IERC20)                        # vừa là token gửi, vừa là token thưởng (USDC)
stake: public(HashMap[address, uint256])     # số token mỗi người đang gửi
totalStaked: public(uint256)
rewardPot: public(uint256)                   # quỹ thưởng còn lại (tách khỏi tiền gửi)
claimed: public(HashMap[address, bool])      # mỗi địa chỉ chỉ claim 1 lần


@deploy
def __init__(_token: IERC20):
    self.token = _token


@external
def fundRewards(_amount: uint256):
    self.rewardPot += _amount
    assert extcall self.token.transferFrom(msg.sender, self, _amount)


@external
def deposit(_amount: uint256):
    self.stake[msg.sender] += _amount
    self.totalStaked += _amount
    assert extcall self.token.transferFrom(msg.sender, self, _amount)


@external
def withdraw(_amount: uint256):
    self.stake[msg.sender] -= _amount
    self.totalStaked -= _amount
    assert extcall self.token.transfer(msg.sender, _amount)


@external
def claim() -> uint256:
    """Nhận thưởng = rewardPot * stake // totalStaked. LỖI CỐ Ý: dùng stake ngay lúc này."""
    assert not self.claimed[msg.sender], "already claimed"
    assert self.totalStaked > 0, "nothing staked"
    reward: uint256 = self.rewardPot * self.stake[msg.sender] // self.totalStaked
    self.claimed[msg.sender] = True
    self.rewardPot -= reward
    assert extcall self.token.transfer(msg.sender, reward)
    return reward
