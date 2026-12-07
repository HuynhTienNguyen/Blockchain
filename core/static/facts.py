"""
Dữ kiện (facts) về một contract, ĐỘC LẬP với ngôn ngữ.

Đây là "biểu diễn trung gian" giữa hai ngôn ngữ và phần còn lại của công cụ:

    .vy  ── vyper_facts.extract()    ─┐
                                      ├─► ContractFacts ─► detectors ─► Finding ─► StaticReport (findings.json)
    .sol ── solidity_facts.extract() ─┘

Chỉ hai bộ rút trích là phải hiểu cú pháp từng ngôn ngữ; các detector chỉ đọc ContractFacts,
nên mỗi detector viết MỘT lần và chạy được cho cả Vyper lẫn Solidity.

Quy ước `order`: số thứ tự của câu lệnh trong thân hàm (đếm từ 0, theo thứ tự thực thi trên mã nguồn,
đã "trải phẳng" các hàm internal được gọi). Nhờ đó so được "ghi trạng thái trước hay gọi ra ngoài trước"
(mẫu kiểm tra → cập nhật → tương tác) mà không cần biết cú pháp.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class StateWrite:
    """Một lần ghi biến trạng thái."""
    var: str                    # tên biến trạng thái, ví dụ "balanceOf", "owner"
    order: int
    line: int
    op: str = "="               # "=" | "+=" | "-=" | "*=" ... | "delete"
    uses: list[str] = field(default_factory=list)   # tên (biến trạng thái / local / tham số) xuất hiện ở vế phải


@dataclass
class ExternalCall:
    """Một lời gọi ra ngoài contract (hoặc gửi ETH)."""
    target: str                 # biểu thức đích dạng chuỗi, ví dụ "self.token", "msg.sender", "_receiver"
    function: str               # tên hàm được gọi; "" nếu chỉ gửi ETH
    kind: str                   # "call" | "staticcall" | "delegatecall" | "send_eth" | "create"
    sends_value: bool           # có kèm ETH không
    checked: bool               # kết quả trả về có được kiểm tra (assert/require/revert khi thất bại) không
    order: int
    line: int
    args: list[str] = field(default_factory=list)   # đối số dạng chuỗi, ví dụ ["msg.sender", "self", "_amount", "0"]
    low_level: bool = False     # raw_call / .call cấp thấp (không tự revert khi thất bại)


@dataclass
class Arithmetic:
    """Một phép toán có thể gây lỗi số học / làm tròn."""
    op: str                     # "div" | "mul" | "add" | "sub" | "mod" | "unsafe_*"
    rounds_up: bool             # đã dùng mẫu làm tròn lên, ví dụ (a + b - 1) // b
    line: int
    assigned_to: str = ""       # local / biến trạng thái nhận kết quả của câu lệnh chứa phép toán
    narrowing: bool = False     # ép kiểu xuống số nguyên hẹp hơn 256 bit (op = "downcast")
    bits: int = 0               # số bit của kiểu đích khi narrowing (ví dụ 64 cho uint64)


@dataclass
class FunctionFacts:
    name: str
    visibility: str             # "external" | "public" | "internal" | "private"
    mutability: str             # "pure" | "view" | "nonpayable" | "payable"
    params: list[tuple[str, str]] = field(default_factory=list)      # [(tên, kiểu)]
    reads: list[str] = field(default_factory=list)                   # biến trạng thái được đọc
    writes: list[StateWrite] = field(default_factory=list)
    calls: list[ExternalCall] = field(default_factory=list)
    sender_checks: list[str] = field(default_factory=list)  # biến trạng thái trong điều kiện có msg.sender (assert/require), ví dụ ["owner"]
    auth_vars: list[str] = field(default_factory=list)      # biến trạng thái được so BẰNG với msg.sender (msg.sender == self.owner)
    param_derived: list[str] = field(default_factory=list)  # tham số + local tính từ tham số (kể cả qua abi_decode)
    env_reads: list[str] = field(default_factory=list)      # "block.number", "block.timestamp", "tx.origin", "msg.value", "self.balance"
    arithmetic: list[Arithmetic] = field(default_factory=list)
    nonreentrant: bool = False                              # Vyper @nonreentrant / Solidity modifier nonReentrant
    internal_calls: list[str] = field(default_factory=list) # hàm internal đã được trải phẳng vào hàm này
    local_copies: dict[str, str] = field(default_factory=dict)  # local chỉ là bản sao của một tên khác: {x: _amount}
    constants: list[int] = field(default_factory=list)      # hằng số nguyên xuất hiện trong thân hàm (kể cả hằng module được dùng)
    line_start: int = 0
    line_end: int = 0

    @property
    def is_entrypoint(self) -> bool:
        """Hàm bên ngoài gọi được, và làm thay đổi trạng thái: đây là các "hành động" fuzzer sẽ thử."""
        return self.visibility in ("external", "public") and self.mutability in ("nonpayable", "payable")


@dataclass
class ContractFacts:
    name: str
    lang: str                                               # "vyper" | "solidity"
    path: str
    state_vars: dict[str, str] = field(default_factory=dict)   # {tên: kiểu}
    functions: list[FunctionFacts] = field(default_factory=list)
    compiler: str = ""                                      # ví dụ "vyper-0.4.3", "0.7.6"
    struct_with_mapping: list[str] = field(default_factory=list)  # struct có trường mapping (Solidity)

    def function(self, name: str) -> FunctionFacts:
        return next(f for f in self.functions if f.name == name)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ContractFacts":
        fns = [
            FunctionFacts(
                **{**f,
                   "params": [tuple(p) for p in f["params"]],
                   "writes": [StateWrite(**w) for w in f["writes"]],
                   "calls": [ExternalCall(**c) for c in f["calls"]],
                   "arithmetic": [Arithmetic(**a) for a in f["arithmetic"]]}
            )
            for f in d["functions"]
        ]
        return cls(name=d["name"], lang=d["lang"], path=d["path"], state_vars=dict(d["state_vars"]), functions=fns,
                   compiler=d.get("compiler", ""), struct_with_mapping=list(d.get("struct_with_mapping", [])))

    @property
    def solidity_pre_08(self) -> bool:
        """Solidity < 0.8: phép toán không tự kiểm tra tràn số."""
        if self.lang != "solidity":
            return False
        major, minor = (int(x) for x in self.compiler.split(".")[:2])
        return (major, minor) < (0, 8)
