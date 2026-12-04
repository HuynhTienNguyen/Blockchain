# pragma version 0.4.3
"""
@title MockPriceFeed – nguồn giá kiểu Chainlink AggregatorV3 (giả lập)
@notice Trả về latestRoundData như Chainlink (answer 8 chữ số thập phân). Owner cập nhật giá;
        `setRoundData` cho phép test đặt thời điểm cập nhật để mô phỏng giá CŨ (stale) khi oracle ngừng cập nhật.
"""

owner: public(address)
decimals: public(uint8)
roundId: uint80
answer: int256
updatedAt: uint256


@deploy
def __init__(_answer: int256):
    self.owner = msg.sender
    self.decimals = 8
    self.roundId = 1
    self.answer = _answer
    self.updatedAt = block.timestamp


@external
def setPrice(_answer: int256):
    """Cập nhật giá mới tại thời điểm hiện tại (một vòng mới)."""
    assert msg.sender == self.owner, "only owner"
    self.roundId += 1
    self.answer = _answer
    self.updatedAt = block.timestamp


@external
def setRoundData(_answer: int256, _updatedAt: uint256):
    """Đặt giá và thời điểm cập nhật tuỳ ý (dùng trong test để tạo giá cũ)."""
    assert msg.sender == self.owner, "only owner"
    self.roundId += 1
    self.answer = _answer
    self.updatedAt = _updatedAt


@view
@external
def latestRoundData() -> (uint80, int256, uint256, uint256, uint80):
    """(roundId, answer, startedAt, updatedAt, answeredInRound) như Chainlink."""
    return (self.roundId, self.answer, self.updatedAt, self.updatedAt, self.roundId)
