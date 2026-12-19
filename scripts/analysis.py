"""Offline reference calculations for the dashboard. All rates are per base unit."""

from collections.abc import Sequence
from math import isfinite

from .rates import Pair, RateError, positive_rate

MIN_OBSERVATIONS = 5
TARGETS = (900, 950, 1000)


def _finite(**values: float) -> dict[str, float]:
    if not all(map(isfinite, values.values())):
        raise RateError("Calculation outside the supported range.")
    return values


def movement(first: Pair, last: Pair) -> dict:
    """Average the two orders of changing AUD/USD and USD/KRW."""
    a0, r0 = map(positive_rate, first)
    a1, r1 = map(positive_rate, last)
    b0, b1 = positive_rate(r0 / a0), positive_rate(r1 / a1)
    aud = (a1 - a0) * (b0 + b1) / 2
    krw = (b1 - b0) * (a0 + a1) / 2
    net = r1 - r0
    values = _finite(
        start_usd_krw=b0, end_usd_krw=b1,
        aud_return=a1 / a0 - 1, krw_return=b0 / b1 - 1, pair_return=r1 / r0 - 1,
        aud_contribution=aud, krw_contribution=krw, net=net,
        aud_only=a1 * b0, krw_only=a0 * b1,
    )
    # Only quote shares when both effects are visible at two decimal places.
    shares = None
    if abs(net) >= 0.01 and min(abs(aud), abs(krw)) >= 0.005 and (aud > 0) == (krw > 0):
        shares = [aud / net, krw / net]
    return {**values, "shares": shares}


def compare_amount(amount: float, latest: float, reference: float) -> dict[str, float]:
    amount, latest, reference = map(positive_rate, (amount, latest, reference))
    if amount > 1_000_000_000:
        raise RateError("Amount outside the supported range.")
    converted, comparison = amount * latest, amount * reference
    return _finite(converted=converted, comparison=comparison, difference=converted - comparison)


def simulate(aud_usd: float, usd_krw: float) -> dict:
    a, b = positive_rate(aud_usd), positive_rate(usd_krw)
    return {
        "aud_krw": positive_rate(a * b),
        "targets": [
            {"target": t, "aud_usd": positive_rate(t / b), "usd_krw": positive_rate(t / a)}
            for t in TARGETS
        ],
    }


def percentile(rates: Sequence[float]) -> float | None:
    """Midrank of the final observation in an inclusive, chronological window."""
    values = [positive_rate(rate) for rate in rates]
    if len(values) < MIN_OBSERVATIONS:
        return None
    latest = values[-1]
    below = sum(rate < latest for rate in values)
    return 100 * (below + 0.5 * values.count(latest)) / len(values)
