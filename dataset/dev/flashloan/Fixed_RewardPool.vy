# pragma version 0.4.3
"""
@title Fixed_RewardPool: bản ĐÃ SỬA của Vuln_RewardPool
@notice Nhóm lỗi: tấn công có vay chớp nhoáng (kinh tế + ghép nối giao thức).
        Sửa: ghi block gửi gần nhất; chỉ claim được ở block SAU block gửi. Vay chớp nhoáng chỉ sống
        trong 1 giao dịch (1 block) nên không qua được kiểm tra này.
@dev    Tự thiết kế, lấy ý tưởng phần vay chớp nhoáng của DeFiVulnLabs Price_manipulation.sol.
"""
from ethereum.ercs import IERC20

token: public(IERC20)                        # vừa là token gửi, vừa là token thưởng (USDC)
stake: public(HashMap[address, uint256])     # số token mỗi người đang gửi
totalStaked: public(uint256)
rewardPot: public(uint256)                   # quỹ thưởng còn lại (tách khỏi tiền gửi)
claimed: public(HashMap[address, bool])      # mỗi địa chỉ chỉ claim 1 lần
depositBlock: HashMap[address, uint256]      # FIX: block gửi gần nhất (không public để giữ nguyên ABI)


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
    self.depositBlock[msg.sender] = block.number
    assert extcall self.token.transferFrom(msg.sender, self, _amount)


@external
def withdraw(_amount: uint256):
    self.stake[msg.sender] -= _amount
    self.totalStaked -= _amount
    assert extcall self.token.transfer(msg.sender, _amount)


@external
def claim() -> uint256:
    """Nhận thưởng = rewardPot * stake // totalStaked."""
    assert not self.claimed[msg.sender], "already claimed"
    assert block.number > self.depositBlock[msg.sender], "too early"  # FIX: không claim trong block vừa gửi
    assert self.totalStaked > 0, "nothing staked"
    reward: uint256 = self.rewardPot * self.stake[msg.sender] // self.totalStaked
    self.claimed[msg.sender] = True
    self.rewardPot -= reward
    assert extcall self.token.transfer(msg.sender, reward)
    return reward
