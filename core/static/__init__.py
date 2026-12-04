"""
Phân tích tĩnh cho cả Vyper và Solidity.

    from core.static import analyze
    report = analyze("dataset/dev/access/Vuln_Treasury.vy")    # → StaticReport (xem findings.py)
    report.save("rq1/results/tmp/Vuln_Treasury.findings.json")

Luồng: compile_contract → <ngôn ngữ>_facts.extract → detectors.run_all → StaticReport.
"""
from __future__ import annotations

import time
from pathlib import Path

from core.compiler import compile_contract
from core.static import detectors, solidity_facts, vyper_facts
from core.static.facts import ContractFacts
from core.static.findings import Finding, StaticReport

EXTRACTORS = {"vyper": vyper_facts.extract, "solidity": solidity_facts.extract}


def extract_facts(path: str | Path, contract_name: str | None = None) -> ContractFacts:
    art = compile_contract(path, contract_name)
    return EXTRACTORS[art.lang](art)


def analyze(path: str | Path, contract_name: str | None = None, only: list[str] | None = None) -> StaticReport:
    t0 = time.perf_counter()
    facts = extract_facts(path, contract_name)
    findings = detectors.run_all(facts, only)
    return StaticReport(contract=facts.name, lang=facts.lang, path=str(path), facts=facts,
                        findings=findings, elapsed_s=time.perf_counter() - t0)


__all__ = ["analyze", "extract_facts", "ContractFacts", "Finding", "StaticReport"]
