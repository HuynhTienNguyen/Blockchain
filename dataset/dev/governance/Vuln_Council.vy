# pragma version 0.4.3
"""
@title Vuln_Council: hội đồng đa chữ ký + timelock chi quỹ USDC (BẢN CÓ LỖI)
@notice Nhóm lỗi: quản trị (governance) + thiếu kiểm tra.
        Quy trình đúng: ai cũng đề xuất được → thành viên duyệt → đủ ngưỡng thì queue (đặt eta = now + 2 ngày)
        → sau eta mới execute.
        Lỗi: execute chỉ kiểm tra block.timestamp >= eta; đề xuất CHƯA được queue có eta = 0 (giá trị mặc định),
        nên 0 <= now luôn đúng → ai cũng tự đề xuất chuyển quỹ cho mình rồi execute ngay.
@dev    Tự thiết kế, theo kiểu lỗi "giá trị mặc định 0 vượt qua kiểm tra thời gian" của các timelock.
"""
from ethereum.ercs import IERC20

struct Proposal:
    recipient: address
    amount: uint256
    approvals: uint256
    eta: uint256
    executed: bool

MAX_MEMBERS: constant(uint256) = 5
DELAY: constant(uint256) = 2 * 86400

treasuryToken: public(IERC20)
isMember: public(HashMap[address, bool])
threshold: public(uint256)
proposals: public(HashMap[uint256, Proposal])
proposalCount: public(uint256)
approved: public(HashMap[uint256, HashMap[address, bool]])


@deploy
def __init__(_treasuryToken: IERC20, _members: DynArray[address, MAX_MEMBERS], _threshold: uint256):
    assert _threshold > 0 and _threshold <= len(_members), "bad threshold"
    self.treasuryToken = _treasuryToken
    for m: address in _members:
        self.isMember[m] = True
    self.threshold = _threshold


@external
def propose(_recipient: address, _amount: uint256) -> uint256:
    pid: uint256 = self.proposalCount
    self.proposals[pid] = Proposal(recipient=_recipient, amount=_amount, approvals=0, eta=0, executed=False)
    self.proposalCount = pid + 1
    return pid


@external
def approve(_pid: uint256):
    assert self.isMember[msg.sender], "only member"
    assert _pid < self.proposalCount, "no proposal"
    assert not self.approved[_pid][msg.sender], "already approved"
    self.approved[_pid][msg.sender] = True
    self.proposals[_pid].approvals += 1


@external
def queue(_pid: uint256):
    p: Proposal = self.proposals[_pid]
    assert p.approvals >= self.threshold, "not approved"
    assert p.eta == 0, "queued"
    self.proposals[_pid].eta = block.timestamp + DELAY


@external
def execute(_pid: uint256):
    p: Proposal = self.proposals[_pid]
    assert _pid < self.proposalCount, "no proposal"
    assert not p.executed, "executed"
    assert block.timestamp >= p.eta, "timelocked"     # LỖI CỐ Ý: không kiểm tra eta != 0 (đã queue)
    self.proposals[_pid].executed = True
    assert extcall self.treasuryToken.transfer(p.recipient, p.amount)
