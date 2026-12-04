"""
Định dạng kết quả của phân tích tĩnh (findings.json), giống nhau cho Vyper và Solidity.

Đây là "hợp đồng" giữa core.static và phần dùng kết quả:
    - rq1/ so Finding với labels.csv (báo đúng / báo nhầm / bỏ sót theo lớp lỗi);
    - core.guide đọc Finding + ContractFacts để định hướng fuzzer (chọn hàm, thứ tự giao dịch, giá trị seed).

    report = StaticReport(...)
    report.save("rq1/results/tmp/Vuln_Treasury.findings.json")
    StaticReport.load(...)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from core.static.facts import ContractFacts

CONFIDENCE = ("low", "medium", "high")


@dataclass
class Finding:
    """Một cảnh báo của một detector."""
    detector: str               # tên detector, ví dụ "missing_access_control"
    rq1_class: str              # mã lớp lỗi (core.dataset.RQ1_CLASSES), ví dụ "ngon_ngu_evm"
    function: str               # hàm bị nghi, so với cột vuln_function của labels.csv
    line: int
    message: str                # giải thích ngắn: vì sao nghi
    confidence: str = "medium"  # "low" | "medium" | "high"
    # Gợi ý cho core.guide, ví dụ {"call_sequence": ["setOwner", "withdrawAll"], "values": {"_amount": [1, 2]}}
    hints: dict = field(default_factory=dict)


@dataclass
class StaticReport:
    contract: str
    lang: str
    path: str
    facts: ContractFacts
    findings: list[Finding] = field(default_factory=list)
    elapsed_s: float = 0.0      # thời gian phân tích (dùng cho RQ2)

    @property
    def flagged(self) -> bool:
        """Contract có bị báo lỗi không (để so với cột vulnerable của labels.csv)."""
        return bool(self.findings)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["facts"] = self.facts.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "StaticReport":
        return cls(
            contract=d["contract"], lang=d["lang"], path=d["path"],
            facts=ContractFacts.from_dict(d["facts"]),
            findings=[Finding(**f) for f in d["findings"]],
            elapsed_s=d.get("elapsed_s", 0.0),
        )

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: str | Path) -> "StaticReport":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
