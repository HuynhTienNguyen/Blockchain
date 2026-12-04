"""
Rút trích ContractFacts từ contract Vyper, dựa trên annotated AST (`Artifact.ast`, tức `annotated_ast_dict` của vyper).

Cần làm (chưa cài đặt):
    - state_vars      : các nút VariableDecl ở cấp module.
    - functions       : mỗi FunctionDef; visibility/mutability/@nonreentrant đọc từ decorator_list.
    - reads / writes  : Attribute có value là Name "self" (self.x); ghi = vế trái của Assign/AugAssign.
    - calls           : ExtCall / StaticCall (Vyper 0.4: extcall/staticcall), raw_call, send;
                        `checked` = lời gọi nằm trong assert, hoặc raw_call(revert_on_failure=True mặc định).
    - sender_checks   : Assert có so sánh msg.sender với self.<biến>.
    - env_reads       : Attribute block.number / block.timestamp / tx.origin / msg.value, self.balance.
    - arithmetic      : BinOp (FloorDiv, Mult, ...); gọi unsafe_add/...; nhận mẫu (a + b - 1) // b là làm tròn lên.
    - order           : đánh số câu lệnh theo thứ tự trong thân hàm; trải phẳng lời gọi hàm @internal (self._f()).

Xem nhanh AST của một file:  vyper -f annotated_ast dataset/common/MiniAMM.vy
"""
from __future__ import annotations

from core.compiler import Artifact
from core.static.facts import ContractFacts


def extract(art: Artifact) -> ContractFacts:
    raise NotImplementedError("core.static.vyper_facts.extract: chưa cài đặt")
