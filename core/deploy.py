"""
Triển khai contract Vyper hoặc Solidity lên CÙNG một EVM giả lập titanoboa.

    from core.deploy import deploy
    vault = deploy("tests/mocks/SolVault.sol", usdc.address)     # Solidity
    amm   = deploy("dataset/common/MiniAMM.vy", weth.address, usdc.address)   # Vyper

Hai loại contract gọi lẫn nhau bình thường (cùng một EVM). Đối tượng trả về đều gọi hàm theo
cùng một cách (`c.fn(...)`, `with boa.env.prank(addr): ...`, `boa.reverts(...)`).
Khác biệt duy nhất: contract Vyper (boa.load) xem được biến nội bộ và có traceback theo dòng
mã nguồn; contract Solidity chỉ có giao diện ABI.
"""
from __future__ import annotations

import json
from pathlib import Path

import boa
from boa.util.abi import abi_encode

from core.compiler import compile_contract, lang_of


def deploy(path: str | Path, *args, contract_name: str | None = None, value: int = 0, sender=None):
    """Triển khai file .vy/.sol với tham số constructor `args`."""
    path = Path(path)
    if lang_of(path) == "vyper":
        kwargs = {"value": value}
        if sender is not None:
            kwargs["sender"] = sender
        return boa.load(path, *args, **kwargs)

    art = compile_contract(path, contract_name)
    if not art.bytecode:
        raise ValueError(f"{art.name} là interface/abstract contract, không triển khai được")
    ctor = next((x for x in art.abi if x.get("type") == "constructor"), None)
    types = [_canonical_type(i) for i in ctor["inputs"]] if ctor else []
    if len(args) != len(types):
        raise TypeError(f"{art.name}: constructor cần {len(types)} tham số {types}, nhận {len(args)}")
    encoded = abi_encode(f"({','.join(types)})", tuple(args)) if types else b""
    address, _ = boa.env.deploy_code(bytecode=art.bytecode + encoded, value=value, sender=sender)
    return boa.loads_abi(json.dumps(art.abi), name=art.name).at(address)


def _canonical_type(param: dict) -> str:
    """Kiểu ABI chuẩn, kể cả struct (tuple) lồng nhau, ví dụ '(uint256,address)[]'."""
    t = param["type"]
    if t.startswith("tuple"):
        inner = ",".join(_canonical_type(c) for c in param["components"])
        return f"({inner}){t[len('tuple'):]}"
    return t
