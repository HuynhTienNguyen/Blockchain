# pragma version 0.4.3
"""
@title Vuln_Governor: DAO nhỏ giữ quỹ USDC, bỏ phiếu bằng token GOV đã gửi vào (BẢN CÓ LỖI)
@notice Nhóm lỗi: quản trị (governance) + lỗi trạng thái.
        Lỗi: sức phiếu = số GOV đang gửi TẠI LÚC bỏ phiếu, và được rút GOV ra ngay sau khi bỏ phiếu.
        → bỏ phiếu, rút, chuyển sang ví khác, gửi lại, bỏ phiếu tiếp: cùng một lượng token được đếm nhiều lần.
@dev    Tự thiết kế (DeFiVulnLabs không có ví dụ governance), theo kiểu lỗi "double voting" của các DAO không chụp số dư.
"""
from ethereum.ercs import IERC20

struct Proposal:
    recipient: address
    amount: uint256
    deadline: uint256
    forVotes: uint256
    executed: bool

govToken: public(IERC20)                         # token bỏ phiếu
treasuryToken: public(IERC20)                    # quỹ của DAO (USDC)
deposits: public(HashMap[address, uint256])      # GOV đang gửi trong DAO
proposals: public(HashMap[uint256, Proposal])
proposalCount: public(uint256)
hasVoted: public(HashMap[uint256, HashMap[address, bool]])

VOTING_PERIOD: constant(uint256) = 3 * 86400


@deploy
def __init__(_govToken: IERC20, _treasuryToken: IERC20):
    self.govToken = _govToken
    self.treasuryToken = _treasuryToken


@external
def deposit(_amount: uint256):
    self.deposits[msg.sender] += _amount
    assert extcall self.govToken.transferFrom(msg.sender, self, _amount)


@external
def withdraw(_amount: uint256):
    # LỖI CỐ Ý: rút được ngay cả khi số GOV này vừa được dùng để bỏ phiếu cho đề xuất đang mở
    self.deposits[msg.sender] -= _amount
    assert extcall self.govToken.transfer(msg.sender, _amount)


@external
def propose(_recipient: address, _amount: uint256) -> uint256:
    """Đề xuất chi _amount USDC từ quỹ cho _recipient; mở bỏ phiếu trong 3 ngày."""
    assert self.deposits[msg.sender] > 0, "no stake"
    pid: uint256 = self.proposalCount
    self.proposals[pid] = Proposal(recipient=_recipient, amount=_amount,
                                   deadline=block.timestamp + VOTING_PERIOD, forVotes=0, executed=False)
    self.proposalCount = pid + 1
    return pid


@external
def vote(_pid: uint256):
    p: Proposal = self.proposals[_pid]
    assert p.deadline != 0, "no proposal"
    assert block.timestamp < p.deadline, "voting closed"
    assert not self.hasVoted[_pid][msg.sender], "already voted"
    self.hasVoted[_pid][msg.sender] = True
    self.proposals[_pid].forVotes += self.deposits[msg.sender]


@external
def execute(_pid: uint256):
    """Sau hạn bỏ phiếu, đề xuất được thông qua nếu phiếu thuận > 50% tổng cung GOV."""
    p: Proposal = self.proposals[_pid]
    assert p.deadline != 0 and block.timestamp >= p.deadline, "voting open"
    assert not p.executed, "executed"
    assert p.forVotes * 2 > staticcall self.govToken.totalSupply(), "not passed"
    self.proposals[_pid].executed = True
    assert extcall self.treasuryToken.transfer(p.recipient, p.amount)
