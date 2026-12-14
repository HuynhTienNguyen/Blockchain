# pragma version ^0.4.0
"""Offline Beanstalk GovernanceFacet + Silo model initialized from block 14602789 snapshot."""

interface IERC20:
    def transfer(to: address, amount: uint256) -> bool: nonpayable
    def transferFrom(sender: address, to: address, amount: uint256) -> bool: nonpayable

bean: public(immutable(address))
stalk: public(HashMap[address, uint256])
total_stalk: public(uint256)
next_bip: public(uint256)
bip_recipient: public(HashMap[uint256, address])
bip_payout: public(HashMap[uint256, uint256])
bip_votes: public(HashMap[uint256, uint256])
bip_executed: public(HashMap[uint256, bool])
voted: public(HashMap[uint256, HashMap[address, bool]])


@deploy
def __init__(_bean: address, _initial_stalk: uint256, _treasury_owner: address):
    bean = _bean
    self.stalk[_treasury_owner] = _initial_stalk
    self.total_stalk = _initial_stalk


@external
def deposit(amount: uint256):
    assert amount > 0, "zero"
    assert extcall IERC20(bean).transferFrom(msg.sender, self, amount), "transferFrom"
    self.stalk[msg.sender] += amount
    self.total_stalk += amount


@external
def withdraw(amount: uint256):
    assert self.stalk[msg.sender] >= amount and amount > 0, "insufficient stalk"
    self.stalk[msg.sender] -= amount
    self.total_stalk -= amount
    assert extcall IERC20(bean).transfer(msg.sender, amount), "transfer"


@external
def propose(recipient: address, payout: uint256) -> uint256:
    assert self.stalk[msg.sender] > 0, "no stalk"
    bip_id: uint256 = self.next_bip
    self.next_bip = bip_id + 1
    self.bip_recipient[bip_id] = recipient
    self.bip_payout[bip_id] = payout
    return bip_id


@external
def vote(bip_id: uint256):
    assert bip_id < self.next_bip, "bad bip"
    assert not self.voted[bip_id][msg.sender], "already voted"
    self.voted[bip_id][msg.sender] = True
    # BUG: counts instantaneous Silo stalk without snapshot or lock
    self.bip_votes[bip_id] += self.stalk[msg.sender]


@external
def emergencyCommit(bip_id: uint256):
    assert bip_id < self.next_bip, "bad bip"
    assert not self.bip_executed[bip_id], "executed"
    assert self.bip_votes[bip_id] * 100 >= self.total_stalk * 67, "insufficient votes"
    self.bip_executed[bip_id] = True
    payout: uint256 = self.bip_payout[bip_id]
    if payout > 0:
        assert extcall IERC20(bean).transfer(self.bip_recipient[bip_id], payout), "payout failed"
