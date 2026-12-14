"""Auto-generated replayable PoC test for cream-amp-2021-08__G_seed4.json."""
from pathlib import Path

from rq3.poc_schema import load_poc_artifact
from rq3.realworld.adjudicate import adjudicate_poc

POC_PATH = Path(r"rq3\realworld\results_production_v2\poc\cream-amp-2021-08__G_seed4.json")


def test_replay_poc():
    poc = load_poc_artifact(POC_PATH)
    rep, decision = adjudicate_poc(poc["sample_id"], poc, attempts=3)
    assert rep.replayed and decision.validated, decision.reason
