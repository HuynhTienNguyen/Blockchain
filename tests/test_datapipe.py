"""
Test pipeline dữ liệu (core.datapipe) trên một dataset thu nhỏ dựng trong thư mục tạm:
mỗi kiểm tra K1–K11 có ca đúng và ca sai; đóng băng rồi sửa file → check_ready phải phát hiện.
"""
import csv
import json
import shutil
from pathlib import Path

import pytest

from core.datapipe.catalog import COLUMNS as CAT_COLUMNS
from core.datapipe.catalog import read_catalog, screen, write_catalog
from core.datapipe.coverage import coverage_table
from core.datapipe.layout import LABEL_COLUMNS, Layout, snake
from core.datapipe.manifest import DatasetNotReady, check_ready, freeze
from core.datapipe.validate import apply_test_outcomes, validate
from core.dataset import Dataset

VULN = '''# pragma version 0.4.3
owner: public(address)


@deploy
def __init__():
    self.owner = msg.sender


@external
def setOwner(_new: address):
    self.owner = _new
'''
FIXED = VULN.replace("def setOwner(_new: address):\n",
                     "def setOwner(_new: address):\n    assert msg.sender == self.owner  # FIX: kiểm tra quyền\n")
TEST = '''import boa
import boa.interpret
import pytest
from pathlib import Path
from tempfile import gettempdir

boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))

DEV = Path(__file__).resolve().parents[3] / "dataset" / "dev" / "g"


@pytest.fixture(params=["Vuln_Box", "Fixed_Box"])
def box(request):
    return boa.load(DEV / f"{request.param}.vy")


def test_normal_usage(box):
    box.setOwner(boa.env.eoa)
    assert box.owner() == boa.env.eoa


def test_exploit_vuln():
    b = boa.load(DEV / "Vuln_Box.vy")
    with boa.env.prank(boa.env.generate_address()):
        b.setOwner(boa.env.generate_address())


def test_exploit_fixed():
    b = boa.load(DEV / "Fixed_Box.vy")
    with boa.env.prank(boa.env.generate_address()), boa.reverts():
        b.setOwner(boa.env.generate_address())
'''


def label(file, vulnerable, split="dev", classes="ngon_ngu_evm", fn="setOwner", role="sample"):
    return {"file": file, "group": file.split("/")[0], "rq1_classes": classes, "vulnerable": str(vulnerable),
            "vuln_function": fn if vulnerable else "", "description": "đổi owner không kiểm tra quyền",
            "source": "designed", "split": split, "role": role}


def cat_row(path, files, decision="dev"):
    r = {c: "" for c in CAT_COLUMNS}
    r.update(source_id="designed", path=path, bug_summary="x", rq1_classes="ngon_ngu_evm", c1_logic="y",
             c2_self_contained="y", c3_short="y", c4_fixable="y", decision=decision, reason="test",
             target_lang="vyper", port_kind="designed", dataset_file=";".join(files))
    return r


def write_labels(layout, rows):
    with layout.labels.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LABEL_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def mini(tmp_path) -> Layout:
    """Dataset hợp lệ nhỏ nhất: một cặp Vuln_Box/Fixed_Box + nhãn + catalog + file test."""
    lay = Layout(tmp_path)
    g = lay.dataset / "dev" / "g"
    g.mkdir(parents=True)
    (lay.dataset / "common").mkdir()
    (lay.dataset / "heldout").mkdir()
    (g / "Vuln_Box.vy").write_text(VULN)
    (g / "Fixed_Box.vy").write_text(FIXED)
    write_labels(lay, [label("g/Vuln_Box.vy", 1), label("g/Fixed_Box.vy", 0)])
    write_catalog([cat_row("g/Box", ["dev/g/Vuln_Box.vy", "dev/g/Fixed_Box.vy"])], lay)
    lay.sources.write_text(json.dumps({"sources": []}))
    tf = lay.test_file("g/Box.vy", "dev")
    tf.parent.mkdir(parents=True)
    tf.write_text(TEST)
    return lay


def errors(res, check):
    return [i for i in res.errors if i.check == check]


# ---------- quy ước ----------
def test_naming_conventions(tmp_path):
    lay = Layout(tmp_path)
    assert snake("RoundingVault") == "rounding_vault" and snake("EthVault") == "eth_vault"
    assert lay.test_file("access/Treasury.vy", "dev") == tmp_path / "tests/dataset/access/test_treasury_vy.py"
    assert lay.test_file("oracle/SpotLending.sol", "heldout") == tmp_path / "tests/heldout/oracle/test_spot_lending_sol.py"


def test_valid_mini_dataset_passes(mini):
    res = validate(mini)
    assert res.ok, [(i.check, i.file, i.message) for i in res.errors]
    st = res.entries["dev/g/Vuln_Box.vy"]
    assert st.compiled and st.compiler.startswith("vyper") and "setOwner(address)" in st.functions


# ---------- từng kiểm tra bắt được lỗi ----------
def test_k1_schema(mini):
    write_labels(mini, [label("g/Vuln_Box.vy", 1, classes="khong_co_lop"), label("g/Fixed_Box.vy", 0, split="x")])
    res = validate(mini)
    msgs = " ".join(i.message for i in errors(res, "K1"))
    assert "lớp RQ1 lạ" in msgs and "split" in msgs


def test_k2_unlabeled_file(mini):
    (mini.dataset / "dev" / "g" / "Vuln_Extra.vy").write_text(VULN)
    assert errors(validate(mini), "K2")


def test_k3_missing_fixed_in_dev(mini):
    (mini.dataset / "dev" / "g" / "Fixed_Box.vy").unlink()
    write_labels(mini, [label("g/Vuln_Box.vy", 1)])
    write_catalog([cat_row("g/Box", ["dev/g/Vuln_Box.vy"])], mini)
    assert any("thiếu bản Fixed_" in i.message for i in errors(validate(mini), "K3"))


def test_k4_compile_error(mini):
    (mini.dataset / "dev" / "g" / "Fixed_Box.vy").write_text(FIXED + "\ndef broken(\n")
    assert errors(validate(mini), "K4")


def test_k5_abi_mismatch(mini):
    (mini.dataset / "dev" / "g" / "Fixed_Box.vy").write_text(FIXED + "\n\n@external\ndef extra():\n    pass\n")
    assert errors(validate(mini), "K5")


def test_k6_missing_fix_marker(mini):
    (mini.dataset / "dev" / "g" / "Fixed_Box.vy").write_text(FIXED.replace("# FIX:", "#"))
    assert errors(validate(mini), "K6")


def test_k7_unknown_vuln_function(mini):
    write_labels(mini, [label("g/Vuln_Box.vy", 1, fn="khongCo"), label("g/Fixed_Box.vy", 0)])
    assert errors(validate(mini), "K7")


def test_k8_catalog(mini):
    write_catalog([cat_row("g/Box", ["dev/g/Vuln_Box.vy"])], mini)          # thiếu Fixed trong catalog
    assert any("không có dòng catalog" in i.message for i in errors(validate(mini), "K8"))
    r = cat_row("g/Box", ["dev/g/Vuln_Box.vy", "dev/g/Fixed_Box.vy"])
    r["decision"] = ""
    write_catalog([r], mini)
    assert any("chưa có quyết định" in i.message for i in errors(validate(mini), "K8"))


def test_k9_heldout_leak(mini):
    h = mini.dataset / "heldout" / "g"
    h.mkdir(parents=True)
    shutil.copy(mini.dataset / "dev" / "g" / "Vuln_Box.vy", h / "Vuln_Box2.vy")
    write_labels(mini, [label("g/Vuln_Box.vy", 1), label("g/Fixed_Box.vy", 0),
                        label("g/Vuln_Box2.vy", 1, split="heldout")])
    write_catalog([cat_row("g/Box", ["dev/g/Vuln_Box.vy", "dev/g/Fixed_Box.vy"]),
                   cat_row("g/Box2", ["heldout/g/Vuln_Box2.vy"], decision="heldout")], mini)
    assert any("trùng y hệt" in i.message for i in errors(validate(mini), "K9"))


def test_k10_todo(mini):
    (mini.dataset / "dev" / "g" / "Vuln_Box.vy").write_text(VULN + "\n# TODO viết tiếp\n")
    assert errors(validate(mini), "K10")


def test_k11_missing_test_file(mini):
    mini.test_file("g/Box.vy", "dev").unlink()
    assert errors(validate(mini), "K11")


def test_k11_outcomes_decide_verification(mini):
    res = validate(mini)
    ents = [e for e in Dataset(mini.dataset).entries()]
    tf = mini.test_file("g/Box.vy", "dev")
    rel = tf.relative_to(mini.root).as_posix()
    ok = {"test_normal_usage[Vuln_Box]": "passed", "test_normal_usage[Fixed_Box]": "passed",
          "test_exploit_vuln": "passed", "test_exploit_fixed": "passed"}
    apply_test_outcomes({rel: ok}, {tf: ents}, mini, res)
    assert all(s.verified for s in res.entries.values())

    res = validate(mini)
    apply_test_outcomes({rel: {**ok, "test_exploit_fixed": "failed"}}, {tf: ents}, mini, res)
    assert not res.entries["dev/g/Fixed_Box.vy"].verified and errors(res, "K11")

    res = validate(mini)
    apply_test_outcomes({rel: {k: v for k, v in ok.items() if k != "test_exploit_vuln"}}, {tf: ents}, mini, res)
    assert not res.entries["dev/g/Vuln_Box.vy"].verified


# ---------- chạy thật: test tấn công → đóng băng → sửa file → phát hiện ----------
def test_run_tests_freeze_and_tamper(mini):
    res = validate(mini, run_tests=True)
    assert res.ok and res.ran_tests, [(i.check, i.message) for i in res.errors]
    assert all(s.verified for s in res.entries.values())

    m = freeze(mini)
    assert m["n_samples"] == 2 and m == freeze(mini)            # cùng dữ liệu → cùng manifest
    assert check_ready(mini)["dataset_version"] == m["dataset_version"]
    source = mini.dataset / "dev" / "g" / "Vuln_Box.vy"
    source.write_bytes(source.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert check_ready(mini)["dataset_version"] == m["dataset_version"]  # chỉ đổi xuống dòng
    source.write_text(VULN + "\n# sửa sau khi đóng băng\n")
    with pytest.raises(DatasetNotReady, match="đã bị sửa"):
        check_ready(mini)


def test_freeze_refuses_invalid_dataset(mini):
    (mini.dataset / "dev" / "g" / "Fixed_Box.vy").write_text(FIXED.replace("# FIX:", "#"))
    with pytest.raises(DatasetNotReady):
        freeze(mini)
    assert not mini.manifest.exists()


# ---------- catalog + độ phủ ----------
def test_screen_keeps_manual_columns(mini):
    up = mini.upstream / "src1" / "src" / "test"
    up.mkdir(parents=True)
    (up / "Bug.sol").write_text('pragma solidity ^0.8.0;\nimport "forge-std/Test.sol";\ncontract A { }\n')
    mini.sources.write_text(json.dumps({"sources": [
        {"id": "src1", "url": "", "commit": "", "sparse": [], "unit": "file", "pattern": "src/test/*.sol"}]}))
    screen(mini)
    rows = {r["path"]: r for r in read_catalog(mini)}
    r = rows["src/test/Bug.sol"]
    assert (r["lines"], r["pragma"], r["imports"], r["needs_fork"]) == ("3", "^0.8.0", "forge-std/Test.sol", "n")
    r.update(decision="reject", reason="lý do tay")
    write_catalog(list(rows.values()), mini)
    screen(mini)
    assert {x["path"]: x for x in read_catalog(mini)}["src/test/Bug.sol"]["reason"] == "lý do tay"


def test_coverage_counts(mini):
    table, warnings = coverage_table(mini)
    assert table["ngon_ngu_evm"]["dev_vuln_vyper"] == 1 and table["ngon_ngu_evm"]["dev_fixed"] == 1
    assert any("ngon_ngu_evm" in w for w in warnings)               # 1 < 2 mẫu có lỗi
