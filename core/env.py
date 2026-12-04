"""
Dựng môi trường DeFi chuẩn trên EVM giả lập titanoboa.
Dùng chung cho: test tay (tests/), fuzzer (core.dynamic), PoC (rq3/poc).
Hạ tầng viết bằng Vyper; contract Solidity dùng lại qua dataset/common/interfaces/*.sol.

    from core.env import DeFiEnv, E18
    env = DeFiEnv.standard()          # WETH, USDC, pool 100 WETH / 200.000 USDC, flash lender 1.000.000 USDC
    env.amm.getSpotPrice()            # 2.000 * E18
"""
from __future__ import annotations

from dataclasses import dataclass

import boa

from core.dataset import Dataset
from core.deploy import deploy

E18 = 10**18
MAX_UINT = 2**256 - 1


@dataclass
class DeFiEnv:
    deployer: str
    weth: object
    usdc: object
    amm: object
    lender: object

    @staticmethod
    def deploy_token(name: str, symbol: str):
        return deploy(Dataset().common_path("ERC20"), name, symbol)

    @staticmethod
    def deploy_amm(weth, usdc, owner, weth_amount: int = 100 * E18, usdc_amount: int = 200_000 * E18):
        """Pool x·y=k có sẵn thanh khoản; mặc định giá spot 2.000 USDC/WETH."""
        pool = deploy(Dataset().common_path("MiniAMM"), weth.address, usdc.address)
        weth.mint(owner, weth_amount)
        usdc.mint(owner, usdc_amount)
        with boa.env.prank(owner):
            weth.approve(pool.address, MAX_UINT)
            usdc.approve(pool.address, MAX_UINT)
            pool.addLiquidity(weth_amount, usdc_amount)
        return pool

    @staticmethod
    def deploy_flash_lender(token, liquidity: int = 1_000_000 * E18):
        fl = deploy(Dataset().common_path("FlashLender"), token.address)
        token.mint(fl.address, liquidity)
        return fl

    @classmethod
    def standard(cls) -> "DeFiEnv":
        deployer = boa.env.eoa
        weth = cls.deploy_token("Wrapped Ether", "WETH")
        usdc = cls.deploy_token("USD Coin", "USDC")
        amm = cls.deploy_amm(weth, usdc, deployer)
        lender = cls.deploy_flash_lender(usdc)
        return cls(deployer, weth, usdc, amm, lender)
