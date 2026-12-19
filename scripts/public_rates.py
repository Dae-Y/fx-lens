"""Refresh the approved fx-data checkout or check the publication decision."""

import argparse
import os
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import refresh_rates
from .rates import (SOURCE_URL, RateError, Rates, decode_json, parse_day,
                    read_snapshot, sessions, write_snapshot)

ROOT = Path(__file__).resolve().parents[1]
PERTH = ZoneInfo("Australia/Perth")
PUBLIC = "data/public/rates.json"
DECISION = "docs/rates-publication.json"


def safe_path(root: Path, relative: str) -> Path:
    path = root
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink():
            raise RateError("Unsafe publication path.")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise RateError("Expected an ordinary publication file.")
    return path


def require_approval(root: Path, today: date) -> None:
    if os.environ.get("FX_PUBLIC_RATES_ENABLED") != "true":
        raise RateError("Public rates are disabled.")
    decision = decode_json(safe_path(root, DECISION).read_bytes())
    if (not isinstance(decision, dict) or decision.get("approved") is not True
            or decision.get("provider") != "RBA" or decision.get("origin") != "frankfurter"
            or decision.get("source_url") != SOURCE_URL
            or not isinstance(decision.get("reuse_basis"), str)
            or not decision["reuse_basis"].strip()
            or parse_day(decision.get("approved_on")) > today):
        raise RateError("An approved source and documented reuse basis are required.")


def publication_window(now: datetime) -> tuple[date, date]:
    # Delayed runs and early manual retries target the last due Perth slot.
    local = now.astimezone(PERTH)
    cutoff = local.date() - timedelta(days=int(local.time() < time(17, 15)))
    days = sessions(refresh_rates.HISTORY_START, cutoff, local.date())
    return days[0], days[-1]


def public_rates(root: Path, now: datetime, *, refresh: bool = False) -> Rates:
    """Read only validated public history. Only the writer can request a refresh."""
    today = now.astimezone(PERTH).date()
    require_approval(root, today)
    first, last = publication_window(now)
    path = safe_path(root, "published/" + PUBLIC)
    if not (root / "published").is_dir():
        raise RateError("Missing fx-data checkout.")
    previous = read_snapshot(path, "frankfurter", today) if path.exists() else {}
    if previous and (min(previous) != first or max(previous) > last):
        raise RateError("Unexpected public history bounds.")
    if refresh:
        # Fetch independently. Private snapshots and fixtures are never inputs.
        rates, _ = refresh_rates.collect(previous, today, end=last)
        if rates != previous:
            write_snapshot(path, rates, "frankfurter", today)
        return rates
    if not previous or max(previous) != last:
        raise RateError("Missing or out-of-date approved rates. Keep the current deployment.")
    return previous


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
