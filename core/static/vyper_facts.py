"""
Rút trích ContractFacts từ contract Vyper, dựa trên annotated AST (`Artifact.ast`, tức `annotated_ast_dict` của vyper).

Duyệt từng hàm theo thứ tự câu lệnh:
    - state_vars      : VariableDecl ở cấp module (bỏ constant).
    - reads / writes  : self.x được đọc; vế trái của Assign/AugAssign có gốc là self.x (kể cả self.m[k].f).
    - calls           : extcall/staticcall (tự revert khi lỗi → checked), raw_call (checked theo revert_on_failure,
                        hoặc khi biến success được assert sau đó), send.
    - sender_checks   : biến trạng thái trong điều kiện assert có msg.sender; auth_vars: msg.sender == self.x.
    - env_reads       : block.timestamp / block.number / msg.value / tx.origin / self.balance.
    - arithmetic      : BinOp, unsafe_*, convert(x, uintN<256) (ép kiểu thu hẹp); (a + b - 1) // b là làm tròn lên.
    - order           : mỗi câu lệnh lấy 2 số (lời gọi trong câu lệnh trước, ghi trạng thái sau);
                        lời gọi self._internal() được trải phẳng tại chỗ.

Xem nhanh AST của một file:  vyper -f annotated_ast dataset/common/MiniAMM.vy
"""
from __future__ import annotations

import re

from core.compiler import Artifact
from core.static.facts import Arithmetic, ContractFacts, ExternalCall, FunctionFacts, StateWrite

ENV_ATTRS = {("block", "timestamp"), ("block", "number"), ("msg", "value"), ("tx", "origin"), ("block", "prevrandao")}
BINOPS = {"FloorDiv": "div", "Div": "div", "Mult": "mul", "Add": "add", "Sub": "sub", "Mod": "mod", "Pow": "pow"}
AUG = {"Add": "+=", "Sub": "-=", "Mult": "*=", "FloorDiv": "/=", "Div": "/=", "Mod": "%="}
UNSAFE = {"unsafe_add": "unsafe_add", "unsafe_sub": "unsafe_sub", "unsafe_mul": "unsafe_mul", "unsafe_div": "unsafe_div"}


# ---------------------------------------------------------------- tiện ích AST
def _is(n, *types) -> bool:
    return isinstance(n, dict) and n.get("ast_type") in types


def _children(n):
    for k, v in n.items():
        if k == "type":
            continue
        if isinstance(v, dict) and "ast_type" in v:
            yield v
        elif isinstance(v, list):
            yield from (x for x in v if isinstance(x, dict) and "ast_type" in x)


def _walk(n):
    yield n
    for c in _children(n):
        yield from _walk(c)


def _walk_no_calls(n):
    if _is(n, "ExtCall", "StaticCall"):
        return
    yield n
    for c in _children(n):
        yield from _walk_no_calls(c)


def expr_str(n) -> str:
    """Biểu diễn chuỗi gọn của một biểu thức (đủ để so khớp, không cần đúng cú pháp tuyệt đối)."""
    if not isinstance(n, dict):
        return str(n)
    t = n.get("ast_type")
    if t == "Name":
        return n["id"]
    if t == "Attribute":
        return f"{expr_str(n['value'])}.{n['attr']}"
    if t == "Subscript":
        return f"{expr_str(n['value'])}[{expr_str(n['slice'])}]"
    if t in ("Int", "Decimal", "Hex", "NameConstant"):
        return str(n["value"])
    if t in ("Str", "Bytes", "HexBytes"):
        return repr(n["value"])
    if t in ("ExtCall", "StaticCall"):
        return expr_str(n["value"])
    if t == "Call":
        return f"{expr_str(n['func'])}({', '.join(expr_str(a) for a in n.get('args', []))})"
    if t == "BinOp":
        return f"({expr_str(n['left'])} {n['op']['ast_type']} {expr_str(n['right'])})"
    if t == "Compare":
        return f"({expr_str(n['left'])} {n['op']['ast_type']} {expr_str(n['right'])})"
    if t == "BoolOp":
        return f" {n['op']['ast_type']} ".join(expr_str(v) for v in n["values"])
    if t == "UnaryOp":
        return f"{n['op']['ast_type']} {expr_str(n['operand'])}"
    if t in ("Tuple", "List"):
        return "(" + ", ".join(expr_str(e) for e in n["elements"]) + ")"
    return t or "?"


def state_root(n, state_vars: set[str]) -> str | None:
    """self.x, self.x[k], self.x[k].f, self.x.address → 'x'."""
    while isinstance(n, dict):
        t = n.get("ast_type")
        if t == "Attribute" and _is(n["value"], "Name") and n["value"]["id"] == "self":
            return n["attr"] if n["attr"] in state_vars else None
        if t in ("Attribute", "Subscript"):
            n = n["value"]
        else:
            return None
    return None


def names_in(n, state_vars: set[str]) -> set[str]:
    """Tên local/tham số và biến trạng thái (gốc) xuất hiện trong biểu thức."""
    out: set[str] = set()
    for x in _walk(n):
        if _is(x, "Name") and x["id"] not in ("self", "msg", "block", "tx", "empty"):
            out.add(x["id"])
        r = state_root(x, state_vars) if _is(x, "Attribute") else None
        if r:
            out.add(r)
    return out


def _int_bits(type_expr) -> int | None:
    m = re.fullmatch(r"u?int(\d+)", expr_str(type_expr))
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- duyệt hàm
class _Walker:
    def __init__(self, state_vars: set[str], functions: dict[str, dict]):
        self.state_vars = state_vars
        self.functions = functions

    def run(self, fn: dict) -> FunctionFacts:
        decos = {expr_str(d) for d in fn.get("decorator_list", [])}
        if "deploy" in decos:
            vis = "deploy"
        elif "internal" in decos:
            vis = "internal"
        else:
            vis = "external"
        mut = next((m for m in ("pure", "view", "payable") if m in decos), "nonpayable")
        params = [(a["arg"], expr_str(a.get("annotation"))) for a in fn["args"]["args"]]
        self.ff = FunctionFacts(name=fn["name"], visibility=vis, mutability=mut, params=params,
                                nonreentrant="nonreentrant" in decos,
                                line_start=fn["lineno"], line_end=fn.get("end_lineno", fn["lineno"]))
        self.ff.param_derived = [p for p, _ in params]
        self.order = 0
        self.pending: list[tuple[ExternalCall, str]] = []     # raw_call chưa kiểm tra + tên biến success
        self.stack = [fn["name"]]
        self._block(fn["body"])
        for f in ("reads", "sender_checks", "auth_vars", "env_reads", "param_derived", "internal_calls"):
            setattr(self.ff, f, sorted(set(getattr(self.ff, f)), key=getattr(self.ff, f).index))
        return self.ff

    # ---- câu lệnh
    def _block(self, stmts):
        for s in stmts:
            self._stmt(s)

    def _next(self) -> int:
        o = self.order
        self.order += 2
        return o

    def _stmt(self, s: dict):
        t = s["ast_type"]
        o = self._next()
        line = s.get("lineno", 0)
        if t in ("Assign", "AugAssign", "AnnAssign"):
            target, value = s["target"], s.get("value")
            tnames = [e["id"] for e in target["elements"]] if _is(target, "Tuple") else \
                [target["id"]] if _is(target, "Name") else []
            assigned = state_root(target, self.state_vars) or (tnames[0] if tnames else "")
            if value is not None:
                self._expr(value, o, line, assigned, success_var=tnames[0] if tnames else "")
            if t == "AugAssign":
                self._expr(target, o, line, assigned)                  # self.x += … cũng đọc self.x
            uses = sorted(names_in(value, self.state_vars)) if value is not None else []
            from_storage = value is not None and state_root(value, self.state_vars) is not None
            if tnames and value is not None and not from_storage and (set(uses) & set(self.ff.param_derived)):
                self.ff.param_derived += tnames
            if _is(target, "Name") and _is(value, "Name"):
                self.ff.local_copies[target["id"]] = value["id"]
            if not _is(target, "Name", "Tuple"):
                self._expr_index(target, o, line)
            root = state_root(target, self.state_vars)
            if root and t != "AnnAssign":
                op = AUG.get(s["op"]["ast_type"], "=") if t == "AugAssign" else "="
                self.ff.writes.append(StateWrite(var=root, order=o + 1, line=line, op=op, uses=uses))
        elif t == "Assert":
            self._expr(s["test"], o, line)
            self._sender_check(s["test"])
            self._mark_checked(s["test"])
        elif t == "If":
            self._expr(s["test"], o, line)
            self._mark_checked(s["test"])
            self._block(s["body"])
            self._block(s.get("orelse", []))
        elif t == "For":
            self._expr(s["iter"], o, line)
            self._block(s["body"])
        elif t in ("Expr", "Return", "Log"):
            if s.get("value") is not None:
                self._expr(s["value"], o, line)
        # Raise / Pass / Break / Continue: không có dữ kiện

    def _expr_index(self, target, o, line):
        """Đọc trong chỉ số của vế trái, ví dụ self.m[self.k] = …"""
        for x in _walk(target):
            if _is(x, "Subscript"):
                self._expr(x["slice"], o, line)

    def _sender_check(self, test):
        """Điều kiện phân quyền: có msg.sender, không tính phần nằm trong lời gọi ngoài (assert extcall f(msg.sender))."""
        nodes = list(_walk_no_calls(test))
        if not any(expr_str(x) == "msg.sender" for x in nodes):
            return
        for x in nodes:
            r = state_root(x, self.state_vars) if _is(x, "Attribute", "Subscript") else None
            if r:
                self.ff.sender_checks.append(r)
            if _is(x, "Compare") and x["op"]["ast_type"] in ("Eq", "NotEq"):
                for a, b in ((x["left"], x["right"]), (x["right"], x["left"])):
                    if expr_str(a) == "msg.sender" and (r := state_root(b, self.state_vars)):
                        self.ff.auth_vars.append(r)

    def _mark_checked(self, test):
        used = {x["id"] for x in _walk(test) if _is(x, "Name")}
        for call, var in self.pending:
            if var and var in used:
                call.checked = True

    # ---- biểu thức
    def _expr(self, n, o, line, assigned="", success_var=""):
        if not isinstance(n, dict):
            return
        t = n.get("ast_type")
        line = n.get("lineno", line)
        if t == "Attribute":
            base = n["value"]
            if _is(base, "Name"):
                if base["id"] == "self" and n["attr"] in self.state_vars:
                    self.ff.reads.append(n["attr"])
                elif (base["id"], n["attr"]) in ENV_ATTRS:
                    self.ff.env_reads.append(f"{base['id']}.{n['attr']}")
                elif base["id"] == "self" and n["attr"] == "balance":
                    self.ff.env_reads.append("self.balance")
            self._expr(base, o, line)
            return
        if t in ("ExtCall", "StaticCall"):
            call = n["value"]
            func = call["func"]
            target = func["value"] if _is(func, "Attribute") else func
            sends = any(k["arg"] == "value" for k in call.get("keywords", []))
            self.ff.calls.append(ExternalCall(
                target=expr_str(target), function=func.get("attr", ""),
                kind="call" if t == "ExtCall" else "staticcall", sends_value=sends, checked=True,
                order=o, line=line, args=[expr_str(a) for a in call.get("args", [])]))
            self._expr(target, o, line)
            for a in call.get("args", []) + [k["value"] for k in call.get("keywords", [])]:
                self._expr(a, o, line)
            return
        if t == "Call":
            self._call(n, o, line, assigned, success_var)
            return
        if t == "BinOp":
            op = BINOPS.get(n["op"]["ast_type"])
            if op:
                rounds_up = op == "div" and _is(n["left"], "BinOp") and n["left"]["op"]["ast_type"] == "Sub" \
                    and expr_str(n["left"]["right"]) == "1" and _is(n["left"]["left"], "BinOp") \
                    and n["left"]["left"]["op"]["ast_type"] == "Add"
                self.ff.arithmetic.append(Arithmetic(op=op, rounds_up=rounds_up, line=line, assigned_to=assigned))
        for c in _children(n):
            self._expr(c, o, line, assigned)

    def _call(self, n, o, line, assigned, success_var):
        func = n["func"]
        args = n.get("args", [])
        kw = {k["arg"]: k["value"] for k in n.get("keywords", [])}
        fname = func.get("id") if _is(func, "Name") else None
        if fname == "raw_call":
            data = args[1] if len(args) > 1 else None
            called, cargs = "", []
            if _is(data, "Call") and expr_str(data["func"]) == "abi_encode":
                cargs = [expr_str(a) for a in data.get("args", [])]
                for k in data.get("keywords", []):
                    if k["arg"] == "method_id":
                        m = re.search(r"'(\w+)\(", expr_str(k["value"]))
                        called = m.group(1) if m else ""
            revert = kw.get("revert_on_failure")
            checked = not (revert is not None and expr_str(revert) == "False")
            call = ExternalCall(target=expr_str(args[0]), function=called, kind="call",
                                sends_value="value" in kw, checked=checked, order=o, line=line,
                                args=cargs, low_level=True)
            self.ff.calls.append(call)
            if not checked:
                self.pending.append((call, success_var))
        elif fname == "send":
            self.ff.calls.append(ExternalCall(target=expr_str(args[0]), function="", kind="send_eth",
                                              sends_value=True, checked=True, order=o, line=line,
                                              args=[expr_str(a) for a in args]))
        elif fname == "convert" and len(args) == 2:
            bits = _int_bits(args[1])
            if bits is not None and bits < 256:
                self.ff.arithmetic.append(Arithmetic(op="downcast", rounds_up=False, line=line,
                                                     assigned_to=assigned, narrowing=True, bits=bits))
        elif fname in UNSAFE:
            self.ff.arithmetic.append(Arithmetic(op=UNSAFE[fname], rounds_up=False, line=line, assigned_to=assigned))
        elif _is(func, "Attribute") and _is(func["value"], "Name") and func["value"]["id"] == "self" \
                and func["attr"] in self.functions and func["attr"] not in self.stack:
            for a in args:
                self._expr(a, o, line, assigned)
            callee = self.functions[func["attr"]]
            self.ff.internal_calls.append(callee["name"])
            self.stack.append(callee["name"])
            self._block(callee["body"])                                # trải phẳng tại chỗ
            self.stack.pop()
            return
        for a in args + list(kw.values()):
            self._expr(a, o, line, assigned)


_FOLD = {"Pow": pow, "Mult": lambda a, b: a * b, "Add": lambda a, b: a + b, "Sub": lambda a, b: a - b,
         "FloorDiv": lambda a, b: a // b if b else None}


def _const_value(n, consts: dict[str, int]) -> int | None:
    """Giá trị của biểu thức hằng đơn giản (literal, hằng module, phép + - * // ** giữa chúng)."""
    if _is(n, "Int"):
        return n["value"]
    if _is(n, "Name") and n["id"] in consts:
        return consts[n["id"]]
    if _is(n, "BinOp") and n["op"]["ast_type"] in _FOLD:
        a, b = _const_value(n["left"], consts), _const_value(n["right"], consts)
        if a is not None and b is not None and not (n["op"]["ast_type"] == "Pow" and b > 256):
            return _FOLD[n["op"]["ast_type"]](a, b)
    return None


def _constants_in(nodes, consts: dict[str, int]) -> list[int]:
    out = []
    for root in nodes:
        for x in _walk(root):
            if _is(x, "Int", "Name", "BinOp"):
                v = _const_value(x, consts)
                if v is not None and v >= 0:
                    out.append(v)
    return sorted(set(out))


def extract(art: Artifact) -> ContractFacts:
    module = art.ast["ast"]
    body = module["body"]
    state_vars = {}
    for n in body:
        if _is(n, "VariableDecl") and not n.get("is_constant"):
            state_vars[n["target"]["id"]] = expr_str(n["annotation"])
    fns = {n["name"]: n for n in body if _is(n, "FunctionDef")}
    walker = _Walker(set(state_vars), {k: v for k, v in fns.items()
                                       if "internal" in {expr_str(d) for d in v.get("decorator_list", [])}})
    functions = [walker.run(f) for f in fns.values()]
    consts: dict[str, int] = {}
    for n in body:
        if _is(n, "VariableDecl") and n.get("is_constant"):
            v = _const_value(n.get("value"), consts)
            if v is not None:
                consts[n["target"]["id"]] = v
    for ff in functions:
        nodes = [fns[ff.name]] + [fns[c] for c in ff.internal_calls if c in fns]
        ff.constants = _constants_in(nodes, consts)
    return ContractFacts(name=art.name, lang="vyper", path=str(art.path), state_vars=state_vars,
                         functions=functions, compiler=f"vyper-{art.compiler_version}")
