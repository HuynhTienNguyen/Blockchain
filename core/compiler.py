"""
Biên dịch contract Vyper (.vy) và Solidity (.sol) về CÙNG một dạng `Artifact`.

Mọi phần còn lại của công cụ (triển khai, phân tích tĩnh, fuzzer) chỉ làm việc với Artifact,
nên không cần biết contract được viết bằng ngôn ngữ nào:

    from core.compiler import compile_contract
    art = compile_contract("dataset/common/MiniAMM.vy")
    art.lang, art.abi, art.bytecode, art.ast        # ast: annotated AST (Vyper) hoặc AST của solc (Solidity)

Trình biên dịch Solidity (solc) được cài vào thư mục .solc/ của repo (không commit):
    python -m core.compiler install          # cài phiên bản mặc định SOLC_DEFAULT
    python -m core.compiler path/to/X.sol    # biên dịch thử, in tóm tắt
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOLC_DIR = ROOT / ".solc"
SOLC_DEFAULT = "0.8.28"           # phiên bản dùng cho các contract Solidity tự viết trong repo

LANG_BY_SUFFIX = {".vy": "vyper", ".sol": "solidity"}
SUFFIXES = tuple(LANG_BY_SUFFIX)


@dataclass(frozen=True)
class Artifact:
    """Kết quả biên dịch của MỘT contract, giống nhau cho cả hai ngôn ngữ."""
    path: Path                # file nguồn
    name: str                 # tên contract (Vyper: tên file; Solidity: tên khai báo `contract X`)
    lang: str                 # "vyper" | "solidity"
    abi: list                 # ABI dạng JSON đã parse
    bytecode: bytes           # mã triển khai (initcode), CHƯA gắn tham số constructor
    ast: dict                 # Vyper: annotated_ast_dict; Solidity: AST của file nguồn (solc)
    compiler_version: str


def lang_of(path: str | Path) -> str:
    """'vyper' hoặc 'solidity' theo đuôi file."""
    suffix = Path(path).suffix
    if suffix not in LANG_BY_SUFFIX:
        raise ValueError(f"Không nhận ra ngôn ngữ của {path} (chỉ hỗ trợ {', '.join(SUFFIXES)})")
    return LANG_BY_SUFFIX[suffix]


def compile_contract(path: str | Path, contract_name: str | None = None) -> Artifact:
    """Biên dịch một file .vy/.sol. Có cache theo (đường dẫn, thời điểm sửa file)."""
    p = Path(path).resolve()
    return _compile_cached(p, p.stat().st_mtime_ns, contract_name)


@lru_cache(maxsize=None)
def _compile_cached(path: Path, _mtime: int, contract_name: str | None) -> Artifact:
    if lang_of(path) == "vyper":
        return _compile_vyper(path)
    return _compile_solidity(path, contract_name)


# ---------------------------------------------------------------- Vyper
def _compile_vyper(path: Path) -> Artifact:
    import vyper

    out = vyper.compile_code(
        path.read_text(encoding="utf-8"),
        contract_path=str(path),
        output_formats=["abi", "bytecode", "annotated_ast_dict"],
    )
    return Artifact(
        path=path,
        name=path.stem,
        lang="vyper",
        abi=out["abi"],
        bytecode=bytes.fromhex(out["bytecode"].removeprefix("0x")),
        ast=out["annotated_ast_dict"],
        compiler_version=vyper.__version__,
    )


# ---------------------------------------------------------------- Solidity
_PRAGMA = re.compile(r"pragma\s+solidity\s+([^;]+);")


def solc_binary(pragma: str | None = None) -> tuple[Path, str]:
    """
    Chọn (và cài nếu cần) solc khớp với `pragma` (ví dụ "^0.8.20").
    Ưu tiên phiên bản đã cài trong .solc/; chưa có thì cài phiên bản mới nhất khớp pragma.
    """
    # py-solc-x tự kiểm tra bản vừa cài ở thư mục MẶC ĐỊNH (~/.solcx) dù đã truyền solcx_binary_path,
    # nên phải trỏ thư mục mặc định về .solc/ của repo qua biến môi trường.
    os.environ.setdefault("SOLCX_BINARY_PATH", str(SOLC_DIR))
    import solcx
    from solcx.install import get_executable, select_pragma_version

    SOLC_DIR.mkdir(exist_ok=True)
    if pragma is None:
        version = solcx.install_solc(SOLC_DEFAULT, solcx_binary_path=SOLC_DIR)
    else:
        installed = solcx.get_installed_solc_versions(solcx_binary_path=SOLC_DIR)
        version = select_pragma_version(pragma, installed)
        if version is None:
            version = solcx.install_solc_pragma(pragma, solcx_binary_path=SOLC_DIR)
    return get_executable(version, solcx_binary_path=SOLC_DIR), str(version)


def _compile_solidity(path: Path, contract_name: str | None) -> Artifact:
    import solcx

    source = path.read_text(encoding="utf-8")
    m = _PRAGMA.search(source)
    binary, version = solc_binary(m.group(1).strip() if m else None)
    settings = {
        "outputSelection": {"*": {"*": ["abi", "evm.bytecode.object"], "": ["ast"]}},
    }
    vendor_root = ROOT / "rq3" / "dataset" / "vendor"
    if vendor_root.is_dir():
        settings["remappings"] = [
            "@openzeppelin/contracts/=rq3/dataset/vendor/openzeppelin-contracts/contracts/",
            "@openzeppelin/contracts-upgradeable/=rq3/dataset/vendor/openzeppelin-contracts-upgradeable/contracts/",
            "solady/=rq3/dataset/vendor/solady/src/",
            "solmate/=rq3/dataset/vendor/solmate/src/",
            "permit2/=rq3/dataset/vendor/permit2/src/",
            "@uniswap/v3-core/=rq3/dataset/vendor/v3-core/",
            "@uniswap/v3-periphery/=rq3/dataset/vendor/v3-periphery/",
            "forge-std/=rq3/dataset/vendor/forge-std/src/",
        ]

    # Tên đơn vị nguồn = đường dẫn tương đối tới gốc repo, để `import "../../common/IERC20.sol"`
    # được solc tự đọc từ đĩa (base_path = gốc repo).
    try:
        unit = path.relative_to(ROOT).as_posix()
    except ValueError:                       # file nằm ngoài repo (ví dụ thư mục tạm của test)
        unit = path.name
    base = ROOT if unit != path.name else path.parent
    out = solcx.compile_standard(
        {
            "language": "Solidity",
            "sources": {unit: {"content": source}},
            "settings": settings,
        },
        base_path=str(base),
        allow_paths=[str(base)],
        solc_binary=binary,
    )
    errors = [e for e in out.get("errors", []) if e.get("severity") == "error"]
    if errors:
        raise RuntimeError("\n".join(e.get("formattedMessage", e["message"]) for e in errors))

    contracts = out["contracts"][unit]
    name = _pick_solidity_contract(path, contracts, contract_name)
    c = contracts[name]
    return Artifact(
        path=path,
        name=name,
        lang="solidity",
        abi=c["abi"],
        bytecode=bytes.fromhex(c["evm"]["bytecode"]["object"]),
        ast=out["sources"][unit]["ast"],
        compiler_version=version,
    )


def _pick_solidity_contract(path: Path, contracts: dict, wanted: str | None) -> str:
    """Một file .sol có thể chứa nhiều contract/interface: lấy `wanted`, hoặc contract trùng tên file,
    hoặc contract triển khai được duy nhất."""
    if wanted:
        if wanted not in contracts:
            raise KeyError(f"{path.name} không có contract {wanted}; có: {sorted(contracts)}")
        return wanted
    if path.stem in contracts:
        return path.stem
    deployable = [n for n, c in contracts.items() if c["evm"]["bytecode"]["object"]]
    if len(deployable) == 1:
        return deployable[0]
    raise ValueError(f"{path.name} có nhiều contract {deployable}: truyền contract_name, "
                     f"hoặc đặt tên contract chính trùng tên file")


def _main(argv: list[str]) -> None:
    if not argv:
        sys.exit("Dùng: python -m core.compiler install | <file.vy|file.sol>")
    if argv[0] == "install":
        binary, version = solc_binary()
        print(f"solc {version}: {binary}")
        return
    art = compile_contract(argv[0], argv[1] if len(argv) > 1 else None)
    fns = [x["name"] for x in art.abi if x.get("type") == "function"]
    print(json.dumps({"name": art.name, "lang": art.lang, "compiler": art.compiler_version,
                      "bytecode_bytes": len(art.bytecode), "functions": fns}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    _main(sys.argv[1:])
