# pragma version 0.4.3
"""
@title Vuln_PuppetPool: cho vay token DVT, thế chấp ETH gấp đôi giá trị (heldout, CÓ LỖI)
@notice Giá DVT lấy trực tiếp từ tỷ lệ số dư WETH/DVT của MiniAMM (giá spot của một pool mỏng thanh khoản).
@dev    Port rút gọn từ Damn Vulnerable DeFi "puppet": Uniswap V1 được thay bằng MiniAMM, ETH trong pool thay bằng WETH.
"""
from ethereum.ercs import IERC20

DEPOSIT_FACTOR: constant(uint256) = 2
ONE: constant(uint256) = 10**18

token: public(IERC20)                         # DVT cho vay
weth: public(IERC20)
pair: public(address)                         # MiniAMM DVT/WETH dùng làm nguồn giá
deposits: public(HashMap[address, uint256])   # ETH thế chấp của từng người

event Borrowed:
    account: indexed(address)
    recipient: indexed(address)
    depositRequired: uint256
    borrowAmount: uint256


@deploy
def __init__(_token: IERC20, _weth: IERC20, _pair: address):
    self.token = _token
    self.weth = _weth
    self.pair = _pair


@view
@internal
def _oraclePrice() -> uint256:
    """Giá 1 DVT tính bằng ETH (nhân 10**18) = số dư WETH / số dư DVT của pair."""
    return staticcall self.weth.balanceOf(self.pair) * ONE // staticcall self.token.balanceOf(self.pair)


@view
@external
def calculateDepositRequired(_amount: uint256) -> uint256:
    return _amount * self._oraclePrice() * DEPOSIT_FACTOR // ONE


@payable
@external
def borrow(_amount: uint256, _recipient: address):
    """Gửi ETH thế chấp (thừa được hoàn lại), nhận _amount DVT."""
    required: uint256 = _amount * self._oraclePrice() * DEPOSIT_FACTOR // ONE
    assert msg.value >= required, "not enough collateral"
    if msg.value > required:
        send(msg.sender, msg.value - required)
    self.deposits[msg.sender] += required
    assert extcall self.token.transfer(_recipient, _amount)
    log Borrowed(account=msg.sender, recipient=_recipient, depositRequired=required, borrowAmount=_amount)
