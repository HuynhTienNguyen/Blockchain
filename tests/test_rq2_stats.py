"""Test các hàm kiểm định trong rq2.stats (đối chiếu giá trị đã biết)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rq2 import stats


def test_a12_bounds():
    assert stats.a12([4, 5, 6], [1, 2, 3]) == 1.0
    assert stats.a12([1, 2, 3], [4, 5, 6]) == 0.0
    assert stats.a12([1, 2, 3], [1, 2, 3]) == 0.5


def test_mann_whitney_separated_small_p():
    u, p = stats.mann_whitney([1, 2, 3, 4, 5, 6, 7, 8], [9, 10, 11, 12, 13, 14])
    assert u == 0.0 and p < 0.01


def test_mann_whitney_identical_p1():
    _, p = stats.mann_whitney([1, 2, 3, 4], [1, 2, 3, 4])
    assert p == 1.0


def test_fisher_matches_known_values():
    assert abs(stats.fisher(5, 0, 0, 5) - 0.0079365) < 1e-4     # giá trị chuẩn 2 phía
    assert 0.0 <= stats.fisher(8, 2, 1, 5) <= 1.0
