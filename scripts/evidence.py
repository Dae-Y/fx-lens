"""Inspect a completed local edition or check one fixed publication without issuing a week."""

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic
from urllib.parse import urlsplit

from . import bnm, brief, build, economic_facts as facts, news_sources as news
from . import preview_weekly, public_rates, weekly
from .news_sources import NewsError
from .public_rates import PERTH, ROOT, safe_path
from .rates import decode_json, parse_day, read_snapshot

LEGACY_BASE = ".cache/evidence"
SCHEMA = 2
BASE = f"{LEGACY_BASE}/v{SCHEMA}"
MAX_BYTES = 16_384
PROBES = {
    "rba-2026-12-08": news.RBA + "/media-releases/2026/mr-26-33.html",
    "rba-2026-11-03": news.RBA + "/media-releases/2026/mr-26-30.html",
    "rba-2025-08-12": news.RBA + "/media-releases/2025/mr-25-22.html",
    "abs-2026-12-17": facts.SERIES + "nov-2026",
}


def fetch(source: dict) -> bytes:
    """Opt in only for the supported dated HTML issues. Refuse every redirect."""
    if facts.adapter(source) not in ("decision", "labour"):
        raise NewsError("No approved adapter.")
    url = urlsplit(source["url"])
    deadline = monotonic() + 18
    for _ in range(2):
        if monotonic() >= deadline:
            break
        conn = news.PublicConnection(url.hostname, timeout=6)
        try:
            conn.request("GET", url.path, headers={
                "User-Agent": "FX-Lens/1.0 (local release check)", "Accept": "text/html",
                "Accept-Encoding": "identity",
            })
            response = conn.getresponse()
            if response.status in (502, 503, 504):
                continue
            if (response.status != 200 or not re.fullmatch(
                    r'text/html(?:\s*;\s*charset="?utf-8"?)?', response.getheader("Content-Type", ""), re.I)
                    or response.getheader("Content-Range") or response.getheader("Content-Disposition")):
                raise NewsError("Publication unavailable.")
            return news.read_body(response, deadline)
        except TimeoutError:
            break
        except (OSError, HTTPException):
            continue
        finally:
            conn.close()
    raise NewsError("Publication unavailable.")


def probe(name, today):
    url = PROBES[name]
    publisher = name[:3].upper()
    day = parse_day(name[4:])
    if day > today:
        raise NewsError("Future publication.")
    source = {"publisher": publisher, "title": facts.DECISION if publisher == "RBA" else facts.LABOUR, "url": url}
    issued, values = facts.extract(source, fetch(source), day)
    period = day.isoformat() if publisher == "RBA" else facts.issue_month(url).strftime("%Y-%m")
    source_id = hashlib.sha256(url.encode()).hexdigest()[:24]
    print(f"{name} verified, issued {issued.isoformat()}, period {period} (probe only)")
    print_rows(fact_rows(source_id, facts.adapter(source), period, values))


def digest(value) -> str:
    normalised = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(normalised.encode()).hexdigest()


def fact_rows(source_id, kind, period, values):
    facts.check_values(kind, period, values)
    if kind == "decision":
        units = {"decision_date": "date", "decision": "category", facts.TARGET: "per_cent",
                 facts.CHANGE: "basis_points"}
        adjustment = "not_applicable"
    else:
        units = {facts.RATE: "per_cent", facts.LEVEL: "people", facts.MOVEMENT: "people"}
        adjustment = "seasonally_adjusted"
    rows = []
    for key, unit in units.items():
        if key not in values:  # A move need not quote a size.
            continue
        if kind == "decision":
            locator = {"section": "decision", "paragraph": 1}
            if key == "decision_date":
                locator.update(header="time[itemprop=datePublished]", basis="meeting_today")
            elif key == facts.CHANGE:
                locator["basis"] = ("derived_from_explicit_hold" if values["decision"].value == "hold"
                                    else "stated_size_and_direction")
            else:
                locator["basis"] = "stated"
        else:
            locator = {
                "caption": facts.CAPTION,
                "row": facts.UNEMPLOYMENT if key == facts.RATE else facts.EMPLOYED,
                "column": facts.MONTHLY if key == facts.MOVEMENT else datetime.strptime(
                    period, "%Y-%m").strftime("%b-%y"),
            }
        rows.append({
            "id": digest([source_id, period, key])[:24], "indicator": key,
            "value": values[key].value, "unit": unit, "adjustment": adjustment,
            "revision": values[key].revision, "locator": locator,
        })
    return rows


def record(source, status, values):
    kind = facts.adapter(source)
    allowed = ("verified", "ambiguous", "unavailable") if kind in ("decision", "labour") else (kind,)
    if status not in allowed:
        raise NewsError("Unexpected extraction status.")
    item = {k: source[k] for k in ("id", "publisher", "url", "published_at", "later")}
    item["timing"] = "subsequent_context" if item["later"] else "by_cutoff"
    item["title"] = source["title"] if kind != "unsupported" else None
    item["permitted_use"] = {"decision": "rba_financial_data_section_5",
                             "labour": "abs_cc_by_4.0"}.get(kind, "link_only")
    item["attribution"] = (f"Source: RBA {source['url'].split('/')[-2]}" if source["publisher"] == "RBA"
                           else source["attribution"])
    item["status"] = status
    item["reference_period"] = None
    item["facts"] = []
    if status == "verified":
        when = news.publication(source["published_at"], "brief")
        period = (when.astimezone(news.SYDNEY).date().isoformat() if kind == "decision"
                  else facts.issue_month(source["url"]).strftime("%Y-%m"))
        item["reference_period"] = period
        item["facts"] = fact_rows(item["id"], kind, period, values)
    elif values:
        raise NewsError("Unverified facts.")
    return item


def inspect(source, read):
    kind = facts.adapter(source)
    if kind in ("link_only", "unsupported"):
        return record(source, kind, {})
    try:
        raw = read(source)
    except (OSError, HTTPException, ValueError):
        return record(source, "unavailable", {})
    try:
        _, values = facts.extract(source, raw, news.publication(source["published_at"], "brief"))
    except (ValueError, OverflowError):
        return record(source, "ambiguous", {})
    return record(source, "verified", values)


def context(edition, rates, now, *, fixture=False):
    """Rebuild the selection, cut-offs and stable IDs before trusting a link or a cache."""
    trusted = brief.validate(brief.encode(edition), rates, now, fixture=fixture, preview=True)
    start, end = (parse_day(trusted[key]) for key in ("rate_start", "rate_end"))
    if not start < end:
        raise NewsError("Two distinct observations required.")
    as_of = parse_day(trusted["rates_as_of"])
    meta = {k: trusted[k] for k in ("week_start", "week_end", "rate_start", "rate_end", "rates_as_of")}
    meta.update(schema_version=SCHEMA, origin=trusted["origin"], weekly_status=trusted["status"],
                incomplete=trusted["incomplete"], verified_at=trusted["verified_at"],
                rates_digest=digest([(d.isoformat(), rates[d]) for d in sorted(rates) if d <= as_of]))
    return meta, trusted["sources"]


def bundle(meta, records, accessed):
    data = meta | {"accessed_on": accessed.isoformat(), "sources": records}
    return data | {"digest": digest(data)}


def validate(raw, edition, rates, now, *, fixture=False, legacy=False, confirmed=None):
    """Check the cache against the weekly selection and, when available, a fresh extraction."""
    if len(raw) > MAX_BYTES:
        raise NewsError("Oversized evidence.")
    meta, selected = context(edition, rates, now, fixture=fixture)
    try:
        data = decode_json(raw)
        accessed = parse_day(data["accessed_on"])
        if not datetime.fromisoformat(meta["verified_at"]).date() <= accessed <= now.astimezone(PERTH).date():
            raise NewsError("Unexpected access date.")
        records = []
        for source, cached in zip(selected, data["sources"], strict=True):
            values = {f["indicator"]: facts.Reading(f["value"], f["revision"]) for f in cached["facts"]}
            records.append(record(source, cached["status"], values))
        if confirmed is not None and records != confirmed:
            raise NewsError("Figures differ from the checked issues.")
        if legacy:
            # Reproduce the original digest without upgrading or rewriting the saved record.
            meta["schema_version"] = 1
            for item in records:
                if item["publisher"] == "RBA":
                    for row in item["facts"]:
                        row["locator"] = {"section": "decision", "paragraph": 1}
        expected = bundle(meta, records, accessed)
        if data != expected or digest(data) != digest(expected):
            raise NewsError("Inconsistent evidence.")
        return expected
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
        raise NewsError("Invalid evidence.") from None


def load_preview(root: Path, start: date, now: datetime):
    brief.completed_week(now, start)
    today = now.astimezone(PERTH).date()
    decision, coverage = public_rates.read_decision(root, today)
    if (decision.get("approved") is not True or not decision.get("reuse_basis")
            or parse_day(decision.get("approved_on")) > today):
        raise NewsError("Missing approval.")
    folder = preview_weekly.OUTPUT
    rates = read_snapshot(safe_path(root, f"{folder}/{build.PREVIEW}"), "bnm", today)
    raw = weekly.read(safe_path(root, f"{folder}/{brief.PUBLIC}"))
    data = brief.validate(raw, rates, now, preview=True)
    if data["week_start"] != start.isoformat():
        raise NewsError("No matching preview.")
    as_of = parse_day(data["rates_as_of"])
    original = {day: pair for day, pair in rates.items() if day <= as_of}
    public_rates.check_history(original, coverage, bnm.cutoff(datetime.fromisoformat(data["verified_at"])))
    return data, original


def sample():
    now = weekly.DEMO_TIME
    _, rates = weekly.demo()
    releases = [
        news.Release("RBA", news.publication("2026-12-15T14:30+11:00", "rba"), facts.DECISION,
                     news.RBA + "/media-releases/2026/mr-26-980.html"),
        news.Release("ABS", news.publication("2026-12-18T16:30+11:00", "abs"), facts.LABOUR,
                     facts.SERIES + "oct-2026"),
        news.parse("statistics", weekly.sample("statistics", 0)).releases[0],
    ]
    return brief.edition(now, rates, releases, [], fixture=True), rates


def example(source):
    path = {"decision": "decision.html", "labour": "labour.html"}[facts.adapter(source)]
    return safe_path(ROOT, "tests/fixtures/evidence/" + path).read_bytes()


def read_file(path):
    with path.open("rb") as handle:
        return handle.read(MAX_BYTES + 1)


def failed(data):
    return any(item["status"] in ("ambiguous", "unavailable") for item in data["sources"])


def persist(path, data, verify):
    if failed(data):
        raise NewsError("Incomplete evidence.")
    raw = brief.encode(data)
    verify(raw)
    if path.exists():
        previous = read_file(path)
        # Keep the original citation date if nothing substantive changed.
        old = decode_json(previous)
        if {**old, "accessed_on": data["accessed_on"], "digest": data["digest"]} == data:
            verify(previous)
            return False
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = NamedTemporaryFile(dir=path.parent, prefix=".evidence-", delete=False)
    try:
        with temp:
            temp.write(raw)
            temp.flush()
            os.fsync(temp.fileno())
        if verify(read_file(Path(temp.name))) != data:
            raise NewsError("Temporary evidence changed.")
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    return True


def print_rows(rows):
    for row in rows:
        print(f"  {row['indicator']} {row['value']} {row['unit']}" +
              (f" ({row['revision']})" if row["revision"] else ""))


def report(data):
    print(f"Week {data['week_start']} to {data['week_end']}, coverage {data['weekly_status']}, "
          f"comparison {data['rate_start']} to {data['rate_end']}.")
    for item in data["sources"]:
        print(item["publisher"], item["status"], item["timing"])


def run(args):
    now = weekly.DEMO_TIME if args.fixture else datetime.now(PERTH)
    if args.probe:
        probe(args.probe, now.date())
        return 0
    edition, rates = sample() if args.fixture else load_preview(ROOT, parse_day(args.week), now)
    meta, selected = context(edition, rates, now, fixture=args.fixture)
    mode = "fixture" if args.fixture else "live"
    name = f"{mode}/{meta['week_start']}.json"
    relative = f"{BASE}/{name}"
    path = safe_path(ROOT, relative)

    if args.check:
        legacy = not path.exists()
        if legacy:
            relative = f"{LEGACY_BASE}/{name}"
            path = safe_path(ROOT, relative)
        data = validate(read_file(path), edition, rates, now, legacy=legacy)
        if legacy:
            print("Schema 1 has paragraph-only RBA locations. Use --live for a separate schema 2 check.")
        print(f"Offline check of {relative}, accessed {data['accessed_on']}. No live check.")
        report(data)
        return int(failed(data))

    records = [inspect(source, example if args.fixture else fetch) for source in selected]

    def verify(raw):
        return validate(raw, edition, rates, now, fixture=args.fixture, confirmed=records)

    data = bundle(meta, records, now.date())
    report(data)
    if failed(data):
        print("Incomplete refresh. No evidence replaced.", file=sys.stderr)
        return 1
    changed = persist(path, data, verify)
    print(f"{mode.capitalize()} evidence {'updated' if changed else 'unchanged'} in {relative}.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", action="store_true", help="Replay synthetic data offline.")
    mode.add_argument("--live", action="store_true", help="Check the matching preview's supported issues.")
    mode.add_argument("--check", action="store_true", help="Validate a saved live bundle offline.")
    mode.add_argument("--probe", choices=PROBES, help="Read one designated publication without saving it.")
    parser.add_argument("--week", help="Perth Monday of the completed local preview.")
    args = parser.parse_args(argv)
    if (args.live or args.check) != (args.week is not None):
        parser.error("Use --week only with --live or --check. Both require it.")
    try:
        return run(args)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, HTTPException):
        print("Evidence check failed. Check the completed week and matching preview. No file replaced.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
