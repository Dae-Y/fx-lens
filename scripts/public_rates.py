"""Refresh the approved fx-data checkout or check the publication decision."""

import argparse
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

from . import bnm
from .rates import (BNM_LICENCE, BNM_SOURCE_URL, RateError, Rates, decode_json,
                    parse_day, read_snapshot, write_snapshot)

ROOT = Path(__file__).resolve().parents[1]
PERTH = ZoneInfo("Australia/Perth")
PUBLIC = "data/public/rates.json"
DECISION = "docs/rates-publication.json"


class Coverage(NamedTuple):
    start: date
    reviewed_through: date
    session_dates_sha256: str


def safe_path(root: Path, relative: str) -> Path:
    path = root
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink():
            raise RateError("Unsafe publication path.")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise RateError("Expected an ordinary publication file.")
    return path


def read_decision(root: Path, today: date) -> tuple[dict, Coverage]:
    """The proposed BNM window also defines the local preview. It grants no permission."""
    decision = decode_json(safe_path(root, DECISION).read_bytes())
    if (not isinstance(decision, dict)
            or decision.get("provider") != "BNM" or decision.get("origin") != "bnm"
            or decision.get("source_url") != BNM_SOURCE_URL or decision.get("licence_url") != BNM_LICENCE
            or decision.get("session") != "1200" or decision.get("rate_type") != "middle"):
        raise RateError("Unexpected BNM source.")
    start = parse_day(decision.get("coverage_start"))
    through = parse_day(decision.get("reviewed_through"))
    digest = decision.get("session_dates_sha256")
    if not (start <= through <= today and isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest)):
        raise RateError("Invalid BNM history review.")
    return decision, Coverage(start, through, digest)


def require_approval(root: Path, today: date) -> Coverage:
    if os.environ.get("FX_PUBLIC_RATES_ENABLED") != "true":
        raise RateError("Public rates are disabled.")
    decision, coverage = read_decision(root, today)
    if (decision.get("approved") is not True
            or not isinstance(decision.get("reuse_basis"), str)
            or not decision["reuse_basis"].strip()
            or parse_day(decision.get("approved_on")) > today):
        raise RateError("An approved source and documented reuse basis are required.")
    return coverage


def check_history(rates: Rates, coverage: Coverage, cutoff: date) -> None:
    days = sorted(rates)
    if (not days or days[0] < coverage.start or (days[0] - coverage.start).days > 7
            or days[-1] > cutoff):
        raise RateError("Unexpected BNM history bounds.")
    # The inclusive start can be a non-trading day. Compare the entire reviewed
    # calendar, including short gaps that the interval limit alone cannot detect.
    reviewed = [day for day in days if day <= coverage.reviewed_through]
    if (not reviewed or reviewed[-1] != coverage.reviewed_through
            or bnm.session_digest(reviewed) != coverage.session_dates_sha256):
        raise RateError("BNM session dates differ from the reviewed calendar.")
    if any((right - left).days > 7 for left, right in zip(days, days[1:])):
        raise RateError("Review the gap in BNM observations.")
    if (cutoff - days[-1]).days > 7:
        raise RateError("Out-of-date BNM snapshot. Keep the current deployment.")


def collect(previous: Rates, coverage: Coverage, now: datetime) -> Rates:
    """Check every previous session before allowing an append or an earlier start."""
    cutoff = bnm.cutoff(now)
    rates = bnm.normalise(bnm.fetch(), coverage.start, cutoff, now.astimezone(bnm.MALAYSIA).date())
    check_history(rates, coverage, cutoff)
    if not previous.keys() <= rates.keys():
        raise RateError("BNM history lost an existing session.")
    for day, pair in previous.items():
        if rates[day] != pair:
            raise RateError(f"Review the BNM revision on {day}.")
    known = coverage.reviewed_through
    if previous:
        first, last = min(previous), max(previous)
        known = max(known, last)
        if any(first < day < last for day in rates.keys() - previous.keys()):
            raise RateError("Review inserted BNM sessions.")
    # Without an independent BNM calendar a new blank weekday may be a closure.
    # Surface it for review without guessing a session or importing NSW holidays.
    new_days = (known + timedelta(days=i) for i in range(1, (cutoff - known).days + 1))
    missing = [day.isoformat() for day in new_days if day.weekday() < 5 and day not in rates]
    if missing:
        print("BNM weekdays without rows (check closures or delays): " + ", ".join(missing), file=sys.stderr)
    return rates


def public_rates(root: Path, now: datetime, *, refresh: bool = False) -> Rates:
    """Read only validated public history. Only the writer can request a refresh."""
    today = now.astimezone(bnm.MALAYSIA).date()
    coverage = require_approval(root, today)
    path = safe_path(root, "published/" + PUBLIC)
    if not (root / "published").is_dir():
        raise RateError("Missing fx-data checkout.")
    previous = read_snapshot(path, "bnm", today) if path.exists() else {}
    if not refresh:
        check_history(previous, coverage, bnm.cutoff(now))
        return previous
    rates = collect(previous, coverage, now)
    if rates != previous:
        write_snapshot(path, rates, "bnm", today)
    return rates


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-approval", action="store_true")
    mode.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    now = datetime.now(PERTH)
    try:
        if args.check_approval:
            require_approval(ROOT, now.date())
            print("Public source approval verified.")
        else:
            rates = public_rates(ROOT, now, refresh=True)
            print(f"Verified {len(rates)} public sessions, as of {max(rates)}.")
    except RateError as error:
        print(f"Publication stopped: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("Publication stopped: file operation failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
