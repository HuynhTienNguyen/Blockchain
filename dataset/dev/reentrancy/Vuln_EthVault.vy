# pragma version 0.4.3
"""
@title Vuln_EthVault: kho gửi ETH, có thể khoá làm tài sản thế chấp (BẢN CÓ LỖI)
@notice Nhóm lỗi: gọi lại xuyên contract (cross-contract / read-only reentrancy).
        Lỗi: withdraw gửi ETH cho người gọi TRƯỚC rồi mới trừ số dư (vi phạm kiểm tra → cập nhật → tương tác).
        withdraw có @nonreentrant nên không gọi lại chính nó được, NHƯNG VaultLender (contract khác) vẫn đọc
        được balanceOf CŨ trong lúc ETH đang được gửi, và cho vay dựa trên số dư đó.
@dev    Port từ DeFiVulnLabs ReadOnlyReentrancy.sol, bỏ pool Curve thật (cần bản sao mạng chính).
"""

owner: public(address)
lender: public(address)                        # VaultLender: contract duy nhất được khoá/mở khoá
balanceOf: public(HashMap[address, uint256])   # số ETH (wei) mỗi người đã gửi
locked: public(HashMap[address, bool])         # True = đang làm tài sản thế chấp, không được rút


@deploy
def __init__():
    self.owner = msg.sender


@external
def setLender(_lender: address):
    """Chỉ owner: đặt địa chỉ VaultLender (gọi 1 lần sau khi triển khai lender)."""
    assert msg.sender == self.owner, "only owner"
    self.lender = _lender


@external
def setLock(_user: address, _value: bool):
    """
    Chỉ lender: khoá hoặc mở khoá số dư của _user. Không gắn @nonreentrant: khoá chống gọi lại của
    Vyper 0.4 dùng chung cho cả contract, gắn vào đây thì lender không khoá được khi người dùng vay bình thường
    trong lúc vault đang chạy một hàm khác.
    """
    assert msg.sender == self.lender, "only lender"
    self.locked[_user] = _value


@external
@payable
def deposit():
    self.balanceOf[msg.sender] += msg.value


@external
@nonreentrant
def withdraw(_amount: uint256):
    assert not self.locked[msg.sender], "locked"
    assert self.balanceOf[msg.sender] >= _amount, "insufficient"
    raw_call(msg.sender, b"", value=_amount)
    self.balanceOf[msg.sender] -= _amount      # LỖI CỐ Ý: cập nhật SAU khi gửi ETH
