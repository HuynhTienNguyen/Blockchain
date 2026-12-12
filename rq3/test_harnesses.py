"""Smoke checks for the frozen heldout World setups, without attack sequences."""
import json
import random
from pathlib import Path
from tempfile import gettempdir

import boa
import boa.interpret
import pytest
from eth_abi import decode

from core.dynamic.action_codec import decode_actions, encode_actions
from core.dynamic.fuzzer import Ctx, Executor, Generator, baseline_check
from core.dynamic.harnesses import build_world as build_dev_world
from core.guide.fuzzer import GuidedGenerator
from core.guide.plan import GUIDE_MODES, GuidancePlan
from rq3.poc_schema import build_poc_artifact
from rq3.replay import availability_loss_invariant, replay_poc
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
            assert not result.o1 and not result.o2 and not result.o3, (sample_id, result)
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
        baseline = baseline_check(world)
        assert baseline.availability_before["ordinary_flash_loan"]
        assert baseline.availability_after["ordinary_flash_loan"]
        before = world.tokens["USDC"].contract.balanceOf(world.target.address)
        world.victim_actions[0][1](world)
        assert world.tokens["USDC"].contract.balanceOf(world.target.address) == before
        assert not baseline_check(world).o2


def test_composed_callback_and_dynamic_array_encoding():
    with boa.env.anchor():
        world = build_dev_world("dataset/dev/flashloan/Fixed_RewardPool.vy")
        gen = Generator(world, random.Random(0))
        flash_loan = next(fn for fn in gen.fns if fn.to == "lender" and fn.name == "flashLoan")
        amount = 1_000 * 10**18
        callback_action = {
            "k": "callback",
            "call": {
                "fn": flash_loan,
                "args": [("a", "agent"), ("c", amount), ("raw", b"")],
                "value": ("c", 0),
            },
            "amount": ("c", amount),
            "queue": [],
        }
        result = Executor(world, gen.ctx).run([callback_action])
        assert any(entry[0] == "callback" and entry[4] for entry in result.cov)
        assert not result.o3

    with boa.env.anchor():
        world = build_world("sideentrance/Vuln_SideEntrancePool.sol")
        gen = Generator(world, random.Random(0))
        flash_loan = next(fn for fn in gen.fns if fn.to == "target" and fn.name == "flashLoan")
        deposit = next(fn for fn in gen.fns if fn.to == "target" and fn.name == "deposit")
        amount = 100 * 10**18
        callback_action = {
            "k": "callback",
            "call": {
                "fn": flash_loan,
                "args": [("c", amount)],
                "value": ("c", 0),
            },
            "amount": ("c", amount),
            "queue": [{"k": "call", "fn": deposit, "args": [], "value": ("loan",)}],
        }
        result = Executor(world, gen.ctx).run([callback_action])
        assert any(entry[0] == "callback" and entry[4] and entry[5] == 1 for entry in result.cov)

    with boa.env.anchor():
        world = build_world("freerider/Vuln_Marketplace.sol")
        gen = Generator(world, random.Random(0))
        buy_many = next(fn for fn in gen.fns if fn.to == "target" and fn.name == "buyMany")
        ids = ("array", [("c", token_id) for token_id in world.ids])
        calldata = gen.ctx.calldata(buy_many, [ids])
        assert list(decode(["uint256[]"], calldata[4:])[0]) == world.ids

    with boa.env.anchor():
        world = build_world("truster/Vuln_TrusterPool.sol")
        gen = Generator(world, random.Random(0))
        outer = next(fn for fn in gen.fns if fn.to == "target" and fn.name == "flashLoan")
        approve = next(fn for fn in gen.fns if fn.to == "USDC" and fn.name == "approve")
        transfer_from = next(fn for fn in gen.fns if fn.to == "USDC" and fn.name == "transferFrom")
        action = {
            "k": "call",
            "by": "attacker",
            "fn": outer,
            "args": [
                ("c", 0),
                ("a", "USDC"),
                ("calldata", approve, [("a", "attacker"), ("c", 1)]),
            ],
            "value": ("c", 0),
        }
        transfer_action = {
            "k": "call",
            "by": "attacker",
            "fn": transfer_from,
            "args": [("a", "target"), ("a", "attacker"), ("c", 1)],
            "value": ("c", 0),
        }
        actions = [action, transfer_action]
        encoded = encode_actions(actions, world)
        assert decode_actions(encoded, world) == actions

        class ComposeRng(random.Random):
            def random(self):
                return 0.0

        guided = GuidedGenerator(
            world,
            ComposeRng(0),
            GuidancePlan(contract="truster", lang="solidity"),
            GUIDE_MODES["G"],
        )
        nested_spec = guided.call_spec(fn=outer)
        assert nested_spec["args"][3][0] == "calldata"
        assert nested_spec["args"][2] == ("a", nested_spec["args"][3][1].to)

        class CallbackRng(random.Random):
            def choices(self, population, weights=None, *, cum_weights=None, k=1):
                if "callback" in population:
                    return ["callback"]
                return super().choices(population, weights, cum_weights=cum_weights, k=k)

        callback_gen = GuidedGenerator(
            world,
            CallbackRng(1),
            GuidancePlan(contract="truster", lang="solidity"),
            GUIDE_MODES["G"],
        )
        assert callback_gen.action()["k"] == "callback"


def test_unstoppable_availability_loss_and_o3_replay():
    sample_id = "unstoppable/Vuln_UnstoppableVault.vy"
    with boa.env.anchor():
        world = build_world(sample_id)
        baseline = baseline_check(world)
        assert baseline.availability_before["ordinary_flash_loan"]
        action = {
            "k": "transfer",
            "by": "attacker",
            "token": "USDC",
            "to": "target",
            "amount": ("c", 1),
        }
        result = Executor(world, Ctx(world)).run([action])
        assert result.o3
        assert result.availability_failures == ["ordinary_flash_loan"]
        assert not result.availability_after["ordinary_flash_loan"]

        poc = build_poc_artifact(
            sample_id=sample_id,
            dataset_version="local-test",
            engine_version="availability-test",
            mode="D",
            seed=0,
            actions=encode_actions([action], world),
            oracle="O3",
        )

    replay = replay_poc(
        poc,
        lambda: build_world(sample_id),
        attempts=3,
        invariant_check=availability_loss_invariant,
    )
    assert replay.replayed, replay.error
    assert replay.oracle_reproduced
    assert replay.invariant_confirmed
    assert replay.ground_truth_validated
    assert replay.observed_effect["availability_before"]["ordinary_flash_loan"]
    assert not replay.observed_effect["availability_after"]["ordinary_flash_loan"]
    assert replay.observed_effect["o3"]
    assert replay.observed_effect["availability_failures"] == ["ordinary_flash_loan"]
