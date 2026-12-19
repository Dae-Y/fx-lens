"""Build a local BNM dashboard in ignored storage. Never write to Pages dist/."""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from . import bnm, build, key_guard, public_rates
from .rates import RateError, Rates, read_snapshot

OUTPUT = ".cache/bnm-preview/dist"


def preview(root: Path, now: datetime, *, live: bool) -> Rates:
    today = now.astimezone(bnm.MALAYSIA).date()
    _, coverage = public_rates.read_decision(root, today)
    output = root / OUTPUT
    path = public_rates.safe_path(root, f"{OUTPUT}/{build.PREVIEW}")
    previous = read_snapshot(path, "bnm", today, upgrade_preview=live) if output.exists() else {}
    if live:
        rates = public_rates.collect(previous, coverage, now)
    else:
        public_rates.check_history(previous, coverage, bnm.cutoff(now))
        rates = previous

    files = build.web_assets(root)
    files[build.PREVIEW] = build.bnm_json(rates)
    build.select_mode(files, "preview")
    # Reuse an identical preview, including its file timestamps. A dashboard
    # edit still needs a rebuild even on days with no new rates.
    if live and (rates != previous or build.list_files(output, set(files)) != set(files)
                 or any((output / name).read_bytes() != raw for name, raw in files.items())):
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        build.write_site(output, files, {*build.WEB, *build.VENDOR, build.PREVIEW})
    build.check(output, files)
    return rates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Fetch and validate the official noon CSV.")
    mode.add_argument("--check", action="store_true", help="Check the existing preview offline.")
    args = parser.parse_args(argv)
    try:
        rates = preview(build.ROOT, datetime.now(bnm.MALAYSIA), live=args.live)
    except (RateError, build.BuildError) as error:
        print(f"BNM preview stopped: {error}", file=sys.stderr)
        return 1
    except (key_guard.Blocked, OSError, UnicodeError):
        print("BNM preview stopped. Check the files and output directory.", file=sys.stderr)
        return 1
    print(f"Verified {OUTPUT}/ (BNM 1200 middle, {len(rates)} sessions, {min(rates)} to {max(rates)}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
