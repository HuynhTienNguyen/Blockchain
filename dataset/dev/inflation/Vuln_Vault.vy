# pragma version 0.4.3
"""
@title Vuln_Vault: kho gửi token, ghi sổ bằng cổ phần (BẢN CÓ LỖI)
@notice Nhóm lỗi: lạm phát cổ phần / người gửi đầu tiên.
        Lỗi cần cài: tổng tài sản = số dư token thực của contract
        (nên ai cũng "tặng" thẳng token vào được), cổ phần làm tròn xuống
        và KHÔNG chặn trường hợp nhận 0 cổ phần.
@dev    Nguồn gốc và kịch bản tấn công: dataset/README.md, nhóm `inflation`.
"""
from ethereum.ercs import IERC20

asset: public(IERC20)                            # token được gửi vào
totalSupply: public(uint256)                     # tổng cổ phần đang lưu hành
balanceOf: public(HashMap[address, uint256])     # cổ phần của từng người


@deploy
def __init__(_asset: IERC20):
    # TODO
    pass


@view
@external
def totalAssets() -> uint256:
    """LỖI CỐ Ý: trả về số dư token thực của vault (staticcall ...balanceOf(self))."""
    # TODO
    return 0


@view
@external
def convertToShares(_assets: uint256) -> uint256:
    """
    Đổi tài sản → cổ phần, làm tròn XUỐNG.
    Nếu totalSupply == 0 thì 1:1, ngược lại _assets * totalSupply // totalAssets.
    Gợi ý: viết hàm @internal _convertToShares để deposit dùng lại.
    """
    # TODO
    return 0


@view
@external
def convertToAssets(_shares: uint256) -> uint256:
    """Đổi cổ phần → tài sản, làm tròn XUỐNG: _shares * totalAssets // totalSupply."""
    # TODO
    return 0


@external
def deposit(_assets: uint256) -> uint256:
    """
    Gửi _assets token, nhận cổ phần. Trả về số cổ phần đã cấp.
    Thứ tự: tính cổ phần (TRƯỚC khi nhận token) → cập nhật sổ → transferFrom.
    LỖI CỐ Ý: không assert shares > 0.
    """
    # TODO
    return 0


@external
def redeem(_shares: uint256) -> uint256:
    """Đốt _shares cổ phần, nhận lại tài sản tương ứng. Trả về số token đã trả."""
    # TODO
    return 0
