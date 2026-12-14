"""Fixture dùng chung cho mọi test: môi trường DeFi tối thiểu trên EVM giả lập titanoboa (lấy từ core.env)."""
from pathlib import Path
from tempfile import gettempdir

import boa
import boa.interpret
import pytest

from core.dataset import Dataset, resolve_source
from core.deploy import deploy
from core.env import E18, MAX_UINT, DeFiEnv  # noqa: F401  (E18, MAX_UINT được các file test nhập lại từ đây)

TESTS = Path(__file__).resolve().parent
boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))
MOCKS = TESTS / "mocks"
ATTACKERS = TESTS / "dataset" / "attackers"
HELDOUT_ATTACKERS = TESTS / "heldout" / "attackers"
DATASET = Dataset()


@pytest.fixture(autouse=True)
def isolate():
    """
    Mỗi test chạy trên một bản sao trạng thái, xong thì quay về (giống snapshot).
    Xoá dấu vết sha3/sstore của boa (chỉ dùng để in storage khi contract revert): để tích luỹ qua nhiều test,
    boa có thể giải mã nhầm khoá mapping và tự lỗi AttributeError ngay lúc dựng thông báo revert.
    """
    boa.env.sha3_trace = {}
    boa.env.sstore_trace = {}
    with boa.env.anchor():
        yield


@pytest.fixture(scope="session")
def deployer():
    return boa.env.eoa


@pytest.fixture(scope="session")
def alice():
    return boa.env.generate_address("alice")


@pytest.fixture(scope="session")
def attacker():
    return boa.env.generate_address("attacker")


@pytest.fixture(scope="session")
def weth():
    return DeFiEnv.deploy_token("Wrapped Ether", "WETH")


@pytest.fixture(scope="session")
def usdc():
    return DeFiEnv.deploy_token("USD Coin", "USDC")


@pytest.fixture(scope="session")
def amm(weth, usdc, deployer):
    """Pool 100 WETH / 200.000 USDC → giá spot 2.000 USDC/WETH."""
    return DeFiEnv.deploy_amm(weth, usdc, deployer)


@pytest.fixture(scope="session")
def lender(usdc):
    """Flash lender có sẵn 1.000.000 USDC thanh khoản."""
    return DeFiEnv.deploy_flash_lender(usdc)


def load_mock(name, *args, **kwargs):
    """Triển khai tests/mocks/<name>.vy hoặc .sol (name có thể kèm đuôi)."""
    return deploy(resolve_source(MOCKS, name), *args, **kwargs)


def load_dev(group, name, *args, **kwargs):
    """Triển khai dataset/dev/<group>/<name> (.vy hoặc .sol), ví dụ load_dev("access", "Vuln_Treasury", usdc.address)."""
    return DATASET.load(group, name, *args, **kwargs)


def load_attacker(name, *args, **kwargs):
    """Triển khai tests/dataset/attackers/<name> (.vy hoặc .sol)."""
    return deploy(resolve_source(ATTACKERS, name), *args, **kwargs)


def load_heldout(group, name, *args, **kwargs):
    """Triển khai dataset/heldout/<group>/<name> (.vy hoặc .sol)."""
    return DATASET.load(group, name, *args, split="heldout", **kwargs)


def load_heldout_attacker(name, *args, **kwargs):
    """Triển khai tests/heldout/attackers/<name> (.vy hoặc .sol)."""
    return deploy(resolve_source(HELDOUT_ATTACKERS, name), *args, **kwargs)
