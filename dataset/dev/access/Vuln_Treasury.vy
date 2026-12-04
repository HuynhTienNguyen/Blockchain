# pragma version 0.4.3
"""
@title Vuln_Treasury: kho bạc giữ token của giao thức (BẢN CÓ LỖI)
@notice Nhóm lỗi: phân quyền (nhóm đối chứng "cổ điển").
        Lỗi cần cài: hàm đổi chủ sở hữu KHÔNG kiểm tra người gọi.
@dev    Nguồn gốc và kịch bản tấn công: dataset/README.md, nhóm `access`.
"""
from ethereum.ercs import IERC20

token: public(IERC20)       # token mà kho bạc đang giữ
owner: public(address)      # người duy nhất được rút tiền

# TODO (tuỳ chọn): khai báo event OwnerChanged(old, new) và Withdrawn(to, amount)


@deploy
def __init__(_token: IERC20):
    """Lưu token, đặt người triển khai (msg.sender) làm owner."""
    # TODO
    pass


@external
def setOwner(_newOwner: address):
    """
    Đổi chủ sở hữu.
    LỖI CỐ Ý: không có dòng kiểm tra msg.sender == self.owner.
    """
    # TODO
    pass


@external
def withdrawAll(_to: address):
    """
    Chỉ owner: chuyển TOÀN BỘ số dư token của kho bạc cho _to.
    Gợi ý: số dư lấy bằng staticcall self.token.balanceOf(self).
    """
    # TODO
    pass
