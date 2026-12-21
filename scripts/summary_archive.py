"""Read one pinned pair of public files and recover dated evidence outside the site."""

import argparse
import os
import re
import subprocess
import sys
from contextlib import closing
from datetime import date, datetime
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from . import bnm, brief, build, evidence, news_sources as news, public_rates, weekly
from .news_sources import NewsError
from .public_rates import PERTH, ROOT, safe_path
from .rates import Rates, parse_day, read_snapshot

BASE = ".cache/summary-inputs"
BUNDLES = evidence.BASE + "/archive"
FILES = (build.PUBLIC, brief.PUBLIC)
ISSUES = frozenset(evidence.PROBES[key] for key in ("rba-2026-12-08", "abs-2026-12-17"))


def pinned(root: Path, ref: str, github: bool) -> dict[str, bytes]:
    """Read both blobs at one immutable commit. Never contact a remote implicitly."""
    if not re.fullmatch("[0-9a-f]{40}", ref):
        raise NewsError("Expected a full commit ID.")
    result = {}
    for name in FILES:
        if github:
            with closing(news.PublicConnection("raw.githubusercontent.com", timeout=10)) as conn:
                conn.request("GET", f"/Dae-Y/fx-lens/{ref}/{name}", headers={"Accept-Encoding": "identity"})
                raw = news.read_body(conn.getresponse(), monotonic() + 20)
        else:
            raw = subprocess.check_output(
                ["git", "cat-file", "blob", f"{ref}:{name}"], cwd=root, stderr=subprocess.DEVNULL,
                env={"GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}, timeout=15)
        result[Path(name).name] = raw
    return result


def checked(root: Path, folder: Path, start: date, now: datetime) -> tuple[dict, Rates]:
    brief.completed_week(now, start)
    today = now.astimezone(PERTH).date()
    policy, coverage = public_rates.read_decision(root, today)
    if (policy.get("approved") is not True or not policy.get("reuse_basis")
            or parse_day(policy.get("approved_on")) > today):
        raise NewsError("Missing approval.")
    rates = read_snapshot(safe_path(folder, "rates.json"), "bnm", today)
    edition = brief.validate(weekly.read(safe_path(folder, "brief.json")), rates, now, preview=True)
    if edition["week_start"] != start.isoformat():
        raise NewsError("Mismatched edition.")
    as_of = parse_day(edition["rates_as_of"])
    original = {day: pair for day, pair in rates.items() if day <= as_of}
    public_rates.check_history(original, coverage, bnm.cutoff(datetime.fromisoformat(edition["verified_at"])))
    if max(rates) > as_of:
        if max(rates) > bnm.cutoff(now):
            raise NewsError("Future BNM session.")
        public_rates.check_history(rates, coverage, max(rates))
    return edition, rates


def inputs(root: Path, start: date, now: datetime) -> tuple[dict, Rates, bytes | None]:
    """Prefer the requested archive. Never mix it with another preview's evidence."""
    folder = safe_path(root, f"{BASE}/{start}/brief.json").parent
    if folder.exists():
        edition, rates = checked(root, folder, start, now)
        base = BUNDLES
    else:
        edition, rates = evidence.load_preview(root, start, now)
        base = evidence.BASE + "/live"
    try:
        raw = evidence.read_file(safe_path(root, f"{base}/{start}.json"))
    except (OSError, ValueError):
        raw = None
    return edition, rates, raw


def verify(raw, edition, rates, now):
    data = evidence.validate(raw, edition, rates, now)
    if evidence.failed(data):
        raise NewsError("Unverified publication.")
    return data


def recover(root: Path, start: date, now: datetime, ref: str, github=False):
    """Publish the pair locally first, so an outage can still leave working links."""
    brief.completed_week(now, start)
    files = pinned(root, ref, github)
    folder = safe_path(root, f"{BASE}/{start}/brief.json").parent
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        staged = Path(tmp) / "week"
        staged.mkdir(mode=0o700)
        for name, raw in files.items():
            (staged / name).write_bytes(raw)
        edition, rates = checked(root, staged, start, now)
        meta, sources = evidence.context(edition, rates, now)
        if folder.exists():
            if any(safe_path(folder, name).read_bytes() != raw for name, raw in files.items()):
                raise NewsError("Existing archive differs.")
        else:
            staged.rename(folder)

    path = safe_path(root, f"{BUNDLES}/{start}.json")
    if path.exists():
        return verify(evidence.read_file(path), edition, rates, now)

    def approved_issue(source):
        if source["url"] not in ISSUES:
            raise NewsError("Outside the approved recovery scope.")
        return evidence.fetch(source)

    records = [evidence.inspect(item, approved_issue) for item in sources]
    data = evidence.bundle(meta, records, now.astimezone(PERTH).date())

    def confirm(raw):
        return evidence.validate(raw, edition, rates, now, confirmed=records)

    evidence.persist(path, data, confirm)
    return confirm(evidence.read_file(path))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recover", action="store_true", help="Read approved, dated public issues if needed.")
    mode.add_argument("--check", action="store_true", help="Check local v2 evidence offline.")
    parser.add_argument("--week", required=True, help="Perth Monday of a closed week.")
    parser.add_argument("--commit", help="Full fx-data commit ID for recovery.")
    parser.add_argument("--github", action="store_true", help="Use public HTTPS for both pinned blobs.")
    args = parser.parse_args(argv)
    if args.recover != (args.commit is not None) or (args.check and args.github):
        parser.error("Only --recover uses --commit and optional --github.")
    try:
        start, now = parse_day(args.week), datetime.now(PERTH)
        if args.recover:
            if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ:
                raise NewsError("Local recovery only.")
            data = recover(ROOT, start, now, args.commit, args.github)
        else:
            edition, rates, raw = inputs(ROOT, start, now)
            data = verify(raw or b"", edition, rates, now)
        evidence.report(data)
        print(f"Schema 2 validated. Edition checked {data['verified_at']}, issues accessed {data['accessed_on']}.")
        return 0
    except (ValueError, OSError, HTTPException, subprocess.SubprocessError, OverflowError):
        print("Archive check failed. Check pinned inputs and dated issues. Existing records retained.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
