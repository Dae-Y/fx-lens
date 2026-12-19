"""Provider-specific sessions and the version 1 rates snapshot contract."""

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple

SOURCE_URL = "https://www.rba.gov.au/statistics/frequency/exchange-rates.html"
BNM_SOURCE_URL = "https://data.gov.my/data-catalogue/exchangerates_daily_1200"
BNM_CREDIT = "Bank Negara Malaysia via data.gov.my · Daily Exchange Rates (1200)"
BNM_LICENCE = "https://creativecommons.org/licenses/by/4.0/"
# The standalone v1 JSON must also credit the original work and explain the change.
BNM_ATTRIBUTION = (f"{BNM_CREDIT} · CC BY 4.0 {BNM_LICENCE} · "
                   "FX Lens calculated cross rates from the noon middle rates.")

# Weekday gaps in F11.1 and NSW closures in the RBA holiday calendars.
# Verify the next calendar before extending coverage. Never fill a gap with a price.
NSW_CLOSURES = {
    2023: "01-02 01-26 04-07 04-10 04-25 06-12 08-07 10-02 12-25 12-26".split(),
    2024: "01-01 01-26 03-29 04-01 04-25 06-10 08-05 10-07 12-25 12-26".split(),
    2025: "01-01 01-27 04-18 04-21 04-25 06-09 08-04 10-06 12-25 12-26".split(),
    2026: "01-01 01-26 04-03 04-06 04-27 06-08 08-03 10-05 12-25 12-28".split(),
    2027: "01-01 01-26 03-26 03-29 04-26 06-14 08-02 10-04 12-27 12-28".split(),
}


class RateError(ValueError):
    """A controlled diagnostic safe for CLI output."""


class Pair(NamedTuple):
    aud_usd: float
    aud_krw: float


Rates = dict[date, Pair]


def parse_day(value: str) -> date:
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise RateError("Expected a valid YYYY-MM-DD date.") from None
    if day.isoformat() != value:
        raise RateError("Expected a YYYY-MM-DD date.")
    return day


def sessions(start: date, end: date, today: date) -> list[date]:
    if start > end or end > today:
        raise RateError("Invalid or future date range.")
    if start.year not in NSW_CLOSURES or end.year not in NSW_CLOSURES:
        raise RateError("Range outside verified RBA calendar coverage.")
    days = []
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        if day.weekday() < 5 and day.isoformat()[5:] not in NSW_CLOSURES[day.year]:
            days.append(day)
    if not days:
        raise RateError("No RBA sessions in this range.")
    return days


def positive_rate(value: object) -> float:
    # bool is an int subclass. Accept only finite, positive JSON numbers.
    if type(value) not in (int, float) or not 0 < value <= sys.float_info.max:
        raise RateError("Invalid rate.")
    return value


def validate_bnm_pair(pair: Pair) -> None:
    # A scaled AUD leg can leave USD/KRW unchanged.
    cross = positive_rate(pair.aud_krw / pair.aud_usd)
    if not (0.2 <= pair.aud_usd < 2 and 100 <= pair.aud_krw < 5_000 and 200 <= cross < 5_000):
        raise RateError("Review BNM cross-rate units.")


def _unique_fields(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise RateError("Repeated JSON field.")
    return result


def decode_json(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError):
        raise RateError("Invalid UTF-8 JSON.") from None


def snapshot(rates: Rates, origin: str) -> dict:
    if not rates or origin not in ("fixture", "frankfurter", "bnm"):
        raise RateError("Missing observations or unknown snapshot origin.")
    days = sorted(rates)
    years = sorted({day.year for day in days})
    if origin == "bnm":
        provider, url, attribution = "BNM", BNM_SOURCE_URL, BNM_ATTRIBUTION
    elif origin == "fixture":
        provider, url, attribution = "synthetic", None, "Synthetic demo data"
    else:
        provider, url = "RBA", SOURCE_URL
        attribution = "Source: RBA " + ", ".join(map(str, years))
    return {
        "schema_version": 1,
        "provider": provider,
        "source_url": url,
        "origin": origin,
        "attribution": attribution,
        # Persist both bounds so removing a valid leading row cannot silently
        # shorten history when the year list and last date are unchanged.
        "coverage_start": days[0].isoformat(),
        "as_of": days[-1].isoformat(),
        "rows": [{"date": day.isoformat(), **rates[day]._asdict()} for day in days],
    }


def read_snapshot(path: Path, origin: str, today: date, *, upgrade_preview: bool = False) -> Rates:
    data = decode_json(path.read_bytes())
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int:
        raise RateError("Invalid snapshot schema.")
    # Only rebuilding an existing 4B preview can migrate its old credit line.
    if upgrade_preview and origin == "bnm" and data.get("attribution") == BNM_CREDIT:
        data["attribution"] = BNM_ATTRIBUTION
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        raise RateError("Missing snapshot rows.")
    rates = {}
    for row in rows:
        if not isinstance(row, dict):
            raise RateError("Invalid snapshot row.")
        day = parse_day(row.get("date"))
        rates[day] = Pair(positive_rate(row.get("aud_usd")), positive_rate(row.get("aud_krw")))
        if origin == "bnm":
            validate_bnm_pair(rates[day])
    # Reconstruct to check the exact fields, ordering, uniqueness and provenance.
    if data != snapshot(rates, origin) or max(rates) > today:
        raise RateError("Invalid snapshot metadata, order or coverage.")
    # BNM supplies its own trading dates, independent of NSW closures.
    if origin != "bnm" and list(rates) != sessions(min(rates), max(rates), today):
        raise RateError("Invalid snapshot metadata, order or coverage.")
    return rates


def write_snapshot(path: Path, rates: Rates, origin: str, today: date) -> None:
    raw = json.dumps(snapshot(rates, origin), allow_nan=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(dir=path.parent, prefix=".rates-", suffix=".tmp", delete=False)
    temp_path = Path(temp.name)
    try:
        with temp:
            temp.write(raw.encode("utf-8"))
            temp.flush()
            os.fsync(temp.fileno())
        if read_snapshot(temp_path, origin, today) != rates:
            raise RateError("Snapshot verification failed.")
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)
