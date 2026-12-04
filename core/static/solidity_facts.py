"""
Rút trích ContractFacts từ contract Solidity, dựa trên AST của solc (`Artifact.ast`, dạng compact JSON).

Cần làm (chưa cài đặt). Tương ứng với vyper_facts.py:
    - state_vars      : VariableDeclaration có stateVariable = true trong ContractDefinition.
    - functions       : FunctionDefinition; visibility, stateMutability; modifiers (nonReentrant, onlyOwner...).
    - reads / writes  : Identifier/MemberAccess có referencedDeclaration trỏ tới biến trạng thái;
                        ghi = vế trái của Assignment, UnaryOperation ++/--, delete.
    - calls           : FunctionCall có expression là MemberAccess trên kiểu contract/interface (call),
                        .call{value:}/.delegatecall/.staticcall cấp thấp, .transfer/.send (send_eth);
                        `checked` = nằm trong require/assert/if, hoặc là lời gọi cấp cao (tự revert).
    - sender_checks   : require(msg.sender == x) trong thân hàm HOẶC trong modifier được gắn.
    - env_reads       : block.number, block.timestamp, tx.origin, msg.value, address(this).balance.
    - arithmetic      : BinaryOperation /, *, +, -, %; khối unchecked { } đánh dấu "unsafe_*".
    - order           : như bên Vyper; trải phẳng hàm internal/private và thân modifier.

Có thể thay bằng Slither (API Python) nếu tự duyệt AST quá tốn công: chỉ cần chuyển kết quả sang ContractFacts.
"""
from __future__ import annotations

from core.compiler import Artifact
from core.static.facts import ContractFacts


def extract(art: Artifact) -> ContractFacts:
    raise NotImplementedError("core.static.solidity_facts.extract: chưa cài đặt")
