"""Step 4 tests: engine wiring, 3x PoC replay adjudication, and reject_if negative controls."""
from __future__ import annotations

from pathlib import Path
from tempfile import gettempdir

import boa
import boa.interpret

from core.dynamic.action_codec import encode_actions
from core.guide import build_plan, fuzz_with_guide
from core.static import analyze
from rq3.poc_schema import build_poc_artifact
from rq3.realworld.adjudicate import adjudicate_observed_only, adjudicate_poc
from rq3.realworld.harnesses import build_realworld_world, MODELS_DIR

boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))


def test_engine_wiring_smoke_on_admitted_cases():
    for case_id, fname in [
        ("harvest-2020-10", "HarvestVaultSim.vy"),
        ("cream-amp-2021-08", "CreamMarketSim.vy"),
        ("beanstalk-2022-04", "BeanstalkGovSim.vy"),
        ("euler-v1-2023-03", "EulerDonateSim.vy"),
    ]:
        srep = analyze(MODELS_DIR / fname)
        plan = build_plan(srep)
        with boa.env.anchor():
            world = build_realworld_world(case_id)
            rep = fuzz_with_guide(world, plan, mode="G", seed=0, budget=5, file=str(MODELS_DIR / fname))
        assert rep.sequences >= 1


def test_adjudicate_rejects_profit_or_alert_without_consequence():
    # Harvest reject_if: profit (O1) or static alert alone without vault loss (O2) must be rejected.
    d_harvest_profit_only = adjudicate_observed_only("harvest-2020-10", replayed=True, o1=True, o2=False)
    assert not d_harvest_profit_only.validated
    assert "rejected" in d_harvest_profit_only.reason

    # CREAM reject_if: nested call / profit without stale debt accounting must be rejected.
    d_cream_no_stale = adjudicate_observed_only("cream-amp-2021-08", replayed=True, o1=True, o2=False, stale_debt=False)
    assert not d_cream_no_stale.validated
    assert "rejected" in d_cream_no_stale.reason

    # Static-only / non-replayed finding must be rejected.
    d_not_replayed = adjudicate_observed_only("harvest-2020-10", replayed=False, o1=True, o2=True)
    assert not d_not_replayed.validated

    # Beanstalk reject_if: passed vote without unauthorized asset payout must be rejected.
    d_beanstalk_vote_only = adjudicate_observed_only("beanstalk-2022-04", replayed=True, o1=False, o2=False, bip_payout=False)
    assert not d_beanstalk_vote_only.validated

    # Euler reject_if: liquidation/profit alone without depositor loss must be rejected.
    d_euler_profit_only = adjudicate_observed_only("euler-v1-2023-03", replayed=True, o1=True, o2=False, reserve_loss=False)
    assert not d_euler_profit_only.validated


def test_adjudicate_cream_reentrancy_poc_3x():
    with boa.env.anchor():
        w = build_realworld_world("cream-amp-2021-08")
        # Build a structured reenter PoC using fuzzer action specs
        from core.dynamic.fuzzer import fuzz_surface

        fns, _ = fuzz_surface(w)
        by_sig = {fn.sig: fn for fn in fns}
        seq = [
            {
                "k": "call",
                "by": "agent",
                "fn": by_sig["supplyCollateral()"],
                "args": [],
                "value": ("c", 10 * 10**18),
            },
            {
                "k": "reenter",
                "outer": {
                    "fn": by_sig["borrow(uint256,bool)"],
                    "args": [("c", 4_000 * 10**18), ("b", True)],
                    "value": ("c", 0),
                },
                "inner": {
                    "fn": by_sig["borrow(uint256,bool)"],
                    "args": [("c", 4_000 * 10**18), ("b", False)],
                    "value": ("c", 0),
                },
                "times": 2,
            },
        ]
        actions = encode_actions(seq, w)

    poc = build_poc_artifact(
        sample_id="cream-amp-2021-08",
        dataset_version="rq3-production-v1",
        engine_version="step4-test",
        mode="G",
        seed=0,
        actions=actions,
        oracle="O1",
    )
    rep, decision = adjudicate_poc("cream-amp-2021-08", poc, attempts=3)
    assert rep.replayed, rep.error
    assert decision.validated, decision.reason
