"""Fixture dùng chung cho mọi test: môi trường DeFi tối thiểu trên EVM giả lập titanoboa (lấy từ core.env)."""
from pathlib import Path

import boa
import pytest

from core.dataset import Dataset
from core.env import E18, DeFiEnv  # noqa: F401  (E18 được các file test nhập lại từ đây)

TESTS = Path(__file__).resolve().parent
MOCKS = TESTS / "mocks"
ATTACKERS = TESTS / "dataset" / "attackers"
DATASET = Dataset()


@pytest.fixture(autouse=True)
def isolate():
    """Mỗi test chạy trên một bản sao trạng thái, xong thì quay về (giống snapshot)."""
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


def load_mock(name, *args):
    return boa.load(MOCKS / f"{name}.vy", *args)


def load_dev(group, name, *args):
    """Triển khai dataset/dev/<group>/<name>.vy, ví dụ load_dev("access", "Vuln_Treasury", usdc.address)."""
    return DATASET.load(group, name, *args)


def load_attacker(name, *args):
    """Triển khai tests/dataset/attackers/<name>.vy."""
    return boa.load(ATTACKERS / f"{name}.vy", *args)
