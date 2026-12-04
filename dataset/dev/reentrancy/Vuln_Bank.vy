# pragma version 0.4.3
"""
@title Vuln_Bank: ngân hàng ETH đơn giản (BẢN CÓ LỖI)
@notice Nhóm lỗi: reentrancy cổ điển trong MỘT contract (lỗi ngôn ngữ/EVM + lỗi trạng thái).
        Lỗi: withdraw gửi ETH trước khi trừ số dư và không có @nonreentrant → contract nhận ETH
        gọi lại withdraw nhiều lần trong lúc số dư vẫn còn nguyên, rút sạch tiền của người khác.
@dev    Port từ DeFiVulnLabs Reentrancy.sol (EtherStore.withdrawFunds), giữ cả dòng `if` chống tràn dưới như gốc.
"""

balances: public(HashMap[address, uint256])


@external
@payable
def deposit():
    self.balances[msg.sender] += msg.value


@external
def withdraw(_amount: uint256):
    assert self.balances[msg.sender] >= _amount, "insufficient"
    raw_call(msg.sender, b"", value=_amount)        # LỖI CỐ Ý: gửi ETH trước khi cập nhật số dư
    if self.balances[msg.sender] >= _amount:
        self.balances[msg.sender] -= _amount
