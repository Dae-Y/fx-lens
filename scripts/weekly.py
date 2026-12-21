"""Build the offline example, check public indexes or pass a validated edition between jobs."""

import argparse
import base64
import os
import sys
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import bnm, brief
from .demo_rates import demo_rates
from .news_sources import NewsError
from .public_rates import PERTH, ROOT, public_rates, safe_path
from .rates import Pair, decode_json, parse_day

DEMO_TIME = datetime(2026, 12, 21, 7, 15, tzinfo=PERTH)
FIXTURE = ".cache/fixtures/demo-brief.json"


def sample(feed: str, number: int) -> bytes:
    suffix = ".html" if feed in ("archive", "abs") else ".xml"
    name = feed + (f"-{number}" if number else "") + suffix
    return safe_path(ROOT, "tests/fixtures/news/" + name).read_bytes()


def demo(now=DEMO_TIME):
    cutoff = bnm.cutoff(now).isoformat()
    rates = {parse_day(r["date"]): Pair(r["aud_usd"], r["aud_krw"])
             for r in decode_json(demo_rates())["rows"] if r["date"] <= cutoff}
    data = brief.collect(now, rates, reader=sample, fixture=True)
    return brief.validate(brief.encode(data), rates, now, fixture=True), rates


def read(path: Path) -> bytes:
    with path.open("rb") as handle:
        return handle.read(brief.MAX_BYTES + 1)


def changed_edition(previous, new):
    if previous["week_end"] > new["week_end"]:
        raise NewsError("Refusing an older edition.")
    if previous["week_end"] == new["week_end"]:
        if (new | {k: previous[k] for k in ("verified_at", "rates_as_of")}) == previous:
            return False
        if new["status"] == "partial" and (
                previous["status"] != "partial" or len(previous["sources"]) > len(new["sources"])
                or not set(new["incomplete"]) <= set(previous["incomplete"])):
            raise NewsError("Preserving better coverage.")
        if new["verified_at"] < previous["verified_at"]:
            raise NewsError("Refusing stale verification.")
    return True


def replace(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(dir=path.parent, prefix=".weekly-", delete=False)
    try:
        with temp:
            temp.write(raw)
            temp.flush()
            os.fsync(temp.fileno())
        if read(Path(temp.name)) != raw:
            raise NewsError("Invalid temporary file.")
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def persist(root, raw, rates, now, *, fixture=False, inputs=None):
    new = brief.validate(raw, rates, now, fixture=fixture, candidate=True)
    path = safe_path(root, FIXTURE if fixture else "published/" + brief.PUBLIC)
    previous = brief.validate(read(path), rates, now, fixture=fixture) if path.exists() else None
    changed = previous is None or changed_edition(previous, new)
    if inputs is not None and not fixture:
        from . import public_summary as summary

        companion = safe_path(root, "published/" + summary.PUBLIC)
        old = read(companion) if companion.exists() else None
        if old is not None:
            checked = summary.validate(old, previous, rates, now)
            if not changed:
                summary.preserve_matching(checked, inputs)
        # A matching edition keeps its original timestamp and rates cut-off.
        edition = new if changed else previous
        updated = summary.render(edition, rates, inputs, now)
        if updated is not None:
            summary.validate(updated, edition, rates, now)
        if updated != old:
            if updated is None:
                companion.unlink()
            else:
                replace(companion, updated)
    else:
        updated = old = None
    if changed:
        replace(path, brief.encode(new))
    return changed or updated != old


def run(args):
    now = datetime.now(PERTH)
    if args.as_at:
        now = datetime.fromisoformat(args.as_at)
        if now.utcoffset() is None or (args.check_live and now > datetime.now(PERTH)):
            raise NewsError("Invalid run time.")
    if args.fixture:
        now = now if args.as_at else DEMO_TIME
        data, rates = demo(now)
        changed = persist(ROOT, brief.encode(data), rates, now, fixture=True)
        print("Fixture updated." if changed else "Fixture unchanged.")
    elif args.check_live:
        # Read-only diagnostics need neither an approved checkout nor credentials.
        checked = datetime.now(PERTH)
        data = brief.collect(checked, {}, start=brief.week(now)[0], report=print)
        brief.validate(brief.encode(data), {}, checked, preview=True)
    else:
        if os.environ.get("FX_WEEKLY_NEWS_ENABLED") != "true":
            raise NewsError("Weekly publication disabled.")
        from . import public_summary as summary

        rates = public_rates(ROOT, now)
        if args.candidate:
            # Compare exclusions and stable IDs with a local check without logging feed text.
            def report_exclusion(line):
                if line.startswith("Excluded "):
                    print(line)

            data = brief.collect(now, rates, report=report_exclusion)
            data = brief.validate(brief.encode(data), rates, now, candidate=True)
            raw = summary.collect(data)
            checked, inputs = summary.unpack(raw, rates, now)
            display = summary.render(checked, rates, inputs, now)
            rows = summary.validate(display, checked, rates, now) if display else {}
            publishers = [s["publisher"] for s in data["sources"]]
            print("Selected publishers:", ", ".join(publishers) or "none")
            print(f"BNM noon: {data['rate_start']} to {data['rate_end']}. "
                  f"Comparison: {bool(display)}. Release summaries: {len(rows)}. "
                  "External model requests: 0.")
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="ascii") as output:
                output.write("candidate=" + base64.b64encode(raw).decode("ascii") + "\n")
        else:
            encoded = os.environ["NEWS_CANDIDATE"]
            if len(encoded) > 2 * brief.MAX_BYTES:
                raise NewsError("Unexpected handoff size.")
            data, inputs = summary.unpack(base64.b64decode(encoded, validate=True), rates, now)
            changed = persist(ROOT, brief.encode(data), rates, now, inputs=inputs)
            print("Edition updated." if changed else "Edition unchanged.")
            return
    if not args.fixture:
        print("Selected IDs:", ", ".join(item["id"] for item in data["sources"]) or "none")
    count = len(data["sources"])
    print(f"Week {data['week_start']} to {data['week_end']}, {data['status']}, "
          f"{count} {'link' if count == 1 else 'links'}. Incomplete indexes: {', '.join(data['incomplete']) or 'none'}.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    for action in ("fixture", "check-live", "candidate", "persist"):
        mode.add_argument("--" + action, action="store_true")
    parser.add_argument("--as-at", help="ISO date and time with offset for offline or read-only checks.")
    args = parser.parse_args(argv)
    if args.as_at and not (args.fixture or args.check_live):
        parser.error("Only checks can override the clock.")
    try:
        run(args)
    except (OSError, ValueError, OverflowError, KeyError):
        print("Weekly check failed. No new edition published.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
