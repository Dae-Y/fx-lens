"""Preview a completed week alongside the locally recorded public BNM snapshot."""

import argparse
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from . import bnm, brief, build, key_guard, public_rates, weekly
from .public_rates import PERTH, safe_path
from .rates import Rates, parse_day, read_snapshot

OUTPUT = ".cache/weekly-preview/dist"
ALLOWED = {*build.WEB, *build.VENDOR, build.PREVIEW, brief.PUBLIC}


def local_rates(root: Path, today: date) -> Rates:
    # Read one public blob. No checkout, fetch or publication flags.
    with TemporaryDirectory() as folder:
        path = Path(folder) / "rates.json"
        with path.open("wb") as output:
            subprocess.run(["git", "cat-file", "blob", "refs/remotes/origin/fx-data:" + build.PUBLIC],
                           cwd=root, stdout=output, stderr=subprocess.DEVNULL, check=True,
                           env={"GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"})
        return read_snapshot(path, "bnm", today)


def preview(root: Path, now: datetime, *, live: bool, start=None, report=None) -> dict:
    today = now.astimezone(PERTH).date()
    decision, coverage = public_rates.read_decision(root, today)
    if (decision.get("approved") is not True or parse_day(decision.get("approved_on")) > today
            or not decision.get("reuse_basis")):
        raise brief.NewsError("Missing approval.")
    output = root / OUTPUT
    path = safe_path(root, f"{OUTPUT}/{brief.PUBLIC}")
    rates_path = safe_path(root, f"{OUTPUT}/{build.PREVIEW}")
    previous = None
    if output.exists():
        build.list_files(output, ALLOWED)
        rates = read_snapshot(rates_path, "bnm", today)
        previous = brief.validate(weekly.read(path), rates, now, preview=True)
    if live:
        start, _ = brief.completed_week(now, start)
        rates = local_rates(root, today)
        public_rates.check_history(rates, coverage, bnm.cutoff(now))
        new = brief.collect(now, rates, start=start, report=report)
        data = brief.validate(brief.encode(new), rates, now, preview=True)
        if previous and not weekly.changed_edition(previous, data):
            data = previous
    else:
        if not previous or (start and start.isoformat() != previous["week_start"]):
            raise brief.NewsError("No matching preview.")
        data = previous
        public_rates.check_history(rates, coverage, bnm.cutoff(datetime.fromisoformat(data["verified_at"])))

    files = build.web_assets(root)
    files[build.PREVIEW] = build.bnm_json(rates)
    files[brief.PUBLIC] = brief.encode(data)
    build.select_mode(files, "preview")
    if live and (not previous or any(not (output / name).exists() or (output / name).read_bytes() != raw
                                    for name, raw in files.items())):
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        build.write_site(output, files, ALLOWED)
    build.check(output, files)
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Check public release indexes and build locally.")
    mode.add_argument("--check", action="store_true", help="Check the existing preview offline.")
    parser.add_argument("--week", help="Perth Monday (YYYY-MM-DD) of a completed week.")
    args = parser.parse_args(argv)
    try:
        start = parse_day(args.week) if args.week else None
        data = preview(build.ROOT, datetime.now(PERTH), live=args.live, start=start, report=print)
    except (ValueError, OverflowError, key_guard.Blocked, OSError, subprocess.SubprocessError):
        print("Preview failed. Check the completed week, local origin/fx-data and public indexes.", file=sys.stderr)
        return 1
    print(f"Verified {OUTPUT}/ ({data['week_start']} to {data['week_end']}, {data['status']}, "
          f"{len(data['sources'])} links, BNM to {data['rates_as_of']}, checked {data['verified_at']}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
