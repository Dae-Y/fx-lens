"""Bank Negara Malaysia daily noon middle rates, distributed via data.gov.my."""

import argparse
import csv
import hashlib
import io
import re
import sys
import time
from collections.abc import Iterable
from contextlib import closing
from datetime import date, datetime, time as local_time, timedelta
from decimal import Decimal, localcontext
from http.client import HTTPException, HTTPSConnection
from math import isclose
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

from .rates import Pair, RateError, Rates, parse_day, positive_rate, validate_bnm_pair

HOST = "storage.data.gov.my"
PATH = "/finsector/exr/daily_1200.csv"
MALAYSIA = ZoneInfo("Asia/Kuala_Lumpur")
MAX_BYTES = 8 * 1024 * 1024
RETRYABLE = {408, 429, 500, 502, 503, 504}
REQUIRED = {"date", "rate_type", "AUD", "USD", "KRW"}
FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/bnm-1200.csv"


class Dataset(NamedTuple):
    raw_rows: int
    rates: Rates


def cutoff(now: datetime) -> date:
    local = now.astimezone(MALAYSIA)
    return local.date() - timedelta(days=int(local.time() < local_time(12)))


def session_digest(days: Iterable[date]) -> str:
    """Fingerprint the reviewed calendar only. Prices and later dates are independent."""
    calendar = "".join(f"{day.isoformat()}\n" for day in sorted(days))
    return hashlib.sha256(calendar.encode("ascii")).hexdigest()


def fetch() -> bytes:
    """Read the fixed public CSV without redirects, credentials or a disk cache."""
    for delay in (0, 1, 2):
        if delay:
            time.sleep(delay)
        try:
            with closing(HTTPSConnection(HOST, timeout=15)) as connection:
                connection.request("GET", PATH, headers={"Accept": "text/csv"})
                with connection.getresponse() as response:
                    if response.status == 200:
                        size = response.length
                        if size is not None and size > MAX_BYTES:
                            raise RateError("BNM CSV too large.")
                        raw = response.read(MAX_BYTES + 1)
                        if len(raw) > MAX_BYTES:
                            raise RateError("BNM CSV too large.")
                        if size is not None and len(raw) != size:
                            raise RateError("Incomplete BNM download.")
                        return raw
                    if response.status not in RETRYABLE:
                        raise RateError("BNM CSV request rejected.")
        except (HTTPException, OSError):
            continue
    raise RateError("BNM CSV unavailable after three attempts.")


def _quote(value: str) -> Decimal:
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,18})?", value):
        raise RateError("Missing or invalid BNM quote.")
    number = Decimal(value)
    if number <= 0:
        raise RateError("BNM quotes must be positive.")
    return number


def _cross_rates(aud: Decimal, usd: Decimal, krw: Decimal) -> Pair:
    # Each CSV quote is MYR per one unit. The BNM dashboard shows MYR per 100 won.
    # Check the source scale too, since a common multiplier cancels in all ratios.
    if not (1 <= aud < 10 and 1 <= usd < 10 and Decimal("0.001") <= krw < Decimal("0.01")):
        raise RateError("Review BNM source quote units.")
    with localcontext(prec=50):
        aud_usd, aud_krw, usd_krw = aud / usd, aud / krw, usd / krw
    # Convert only the finished rates to the v1 numeric representation.
    pair = Pair(positive_rate(float(aud_usd)), positive_rate(float(aud_krw)))
    validate_bnm_pair(pair)
    if not isclose(pair.aud_krw / pair.aud_usd, float(usd_krw), rel_tol=1e-12):
        raise RateError("Inconsistent BNM cross rate.")
    return pair


def read_csv(raw: bytes, start: date, end: date, today: date) -> Dataset:
    """Use only MYR per one unit on the same middle row, without interpolation."""
    if not raw or len(raw) > MAX_BYTES or start > end or end > today:
        raise RateError("Invalid BNM input size or date range.")
    quotes = {}
    seen = set()
    try:
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        if not REQUIRED.issubset(header) or len(set(header)) != len(header):
            raise RateError("Invalid BNM column names.")
        for fields in reader:
            if len(fields) != len(header):
                raise RateError("Invalid BNM row width.")
            row = dict(zip(header, fields, strict=True))
            day = parse_day(row["date"])
            kind = row["rate_type"]
            if day > today or kind not in ("buying", "selling", "middle"):
                raise RateError("Future date or unknown BNM rate type.")
            if not start <= day <= end:
                continue
            if kind == "middle":
                values = tuple(_quote(row[key]) for key in ("AUD", "USD", "KRW"))
                if day in quotes and quotes[day] != values:
                    raise RateError(f"Conflicting BNM middle rates on {day}.")
                quotes[day] = values
            if (day, kind) in seen:
                raise RateError(f"Duplicate BNM {kind} rate on {day}.")
            seen.add((day, kind))
    except (UnicodeError, csv.Error):
        raise RateError("Invalid UTF-8 CSV from BNM.") from None
    if not quotes or {day for day, _ in seen} != quotes.keys():
        raise RateError("Missing BNM middle session.")
    return Dataset(len(seen), {day: _cross_rates(*quotes[day]) for day in sorted(quotes)})


def normalise(raw: bytes, start: date, end: date, today: date) -> Rates:
    return read_csv(raw, start, end, today).rates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Check the official CSV in memory.")
    mode.add_argument("--fixture", action="store_true", help="Check the synthetic test CSV offline.")
    parser.add_argument("--from", dest="start", type=parse_day, required=True)
    parser.add_argument("--to", dest="end", type=parse_day)
    args = parser.parse_args(argv)
    now = datetime.now(MALAYSIA)
    today = now.date()
    end = args.end or (today if args.fixture else cutoff(now))
    try:
        if args.start > end or end > today:
            raise RateError("Invalid or future date range.")
        raw_rows, rates = read_csv(FIXTURE.read_bytes() if args.fixture else fetch(), args.start, end, today)
    except RateError as error:
        print(f"BNM check stopped: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("BNM fixture unavailable.", file=sys.stderr)
        return 1
    latest = rates[max(rates)]
    source = "Synthetic fixture" if args.fixture else "Bank Negara Malaysia via data.gov.my"
    print(f"{source} (1200 middle): {min(rates)} to {max(rates)}, {raw_rows} raw rows, {len(rates)} sessions.")
    print(f"Session dates SHA-256: {session_digest(rates)}")
    days = list(rates)
    gap = max(((b - a).days for a, b in zip(days, days[1:])), default=0)
    print(f"Longest interval: {gap} days. Weekend observations: {sum(d.weekday() >= 5 for d in days)}.")
    print(f"AUD/USD {latest.aud_usd:.8f}, USD/KRW {latest.aud_krw / latest.aud_usd:.8f}, "
          f"AUD/KRW {latest.aud_krw:.8f}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
