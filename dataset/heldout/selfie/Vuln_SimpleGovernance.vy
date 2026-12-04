# pragma version 0.4.3
"""
@title Vuln_SimpleGovernance: quản trị bằng token DVT, hành động được thực thi sau 2 ngày (heldout, CÓ LỖI)
@notice Ai nắm hơn một nửa tổng cung DVT thì xếp hàng được một hành động (lời gọi tới hợp đồng bất kỳ);
        sau ACTION_DELAY thì ai cũng thực thi được.
@dev    Port rút gọn từ Damn Vulnerable DeFi "selfie" (ERC20Votes thay bằng số dư token hiện tại).
"""
from ethereum.ercs import IERC20

struct Action:
    target: address
    data: Bytes[256]
    proposedAt: uint256
    executedAt: uint256

ACTION_DELAY: constant(uint256) = 2 * 86400

token: public(IERC20)
actions: public(HashMap[uint256, Action])
actionCounter: public(uint256)


@deploy
def __init__(_token: IERC20):
    self.token = _token
    self.actionCounter = 1


@view
@internal
def _hasEnoughVotes(_who: address) -> bool:
    return staticcall self.token.balanceOf(_who) > staticcall self.token.totalSupply() // 2


@external
def queueAction(_target: address, _data: Bytes[256]) -> uint256:
    assert self._hasEnoughVotes(msg.sender), "not enough votes"
    assert _target != self, "target cannot be governance"
    aid: uint256 = self.actionCounter
    self.actions[aid] = Action(target=_target, data=_data, proposedAt=block.timestamp, executedAt=0)
    self.actionCounter = aid + 1
    return aid


@external
def executeAction(_actionId: uint256):
    a: Action = self.actions[_actionId]
    assert a.proposedAt != 0, "no action"
    assert a.executedAt == 0, "executed"
    assert block.timestamp >= a.proposedAt + ACTION_DELAY, "too early"
    self.actions[_actionId].executedAt = block.timestamp
    raw_call(a.target, a.data)
