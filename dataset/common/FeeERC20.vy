# pragma version 0.4.3
"""
@title FeeERC20 – token ERC-20 thu phí khi chuyển (deflationary / fee-on-transfer)
@notice Giống ERC20.vy nhưng mỗi lần chuyển, 1% số token bị đốt: người nhận chỉ nhận 99%.
        Mô phỏng các token như STA, PAXG; contract nào giả định "nhận đúng số đã chuyển" sẽ ghi sổ sai.
"""
from ethereum.ercs import IERC20

implements: IERC20

event Transfer:
    sender: indexed(address)
    receiver: indexed(address)
    value: uint256

event Approval:
    owner: indexed(address)
    spender: indexed(address)
    value: uint256

name: public(String[32])
symbol: public(String[8])
decimals: public(uint8)
totalSupply: public(uint256)
balanceOf: public(HashMap[address, uint256])
allowance: public(HashMap[address, HashMap[address, uint256]])
owner: public(address)


@deploy
def __init__(_name: String[32], _symbol: String[8]):
    self.name = _name
    self.symbol = _symbol
    self.decimals = 18
    self.owner = msg.sender


@external
def transfer(_to: address, _value: uint256) -> bool:
    self._transfer(msg.sender, _to, _value)
    return True


@external
def transferFrom(_from: address, _to: address, _value: uint256) -> bool:
    # Underflow tự revert nếu allowance không đủ (Vyper kiểm tra tràn số)
    self.allowance[_from][msg.sender] -= _value
    self._transfer(_from, _to, _value)
    return True


@external
def approve(_spender: address, _value: uint256) -> bool:
    self.allowance[msg.sender][_spender] = _value
    log Approval(owner=msg.sender, spender=_spender, value=_value)
    return True


@external
def mint(_to: address, _value: uint256):
    assert msg.sender == self.owner, "only owner"
    self.totalSupply += _value
    self.balanceOf[_to] += _value
    log Transfer(sender=empty(address), receiver=_to, value=_value)


FEE_BPS: constant(uint256) = 100          # 1%
BPS: constant(uint256) = 10000


@internal
def _transfer(_from: address, _to: address, _value: uint256):
    fee: uint256 = _value * FEE_BPS // BPS
    self.balanceOf[_from] -= _value
    self.balanceOf[_to] += _value - fee
    self.totalSupply -= fee                  # phí bị đốt
    log Transfer(sender=_from, receiver=_to, value=_value - fee)
    log Transfer(sender=_from, receiver=empty(address), value=fee)
