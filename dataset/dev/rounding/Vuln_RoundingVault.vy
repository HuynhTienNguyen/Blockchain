# pragma version 0.4.3
"""
@title Vuln_RoundingVault: kho có lãi, rút theo SỐ TÀI SẢN (BẢN CÓ LỖI)
@notice Nhóm lỗi: ghi sổ / làm tròn sai hướng.
        Lỗi cần cài: withdraw(_assets) tính số cổ phần phải đốt bằng phép chia làm tròn XUỐNG
        → khi 1 cổ phần đáng giá hơn 1 đơn vị tài sản, rút một lượng rất nhỏ sẽ đốt 0 cổ phần.
@dev    Nguồn gốc và kịch bản tấn công: dataset/README.md, nhóm `rounding`.
"""
from ethereum.ercs import IERC20

asset: public(IERC20)
owner: public(address)
totalSupply: public(uint256)
totalAssets: public(uint256)                     # ghi sổ nội bộ (không dùng balanceOf)
balanceOf: public(HashMap[address, uint256])


@deploy
def __init__(_asset: IERC20):
    # TODO: lưu asset, owner = msg.sender
    pass


@external
def deposit(_assets: uint256) -> uint256:
    """Giống vault thường: lần đầu 1:1, sau đó _assets * totalSupply // totalAssets. Cập nhật cả totalAssets."""
    # TODO
    return 0


@external
def harvest(_amount: uint256):
    """
    Chỉ owner: nạp thêm lợi nhuận vào kho (transferFrom owner → kho, totalAssets += _amount).
    Không phát thêm cổ phần → giá mỗi cổ phần TĂNG. Đây là điều kiện để lỗi làm tròn lộ ra.
    """
    # TODO
    pass


@external
def withdraw(_assets: uint256) -> uint256:
    """
    Rút đúng _assets token. Trả về số cổ phần đã đốt.
    LỖI CỐ Ý: shares = _assets * totalSupply // totalAssets  (làm tròn XUỐNG).
    Sau đó trừ cổ phần của người gọi, trừ totalSupply, trừ totalAssets, rồi transfer.
    """
    # TODO
    return 0
