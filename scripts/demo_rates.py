"""Generate six years of fictitious weekday quotes without any source files."""

import json
from datetime import date, timedelta
from random import Random

from .rates import Pair, positive_rate, snapshot

START = date(2020, 12, 18)
END = date(2026, 12, 18)


def demo_rates() -> bytes:
    # This calendar deliberately makes no claims about RBA trading holidays.
    # A fixed seed and integer steps make the demo independent of the build date.
    random = Random(490)
    won, usd = 88_900, 6_680  # Hundredths of a won and ten-thousandths of a USD.
    rates = {}
    for offset in range((END - START).days + 1):
        day = START + timedelta(days=offset)
        if day.weekday() >= 5:
            continue
        common = random.randint(-200, 200)
        won += common + random.randint(-390, 390) + round((90_800 - won) / 95)
        usd += round(common / 15) + random.randint(-24, 24) + round((6_650 - usd) / 95)
        rates[day] = Pair(positive_rate(usd / 10_000), positive_rate(won / 100))
    data = snapshot(rates, "fixture")
    return (json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
