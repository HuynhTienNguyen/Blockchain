"""
Rút trích ContractFacts từ contract Solidity, dựa trên AST compact JSON của solc (`Artifact.ast`).
Cùng ý nghĩa các trường như vyper_facts.py:
    - state_vars      : VariableDeclaration có stateVariable = true (bỏ constant).
    - functions       : FunctionDefinition (constructor → visibility "deploy"); modifier được trải phẳng
                        (nonReentrant → nonreentrant), hàm internal/private được trải phẳng tại chỗ gọi.
    - reads / writes  : Identifier trỏ tới biến trạng thái; ghi = vế trái của Assignment, ++/--, delete;
                        biến cục bộ `storage` trỏ vào biến trạng thái được quy về biến đó (Order storage o = orders[id]).
    - calls           : lời gọi qua kiểu contract/interface (call/staticcall, tự revert → checked);
                        .call/.delegatecall/.staticcall cấp thấp (checked khi biến success được require/if sau đó);
                        .transfer (send_eth, checked), .send (send_eth, không checked).
    - sender_checks   : require/assert/if-revert có msg.sender; auth_vars: msg.sender == x.
    - arithmetic      : BinaryOperation và Assignment op=; trong unchecked { } hoặc solc < 0.8 → "unsafe_*";
                        ép kiểu uintN(...) với N < 256 → "downcast".
"""
from __future__ import annotations

import bisect
import re
from pathlib import Path

from core.compiler import Artifact
from core.static.facts import Arithmetic, ContractFacts, ExternalCall, FunctionFacts, StateWrite

BINOPS = {"/": "div", "*": "mul", "+": "add", "-": "sub", "%": "mod", "**": "pow"}
ENV = {("block", "timestamp"), ("block", "number"), ("msg", "value"), ("tx", "origin"), ("block", "prevrandao")}
GLOBALS = {"msg", "block", "tx", "this", "abi", "require", "assert", "revert", "keccak256", "address", "type"}


def _is(n, *types) -> bool:
    return isinstance(n, dict) and n.get("nodeType") in types


def _children(n):
    for k, v in n.items():
        if k in ("typeDescriptions", "typeName", "argumentTypes"):
            continue
        if isinstance(v, dict) and "nodeType" in v:
            yield v
        elif isinstance(v, list):
            yield from (x for x in v if isinstance(x, dict) and "nodeType" in x)


def _walk(n, skip_calls=False):
    if skip_calls and _is(n, "FunctionCall") and _ext_kind(n):
        return
    yield n
    for c in _children(n):
        yield from _walk(c, skip_calls)


def _type(n) -> str:
    return (n.get("typeDescriptions") or {}).get("typeString") or ""


def expr_str(n) -> str:
    if not isinstance(n, dict):
        return str(n)
    t = n.get("nodeType")
    if t == "Identifier":
        return "self" if n["name"] == "this" else n["name"]
    if t == "MemberAccess":
        return f"{expr_str(n['expression'])}.{n['memberName']}"
    if t == "IndexAccess":
        return f"{expr_str(n['baseExpression'])}[{expr_str(n.get('indexExpression'))}]"
    if t == "Literal":
        return str(n.get("value"))
    if t == "FunctionCall":
        if n.get("kind") == "typeConversion" and len(n["arguments"]) == 1:
            inner = expr_str(n["arguments"][0])
            return inner if inner == "self" else f"{expr_str(n['expression'])}({inner})"
        return f"{expr_str(n['expression'])}({', '.join(expr_str(a) for a in n['arguments'])})"
    if t == "FunctionCallOptions":
        return expr_str(n["expression"])
    if t == "ElementaryTypeNameExpression":
        tn = n.get("typeName")
        return tn.get("name", "?") if isinstance(tn, dict) else str(tn)
    if t == "BinaryOperation":
        return f"({expr_str(n['leftExpression'])} {n['operator']} {expr_str(n['rightExpression'])})"
    if t == "UnaryOperation":
        return f"{n['operator']}{expr_str(n['subExpression'])}"
    if t == "TupleExpression":
        return "(" + ", ".join(expr_str(c) for c in n["components"] if c) + ")"
    if t == "Conditional":
        return f"({expr_str(n['condition'])} ? {expr_str(n['trueExpression'])} : {expr_str(n['falseExpression'])})"
    return t or "?"


def _callee(call: dict) -> dict:
    e = call["expression"]
    return e["expression"] if _is(e, "FunctionCallOptions") else e


def _ext_kind(call: dict) -> str | None:
    """Loại lời gọi ra ngoài của một FunctionCall, hoặc None nếu không phải."""
    if call.get("kind") != "functionCall":
        return None
    e = _callee(call)
    if not _is(e, "MemberAccess"):
        return None
    base_t = _type(e["expression"])
    if base_t.startswith("contract ") or base_t.startswith("library "):
        return "staticcall" if re.search(r"\b(view|pure)\b", _type(e)) else "call"
    if base_t.startswith("address"):
        return {"call": "call", "delegatecall": "delegatecall", "staticcall": "staticcall",
                "transfer": "send_eth", "send": "send_eth"}.get(e["memberName"])
    return None


def _end_src(n: dict) -> str:
    start, length, *_ = n["src"].split(":")
    return f"{int(start) + max(int(length) - 1, 0)}:0:0"


def _int_bits(name: str) -> int | None:
    m = re.fullmatch(r"u?int(\d*)", name or "")
    return (int(m.group(1)) if m.group(1) else 256) if m else None


class _Walker:
    def __init__(self, contract: dict, state: dict[int, str], pre08: bool, source: bytes):
        self.line_starts = [0] + [i + 1 for i, b in enumerate(source) if b == 0x0A]
        self.state = state                                       # id khai báo → tên biến trạng thái
        self.pre08 = pre08
        self.functions = {n["id"]: n for n in contract["nodes"] if _is(n, "FunctionDefinition")}
        self.modifiers = {n["name"]: n for n in contract["nodes"] if _is(n, "ModifierDefinition")}

    # ---- tiện ích
    def line(self, n) -> int:
        """Số dòng từ trường src "offset:độ dài:file" (offset tính theo byte)."""
        try:
            return bisect.bisect_right(self.line_starts, int(n["src"].split(":")[0]))
        except (KeyError, ValueError, AttributeError):
            return 0

    def root(self, n) -> str | None:
        while isinstance(n, dict):
            if _is(n, "Identifier"):
                rid = n.get("referencedDeclaration")
                return self.state.get(rid) or self.alias.get(rid)
            if _is(n, "IndexAccess"):
                n = n["baseExpression"]
            elif _is(n, "MemberAccess"):
                n = n["expression"]
            else:
                return None
        return None

    def names(self, n) -> set[str]:
        out = set()
        if n is None:
            return out
        for x in _walk(n):
            if _is(x, "Identifier") and x["name"] not in GLOBALS:
                out.add(self.state.get(x.get("referencedDeclaration")) or x["name"])
        return out

    # ---- hàm
    def run(self, fn: dict) -> FunctionFacts:
        vis = "deploy" if fn["kind"] == "constructor" else fn["visibility"]
        name = fn["name"] or fn["kind"]
        params = [(p["name"], _type(p)) for p in fn["parameters"]["parameters"]]
        mods = [m["modifierName"]["name"] for m in fn.get("modifiers", [])]
        self.ff = FunctionFacts(name=name, visibility=vis, mutability=fn["stateMutability"], params=params,
                                nonreentrant=any("nonreentrant" in m.lower() for m in mods),
                                line_start=self.line(fn), line_end=self.line({"src": _end_src(fn)}))
        self.ff.param_derived = [p for p, _ in params]
        self.order, self.unchecked = 0, 0
        self.pending: list[tuple[ExternalCall, str]] = []
        self.alias: dict[int, str] = {}
        self.stack = [fn["id"]]
        self.body = fn.get("body")
        pre = [self.modifiers[m] for m in mods if m in self.modifiers]
        if pre:
            self._modifier_chain(pre)
        elif self.body:
            self._stmt(self.body)
        for f in ("reads", "sender_checks", "auth_vars", "env_reads", "param_derived", "internal_calls"):
            setattr(self.ff, f, sorted(set(getattr(self.ff, f)), key=getattr(self.ff, f).index))
        return self.ff

    def _modifier_chain(self, mods):
        self.placeholder = mods[1:]
        self._stmt(mods[0]["body"])

    # ---- câu lệnh
    def _next(self) -> int:
        o = self.order
        self.order += 2
        return o

    def _stmt(self, s):
        if not isinstance(s, dict):
            return
        t = s["nodeType"]
        if t in ("Block", "UncheckedBlock"):
            self.unchecked += t == "UncheckedBlock"
            for x in s["statements"]:
                self._stmt(x)
            self.unchecked -= t == "UncheckedBlock"
            return
        if t == "PlaceholderStatement":
            rest = getattr(self, "placeholder", [])
            if rest:
                self._modifier_chain(rest)
            elif self.body:
                self._stmt(self.body)
            return
        o = self._next()
        if t == "ExpressionStatement":
            self._expr(s["expression"], o)
        elif t == "VariableDeclarationStatement":
            decls = [d for d in s["declarations"] if d]
            names = [d["name"] for d in decls]
            init = s.get("initialValue")
            if init is not None:
                self._expr(init, o, assigned=names[0] if names else "", success_var=names[0] if names else "")
                if self.root(init) is None and self.names(init) & set(self.ff.param_derived):
                    self.ff.param_derived += names
                if len(decls) == 1 and _is(init, "Identifier"):
                    self.ff.local_copies[names[0]] = init["name"]
                for d in decls:
                    if d.get("storageLocation") == "storage" and (r := self.root(init)):
                        self.alias[d["id"]] = r
        elif t == "IfStatement":
            self._expr(s["condition"], o)
            self._mark_checked(s["condition"])
            if any(_is(x, "RevertStatement") or (_is(x, "Identifier") and x["name"] == "revert")
                   for x in _walk(s["trueBody"])):
                self._sender_check(s["condition"])
            self._stmt(s["trueBody"])
            self._stmt(s.get("falseBody"))
        elif t in ("ForStatement", "WhileStatement", "DoWhileStatement"):
            self._stmt(s.get("initializationExpression"))
            self._expr(s.get("condition"), o)
            self._stmt(s["body"])
            self._stmt(s.get("loopExpression"))
        elif t == "Return":
            self._expr(s.get("expression"), o)
        elif t == "EmitStatement":
            self._expr(s["eventCall"], o)
        elif t == "RevertStatement":
            self._expr(s["errorCall"], o)

    def _sender_check(self, cond):
        nodes = list(_walk(cond, skip_calls=True))
        if not any(expr_str(x) == "msg.sender" for x in nodes):
            return
        for x in nodes:
            if r := (self.root(x) if _is(x, "Identifier", "IndexAccess", "MemberAccess") else None):
                self.ff.sender_checks.append(r)
            if _is(x, "BinaryOperation") and x["operator"] in ("==", "!="):
                for a, b in ((x["leftExpression"], x["rightExpression"]), (x["rightExpression"], x["leftExpression"])):
                    if expr_str(a) == "msg.sender" and (r := self.root(b)):
                        self.ff.auth_vars.append(r)

    def _mark_checked(self, cond):
        used = {x["name"] for x in _walk(cond) if _is(x, "Identifier")}
        for call, var in self.pending:
            if var and var in used:
                call.checked = True

    def _arith(self, op: str, line: int, assigned: str, rounds_up=False):
        if op in ("add", "sub", "mul", "pow") and (self.unchecked or self.pre08):
            op = "unsafe_" + op
        self.ff.arithmetic.append(Arithmetic(op=op, rounds_up=rounds_up, line=line, assigned_to=assigned))

    # ---- biểu thức
    def _expr(self, n, o, assigned="", success_var=""):
        if not isinstance(n, dict):
            return
        t = n.get("nodeType")
        line = self.line(n)
        if t == "Identifier":
            if (r := self.state.get(n.get("referencedDeclaration"))):
                self.ff.reads.append(r)
            return
        if t == "MemberAccess":
            base = n["expression"]
            if _is(base, "Identifier") and (base["name"], n["memberName"]) in ENV:
                self.ff.env_reads.append(f"{base['name']}.{n['memberName']}")
            elif n["memberName"] == "balance" and expr_str(base) == "self":
                self.ff.env_reads.append("self.balance")
            self._expr(base, o)
            return
        if t == "Assignment":
            lhs, rhs = n["leftHandSide"], n["rightHandSide"]
            tnames = [c["name"] for c in lhs["components"] if _is(c, "Identifier")] if _is(lhs, "TupleExpression") \
                else [lhs["name"]] if _is(lhs, "Identifier") else []
            target = self.root(lhs) or (tnames[0] if tnames else "")
            self._expr(rhs, o, assigned=target, success_var=tnames[0] if tnames else "")
            if n["operator"] != "=":
                self._expr(lhs, o)
                self._arith(BINOPS[n["operator"][:-1]], line, target)
            for x in _walk(lhs):
                if _is(x, "IndexAccess"):
                    self._expr(x.get("indexExpression"), o)
            if tnames and self.names(rhs) & set(self.ff.param_derived):
                self.ff.param_derived += [x for x in tnames if x not in self.state.values()]
            if r := self.root(lhs):
                self.ff.writes.append(StateWrite(var=r, order=o + 1, line=line, op=n["operator"],
                                                 uses=sorted(self.names(rhs))))
            return
        if t == "UnaryOperation":
            sub = n["subExpression"]
            self._expr(sub, o)
            if n["operator"] in ("++", "--", "delete") and (r := self.root(sub)):
                op = {"++": "+=", "--": "-=", "delete": "delete"}[n["operator"]]
                if op == "delete" and "struct" not in _type(sub):
                    op = "delete_value"                                 # xoá một giá trị, không phải cả struct
                self.ff.writes.append(StateWrite(var=r, order=o + 1, line=line, op=op))
                if op != "delete":
                    self._arith("add" if op == "+=" else "sub", line, r)
            return
        if t == "BinaryOperation":
            op = BINOPS.get(n["operator"])
            if op:
                left = n["leftExpression"]
                rounds_up = op == "div" and _is(left, "BinaryOperation") and left["operator"] == "-" \
                    and expr_str(left["rightExpression"]) == "1" and _is(left["leftExpression"], "BinaryOperation") \
                    and left["leftExpression"]["operator"] == "+"
                self._arith(op, line, assigned, rounds_up)
            self._expr(n["leftExpression"], o, assigned)
            self._expr(n["rightExpression"], o, assigned)
            return
        if t == "FunctionCall":
            self._call(n, o, assigned, success_var)
            return
        for c in _children(n):
            self._expr(c, o, assigned)

    def _call(self, n, o, assigned, success_var):
        args = n.get("arguments", [])
        line = self.line(n)
        callee = _callee(n)
        kind = _ext_kind(n)
        if n.get("kind") == "typeConversion":
            bits = _int_bits(expr_str(n["expression"]))
            if bits is not None and bits < 256:
                self.ff.arithmetic.append(Arithmetic(op="downcast", rounds_up=False, line=line,
                                                     assigned_to=assigned, narrowing=True, bits=bits))
        elif kind:
            member = callee["memberName"]
            opts = n["expression"] if _is(n["expression"], "FunctionCallOptions") else None
            sends = bool(opts and "value" in opts.get("names", [])) or kind == "send_eth"
            low = member in ("call", "delegatecall", "staticcall", "send")
            fname, cargs = member, [expr_str(a) for a in args]
            if member in ("call", "delegatecall", "staticcall"):
                fname, cargs = self._decode_payload(args[0] if args else None)
            elif member == "transfer" and kind == "send_eth":
                fname = ""
            call = ExternalCall(target=expr_str(callee["expression"]), function=fname, kind=kind, sends_value=sends,
                                checked=not low, order=o, line=line, args=cargs, low_level=low)
            self.ff.calls.append(call)
            if low:
                self.pending.append((call, success_var))
        elif _is(callee, "Identifier") and callee["name"] in ("require", "assert"):
            if args:
                self._sender_check(args[0])
                self._mark_checked(args[0])
        elif _is(callee, "Identifier") and callee.get("referencedDeclaration") in self.functions \
                and callee["referencedDeclaration"] not in self.stack:
            for a in args:
                self._expr(a, o, assigned)
            fn = self.functions[callee["referencedDeclaration"]]
            self.ff.internal_calls.append(fn["name"])
            self.stack.append(fn["id"])
            saved = self.body
            self.body = None
            self._stmt(fn.get("body"))
            self.body = saved
            self.stack.pop()
            return
        if kind and _is(callee, "MemberAccess"):
            self._expr(callee["expression"], o)
        elif not kind:
            self._expr(n["expression"], o, assigned)
        if _is(n["expression"], "FunctionCallOptions"):
            for v in n["expression"].get("options", []):
                self._expr(v, o)
        for a in args:
            self._expr(a, o, assigned)

    @staticmethod
    def _decode_payload(data) -> tuple[str, list[str]]:
        """abi.encodeWithSelector(I.f.selector, a, b) / encodeWithSignature("f(..)", …) / encodeCall(I.f, (…))."""
        if not _is(data, "FunctionCall") or not _is(data["expression"], "MemberAccess"):
            return "", []
        how = data["expression"]["memberName"]
        args = data["arguments"]
        if how == "encodeWithSelector" and args:
            m = re.search(r"\.(\w+)\.selector$", expr_str(args[0]))
            return (m.group(1) if m else ""), [expr_str(a) for a in args[1:]]
        if how == "encodeWithSignature" and args:
            m = re.match(r"(\w+)\(", str(args[0].get("value", "")))
            return (m.group(1) if m else ""), [expr_str(a) for a in args[1:]]
        if how == "encodeCall" and len(args) == 2:
            inner = args[1]["components"] if _is(args[1], "TupleExpression") else [args[1]]
            return expr_str(args[0]).split(".")[-1], [expr_str(a) for a in inner if a]
        return "", [expr_str(a) for a in args]


def _int_const(n) -> int | None:
    """solc ghi giá trị của biểu thức hằng trong kiểu: "int_const 604800" (bỏ qua số quá dài bị rút gọn)."""
    t = _type(n)
    if t.startswith("int_const "):
        try:
            return int(t.split(" ", 1)[1])
        except ValueError:
            return None
    return None


def _constants_in(nodes, const_decl: dict) -> list[int]:
    out = []
    for root in nodes:
        for x in _walk(root):
            v = _int_const(x)
            if v is None and _is(x, "Identifier") and x.get("referencedDeclaration") in const_decl:
                v = _int_const(const_decl[x["referencedDeclaration"]] or {})
            if v is not None and v >= 0:
                out.append(v)
    return sorted(set(out))


def extract(art: Artifact) -> ContractFacts:
    contract = next(n for n in art.ast["nodes"] if _is(n, "ContractDefinition") and n["name"] == art.name)
    state: dict[int, str] = {}
    state_vars: dict[str, str] = {}
    structs = []
    for n in contract["nodes"]:
        if _is(n, "VariableDeclaration") and n.get("stateVariable") and n.get("mutability") != "constant":
            state[n["id"]] = n["name"]
            state_vars[n["name"]] = _type(n)
        if _is(n, "StructDefinition") and any(_is(m.get("typeName"), "Mapping") for m in n["members"]):
            structs.append(n["name"])
    major, minor = (int(x) for x in art.compiler_version.split(".")[:2])
    walker = _Walker(contract, state, (major, minor) < (0, 8), Path(art.path).read_bytes())
    fn_nodes = [f for f in contract["nodes"] if _is(f, "FunctionDefinition") and f.get("implemented", True)]
    functions = [walker.run(f) for f in fn_nodes]
    const_decl = {n["id"]: n.get("value") for n in contract["nodes"]
                  if _is(n, "VariableDeclaration") and n.get("mutability") == "constant"}
    by_name = {f["name"] or f["kind"]: f for f in fn_nodes}
    for ff, node in zip(functions, fn_nodes):
        ff.constants = _constants_in([node] + [by_name[c] for c in ff.internal_calls if c in by_name], const_decl)
    return ContractFacts(name=art.name, lang="solidity", path=str(art.path), state_vars=state_vars,
                         functions=functions, compiler=art.compiler_version, struct_with_mapping=structs)
