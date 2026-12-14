"""
Test phân tích động: harness dựng được World, oracle không tự báo trên chuỗi rỗng, agent tấn công hoạt động
(gọi lại khi nhận ETH, callback vay chớp nhoáng), fuzzer tìm ra lỗi dễ và chạy lại cho cùng kết quả.
"""
import random

import boa
import pytest

from core.dataset import Dataset
from core.dynamic.fuzzer import DynamicReport, Executor, Generator, baseline_check, fuzz, fuzz_surface
from core.dynamic.harnesses import HARNESSES, build_world
from core.dynamic.world import E18
from core.guide.fuzzer import GuidedGenerator
from core.guide.plan import GUIDE_MODES, GuidancePlan
from rq3.harnesses import build_world as build_heldout_world

DS = Dataset()
DEV = DS.root / "dev"
SAMPLES = sorted(e.file for e in DS.entries("dev") if e.role == "sample")


@pytest.fixture(autouse=True)
def fresh_state():
    with boa.env.anchor():
        yield


def world_and_executor(rel):
    w = build_world(DEV / rel)
    return w, Executor(w, Generator(w, random.Random(0)).ctx)


def call(w, by, name, *args, to="target", value=0):
    fn = next(f for f in fuzz_surface(w)[0] if f.name == name and f.to == to)
    return {"k": "call", "by": by, "fn": fn, "args": list(args), "value": ("c", value)}


def test_every_dev_pair_has_a_harness():
    assert {e.pair_key for e in DS.entries("dev") if e.role == "sample"} == set(HARNESSES)


@pytest.mark.parametrize("rel", SAMPLES)
def test_empty_sequence_raises_no_oracle(rel):
    """Harness không tự gây lãi cho kẻ tấn công hay thiệt hại cho nạn nhân.
    Ngoại lệ có chủ đích: Vuln_FeeVault làm nạn nhân không rút được ngay khi dùng bình thường (lỗi lộ ra không cần tấn công)."""
    b = baseline_check(build_world(DEV / rel))
    expected = rel == "composability/Vuln_FeeVault.vy"
    assert (b.o1 or b.o2) == expected


def test_agent_reentrancy_drains_vuln_bank():
    for name, exploitable in (("Vuln_Bank", True), ("Fixed_Bank", False)):
        with boa.env.anchor():
            w, ex = world_and_executor(f"reentrancy/{name}.vy")
            seq = [call(w, "agent", "deposit", value=E18),
                   {"k": "reenter", "outer": call(w, "agent", "withdraw", ("c", E18)),
                    "inner": call(w, "agent", "withdraw", ("c", E18)), "times": 5}]
            r = ex.run(seq)
            assert r.o1 == exploitable and r.o2 == exploitable
            if exploitable:
                assert r.profit == 5 * E18 * 2_000      # 5 ETH của nạn nhân, giá 2.000 USD


def test_agent_flash_loan_callback_repays():
    w, ex = world_and_executor("flashloan/Fixed_RewardPool.vy")
    seq = [{"k": "flash", "amount": ("c", 1_000 * E18), "queue": [call(w, "agent", "deposit", ("loan",))]}]
    r = ex.run(seq)
    assert not r.o1 and any(k[0] == "flash" and k[2] for k in r.cov)   # vay + gửi + (thiếu tiền trả) → giao dịch hỏng hoặc lỗ
    seq = [{"k": "flash", "amount": ("c", 1_000 * E18), "queue": []}]
    r = ex.run(seq)
    assert r.profit == -int(1_000 * E18 * 9 // 10_000)                  # chỉ mất phí vay 0,09%


def test_time_profit_is_not_atomic_exploit():
    """Fixed_RewardPool: gửi, chờ 1 block, claim → lãi hợp lệ, chỉ tính là o1_time, không phải O1."""
    w, ex = world_and_executor("flashloan/Fixed_RewardPool.vy")
    seq = [call(w, "attacker", "deposit", ("c", 100_000 * E18)), {"k": "time", "seconds": 12},
           call(w, "attacker", "claim"), call(w, "attacker", "withdraw", ("c", 100_000 * E18))]
    r = ex.run(seq)
    assert r.o1_time and not r.o1 and not r.o2


@pytest.mark.parametrize("pair", ["access/{}_Treasury.vy", "access/{}_Treasury.sol"])
def test_fuzzer_finds_treasury_and_not_fixed(pair):
    vuln = fuzz(build_world(DEV / pair.format("Vuln")), seed=0, budget=200)
    assert vuln.found and "O2" in vuln.oracle and "setOwner" in vuln.functions
    with boa.env.anchor():
        fixed = fuzz(build_world(DEV / pair.format("Fixed")), seed=0, budget=200)
    assert not fixed.found and fixed.sequences == 200


def test_fuzzer_is_reproducible(tmp_path):
    runs = []
    for _ in range(2):
        with boa.env.anchor():
            r = fuzz(build_world(DEV / "unchecked/Vuln_TokenVault.sol"), seed=0, budget=300)
        r.seconds = 0
        runs.append(r)
    assert runs[0] == runs[1] and runs[0].found
    assert DynamicReport.load(runs[0].save(tmp_path / "d.json")) == runs[0]


def test_guided_swap_selection_uses_only_world_tokens():
    with boa.env.anchor():
        world = build_heldout_world("puppet/Vuln_PuppetPool.vy")
        assert set(world.tokens) == {"DVT", "WETH"}
        plan = GuidancePlan(contract="puppet", lang="vyper")

        for mode in ("D", "G"):
            gen = GuidedGenerator(world, random.Random(0), plan, GUIDE_MODES[mode])
            action = gen._instantiate_step("@swap", "attacker", None)
            assert action["token"] in world.tokens
            result = Executor(world, gen.ctx).run([action])
            assert any(entry[0] == "swap" and entry[1] in world.tokens for entry in result.cov)
