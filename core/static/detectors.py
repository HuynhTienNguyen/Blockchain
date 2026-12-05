"""
Các detector của phân tích tĩnh. Mỗi detector là một hàm ContractFacts → list[Finding],
KHÔNG phụ thuộc ngôn ngữ (chỉ đọc ContractFacts), đăng ký bằng decorator @detector.

Detector là các MẪU CHUNG (kiểu Slither), không gắn với tên contract hay tên hàm cụ thể của dataset:

    detector                 lớp RQ1        tin cậy  mẫu
    missing_access_control   ngon_ngu_evm   high     entrypoint ghi biến đặc quyền (biến đơn được so == msg.sender ở
                                                     nơi khác) mà không có kiểm tra người gọi
    unchecked_call           ngon_ngu_evm   high     lời gọi cấp thấp (raw_call / .call / .send) không kiểm tra kết quả
    reentrancy_cei           ngon_ngu_evm   high     chuyển quyền điều khiển ra ngoài (gửi ETH / gọi cấp thấp tới địa chỉ
                             lien_contract  low      không tin cậy) TRƯỚC khi ghi trạng thái; nếu hàm có khoá chống gọi lại
                                                     thì chỉ còn nguy cơ read-only / liên contract
    spot_price_oracle        nguon_gia      medium   giá lấy từ getSpotPrice / getReserves / getAmountOut của pool
    stale_oracle             nguon_gia      medium   đọc latestRoundData / latestAnswer mà không so với block.timestamp
    balance_as_accounting    so_hoc         medium   balanceOf(self) dùng trong phép chia quy đổi (cổ phần ↔ tài sản)
    rounding_down_debit      so_hoc         medium   kết quả chia làm tròn xuống bị trừ khỏi số dư (mapping) của người dùng
    integer_overflow         so_hoc         medium   phép toán không kiểm tra tràn: solc < 0.8
                                            low      … hoặc trong unchecked { } / unsafe_*
    unsafe_downcast          so_hoc         medium   ép kiểu xuống số nguyên hẹp hơn 256 bit
    instant_share_payout     kinh_te        medium   chi trả = phép chia theo số dư hiện tại, không phụ thuộc block/thời gian
    missing_slippage         kinh_te        high     gọi swap/exchange với mức nhận tối thiểu là hằng 0
    fee_on_transfer_credit   lap_ghep       low      transferFrom(…, self, x) rồi ghi có đúng x, không đo số thực nhận
    unprotected_payout       lap_ghep       medium   entrypoint không kiểm tra người gọi, chuyển token cho địa chỉ VÀ số lượng
                                                     lấy từ calldata
    mapping_struct_delete    trang_thai     medium   delete struct có trường mapping (mapping không bị xoá)
    movable_vote_weight      quan_tri       medium   cộng phiếu bằng số dư đang gửi, trong khi số dư đó rút được mà không có
                                                     ràng buộc thời gian
"""
from __future__ import annotations

from collections.abc import Callable

from core.static.facts import ContractFacts, ExternalCall, FunctionFacts
from core.static.findings import Finding

Detector = Callable[[ContractFacts], list[Finding]]
REGISTRY: dict[str, tuple[str, Detector]] = {}      # {tên: (lớp RQ1 chính, hàm)}

MOVE_VALUE = {"transfer", "transferFrom", "send", "safeTransfer", "safeTransferFrom"}
SPOT_PRICE = {"getSpotPrice", "getReserves", "reserve0", "reserve1", "getAmountOut", "getAmountsOut"}
FEED_PRICE = {"latestRoundData", "latestAnswer"}
SWAPS = {"swap", "exchange", "swapExactTokensForTokens", "swapExactETHForTokens", "swapExactTokensForETH"}
TIME = {"block.timestamp", "block.number"}


def detector(name: str, rq1_class: str) -> Callable[[Detector], Detector]:
    def wrap(fn: Detector) -> Detector:
        REGISTRY[name] = (rq1_class, fn)
        return fn
    return wrap


def run_all(facts: ContractFacts, only: list[str] | None = None) -> list[Finding]:
    """Chạy mọi detector (hoặc chỉ các detector trong `only`); mỗi (detector, dòng) chỉ báo một lần."""
    out: list[Finding] = []
    seen: set[tuple[str, int]] = set()
    for name, (_cls, fn) in REGISTRY.items():
        if only is not None and name not in only:
            continue
        for f in fn(facts):
            key = (f.detector, f.line)
            if key not in seen:
                seen.add(key)
                out.append(f)
    return out


# ---------------------------------------------------------------- tiện ích
def entrypoints(facts: ContractFacts) -> list[FunctionFacts]:
    return [f for f in facts.functions if f.is_entrypoint]


def owner_of_line(facts: ContractFacts, line: int, default: str) -> str:
    """Hàm định nghĩa dòng `line` (hàm internal được trải phẳng vẫn báo đúng hàm chứa lỗi)."""
    best = None
    for f in facts.functions:
        if f.line_start <= line <= f.line_end and (best is None or f.line_start >= best.line_start):
            best = f
    return best.name if best else default


def finding(facts, name, fn: FunctionFacts, line, message, confidence="medium", rq1_class=None, **hints) -> Finding:
    return Finding(detector=name, rq1_class=rq1_class or REGISTRY[name][0],
                   function=owner_of_line(facts, line, fn.name), line=line, message=message,
                   confidence=confidence, hints={"entrypoint": fn.name, **hints})


def is_mapping(facts: ContractFacts, var: str) -> bool:
    t = facts.state_vars.get(var, "")
    return t.startswith("HashMap") or t.startswith("mapping")


def is_scalar(facts: ContractFacts, var: str) -> bool:
    t = facts.state_vars.get(var, "")
    return bool(t) and not any(t.startswith(x) for x in ("HashMap", "mapping", "DynArray")) and "[]" not in t


def protected(fn: FunctionFacts) -> bool:
    return bool(fn.sender_checks or fn.auth_vars)


def moves_value(c: ExternalCall) -> bool:
    return c.function in MOVE_VALUE or c.kind == "send_eth" or c.sends_value


def root_name(expr: str) -> str:
    """'self.token.address' → 'token'; 'address(token)' → 'token'; 'p.recipient' → 'p'."""
    expr = expr.strip()
    if expr.startswith("address(") and expr.endswith(")"):
        expr = expr[8:-1]
    if expr.startswith("self."):
        expr = expr[5:]
    return expr.split(".")[0].split("[")[0].strip("()")


def resolve(fn: FunctionFacts, names) -> set[str]:
    """Tên + nguồn gốc qua các bản sao local (credited = _amount → {credited, _amount})."""
    out = set()
    for n in names:
        seen = 0
        while n and n not in out and seen < 8:
            out.add(n)
            n, seen = fn.local_copies.get(n), seen + 1
    return out


# ---------------------------------------------------------------- ngon_ngu_evm
@detector("missing_access_control", "ngon_ngu_evm")
def missing_access_control(facts: ContractFacts) -> list[Finding]:
    privileged = {v for f in facts.functions for v in f.auth_vars if is_scalar(facts, v)}
    out = []
    for fn in entrypoints(facts):
        if protected(fn):
            continue
        for w in fn.writes:
            if w.var in privileged:
                out.append(finding(facts, "missing_access_control", fn, w.line,
                                   f"ghi biến đặc quyền '{w.var}' (nơi khác dùng để kiểm tra msg.sender) "
                                   f"mà không kiểm tra người gọi", "high", target_var=w.var))
    return out


@detector("unchecked_call", "ngon_ngu_evm")
def unchecked_call(facts: ContractFacts) -> list[Finding]:
    return [finding(facts, "unchecked_call", fn, c.line,
                    f"lời gọi cấp thấp tới {c.target}.{c.function or '(ETH)'} không kiểm tra kết quả", "high",
                    call=c.function)
            for fn in entrypoints(facts) for c in fn.calls if c.low_level and not c.checked]


@detector("reentrancy_cei", "ngon_ngu_evm")
def reentrancy_cei(facts: ContractFacts) -> list[Finding]:
    read_anywhere = {v for f in facts.functions for v in f.reads}
    out = []
    for fn in entrypoints(facts):
        for c in fn.calls:
            untrusted = c.sends_value or (c.low_level and root_name(c.target) not in facts.state_vars)
            if not untrusted:
                continue
            late = [w for w in fn.writes if w.order > c.order and w.var in read_anywhere]
            if not late:
                continue
            w = late[0]
            if fn.nonreentrant:
                out.append(finding(facts, "reentrancy_cei", fn, w.line,
                                   f"ghi '{w.var}' SAU khi gửi ETH/gọi ra ngoài; hàm có khoá chống gọi lại nhưng contract "
                                   f"khác vẫn đọc được trạng thái cũ (read-only reentrancy)", "low",
                                   rq1_class="lien_contract", target_var=w.var))
            else:
                out.append(finding(facts, "reentrancy_cei", fn, w.line,
                                   f"ghi '{w.var}' SAU khi gửi ETH/gọi ra ngoài (vi phạm checks-effects-interactions)",
                                   "high", target_var=w.var))
    return out


# ---------------------------------------------------------------- nguon_gia
@detector("spot_price_oracle", "nguon_gia")
def spot_price_oracle(facts: ContractFacts) -> list[Finding]:
    out = []
    for fn in entrypoints(facts):
        if not any(moves_value(c) for c in fn.calls):
            continue
        for c in fn.calls:
            if c.kind == "staticcall" and c.function in SPOT_PRICE:
                out.append(finding(facts, "spot_price_oracle", fn, c.line,
                                   f"định giá bằng {c.target}.{c.function}() (giá spot của pool, thao túng được trong "
                                   f"một giao dịch) rồi chuyển tài sản", seed_actions=["amm_swap"]))
    return out


@detector("stale_oracle", "nguon_gia")
def stale_oracle(facts: ContractFacts) -> list[Finding]:
    return [finding(facts, "stale_oracle", fn, c.line,
                    f"dùng {c.target}.{c.function}() mà không so thời điểm cập nhật với block.timestamp",
                    seed_actions=["time_travel"])
            for fn in entrypoints(facts) if "block.timestamp" not in fn.env_reads
            for c in fn.calls if c.function in FEED_PRICE]


# ---------------------------------------------------------------- so_hoc
@detector("balance_as_accounting", "so_hoc")
def balance_as_accounting(facts: ContractFacts) -> list[Finding]:
    out = []
    for fn in entrypoints(facts):
        if not fn.writes or not any(a.op == "div" for a in fn.arithmetic):
            continue
        for c in fn.calls:
            if c.kind == "staticcall" and c.function == "balanceOf" and c.args == ["self"]:
                out.append(finding(facts, "balance_as_accounting", fn, c.line,
                                   "số dư thực balanceOf(self) dùng trong phép quy đổi: token chuyển thẳng vào "
                                   "(không qua hàm gửi) làm lệch tỷ giá", seed_actions=["donate"]))
    return out


@detector("rounding_down_debit", "so_hoc")
def rounding_down_debit(facts: ContractFacts) -> list[Finding]:
    out = []
    for fn in entrypoints(facts):
        if not any(moves_value(c) for c in fn.calls):
            continue
        floor_vars = {a.assigned_to for a in fn.arithmetic if a.op == "div" and not a.rounds_up and a.assigned_to}
        for w in fn.writes:
            if w.op == "-=" and is_mapping(facts, w.var) and floor_vars & set(w.uses):
                out.append(finding(facts, "rounding_down_debit", fn, w.line,
                                   f"trừ '{w.var}' bằng kết quả phép chia làm tròn XUỐNG (có lợi cho người rút)"))
    return out


@detector("integer_overflow", "so_hoc")
def integer_overflow(facts: ContractFacts) -> list[Finding]:
    out = []
    for fn in entrypoints(facts):
        for a in fn.arithmetic:
            if a.op.startswith("unsafe_") and a.op != "unsafe_div":
                pre = facts.solidity_pre_08
                out.append(finding(facts, "integer_overflow", fn, a.line,
                                   f"phép {a.op[7:]} không kiểm tra tràn số"
                                   + (" (Solidity < 0.8)" if pre else " (unchecked / unsafe_*)"),
                                   "medium" if pre else "low", target_var=a.assigned_to))
    return out


@detector("unsafe_downcast", "so_hoc")
def unsafe_downcast(facts: ContractFacts) -> list[Finding]:
    return [finding(facts, "unsafe_downcast", fn, a.line, "ép kiểu xuống số nguyên hẹp hơn 256 bit, bị cắt bớt "
                    "khi giá trị lớn", target_var=a.assigned_to)
            for fn in entrypoints(facts) for a in fn.arithmetic if a.op == "downcast"]


# ---------------------------------------------------------------- kinh_te
@detector("instant_share_payout", "kinh_te")
def instant_share_payout(facts: ContractFacts) -> list[Finding]:
    out = []
    for fn in entrypoints(facts):
        if set(fn.env_reads) & TIME:
            continue
        shares = {a.assigned_to for a in fn.arithmetic if a.op == "div" and a.assigned_to}
        for c in fn.calls:
            if c.function in MOVE_VALUE and shares & set(c.args):
                out.append(finding(facts, "instant_share_payout", fn, c.line,
                                   "chi trả theo tỷ lệ số dư tại thời điểm gọi, không phụ thuộc thời gian/block "
                                   "(vốn vay chớp nhoáng hưởng trọn phần chia)", seed_actions=["flash_loan"]))
    return out


@detector("missing_slippage", "kinh_te")
def missing_slippage(facts: ContractFacts) -> list[Finding]:
    return [finding(facts, "missing_slippage", fn, c.line,
                    f"{c.target}.{c.function}(...) với mức nhận tối thiểu = 0 (không chống trượt giá / kẹp lệnh)", "high",
                    seed_actions=["amm_swap"])
            for fn in entrypoints(facts) for c in fn.calls
            if c.function in SWAPS and len(c.args) >= 3 and c.args[-1] == "0"]


# ---------------------------------------------------------------- lap_ghep
@detector("fee_on_transfer_credit", "lap_ghep")
def fee_on_transfer_credit(facts: ContractFacts) -> list[Finding]:
    out = []
    for fn in entrypoints(facts):
        if any(c.function == "balanceOf" and c.args == ["self"] for c in fn.calls):
            continue
        for c in fn.calls:
            if c.function == "transferFrom" and len(c.args) == 3 and c.args[1] == "self":
                amount = c.args[2]
                if any(w.op == "+=" and amount in resolve(fn, w.uses) for w in fn.writes):
                    out.append(finding(facts, "fee_on_transfer_credit", fn, c.line,
                                       f"ghi có đúng '{amount}' sau transferFrom, không đo số token thực nhận "
                                       "(sai với token thu phí khi chuyển)", "low"))
    return out


@detector("unprotected_payout", "lap_ghep")
def unprotected_payout(facts: ContractFacts) -> list[Finding]:
    out = []
    for fn in entrypoints(facts):
        if protected(fn):
            continue
        derived = set(fn.param_derived)
        for c in fn.calls:
            if c.function == "transfer" and len(c.args) == 2 and root_name(c.args[0]) in derived \
                    and root_name(c.args[1]) in derived:
                out.append(finding(facts, "unprotected_payout", fn, c.line,
                                   f"ai cũng gọi được: chuyển token cho '{c.args[0]}' với số lượng '{c.args[1]}' "
                                   "lấy từ calldata", seed_actions=["flash_loan", "direct_call"]))
    return out


# ---------------------------------------------------------------- trang_thai
@detector("mapping_struct_delete", "trang_thai")
def mapping_struct_delete(facts: ContractFacts) -> list[Finding]:
    structs = facts.struct_with_mapping
    return [finding(facts, "mapping_struct_delete", fn, w.line,
                    f"delete '{w.var}' (struct có mapping): các trường mapping KHÔNG bị xoá", target_var=w.var)
            for fn in entrypoints(facts) for w in fn.writes
            if w.op == "delete" and any(s in facts.state_vars.get(w.var, "") for s in structs)]


# ---------------------------------------------------------------- quan_tri
@detector("movable_vote_weight", "quan_tri")
def movable_vote_weight(facts: ContractFacts) -> list[Finding]:
    free_exit = {w.var for g in entrypoints(facts) if not set(g.env_reads) & TIME
                 for w in g.writes if w.op == "-=" and is_mapping(facts, w.var)}
    out = []
    for fn in entrypoints(facts):
        for w in fn.writes:
            weights = [u for u in w.uses if u in free_exit and u != w.var]
            if w.op == "+=" and weights:
                out.append(finding(facts, "movable_vote_weight", fn, w.line,
                                   f"cộng '{w.var}' bằng số dư '{weights[0]}' hiện tại, trong khi số dư này rút ra được "
                                   "ngay (cùng token bỏ phiếu nhiều lần)", target_var=w.var))
    return out
