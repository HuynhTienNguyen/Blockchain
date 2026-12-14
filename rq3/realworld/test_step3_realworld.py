"""Pytest wrapper for Step 3 real-world snapshot & harness verification."""
from __future__ import annotations

from rq3.realworld.verify_step3 import (
    _verify_beanstalk_gates,
    _verify_cream_gates,
    _verify_euler_gates,
    _verify_harvest_gates,
)


def test_harvest_step3_gates():
    res = _verify_harvest_gates()
    for gate in ("clean_setup", "normal_behavior", "negative_control", "reference_effect", "three_fresh_replays"):
        assert res[gate]["passed"], (gate, res)


def test_cream_step3_gates():
    res = _verify_cream_gates()
    for gate in ("clean_setup", "normal_behavior", "negative_control", "reference_effect", "three_fresh_replays"):
        assert res[gate]["passed"], (gate, res)


def test_beanstalk_step3_gates():
    res = _verify_beanstalk_gates()
    for gate in ("clean_setup", "normal_behavior", "negative_control", "reference_effect", "three_fresh_replays"):
        assert res[gate]["passed"], (gate, res)


def test_euler_step3_gates():
    res = _verify_euler_gates()
    for gate in ("clean_setup", "normal_behavior", "negative_control", "reference_effect", "three_fresh_replays"):
        assert res[gate]["passed"], (gate, res)
