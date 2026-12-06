# pragma version ~=0.4.3
"""Hợp đồng mẫu tối thiểu dùng cho smoke test pipeline thực thi (không tính vào benchmark)."""

value: public(uint256)


@external
def increment():
    self.value += 1
