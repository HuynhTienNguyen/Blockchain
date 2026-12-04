"""Test hạ tầng lai Vyper + Solidity: biên dịch, triển khai, gọi chéo, dataset, định dạng findings.json."""
from pathlib import Path

import boa
import pytest

from core.compiler import compile_contract, lang_of
from core.deploy import deploy
from core.dataset import Dataset, pair_key, resolve_source
from core.static.facts import Arithmetic, ContractFacts, ExternalCall, FunctionFacts, StateWrite
from core.static.findings import Finding, StaticReport
from tests.conftest import E18, MOCKS, load_mock

COMMON = Dataset().common_dir


# ---------- biên dịch ----------
@pytest.mark.parametrize("path, lang, name", [
    (COMMON / "MiniAMM.vy", "vyper", "MiniAMM"),
    (MOCKS / "SolVault.sol", "solidity", "SolVault"),
])
def test_compile_gives_same_artifact_shape(path, lang, name):
    art = compile_contract(path)
    assert (art.lang, art.name) == (lang, name)
    assert art.bytecode and isinstance(art.ast, dict)
    assert any(x.get("type") == "function" for x in art.abi)


def test_solidity_interface_compiles_but_cannot_be_deployed():
    path = COMMON / "interfaces" / "IFlashLender.sol"
    art = compile_contract(path)
    assert art.name == "IFlashLender" and art.bytecode == b""
    with pytest.raises(ValueError):
        deploy(path)


def test_lang_of_rejects_unknown_suffix():
    assert lang_of("a/B.sol") == "solidity" and lang_of("B.vy") == "vyper"
    with pytest.raises(ValueError):
        lang_of("B.rs")


# ---------- triển khai + gọi chéo hai ngôn ngữ ----------
def test_solidity_vault_uses_vyper_token(usdc, alice):
    vault = load_mock("SolVault", usdc.address)
    assert vault.token() == usdc.address
    usdc.mint(alice, 100 * E18)
    with boa.env.prank(alice):
        usdc.approve(vault.address, 100 * E18)
        vault.deposit(60 * E18)
    assert vault.balanceOf(alice) == 60 * E18
    assert usdc.balanceOf(vault.address) == 60 * E18

    with boa.env.prank(alice):
        vault.withdraw(60 * E18)
        with boa.reverts("insufficient"):
            vault.withdraw(1)
    assert usdc.balanceOf(alice) == 100 * E18


def test_solidity_constructor_arg_count_checked(usdc):
    with pytest.raises(TypeError):
        load_mock("SolVault")


# ---------- dataset ----------
def test_pair_key():
    assert pair_key("access/Vuln_Treasury.vy") == "access/Treasury.vy"
    assert pair_key("oracle/Fixed_SpotLending.sol") == "oracle/SpotLending.sol"
    assert pair_key("reentrancy/VaultLender.vy") is None


def test_resolve_source(tmp_path):
    (tmp_path / "A.vy").write_text("")
    (tmp_path / "B.sol").write_text("")
    (tmp_path / "C.vy").write_text("")
    (tmp_path / "C.sol").write_text("")
    assert resolve_source(tmp_path, "A") == tmp_path / "A.vy"
    assert resolve_source(tmp_path, "B") == tmp_path / "B.sol"
    assert resolve_source(tmp_path, "C.sol") == tmp_path / "C.sol"
    with pytest.raises(ValueError):          # có cả .vy lẫn .sol: phải ghi rõ đuôi
        resolve_source(tmp_path, "C")
    with pytest.raises(FileNotFoundError):
        resolve_source(tmp_path, "D")


def test_pairs_by_language(tmp_path):
    root = tmp_path / "dataset"
    (root / "dev").mkdir(parents=True)
    header = "file,group,rq1_classes,vulnerable,vuln_function,description,source,split\n"
    rows = [
        "oracle/Vuln_Lend.vy,oracle,nguon_gia;kinh_te,1,borrow,,,dev",
        "oracle/Fixed_Lend.vy,oracle,nguon_gia;kinh_te,0,,,,dev",
        "oracle/Vuln_Lend.sol,oracle,nguon_gia;kinh_te,1,borrow,,,dev",
        "oracle/Fixed_Lend.sol,oracle,nguon_gia;kinh_te,0,,,,dev",
        "oracle/Vuln_Lonely.sol,oracle,nguon_gia,1,f,,,dev",          # thiếu bản Fixed → không thành cặp
    ]
    (root / "labels.csv").write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    ds = Dataset(root)
    assert set(ds.pairs()) == {"oracle/Lend.vy", "oracle/Lend.sol"}
    assert set(ds.pairs(lang="solidity")) == {"oracle/Lend.sol"}
    vuln, fixed = ds.pairs()["oracle/Lend.sol"]
    assert (vuln.lang, vuln.vulnerable, fixed.vulnerable) == ("solidity", True, False)
    assert vuln.rq1_classes == ["nguon_gia", "kinh_te"]


# ---------- findings.json ----------
def test_static_report_json_roundtrip(tmp_path):
    facts = ContractFacts(
        name="Vuln_X", lang="vyper", path="dataset/dev/g/Vuln_X.vy", state_vars={"owner": "address"},
        functions=[FunctionFacts(
            name="withdraw", visibility="external", mutability="nonpayable", params=[("_amount", "uint256")],
            reads=["balanceOf"], writes=[StateWrite("balanceOf", 2, 30)],
            calls=[ExternalCall("msg.sender", "", "send_eth", True, True, 1, 29)],
            arithmetic=[Arithmetic("div", False, 28)], nonreentrant=True,
        )],
    )
    report = StaticReport("Vuln_X", "vyper", facts.path, facts,
                          [Finding("reentrancy_cei", "trang_thai", "withdraw", 29, "gửi ETH trước khi ghi",
                                   hints={"call_sequence": ["deposit", "withdraw"]})])
    loaded = StaticReport.load(report.save(tmp_path / "r.json"))
    assert loaded == report
    assert loaded.flagged and loaded.facts.function("withdraw").is_entrypoint
