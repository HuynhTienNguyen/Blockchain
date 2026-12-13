"""Auto-generated replayable PoC test for D:/Blockchain/rq3/realworld/results_production/poc/cream-amp-2021-08__G_seed0.json."""
from pathlib import Path

from rq3.realworld.harnesses import build_realworld_world
from rq3.poc_schema import load_poc_artifact
from rq3.replay import replay_poc

POC_PATH = Path(r"D:\Blockchain\rq3\realworld\results_production\poc\cream-amp-2021-08__G_seed0.json")


def test_replay_poc():
    poc = load_poc_artifact(POC_PATH)
    result = replay_poc(
        poc,
        lambda: build_realworld_world(poc["sample_id"]),
        attempts=3,
    )
    assert result.replayed, result.error
