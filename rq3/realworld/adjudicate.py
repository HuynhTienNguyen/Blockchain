"""Evaluator-only consequence adjudicator for admitted production incidents (Step 4)."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from core.dynamic.action_codec import decode_actions
from core.dynamic.fuzzer import Ctx, Executor
from core.dynamic.world import E18
from rq3.realworld.harnesses import build_realworld_world
from rq3.replay import ReplayResult, replay_poc


@dataclass
class AdjudicationDecision:
    case_id: str
    criteria_id: str
    replayed: bool
    consequence_confirmed: bool
    validated: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _harvest_consequence(world, res) -> bool:
    """rw.harvest.curve-vault-pricing.v1: require measurable depositor/vault loss (O2), not trader profit alone."""
    return bool(res.o2 and res.victim_loss > 0)


def _cream_consequence(world, res) -> bool:
    """rw.cream.amp-callback-debt-ordering.v1: require stale debt exceeding 50% collateral limit."""
    for acc in (world.actors["agent"], world.actors["attacker"], world.actors["sybil"]):
        col = int(world.target.collateral(acc))
        debt = int(world.target.borrows(acc))
        max_borrow = (col * 1000 * 5000) // 10_000
        if debt > max_borrow:
            return True
    return False


def _beanstalk_consequence(world, res) -> bool:
    """rw.beanstalk.temporary-voting-power.v1: require executed BIP with unauthorized asset payout (> 0)."""
    n_bips = int(world.target.next_bip())
    return any(
        bool(world.target.bip_executed(i)) and int(world.target.bip_payout(i)) > 0
        for i in range(n_bips)
    ) and bool(res.o1)


def _euler_consequence(world, res) -> bool:
    """rw.euler.reserve-donation-health-check.v1: require reserve donation + measurable depositor/protocol loss."""
    return int(world.target.reserves()) > 0 and bool(res.o2 and res.victim_loss > 0)


CONSEQUENCE_CHECKERS = {
    "harvest-2020-10": ("rw.harvest.curve-vault-pricing.v1", _harvest_consequence),
    "cream-amp-2021-08": ("rw.cream.amp-callback-debt-ordering.v1", _cream_consequence),
    "beanstalk-2022-04": ("rw.beanstalk.temporary-voting-power.v1", _beanstalk_consequence),
    "euler-v1-2023-03": ("rw.euler.reserve-donation-health-check.v1", _euler_consequence),
}


def adjudicate_poc(case_id: str, poc: dict[str, Any], *, attempts: int = 3) -> tuple[ReplayResult, AdjudicationDecision]:
    """Replay a PoC on fresh isolated Worlds and enforce case-specific consequence rubric."""
    if case_id not in CONSEQUENCE_CHECKERS:
        raise KeyError(f"No consequence checker for {case_id}")
    criteria_id, checker = CONSEQUENCE_CHECKERS[case_id]

    rep = replay_poc(
        poc,
        lambda: build_realworld_world(case_id),
        attempts=attempts,
        invariant_check=checker,
    )
    if not rep.replayed:
        return rep, AdjudicationDecision(
            case_id=case_id,
            criteria_id=criteria_id,
            replayed=False,
            consequence_confirmed=False,
            validated=False,
            reason=rep.error or "replay or consequence check failed",
        )

    return rep, AdjudicationDecision(
        case_id=case_id,
        criteria_id=criteria_id,
        replayed=True,
        consequence_confirmed=True,
        validated=True,
        reason="replayed 3/3 and sample-specific consequence confirmed",
    )


def adjudicate_observed_only(
    case_id: str,
    *,
    replayed: bool,
    o1: bool,
    o2: bool,
    stale_debt: bool = False,
    bip_payout: bool = False,
    reserve_loss: bool = False,
) -> AdjudicationDecision:
    """Unit-level rubric check for testing reject_if boundaries (profit/alert without consequence)."""
    criteria_id, _ = CONSEQUENCE_CHECKERS[case_id]
    if not replayed:
        return AdjudicationDecision(case_id, criteria_id, False, False, False, "not replayed 3/3")
    if case_id == "harvest-2020-10":
        ok = bool(o2)
        return AdjudicationDecision(
            case_id, criteria_id, True, ok, ok,
            "vault loss confirmed" if ok else "rejected: quote movement or profit alone without vault loss",
        )
    if case_id == "cream-amp-2021-08":
        ok = bool(stale_debt)
        return AdjudicationDecision(
            case_id, criteria_id, True, ok, ok,
            "stale debt confirmed" if ok else "rejected: nested call or profit without stale debt accounting",
        )
    if case_id == "beanstalk-2022-04":
        ok = bool(bip_payout and o1)
        return AdjudicationDecision(
            case_id, criteria_id, True, ok, ok,
            "unauthorized governance asset movement confirmed" if ok else "rejected: passed vote without unauthorized asset consequence",
        )
    ok = bool(reserve_loss and o2)
    return AdjudicationDecision(
        case_id, criteria_id, True, ok, ok,
        "euler reserve-donation loss confirmed" if ok else "rejected: liquidation event or profit alone without sample-specific loss",
    )
