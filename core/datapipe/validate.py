"""
Bước 4 – Kiểm định: kiểm tra toàn bộ dataset và kiểm chứng nhãn bằng test tấn công.

    python -m core.datapipe validate               # kiểm tra tĩnh (lược đồ, cặp, biên dịch, ABI, catalog, rò rỉ...)
    python -m core.datapipe validate --run-tests   # + chạy test tấn công để kiểm chứng từng nhãn

Kết quả: dataset/reports/validation.{md,json}. Lỗi (error) làm pipeline dừng; cảnh báo (warning) chỉ để xem lại.
Danh sách kiểm tra (mã ở cột `check` của báo cáo) – mô tả chi tiết trong dataset/METHODS.md:
    K1 lược đồ labels.csv        K2 file chưa có nhãn          K3 cặp Vuln/Fixed và nhất quán nhãn
    K4 biên dịch                 K5 cùng chữ ký hàm Vuln/Fixed K6 dấu FIX + độ lệch Vuln/Fixed
    K7 hàm lỗi tồn tại           K8 khớp catalog               K9 rò rỉ dev ↔ heldout
    K10 còn TODO                 K11 có file test, test pass → nhãn được kiểm chứng
"""
from __future__ import annotations

import csv
import difflib
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path

from core.compiler import SUFFIXES, compile_contract
from core.dataset import FIXED_PREFIX, RQ1_CLASSES, VULN_PREFIX, ContractEntry, Dataset
from core.datapipe.catalog import COLUMNS as CATALOG_COLUMNS
from core.datapipe.catalog import DECISIONS, PORT_KINDS, dataset_files, read_catalog
from core.datapipe.layout import (FIX_MARKERS, LABEL_COLUMNS, ROLES, SPLITS, T_EXPLOIT_FIXED, T_EXPLOIT_VULN,
                                  T_NORMAL, Layout, pair_key)

MAX_FIX_DIFF_LINES = 15
NEAR_DUP_RATIO = 0.9
_TODO = re.compile(r"\bTODO\b|NotImplementedError")


@dataclass
class Issue:
    level: str          # "error" | "warning"
    check: str          # K1..K11
    file: str
    message: str


@dataclass
class EntryStatus:
    split: str
    file: str
    role: str
    lang: str
    vulnerable: bool
    rq1_classes: list[str]
    compiled: bool = False
    compiler: str = ""
    functions: list[str] = field(default_factory=list)
    sha256: str = ""
    verified: bool | None = None          # None = chưa chạy test / không áp dụng (support)
    tests: dict[str, str] = field(default_factory=dict)


@dataclass
class ValidationResult:
    issues: list[Issue] = field(default_factory=list)
    entries: dict[str, EntryStatus] = field(default_factory=dict)   # khoá "<split>/<file>"
    ran_tests: bool = False

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def err(self, check: str, file: str, msg: str) -> None:
        self.issues.append(Issue("error", check, file, msg))

    def warn(self, check: str, file: str, msg: str) -> None:
        self.issues.append(Issue("warning", check, file, msg))

    def to_dict(self) -> dict:
        return {"ok": self.ok, "ran_tests": self.ran_tests,
                "n_errors": len(self.errors), "n_warnings": len(self.warnings),
                "issues": [asdict(i) for i in self.issues],
                "entries": {k: asdict(v) for k, v in sorted(self.entries.items())}}


def sha256_file(path: Path) -> str:
    # Tracked files are text; Git may check them out with CRLF on Windows.
    # Hash the canonical LF form so the frozen manifest is portable.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def abi_signatures(abi: list) -> list[str]:
    """Chữ ký hàm dạng 'name(type,...)' + 'constructor(...)', sắp xếp."""
    def sig(x):
        return f"{x.get('name', x['type'])}({','.join(i['type'] for i in x.get('inputs', []))})"
    return sorted(sig(x) for x in abi if x.get("type") in ("function", "constructor"))


# ======================================================================= các bước kiểm tra
def validate(layout: Layout = Layout(), run_tests: bool = False) -> ValidationResult:
    res = ValidationResult()
    ds = Dataset(layout.dataset)
    rows = _check_schema(layout, res)                                  # K1
    entries = [e for e in ds.entries() if (e.split, e.file) in rows]
    for e in entries:
        res.entries[f"{e.split}/{e.file}"] = EntryStatus(e.split, e.file, e.role, _lang(e.file), e.vulnerable,
                                                         e.rq1_classes)
    _check_unlabeled(layout, ds, rows, res)                            # K2
    _check_pairs(entries, res)                                         # K3
    _check_compile(layout, ds, entries, res)                           # K4 (+ sha256)
    _check_abi_and_fix(entries, res)                                   # K5, K6
    _check_vuln_function(entries, res)                                 # K7
    _check_catalog(layout, entries, res)                               # K8
    _check_leakage(layout, entries, res)                               # K9
    _check_todo(layout, res)                                           # K10
    _check_tests(layout, entries, res, run_tests)                      # K11
    return res


def _lang(file: str) -> str:
    return {".vy": "vyper", ".sol": "solidity"}.get(Path(file).suffix, "?")


def _check_schema(layout: Layout, res: ValidationResult) -> set[tuple[str, str]]:
    """K1. Trả về tập (split, file) của các dòng hợp lệ để các bước sau dùng."""
    if not layout.labels.exists():
        res.err("K1", "labels.csv", "không có file nhãn")
        return set()
    with layout.labels.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        rows = list(reader)
    missing = [c for c in LABEL_COLUMNS if c not in header]
    if missing:
        res.err("K1", "labels.csv", f"thiếu cột {missing}")
        return set()
    if extra := [c for c in header if c not in LABEL_COLUMNS]:
        res.warn("K1", "labels.csv", f"cột lạ {extra}")

    good, seen = set(), set()
    for n, r in enumerate(rows, start=2):
        r = {k: (v or "").strip() for k, v in r.items()}
        file, split, role = r["file"], r["split"], r["role"] or "sample"
        where = f"labels.csv:{n} {file}"
        problems = []
        if split not in SPLITS:
            problems.append(f"split '{split}' không thuộc {SPLITS}")
        if role not in ROLES:
            problems.append(f"role '{role}' không thuộc {ROLES}")
        if r["vulnerable"] not in ("0", "1"):
            problems.append(f"vulnerable '{r['vulnerable']}' phải là 0/1")
        if Path(file).suffix not in SUFFIXES:
            problems.append("đuôi file phải là .vy/.sol")
        if not file or Path(file).parts[0] != r["group"]:
            problems.append(f"group '{r['group']}' phải là thư mục đầu của file")
        classes = [c for c in r["rq1_classes"].split(";") if c.strip()]
        if bad := [c for c in classes if c.strip() not in RQ1_CLASSES]:
            problems.append(f"lớp RQ1 lạ {bad}")
        if role == "sample" and not classes:
            problems.append("mẫu phải có ít nhất một lớp RQ1")
        if role == "support" and (r["vulnerable"] != "0" or r["vuln_function"]):
            problems.append("contract support phải có vulnerable=0 và không có vuln_function")
        if role == "sample" and not r["description"]:
            problems.append("thiếu description (mô tả lỗi / bất biến)")
        if role == "sample" and not r["source"]:
            problems.append("thiếu source")
        if split in SPLITS and not (layout.dataset / split / file).exists():
            problems.append("file không tồn tại")
        if (split, file) in seen:
            problems.append("dòng trùng")
        seen.add((split, file))
        for p in problems:
            res.err("K1", where, p)
        if not problems:
            good.add((split, file))
    return good


def _check_unlabeled(layout: Layout, ds: Dataset, rows: set, res: ValidationResult) -> None:
    for split in SPLITS:
        if not (layout.dataset / split).exists():
            continue
        for p in ds.files(split):
            rel = p.relative_to(layout.dataset / split).as_posix()
            if (split, rel) not in rows:
                res.err("K2", f"{split}/{rel}", "file chưa có nhãn hợp lệ trong labels.csv")


def _check_pairs(entries: list[ContractEntry], res: ValidationResult) -> None:
    by_key: dict[tuple[str, str], dict[str, ContractEntry]] = {}
    for e in entries:
        if e.role == "support":
            continue
        key = e.pair_key
        where = f"{e.split}/{e.file}"
        if key is None:
            res.err("K3", where, f"mẫu phải bắt đầu bằng {VULN_PREFIX} hoặc {FIXED_PREFIX} (hoặc đặt role=support)")
            continue
        kind = "vuln" if e.name.startswith(VULN_PREFIX) else "fixed"
        if kind == "vuln" and (not e.vulnerable or not e.vuln_function):
            res.err("K3", where, "bản Vuln_ phải có vulnerable=1 và vuln_function")
        if kind == "fixed" and (e.vulnerable or e.vuln_function):
            res.err("K3", where, "bản Fixed_ phải có vulnerable=0 và vuln_function rỗng")
        by_key.setdefault((e.split, key), {})[kind] = e
    for (split, key), d in sorted(by_key.items()):
        if "vuln" not in d:
            res.err("K3", f"{split}/{key}", "có Fixed_ nhưng thiếu Vuln_")
        elif "fixed" not in d and split == "dev":
            res.err("K3", f"{split}/{key}", "tập dev: thiếu bản Fixed_")
        if {"vuln", "fixed"} <= d.keys() and d["vuln"].rq1_classes != d["fixed"].rq1_classes:
            res.warn("K3", f"{split}/{key}", "rq1_classes của Vuln và Fixed khác nhau")


def _check_compile(layout: Layout, ds: Dataset, entries: list[ContractEntry], res: ValidationResult) -> None:
    for p in sorted(p for p in ds.common_dir.rglob("*") if p.suffix in SUFFIXES):
        try:
            compile_contract(p)
        except Exception as ex:  # noqa: BLE001 – báo mọi lỗi biên dịch
            res.err("K4", p.relative_to(layout.dataset).as_posix(), f"không biên dịch được: {_short(ex)}")
    for e in entries:
        st = res.entries[f"{e.split}/{e.file}"]
        st.sha256 = sha256_file(e.path)
        try:
            art = compile_contract(e.path)
        except Exception as ex:  # noqa: BLE001
            res.err("K4", f"{e.split}/{e.file}", f"không biên dịch được: {_short(ex)}")
            continue
        st.compiled, st.compiler, st.functions = True, f"{art.lang} {art.compiler_version}", abi_signatures(art.abi)


def _pairs(entries: list[ContractEntry]) -> list[tuple[ContractEntry, ContractEntry]]:
    d: dict[tuple[str, str], dict[str, ContractEntry]] = {}
    for e in entries:
        if e.role == "sample" and e.pair_key:
            d.setdefault((e.split, e.pair_key), {})["vuln" if e.name.startswith(VULN_PREFIX) else "fixed"] = e
    return [(x["vuln"], x["fixed"]) for x in d.values() if {"vuln", "fixed"} <= x.keys()]


def _check_abi_and_fix(entries: list[ContractEntry], res: ValidationResult) -> None:
    for v, f in _pairs(entries):
        sv, sf = res.entries[f"{v.split}/{v.file}"], res.entries[f"{f.split}/{f.file}"]
        if sv.compiled and sf.compiled and sv.functions != sf.functions:
            only_v = sorted(set(sv.functions) - set(sf.functions))
            only_f = sorted(set(sf.functions) - set(sv.functions))
            res.err("K5", f"{f.split}/{f.file}", f"khác chữ ký hàm với bản Vuln: chỉ Vuln {only_v}, chỉ Fixed {only_f}")
        text_f = f.path.read_text(encoding="utf-8")
        if not any(m in text_f for m in FIX_MARKERS):
            res.err("K6", f"{f.split}/{f.file}", f"thiếu dấu {' / '.join(FIX_MARKERS)} tại chỗ sửa")
        changed = _changed_lines(v.path.read_text(encoding="utf-8"), text_f)
        if changed > MAX_FIX_DIFF_LINES:
            res.warn("K6", f"{f.split}/{f.file}", f"lệch {changed} dòng so với bản Vuln (> {MAX_FIX_DIFF_LINES})")


def _code_lines(text: str) -> list[str]:
    """Bỏ dòng trống, comment và docstring để so độ lệch thực chất giữa Vuln/Fixed."""
    out, in_doc = [], False
    for line in text.splitlines():
        s = line.strip()
        if in_doc:
            if '"""' in s:
                in_doc = False
            continue
        if s.startswith('"""'):
            in_doc = s.count('"""') == 1          # mở docstring nhiều dòng; '"""một dòng"""' thì bỏ luôn
            continue
        if not s or s.startswith(("#", "//", "/*", "*")):
            continue
        out.append(s)
    return out


def _changed_lines(a: str, b: str) -> int:
    diff = difflib.unified_diff(_code_lines(a), _code_lines(b), lineterm="", n=0)
    return sum(1 for d in diff if d[:1] in "+-" and not d.startswith(("+++", "---")))


def _check_vuln_function(entries: list[ContractEntry], res: ValidationResult) -> None:
    for e in entries:
        if not e.vuln_function:
            continue
        text = e.path.read_text(encoding="utf-8")
        for fn in (x.strip() for x in e.vuln_function.split(";") if x.strip()):
            if not re.search(rf"\b(def|function)\s+{re.escape(fn)}\s*\(", text):
                res.err("K7", f"{e.split}/{e.file}", f"vuln_function '{fn}' không có trong mã nguồn")


def _check_catalog(layout: Layout, entries: list[ContractEntry], res: ValidationResult) -> None:
    rows = read_catalog(layout)
    if layout.catalog.exists():
        with layout.catalog.open(newline="", encoding="utf-8") as f:
            header = csv.DictReader(f).fieldnames or []
        if missing := [c for c in CATALOG_COLUMNS if c not in header]:
            res.err("K8", "catalog/candidates.csv", f"thiếu cột {missing}")
    listed: dict[str, str] = {}
    for r in rows:
        where = f"catalog {r['source_id']}:{r['path']}"
        dec = r["decision"]
        if not dec:
            res.err("K8", where, "chưa có quyết định sàng lọc (decision)")
            continue
        if dec not in DECISIONS:
            res.err("K8", where, f"decision '{dec}' không thuộc {DECISIONS}")
        if not r["reason"]:
            res.err("K8", where, "thiếu lý do (reason)")
        if bad := [c for c in ("c1_logic", "c2_self_contained", "c3_short", "c4_fixable") if r[c] not in ("y", "n")]:
            res.err("K8", where, f"tiêu chí {bad} phải là y/n")
        if r["port_kind"] not in PORT_KINDS:
            res.err("K8", where, f"port_kind '{r['port_kind']}' không thuộc {PORT_KINDS}")
        files = dataset_files(r)
        if dec in ("dev", "heldout"):
            if not files:
                res.err("K8", where, "được chọn nhưng chưa có dataset_file")
            if not r["port_kind"]:
                res.err("K8", where, "được chọn nhưng thiếu port_kind")
        elif files:
            res.err("K8", where, "bị loại nhưng vẫn có dataset_file")
        for x in files:
            if x in listed:
                res.err("K8", where, f"{x} đã thuộc dòng catalog khác ({listed[x]})")
            listed[x] = where
            if x.split("/", 1)[0] != dec:
                res.err("K8", where, f"{x} nằm ở split khác với decision '{dec}'")
    labeled = {f"{e.split}/{e.file}" for e in entries}
    for x in sorted(labeled - listed.keys()):
        res.err("K8", x, "không có dòng catalog nào ghi nguồn gốc của file này (cột dataset_file)")
    for x in sorted(listed.keys() - labeled):
        res.err("K8", listed[x], f"dataset_file {x} không có trong labels.csv")


def _check_leakage(layout: Layout, entries: list[ContractEntry], res: ValidationResult) -> None:
    dev = [e for e in entries if e.split == "dev"]
    held = [e for e in entries if e.split == "heldout"]
    texts = {id(e): e.path.read_text(encoding="utf-8") for e in dev + held}
    for h in held:
        for d in dev:
            if Path(h.file).suffix != Path(d.file).suffix:
                continue
            a, b = texts[id(h)], texts[id(d)]
            if a == b:
                res.err("K9", f"heldout/{h.file}", f"trùng y hệt dev/{d.file}")
                continue
            sm = difflib.SequenceMatcher(None, _code_lines(a), _code_lines(b), autojunk=False)
            if sm.quick_ratio() > NEAR_DUP_RATIO and sm.ratio() > NEAR_DUP_RATIO:
                res.err("K9", f"heldout/{h.file}", f"gần trùng dev/{d.file} (tỉ lệ {sm.ratio():.2f})")
    if held and layout.core.exists():
        names = {Path(h.file).stem for h in held}
        for p in layout.core.rglob("*.py"):
            text = p.read_text(encoding="utf-8")
            for n in names:
                if re.search(rf"\b{re.escape(n)}\b", text):
                    res.err("K9", p.relative_to(layout.root).as_posix(), f"công cụ nhắc tới contract heldout {n}")


def _check_todo(layout: Layout, res: ValidationResult) -> None:
    roots = [layout.dataset / d for d in ("common", *SPLITS)] + [layout.tests_dir(s) for s in SPLITS]
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if p.suffix in (*SUFFIXES, ".py") and p.is_file():
                for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                    if _TODO.search(line):
                        res.err("K10", f"{p.relative_to(layout.root).as_posix()}:{n}", "còn TODO / NotImplementedError")
                        break


# ======================================================================= K11: test tấn công
def required_tests(e: ContractEntry) -> list[tuple[str, str | None]]:
    """(tên test, tên contract phải có trong id tham số hoặc None) mà một nhãn cần pass để được kiểm chứng."""
    if e.name.startswith(VULN_PREFIX):
        return [(T_NORMAL, e.name), (T_EXPLOIT_VULN, None)]
    return [(T_NORMAL, e.name), (T_EXPLOIT_FIXED, None)]


def _check_tests(layout: Layout, entries: list[ContractEntry], res: ValidationResult, run: bool) -> None:
    files: dict[Path, list[ContractEntry]] = {}
    for e in entries:
        if e.role != "sample" or not e.pair_key:
            continue
        tf = layout.test_file(e.pair_key, e.split)
        if not tf.exists():
            res.err("K11", f"{e.split}/{e.file}", f"thiếu file test {tf.relative_to(layout.root).as_posix()}")
            continue
        files.setdefault(tf, []).append(e)
    if not run or not files:
        return
    res.ran_tests = True
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "junit.xml"
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             f"--rootdir={layout.root}", f"--junitxml={xml}",
             *[str(p) for p in sorted(files)]],
            cwd=layout.root, capture_output=True, text=True,
        )
        if not xml.exists():
            res.err("K11", "pytest", f"không chạy được pytest:\n{proc.stdout[-2000:]}{proc.stderr[-2000:]}")
            return
        outcomes = parse_junit(xml, layout.root)
    apply_test_outcomes(outcomes, files, layout, res)


def parse_junit(xml: Path, root: Path) -> dict[str, dict[str, str]]:
    """{đường dẫn file test tương đối: {tên test kèm tham số: 'passed'|'failed'|'error'|'skipped'}}."""
    out: dict[str, dict[str, str]] = {}
    for tc in ET.parse(xml).getroot().iter("testcase"):
        path = tc.get("classname", "").replace(".", "/") + ".py"
        outcome = "passed"
        for child, name in (("failure", "failed"), ("error", "error"), ("skipped", "skipped")):
            if tc.find(child) is not None:
                outcome = name
        out.setdefault(path, {})[tc.get("name", "")] = outcome
    return out


def apply_test_outcomes(outcomes: dict[str, dict[str, str]], files: dict[Path, list[ContractEntry]],
                        layout: Layout, res: ValidationResult) -> None:
    for tf, ents in files.items():
        rel = tf.relative_to(layout.root).as_posix()
        results = outcomes.get(rel, {})
        bad = {n: o for n, o in results.items() if o != "passed"}
        for e in ents:
            st = res.entries[f"{e.split}/{e.file}"]
            st.tests = {n: o for n, o in results.items()}
            missing = []
            for test, param in required_tests(e):
                cases = [n for n in results if n == test or n.startswith(f"{test}[")]
                if param is not None and any("[" in n for n in cases):
                    cases = [n for n in cases if param in n]
                if not cases:
                    missing.append(test + (f"[{param}]" if param else ""))
            st.verified = not missing and not bad and bool(results)
            if missing:
                res.err("K11", f"{e.split}/{e.file}", f"{rel} thiếu test bắt buộc {missing}")
            if bad:
                res.err("K11", f"{e.split}/{e.file}", f"{rel} có test không pass: {bad}")
            if not results:
                res.err("K11", f"{e.split}/{e.file}", f"{rel} không thu được kết quả test nào")


# ======================================================================= báo cáo
def write_report(res: ValidationResult, layout: Layout = Layout()) -> tuple[Path, Path]:
    layout.reports.mkdir(parents=True, exist_ok=True)
    pj, pm = layout.reports / "validation.json", layout.reports / "validation.md"
    pj.write_text(json.dumps(res.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    samples = [s for s in res.entries.values() if s.role == "sample"]
    lines = [
        "# Báo cáo kiểm định dataset",
        "",
        "Sinh tự động bởi `python -m core.datapipe validate"
        + (" --run-tests`" if res.ran_tests else "`") + ". Định nghĩa các kiểm tra: `dataset/METHODS.md`.",
        "",
        f"- Kết quả: **{'ĐẠT' if res.ok else 'KHÔNG ĐẠT'}** – {len(res.errors)} lỗi, {len(res.warnings)} cảnh báo",
        f"- Số file có nhãn: {len(res.entries)} ({len(samples)} mẫu, {len(res.entries) - len(samples)} support)",
        f"- Biên dịch được: {sum(s.compiled for s in res.entries.values())}/{len(res.entries)}",
        f"- Nhãn đã kiểm chứng bằng test: "
        + (f"{sum(bool(s.verified) for s in samples)}/{len(samples)}" if res.ran_tests else "chưa chạy (--run-tests)"),
        "",
    ]
    if res.issues:
        lines += ["## Vấn đề", "", "| Mức | Kiểm tra | Vị trí | Nội dung |", "|---|---|---|---|"]
        for i in sorted(res.issues, key=lambda i: (i.level != "error", i.check, i.file)):
            lines.append(f"| {i.level} | {i.check} | `{i.file}` | {i.message.replace('|', '/')} |")
        lines.append("")
    lines += ["## Từng file", "", "| Split | File | Vai trò | Ngôn ngữ | Có lỗi | Lớp RQ1 | Biên dịch | Kiểm chứng |",
              "|---|---|---|---|---|---|---|---|"]
    for k, s in sorted(res.entries.items()):
        ver = "–" if s.verified is None else ("✅" if s.verified else "❌")
        lines.append(f"| {s.split} | `{s.file}` | {s.role} | {s.lang} | {int(s.vulnerable)} | "
                     f"{', '.join(s.rq1_classes)} | {s.compiler if s.compiled else '❌'} | {ver} |")
    pm.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pj, pm


def _short(ex: Exception) -> str:
    s = str(ex).strip().splitlines()
    return (s[0] if s else type(ex).__name__)[:200]
