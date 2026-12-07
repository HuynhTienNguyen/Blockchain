"""
Kiểm định thống kê viết bằng Python thuần (máy không có scipy), dùng cho so sánh các cấu hình fuzzer.

Theo khuyến nghị của Klees et al. 2018, "Evaluating Fuzz Testing": fuzzer là quá trình ngẫu nhiên, nên phải
chạy nhiều seed và so sánh bằng kiểm định phi tham số + độ lớn hiệu ứng, không so một lần chạy.

    a12(x, y)         Vargha–Delaney Â12: xác suất một mẫu của x lớn hơn một mẫu của y (0.5 = như nhau)
    mann_whitney(x,y) Mann–Whitney U hai phía, xấp xỉ chuẩn có hiệu chỉnh hạng bằng nhau → (U, p)
    fisher(a,b,c,d)   kiểm định chính xác Fisher hai phía trên bảng 2×2 → p
"""
from __future__ import annotations

import math


def _ranks(values: list[float]) -> list[float]:
    """Hạng trung bình (xử lý giá trị bằng nhau) theo thứ tự đầu vào."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1  # hạng trung bình, đếm từ 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def a12(x: list[float], y: list[float]) -> float:
    """Vargha–Delaney Â12. > 0.5: x có xu hướng lớn hơn y. Dùng công thức theo hạng (tương đương đếm cặp)."""
    if not x or not y:
        return 0.5
    m, n = len(x), len(y)
    r = _ranks(list(x) + list(y))
    r1 = sum(r[:m])
    return (r1 / m - (m + 1) / 2) / n


def mann_whitney(x: list[float], y: list[float]) -> tuple[float, float]:
    """Mann–Whitney U hai phía, xấp xỉ chuẩn có hiệu chỉnh ties. Trả (U, p). p chỉ tin cậy khi mẫu không quá nhỏ."""
    m, n = len(x), len(y)
    if m == 0 or n == 0:
        return 0.0, 1.0
    r = _ranks(list(x) + list(y))
    r1 = sum(r[:m])
    u1 = r1 - m * (m + 1) / 2
    u = min(u1, m * n - u1)
    mu = m * n / 2
    # hiệu chỉnh phương sai cho ties
    counts: dict[float, int] = {}
    for v in list(x) + list(y):
        counts[v] = counts.get(v, 0) + 1
    tie = sum(t ** 3 - t for t in counts.values())
    big = m + n
    var = m * n / 12 * ((big + 1) - tie / (big * (big - 1))) if big > 1 else 0.0
    if var <= 0:
        return u, 1.0
    z = (abs(u - mu) - 0.5) / math.sqrt(var)  # hiệu chỉnh liên tục
    p = 2 * (1 - _norm_cdf(z))
    return u, max(0.0, min(1.0, p))


def _norm_cdf(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _log_factorial(n: int) -> float:
    return math.lgamma(n + 1)


def _hypergeom_logp(a: int, b: int, c: int, d: int) -> float:
    n = a + b + c + d
    return (_log_factorial(a + b) + _log_factorial(c + d) + _log_factorial(a + c) + _log_factorial(b + d)
            - _log_factorial(n) - _log_factorial(a) - _log_factorial(b) - _log_factorial(c) - _log_factorial(d))


def fisher(a: int, b: int, c: int, d: int) -> float:
    """Kiểm định chính xác Fisher hai phía trên bảng [[a,b],[c,d]] → p."""
    p_obs = _hypergeom_logp(a, b, c, d)
    row1, row2, col1 = a + b, c + d, a + c
    total = a + b + c + d
    lo = max(0, col1 - row2)
    hi = min(row1, col1)
    p = 0.0
    for aa in range(lo, hi + 1):
        bb, cc, dd = row1 - aa, col1 - aa, row2 - (col1 - aa)
        lp = _hypergeom_logp(aa, bb, cc, dd)
        if lp <= p_obs + 1e-9:
            p += math.exp(lp)
    return max(0.0, min(1.0, p))
