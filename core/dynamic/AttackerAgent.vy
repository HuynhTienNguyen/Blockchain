# pragma version 0.4.3
"""
@title AttackerAgent – contract tấn công CHUNG của fuzzer (không biết lỗi cụ thể nào)
@notice Cho fuzzer những khả năng mà một tài khoản thường (EOA) không có:
        - act       : gọi contract bất kỳ nhân danh agent (agent là một "người dùng" thứ hai của kẻ tấn công);
        - reentry   : khi nhận ETH (__default__), gọi lại một lời gọi đã cài sẵn, tối đa `reentryLeft` lần;
        - callback  : onFlashLoan / execute chạy queue và xử lý callback ERC721;
        - sweep     : gom token / ETH về chủ (kẻ tấn công).
        Lời gọi trong callback và reentry dùng revert_on_failure=False: một bước hỏng không làm hỏng cả chuỗi.
"""

interface IERC20:
    def transfer(_to: address, _value: uint256) -> bool: nonpayable
    def balanceOf(_owner: address) -> uint256: view

interface ITokenOf:
    def token() -> address: view

struct Call:
    target: address
    data: Bytes[1024]
    value: uint256

MAX_CALLS: constant(uint256) = 8

owner: public(address)
queue: DynArray[Call, MAX_CALLS]
reentryTarget: public(address)
reentryData: Bytes[1024]
reentryLeft: public(uint256)
callbacks: public(uint256)                   # số lần callback đã chạy (để fuzzer biết callback có xảy ra)
reentryOk: public(uint256)                   # số lần gọi lại (reentry) thành công
queueOk: public(uint256)                     # bitmask: lời gọi thứ i trong queue thành công ở lần callback gần nhất


@deploy
def __init__():
    self.owner = msg.sender


@external
@payable
def act(_target: address, _data: Bytes[1024], _value: uint256):
    """Gọi _target nhân danh agent; thất bại thì revert (fuzzer ghi nhận giao dịch hỏng)."""
    assert msg.sender == self.owner, "only owner"
    raw_call(_target, _data, value=_value)


@external
def setQueue(_calls: DynArray[Call, MAX_CALLS]):
    assert msg.sender == self.owner, "only owner"
    self.queue = _calls


@external
def setReentry(_target: address, _data: Bytes[1024], _times: uint256):
    assert msg.sender == self.owner, "only owner"
    self.reentryTarget = _target
    self.reentryData = _data
    self.reentryLeft = _times
    self.reentryOk = 0


@internal
def _runQueue():
    self.callbacks += 1
    mask: uint256 = 0
    i: uint256 = 0
    for c: Call in self.queue:
        success: bool = raw_call(c.target, c.data, value=c.value, revert_on_failure=False)
        if success:
            mask |= 1 << i
        i += 1
    self.queueOk = mask


@external
def onFlashLoan(_initiator: address, _amount: uint256, _fee: uint256, _data: Bytes[1024]) -> bool:
    """Người vay kiểu "push": chạy queue rồi chuyển trả amount + fee cho lender (msg.sender)."""
    self._runQueue()
    token: address = staticcall ITokenOf(msg.sender).token()
    extcall IERC20(token).transfer(msg.sender, _amount + _fee)
    return True


@external
@payable
def execute():
    """Callback trả bằng ETH: chạy queue."""
    self._runQueue()


@external
def onERC721Received(_operator: address, _from: address, _tokenId: uint256, _data: Bytes[1024]) -> bytes4:
    return 0x150b7a02


@external
def sweep(_tokens: DynArray[address, 8]):
    assert msg.sender == self.owner, "only owner"
    for t: address in _tokens:
        bal: uint256 = staticcall IERC20(t).balanceOf(self)
        if bal > 0:
            extcall IERC20(t).transfer(self.owner, bal)
    if self.balance > 0:
        send(self.owner, self.balance)


@external
@payable
def __default__():
    if self.reentryLeft > 0:
        self.reentryLeft -= 1
        success: bool = raw_call(self.reentryTarget, self.reentryData, revert_on_failure=False)
        if success:
            self.reentryOk += 1
