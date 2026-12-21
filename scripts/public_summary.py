"""Publish deterministic weekly text. Only the read-only collector fetches release pages."""

import hashlib
import json
from dataclasses import asdict

from . import analysis, brief, economic_facts as facts, evidence, news_sources as news, weekly_summary
from .news_sources import NewsError
from .public_rates import PERTH
from .rates import Rates, decode_json, parse_day

PUBLIC = "data/public/summary.json"
MAX_BYTES = 8192


def compact(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def binding(edition, rates: Rates) -> bytes:
    """Match JS JSON.stringify for the two bounded BNM pairs and ordered public links."""
    def pair(key):
        return [int(n) if float(n).is_integer() else n for n in rates[parse_day(edition[key])]]

    sources = [[s[k] for k in ("id", "publisher", "published_at", "title", "url", "later")]
               for s in edition["sources"]]
    return compact([edition["verified_at"], edition["status"], pair("rate_start"), pair("rate_end"), sources])


def pin(raw, edition, rates):
    return hashlib.sha256(raw + binding(edition, rates)).hexdigest()


def eligible(edition):
    if edition["status"] == "complete":
        for source in edition["sources"]:
            if not source["later"] and facts.adapter(source) in ("decision", "labour"):
                yield source


def collect(edition):
    """Pass only the checked readings and reference period across the job boundary."""
    reports = {}
    for source in eligible(edition):
        record = evidence.inspect(source, evidence.fetch)
        flags = {row["revision"] for row in record["facts"]}
        if record["status"] == "verified" and len(flags) == 1:
            reports[source["id"]] = {
                "period": record["reference_period"], "revision": flags.pop(),
                "values": {row["indicator"]: row["value"] for row in record["facts"]},
            }
        else:
            reports[source["id"]] = "unavailable" if record["status"] == "unavailable" else "ambiguous"
    return compact({"brief": edition, "reports": reports})


def checked_inputs(source, values, revision, *, display=False):
    kind = facts.adapter(source)
    day = news.publication(source["published_at"], "brief").astimezone(news.SYDNEY).date()
    if kind == "labour":
        month = facts.issue_month(source["url"])
        facts.require(month < day.replace(day=1))
        period = month.strftime("%Y-%m")
    else:
        period = day.isoformat()
    readings = {key: facts.Reading(value, revision) for key, value in values.items()}
    facts.check_values(kind, period, readings, display=display)
    return period


def unpack(raw, rates, now):
    """Recheck the selected links, cut-off, permitted use and typed values in the writer."""
    if len(raw) > brief.MAX_BYTES:
        raise NewsError("Oversized weekly handoff.")
    candidate = decode_json(raw)
    try:
        facts.require(set(candidate) == {"brief", "reports"})
        edition = brief.validate(brief.encode(candidate["brief"]), rates, now, candidate=True)
        reports = candidate["reports"]
        allowed = {s["id"]: s for s in eligible(edition)}
        facts.require(isinstance(reports, dict) and reports.keys() == allowed.keys())
        inputs = {}
        for key, report in reports.items():
            if report == "unavailable":
                inputs[key] = None  # Only transient outages may reuse a previously verified row.
                continue
            if report == "ambiguous":
                continue
            facts.require(set(report) == {"period", "revision", "values"})
            values, revision = report["values"], report["revision"]
            facts.require(checked_inputs(allowed[key], values, revision) == report["period"])
            # The ABS level is checked in both jobs, but never exported.
            inputs[key] = {"values": {k: v for k, v in values.items() if k != facts.LEVEL}}
            if facts.adapter(allowed[key]) == "labour":
                inputs[key].update(revision=revision, accessed_on=edition["verified_at"][:10])
        return edition, inputs
    except (AttributeError, TypeError, KeyError, ValueError, OverflowError):
        raise NewsError("Invalid weekly handoff.") from None


def render(edition, rates, inputs, now):
    """Rebuild every line from display values, including during daily Pages builds."""
    before, after = edition["rate_start"], edition["rate_end"]
    if not before or not after or before >= after:
        return None
    change = analysis.movement(rates[parse_day(before)], rates[parse_day(after)])
    inputs = {k: v for k, v in inputs.items() if v is not None}
    items = []
    for source in eligible(edition):
        key = source["id"]
        if key not in inputs:
            continue
        params = inputs[key]
        labour = facts.adapter(source) == "labour"
        facts.require(set(params) == ({"values", "revision", "accessed_on"} if labour else {"values"}))
        revision, accessed = params.get("revision"), params.get("accessed_on")
        if labour:
            facts.require(parse_day(edition["verified_at"][:10]) <= parse_day(accessed) <= now.astimezone(PERTH).date())
        checked_inputs(source, params["values"], revision, display=True)
        row, note = weekly_summary.dashboard_row(source, params["values"], revision, accessed)
        items.append({"source_id": key, "text": asdict(row), "note": asdict(note), "inputs": params})
    facts.require(len(items) == len(inputs))
    data = {k: edition[k] for k in ("week_start", "week_end", "rate_start", "rate_end")}
    # This identifier covers only public comparison inputs. Later daily rows are independent.
    data.update(schema_version=1, edition_id=hashlib.sha256(binding(edition, rates)).hexdigest(),
                direction=asdict(weekly_summary.direction(change)), items=items)
    raw = compact(data) + b"\n"
    facts.require(len(raw) <= MAX_BYTES)
    return raw


def validate(raw, edition, rates, now):
    if not edition or len(raw) > MAX_BYTES:
        raise NewsError("Orphaned or oversized summary.")
    try:
        data = decode_json(raw)
        inputs = {row["source_id"]: row["inputs"] for row in data["items"]}
        facts.require(render(edition, rates, inputs, now) == raw)
        return inputs
    except (AttributeError, TypeError, KeyError, ValueError, OverflowError):
        raise NewsError("Invalid weekly summary.") from None


def preserve_matching(previous, inputs):
    """Retain checked rows on a transient failure and ignore a later access date alone."""
    for key, old in previous.items():
        if key in inputs:
            new = inputs[key]
            if new is None or (old | {"accessed_on": None}) == (new | {"accessed_on": None}):
                inputs[key] = old
