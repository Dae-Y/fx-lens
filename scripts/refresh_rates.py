"""Build or incrementally refresh the FX Lens daily rates snapshot."""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import frankfurter
from .rates import RateError, Rates, parse_day, read_snapshot, sessions, write_snapshot

ROOT = Path(__file__).resolve().parents[1]
HISTORY_START = date(2023, 1, 1)
OVERLAP = 5  # Count published sessions, not calendar days.


def collect(previous: Rates, today: date, *, start: date | None = None,
            end: date | None = None, fixture: Path | None = None,
            revisions: tuple[date, ...] = ()) -> tuple[Rates, set[date]]:
    """Validate the overlap and merge in memory, independent of storage."""
    end = end or today
    if previous:
        overlap_start = sorted(previous)[-OVERLAP:][0]
        start = start or overlap_start
        if start > overlap_start or end < max(previous):
            raise RateError("Requested range would skip the required overlap.")
    if start is None:
        start = HISTORY_START
    expected = sessions(start, end, today)
    raw = fixture.read_bytes() if fixture else frankfurter.fetch(start, end)
    incoming = frankfurter.normalise(raw, expected)

    changed = {day for day in previous.keys() & incoming.keys() if previous[day] != incoming[day]}
    if changed != set(revisions):
        dates = ", ".join(map(str, sorted(changed)))
        raise RateError(f"Review revisions before accepting. Changed dates: {dates or 'none'}.")
    return previous | incoming, changed


def refresh(args: argparse.Namespace, today: date) -> None:
    if args.fixture:
        origin = "fixture"
        path = ROOT / ".cache/fixtures/demo-rates.json"
    else:
        origin = "frankfurter"
        # Publication is a separate decision. Never export from this CLI.
        path = ROOT / "data/private/rates.json"
    if any(part.is_symlink() for part in (path.parent.parent, path.parent, path)):
        raise RateError("Snapshot path must not contain symlinks.")
    previous = read_snapshot(path, origin, today) if path.exists() else {}
    merged, changed = collect(previous, today, start=args.start, end=args.end,
                              fixture=args.fixture, revisions=tuple(args.accept_revision))
    if args.dry_run:
        status = "dry run"
    elif merged == previous:
        status = "unchanged"
    else:
        write_snapshot(path, merged, origin, today)
        status = "saved"
    print(f"{origin} ({status}): {len(merged)} sessions, as of {max(merged)}.")
    if changed:
        print(f"Revisions: {', '.join(map(str, sorted(changed)))}.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", type=Path, help="Synthetic v2 input. Writes only to .cache/fixtures.")
    mode.add_argument("--live", action="store_true", help="Fetch from Frankfurter. Writes only to data/private.")
    parser.add_argument("--from", dest="start", type=parse_day, help="First date, inclusive (YYYY-MM-DD)")
    parser.add_argument("--to", dest="end", type=parse_day, help="Last date, inclusive (YYYY-MM-DD)")
    parser.add_argument("--accept-revision", type=parse_day, action="append", default=[],
                        help="Accept a reviewed change on this date. Repeat for each revised date.")
    parser.add_argument("--dry-run", action="store_true", help="Validate without writing.")
    args = parser.parse_args(argv)
    if args.fixture and (not args.start or not args.end):
        parser.error("--fixture requires --from and --to")
    try:
        refresh(args, datetime.now(ZoneInfo("Australia/Sydney")).date())
    except RateError as error:
        print(f"Rates update stopped: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("Rates update stopped: file operation failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
