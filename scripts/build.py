"""Build or check the static site. Only --demo includes synthetic rates."""

import argparse
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin

from . import brief, key_guard, weekly
from .demo_rates import demo_rates
from .public_rates import PERTH, PUBLIC, public_rates, safe_path
from .rates import RateError, Rates, snapshot

ROOT = Path(__file__).resolve().parents[1]
WEB = (
    "index.html", "mark.svg", "css/base.css", "css/dashboard.css",
    "js/main.js", "js/analysis/ranges.js", "js/analysis/rates.js", "js/i18n/index.js",
    "js/renderers/chart.js", "js/renderers/dashboard.js", "js/renderers/calculators.js",
    "js/utils/dates.js", "js/utils/snapshot.js", "js/utils/brief.js", "js/renderers/weekly.js",
)
VENDOR = {
    "vendor/echarts-6.1.0/echarts.common.min.js": "61f13280aba3161f77fc801bf5f9c786f55f10432153a0683fc5cc0700b013d5",
    "vendor/echarts-6.1.0/LICENSE": "634293835b43a6dd2094fa39182a3d9a6b9ca43b7fdb9ac354e8037af2a3093a",
    "vendor/echarts-6.1.0/NOTICE": "d491d358344f842685c1b1585970999db65fe30ecf7ef3867af8814f4016c016",
    "vendor/ibm-plex-sans-5.3.1/ibm-plex-sans-latin-wght-normal.woff2": "e2291e842cf5af167122a22881a740c7f2dda7716f1e8cd76680264f4a859470",
    "vendor/ibm-plex-sans-5.3.1/LICENSE": "d0283623ef57e722fd0eb688a8041589670c608ab780cd3612d06ba6f153d3fd",
}
DEMO = "data/demo-rates.json"
DEMO_BRIEF = "data/demo-brief.json"
PREVIEW = "data/bnm-preview.json"
SUMMARY = "data/public/summary.json"
SUMMARY_MODULE = "js/utils/summary.js"
PAGES_BASE = "https://dae-y.github.io/fx-lens/"
BLOCKED = re.compile(
    rb"sourceMappingURL|data/private/|github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,}"
    rb"""|(?i:authorization['"]?\s*[:=]\s*['"]?(?:bearer|basic)\s+\S+"""
    rb"""|(?:api[_-]?key|access[_-]?token)['"]?\s*[:=]\s*['"][^'"]+)"""
)


class BuildError(ValueError):
    """Safe build failure without file contents."""


def regular_file(root: Path, name: str) -> Path:
    path = root
    for part in Path(name).parts:
        path = path / part
        if part.startswith(".") or path.is_symlink():
            raise BuildError("Unsafe asset path.")
    if not path.is_file() or path.stat().st_nlink != 1:
        raise BuildError("Missing web asset.")
    return path


def web_assets(root: Path) -> dict[str, bytes]:
    files = {name: regular_file(root, name).read_bytes() for name in (*WEB, *VENDOR)}
    for name, digest in VENDOR.items():
        if hashlib.sha256(files[name]).hexdigest() != digest:
            raise BuildError("Vendor checksum mismatch.")
    return files


def mark_summary(files, checksum):
    marker = b'data-weekly="available"'
    if files["index.html"].count(marker) != 1 or b"data-summary=" in files["index.html"]:
        raise BuildError("Invalid summary marker.")
    files["index.html"] = files["index.html"].replace(marker, marker + f' data-summary="{checksum}"'.encode())


def select_mode(files: dict[str, bytes], mode: str) -> None:
    marker = b'data-snapshot="unavailable"'
    if files["index.html"].count(marker) != 1:
        raise BuildError("Missing or ambiguous snapshot mode.")
    attributes = f'data-snapshot="{mode}"'
    if brief.PUBLIC in files or DEMO_BRIEF in files:
        attributes += ' data-weekly="available"'
    files["index.html"] = files["index.html"].replace(marker, attributes.encode())
    if SUMMARY_MODULE not in files:
        for name in ("js/utils/brief.js", "js/i18n/index.js"):
            lines = files[name].splitlines(keepends=True)
            files[name] = b"".join(line for line in lines if not line.rstrip().endswith(b"// summary-only"))
    if mode in ("public", "unavailable"):
        # Keep local endpoints and preview captions out of public builds.
        for name in ("js/utils/snapshot.js", "js/utils/brief.js", "js/i18n/index.js", SUMMARY_MODULE):
            if name not in files:
                continue
            lines = files[name].splitlines(keepends=True)
            files[name] = b"".join(line for line in lines if not line.rstrip().endswith(b"// local-only"))


def bnm_json(rates: Rates) -> bytes:
    # Only serialise the validated values, never a second read of the source.
    return (json.dumps(snapshot(rates, "bnm"), allow_nan=False, indent=2) + "\n").encode("utf-8")


def assets(root: Path, demo: bool, require_public: bool = False) -> dict[str, bytes]:
    if require_public and demo:
        raise BuildError("A demo cannot be deployed.")
    files = web_assets(root)
    mode = "unavailable"
    checksum = None
    if demo:
        files[DEMO] = demo_rates()
        files[DEMO_BRIEF] = brief.encode(weekly.demo()[0])
        mode = "demo"
    elif require_public:
        now = datetime.now(PERTH)
        rates = public_rates(root, now)
        files[PUBLIC] = bnm_json(rates)
        path = safe_path(root, "published/" + brief.PUBLIC)
        names = list_files(path.parent, {"rates.json", "brief.json", "summary.json"})
        if path.exists():
            edition = brief.validate(weekly.read(path), rates, now)
            files[brief.PUBLIC] = brief.encode(edition)
        if "summary.json" in names:
            from . import public_summary

            if brief.PUBLIC not in files:
                raise BuildError("Missing weekly edition.")
            raw = weekly.read(safe_path(root, "published/" + SUMMARY))
            public_summary.validate(raw, edition, rates, now)
            files[SUMMARY] = raw
            files[SUMMARY_MODULE] = regular_file(root, SUMMARY_MODULE).read_bytes()
            checksum = public_summary.pin(raw, edition, rates)
        mode = "public"
    select_mode(files, mode)
    if checksum:
        mark_summary(files, checksum)
    return files


def list_files(folder: Path, allowed: set[str]) -> set[str]:
    if folder.is_symlink() or not folder.is_dir():
        raise BuildError("Invalid output directory.")
    directories = {str(p) for name in allowed for p in Path(name).parents}
    found = set()
    for path in folder.rglob("*"):
        name = path.relative_to(folder).as_posix()
        if path.is_symlink() or path.name.startswith("."):
            raise BuildError("Unexpected hidden file or symlink in output.")
        if path.is_dir() and name in directories:
            continue
        if name not in allowed or not path.is_file() or path.stat().st_nlink != 1:
            raise BuildError("Unexpected entry in output.")
        found.add(name)
    return found


def check_paths(files: dict[str, bytes]) -> None:
    """Follow the site's static HTML, CSS and module references from /fx-lens/."""
    pending = ["index.html"]
    visited = set()
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        if name not in WEB and name != SUMMARY_MODULE:
            continue
        source = files[name].decode("utf-8")
        if name.endswith(".js"):
            targets = re.findall(r"""(?:\bfrom\s+|\bimport\s*(?:\(\s*)?|\bnew URL\(\s*)['"]([^'"]+)""", source)
        elif name.endswith(".css"):
            targets = re.findall(r"""(?:url\(\s*|@import\s+)['"]?([^'")\s]+)""", source, re.I)
        else:
            targets = re.findall(r"""\b(?:src|href)\s*=\s*['"]?([^'"\s>]+)""", source, re.I)
        for target in targets:
            url = urljoin(PAGES_BASE + name, target)
            if not target.startswith(("./", "../")) or not url.startswith(PAGES_BASE):
                raise BuildError("Asset leaves the project subpath.")
            asset = url.removeprefix(PAGES_BASE)
            # The shared loader only requests the selected snapshot.
            if name == "js/utils/snapshot.js" and asset in {PUBLIC, DEMO, PREVIEW} and asset not in files:
                continue
            if name == "js/utils/brief.js" and asset in {brief.PUBLIC, DEMO_BRIEF} and asset not in files:
                continue
            if name == SUMMARY_MODULE and asset == SUMMARY and "data/weekly-summary.json" in files:
                continue
            if asset not in files:
                raise BuildError("Unresolved asset reference.")
            pending.append(asset)
    if any(name not in visited and Path(name).name not in {"LICENSE", "NOTICE"} for name in files):
        raise BuildError("Unreachable site asset.")


def check(folder: Path, expected: dict[str, bytes]) -> None:
    if list_files(folder, set(expected)) != set(expected):
        raise BuildError("Incomplete output.")
    for name, content in expected.items():
        key_guard.check_name(name.encode())
        raw = (folder / name).read_bytes()
        if key_guard.SECRET.search(raw) or key_guard.ASSIGN.search(raw) or BLOCKED.search(raw):
            raise BuildError("Blocked content in output.")
        if raw != content:
            raise BuildError("Output differs from the validated build.")
    check_paths(expected)


def write_site(output: Path, files: dict[str, bytes], allowed: set[str]) -> None:
    if not files.keys() <= allowed:
        raise BuildError("Unexpected site asset.")
    if output.is_symlink() or output.exists():
        # Preserve unrelated files rather than deleting an unknown directory.
        list_files(output, allowed)
    with TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / "site"
        old = Path(temp) / "old"
        for name, content in files.items():
            path = staged / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        check(staged, files)
        if output.exists():
            os.replace(output, old)
        try:
            os.replace(staged, output)
        except OSError:
            if old.exists():
                os.replace(old, output)
            raise


def build(root: Path, demo: bool, check_only: bool = False, *, require_public: bool = False) -> int:
    output = root / "dist"
    files = assets(root, demo, require_public)
    if not check_only:
        write_site(output, files, {*WEB, *VENDOR, DEMO, DEMO_BRIEF, PUBLIC, brief.PUBLIC, SUMMARY, SUMMARY_MODULE})
    check(output, files)
    return len(files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Include the deterministic demo.")
    mode.add_argument("--require-public", action="store_true", help="Require approved, current fx-data rates.")
    parser.add_argument("--check", action="store_true", help="Verify dist without writing.")
    args = parser.parse_args()
    try:
        count = build(ROOT, args.demo, args.check, require_public=args.require_public)
    except (BuildError, RateError, brief.NewsError, key_guard.Blocked, OSError, UnicodeError):
        print("Site check failed. Verify inputs, dependencies and the dist allowlist.")
        return 1
    label = "demo" if args.demo else "public" if args.require_public else "production"
    print(f"Verified dist/ ({label}, {count} files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
