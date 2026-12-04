# pragma version 0.4.3
"""
@title Fixed_Bank: bản ĐÃ SỬA của Vuln_Bank
@notice Nhóm lỗi: reentrancy cổ điển trong MỘT contract (lỗi ngôn ngữ/EVM + lỗi trạng thái).
        Sửa: trừ số dư trước khi gửi ETH (kiểm tra → cập nhật → tương tác) và thêm @nonreentrant.
@dev    Port từ DeFiVulnLabs Reentrancy.sol (EtherStore.withdrawFunds), giữ cả dòng `if` chống tràn dưới như gốc.
"""

balances: public(HashMap[address, uint256])


@external
@payable
def deposit():
    self.balances[msg.sender] += msg.value


@external
@nonreentrant  # FIX: chặn gọi lại
def withdraw(_amount: uint256):
    assert self.balances[msg.sender] >= _amount, "insufficient"
    self.balances[msg.sender] -= _amount            # FIX: cập nhật số dư TRƯỚC khi gửi ETH
    raw_call(msg.sender, b"", value=_amount)
