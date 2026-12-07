"""Smoke checks for the frozen heldout World setups, without attack sequences."""
import json
from pathlib import Path
from tempfile import gettempdir

import boa
import boa.interpret
import pytest

from core.dynamic.fuzzer import baseline_check
from rq3.harnesses import HARNESSES, build_world


PROTOCOL = json.loads((Path(__file__).with_name("evaluation_protocol.json")).read_text(encoding="utf-8"))
boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))


@pytest.mark.parametrize("sample_id", PROTOCOL["sample_ids"])
def test_heldout_world_baseline(sample_id):
    assert sample_id in HARNESSES
    with boa.env.anchor():
        world = build_world(sample_id)
        assert world.target_path.endswith(Path(sample_id).name)
        assert str(world.target.address) in world.abis
        assert all(str(contract.address) in world.abis for contract in world.extras)
        initial = world.holdings(world.attacker_accounts)
        for _ in range(2):
            result = baseline_check(world)
            assert not result.o1 and not result.o2, (sample_id, result)
            assert result.txs == 0
            assert world.holdings(world.attacker_accounts) == initial


@pytest.mark.parametrize("sample_id", PROTOCOL["sample_ids"])
def test_heldout_world_rebuilds_independently(sample_id):
    with boa.env.anchor():
        first = build_world(sample_id)
        snapshot = (first.target.address, first.holdings(first.attacker_accounts),
                    first.holdings(first.victims))
    with boa.env.anchor():
        second = build_world(sample_id)
        assert (second.target.address, second.holdings(second.attacker_accounts),
                second.holdings(second.victims)) == snapshot


def test_unstoppable_ordinary_flash_loan():
    with boa.env.anchor():
        world = build_world("unstoppable/Vuln_UnstoppableVault.vy")
        before = world.tokens["USDC"].contract.balanceOf(world.target.address)
        world.victim_actions[0][1](world)
        assert world.tokens["USDC"].contract.balanceOf(world.target.address) == before
        assert not baseline_check(world).o2
