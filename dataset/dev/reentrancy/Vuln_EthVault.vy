# pragma version 0.4.3
"""
@title Vuln_EthVault: kho gửi ETH, có thể khoá làm tài sản thế chấp (BẢN CÓ LỖI)
@notice Nhóm lỗi: gọi lại xuyên contract (cross-contract reentrancy).
        Lỗi cần cài: withdraw gửi ETH cho người gọi TRƯỚC rồi mới trừ số dư (vi phạm thứ tự
        kiểm tra → cập nhật → tương tác). withdraw có @nonreentrant nên không gọi lại chính nó được,
        NHƯNG VaultLender (contract khác) vẫn đọc được balanceOf CŨ trong lúc ETH đang được gửi.
@dev    Nguồn gốc và kịch bản tấn công: dataset/README.md, nhóm `reentrancy`.
"""

owner: public(address)
lender: public(address)                        # VaultLender: contract duy nhất được khoá/mở khoá
balanceOf: public(HashMap[address, uint256])   # số ETH (wei) mỗi người đã gửi
locked: public(HashMap[address, bool])         # True = đang làm tài sản thế chấp, không được rút


@deploy
def __init__():
    # TODO: owner = msg.sender
    pass


@external
def setLender(_lender: address):
    """Chỉ owner: đặt địa chỉ VaultLender (gọi 1 lần sau khi triển khai lender)."""
    # TODO
    pass


@external
def setLock(_user: address, _value: bool):
    """Chỉ lender: khoá hoặc mở khoá số dư của _user. KHÔNG gắn @nonreentrant (vì sao? xem hướng dẫn)."""
    # TODO
    pass


@external
@payable
def deposit():
    """balanceOf[msg.sender] += msg.value."""
    # TODO
    pass


@external
@nonreentrant
def withdraw(_amount: uint256):
    """
    assert không bị khoá, "locked"; assert đủ số dư
    → raw_call(msg.sender, b"", value=_amount) → SAU ĐÓ mới trừ balanceOf.
    LỖI CỐ Ý: tương tác trước, cập nhật sau.
    """
    # TODO
    pass
