"""A share divided between the day of a value and the day of a price.

A value per share is per share OF ITS DAY; the vendor's price is per share of
today. After a 2:1 split the price halves, the value stands, and a name at its
value reads as one at half of it. Found 2026-12-23 by asking what the queue
would say: "UNDER MBP". Amphenol (3 September 2026) and Mueller (1 July) were
divided this year; no name with a value in the queue has been yet. The nightly
run has its own answer (E122(d) blocks a name whose past closes are restated
across a level); this is for the readers that have none.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Iterable

#: a stock dividend of a percent or two moves no line
NOTHING = 0.03


def in_frame(frame, after: date) -> tuple[tuple[date, float], ...]:
    """The splits a price series holds after ``after``: (day, new shares per old)."""
    if frame is None or "Stock Splits" not in getattr(frame, "columns", ()):
        return ()
    out = []
    for when, ratio in frame["Stock Splits"].dropna().items():
        day = when.date() if hasattr(when, "date") else when
        if ratio and abs(float(ratio) - 1) > NOTHING and day > after:
            out.append((day, float(ratio)))
    return tuple(out)


@lru_cache(maxsize=None)
def recent(ticker: str) -> tuple[tuple[date, float], ...]:
    """The ticker's splits of the last two years, off the live series."""
    from .fetch import fetch_live
    return in_frame(fetch_live(ticker, period="2y"), date.min)


def factor(splits: Iterable[tuple[date, float]]) -> float:
    k = 1.0
    for _, ratio in splits:
        k *= ratio
    return k


#: the divisions that are no whole number, new for old. Below one only what is
#: far from the 24:25 and 8:9 that go with a payment in cash (Reckitt, Unilever)
_PIECES = (*((n + 1, n) for n in (2, 3, 4, 5, 10, 20)), (5, 2), (7, 2), (9, 2), (5, 3), (7, 4), (2, 5), (2, 7))


def _pieces(k: float) -> str | None:
    return next((f"{new}:{old}" for new, old in _PIECES if abs(k - new / old) <= 0.0005), None)


def is_division(k: float) -> bool:
    """Whether the ratio divides the same company into other pieces: whole
    numbers either way, 3:2, 5:4, 5:2, a bonus issue of one in ten. A spin-off is
    written as a split too, with the ratio of two prices (FedEx 1.241, Corteva
    6.665, S&P 1.057 in 2026), and no division gives back what left. Johnson
    Matthey's 3 for 4 went with a payment in cash and is not one either."""
    if k <= 0:
        return False
    whole = max(k, 1 / k)
    return ((round(whole) >= 2 and abs(whole - round(whole)) <= 0.002 * whole)
            or _pieces(k) is not None)


def words(splits: Iterable[tuple[date, float]], *, swedish: bool = False) -> str:
    """`2:1 on 2026-09-03`, `1:10 on ...`, or a spin-off's odd ratio."""
    on, left = ("den", "avknoppning eller liknande") if swedish else ("on", "a spin-off or the like")
    said = []
    for day, k in splits:
        ratio = _pieces(k) or (f"{k:g}:1" if k >= 1 else f"1:{1 / k:.4g}")
        said.append(f"{ratio} {on} {day.isoformat()}" if is_division(k)
                    else f"{left} {on} {day.isoformat()} ({k:g})")
    return ", ".join(said)
