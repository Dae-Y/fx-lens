"""Assemble or verify a closed week's local dashboard without fetching anything."""

import argparse
import ctypes
import hashlib
import json
import os
import sys
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from . import brief, build, key_guard, preview_weekly, weekly_summary
from .public_rates import PERTH, ROOT, safe_path
from .rates import Rates, parse_day

OUTPUT = ".cache/summary-preview/dist"
DISPLAY = "data/weekly-summary.json"
ALLOWED = {*preview_weekly.ALLOWED, build.SUMMARY_MODULE, DISPLAY}


def compact(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def binding(edition, rates: Rates) -> bytes:
    """Match JS JSON.stringify for the two bounded BNM pairs and ordered public links."""
    def pair(key):
        return [int(n) if float(n).is_integer() else n for n in rates[parse_day(edition[key])]]

    sources = [[s[k] for k in ("id", "publisher", "published_at", "title", "url", "later")]
               for s in edition["sources"]]
    return compact([edition["verified_at"], edition["status"], pair("rate_start"), pair("rate_end"), sources])


def display(result: weekly_summary.Summary, rates: Rates) -> tuple[bytes, str]:
    if result.status not in ("verified", "empty", "partial") or result.direction is None:
        raise build.BuildError("Cannot replace a preview with unchecked input.")
    edition = result.edition
    data = {key: edition[key] for key in ("week_start", "week_end", "rate_start", "rate_end")}
    data.update(schema_version=1, direction=asdict(result.direction),
                items=[{"source_id": event.source_id, "text": asdict(event.row), "note": asdict(event.note)}
                       for event in result.events])
    raw = compact(data) + b"\n"
    if len(raw) > 8192:
        raise build.BuildError("Oversized summary.")
    # Only public display bytes and public observations contribute to this integrity check.
    return raw, hashlib.sha256(raw + binding(edition, rates)).hexdigest()


def assemble(root: Path, start: date, now: datetime):
    result, rates = weekly_summary.load(root, start, now)
    raw, checksum = display(result, rates)
    files = build.web_assets(root)
    files[build.PREVIEW] = build.bnm_json(rates)
    files[brief.PUBLIC] = brief.encode(result.edition)
    files[build.SUMMARY_MODULE] = build.regular_file(root, build.SUMMARY_MODULE).read_bytes()
    files[DISPLAY] = raw
    build.select_mode(files, "preview")
    marker = b'data-weekly="available"'
    if files["index.html"].count(marker) != 1 or b"data-summary=" in files["index.html"]:
        raise build.BuildError("Invalid preview marker.")
    files["index.html"] = files["index.html"].replace(marker, marker + f' data-summary="{checksum}"'.encode())
    if set(files) != ALLOWED:
        raise build.BuildError("Unexpected preview files.")
    return files


def install(output: Path, files: dict[str, bytes]):
    """Swap checked directories atomically on WSL/Linux. Fail closed without renameat2."""
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "ready"
        build.write_site(staged, files, ALLOWED)
        if not output.exists():
            staged.rename(output)
            return
        build.list_files(output, ALLOWED)
        exchange = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
        if exchange is None:
            raise build.BuildError("Atomic directory exchange unavailable.")
        # AT_FDCWD and RENAME_EXCHANGE. The old directory is now inside the temporary folder.
        if exchange(-100, os.fsencode(staged), -100, os.fsencode(output), 2):
            raise OSError(ctypes.get_errno(), "Preview exchange failed.")


def preview(root: Path, start: date, now: datetime, *, check_only: bool):
    output = safe_path(root, f"{OUTPUT}/index.html").parent
    files = assemble(root, start, now)
    if not check_only:
        existing = build.list_files(output, ALLOWED) if output.exists() else set()
        if existing != ALLOWED or any((output / name).read_bytes() != raw for name, raw in files.items()):
            install(output, files)
    build.check(output, files)
    return len(files)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--check", action="store_true", help="Verify all files without writing.")
    parser.add_argument("--week", required=True, help="Completed Perth week, starting Monday.")
    args = parser.parse_args(argv)
    try:
        start = parse_day(args.week)
        count = preview(ROOT, start, datetime.now(PERTH), check_only=args.check)
    except (ValueError, OSError, OverflowError, key_guard.Blocked):
        print("Preview check failed. Check the week, v2 evidence and local assets.", file=sys.stderr)
        return 1
    print(f"Verified {OUTPUT}/ · {start} · {count} files · external model requests: 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
