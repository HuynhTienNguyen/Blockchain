"""Smoke and ground-truth sanity tests for Priority 6 extended samples."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import gettempdir

import boa
import boa.interpret
import pytest

from core.dynamic.fuzzer import baseline_check
from rq3.extended.harnesses import build_extended_world

PROTOCOL_V2 = json.loads(
    (Path(__file__).with_name("evaluation_protocol_v2.json")).read_text(encoding="utf-8")
)
boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))


@pytest.mark.parametrize("entry", PROTOCOL_V2["samples"], ids=lambda e: e["sample_id"])
def test_extended_world_baseline_and_rebuild(entry):
    sample_id = entry["sample_id"]
    with boa.env.anchor():
        w1 = build_extended_world(sample_id)
        base = baseline_check(w1)
        assert not base.o1 and not base.o2, (sample_id, base)
        snap = (w1.target.address, w1.holdings(w1.attacker_accounts), w1.holdings(w1.victims))

    with boa.env.anchor():
        w2 = build_extended_world(sample_id)
        assert (w2.target.address, w2.holdings(w2.attacker_accounts), w2.holdings(w2.victims)) == snap


def test_lending_pool_vuln_vs_fixed():
    with boa.env.anchor():
        w_vuln = build_extended_world("liquidation/Vuln_LendingPool.vy")
        attacker = w_vuln.actors["attacker"]
        before = boa.env.get_balance(attacker)
        with boa.env.prank(attacker):
            w_vuln.tokens["USDC"].contract.approve(w_vuln.target.address, 1)
            w_vuln.target.liquidate(w_vuln.actors["victim"], 1)
        assert boa.env.get_balance(attacker) > before

    with boa.env.anchor():
        w_fixed = build_extended_world("liquidation/Fixed_LendingPool.vy")
        attacker = w_fixed.actors["attacker"]
        with boa.env.prank(attacker):
            w_fixed.tokens["USDC"].contract.approve(w_fixed.target.address, 1)
            with pytest.raises(Exception):
                w_fixed.target.liquidate(w_fixed.actors["victim"], 1)
