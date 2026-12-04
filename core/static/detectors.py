"""
Các detector của phân tích tĩnh. Mỗi detector là một hàm ContractFacts → list[Finding],
KHÔNG phụ thuộc ngôn ngữ, đăng ký bằng decorator @detector.

    @detector("missing_access_control", "ngon_ngu_evm")
    def missing_access_control(facts: ContractFacts) -> list[Finding]:
        ...  # hàm entrypoint ghi biến nhạy cảm (owner, admin...) mà sender_checks rỗng

Danh sách detector dự kiến (mỗi nhóm lỗi ít nhất một), chưa cài đặt:
    missing_access_control   ngon_ngu_evm   ghi owner/biến quản trị không kiểm tra msg.sender
    unchecked_call           ngon_ngu_evm   ExternalCall.checked == False
    reentrancy_cei           trang_thai / lien_contract
                                            gọi ra ngoài (send_eth/call) TRƯỚC khi ghi biến mà hàm khác đọc
    spot_price_oracle        nguon_gia      định giá bằng staticcall getSpotPrice/getReserves/balanceOf của pool
    balance_as_accounting    so_hoc / kinh_te
                                            dùng balanceOf(self) làm tổng tài sản (lạm phát cổ phần)
    rounding_direction       so_hoc         phép chia làm tròn xuống khi tính phần người dùng phải trả/đốt
    instant_balance_reward   kinh_te / lap_ghep
                                            chia thưởng/phiếu theo số dư hiện tại, không có mốc thời gian/block
"""
from __future__ import annotations

from collections.abc import Callable

from core.static.facts import ContractFacts
from core.static.findings import Finding

Detector = Callable[[ContractFacts], list[Finding]]
REGISTRY: dict[str, tuple[str, Detector]] = {}      # {tên: (lớp RQ1, hàm)}


def detector(name: str, rq1_class: str) -> Callable[[Detector], Detector]:
    def wrap(fn: Detector) -> Detector:
        REGISTRY[name] = (rq1_class, fn)
        return fn
    return wrap


def run_all(facts: ContractFacts, only: list[str] | None = None) -> list[Finding]:
    """Chạy mọi detector (hoặc chỉ các detector trong `only`)."""
    out: list[Finding] = []
    for name, (_cls, fn) in REGISTRY.items():
        if only is None or name in only:
            out.extend(fn(facts))
    return out
