"""
Định hướng: biến StaticReport (core.static.findings) thành kế hoạch cho fuzzer:
hàm ưu tiên, thứ tự giao dịch, giá trị seed.

Chỉ đọc Finding.hints và ContractFacts, nên không phụ thuộc ngôn ngữ của contract.
"""
from core.guide.fuzzer import COV_CHECKPOINTS, GuidedGenerator, GuidedReport, fuzz_with_guide
from core.guide.plan import GUIDE_MODES, GuidancePlan, GuideFlags, SeqTemplate, build_plan

__all__ = [
    "COV_CHECKPOINTS",
    "GUIDE_MODES",
    "GuidancePlan",
    "GuideFlags",
    "GuidedGenerator",
    "GuidedReport",
    "SeqTemplate",
    "build_plan",
    "fuzz_with_guide",
]
