"""Select and validate a small, independently dated list of primary releases."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta

from . import bnm, news_sources as news
from .news_sources import FEEDS, LABELS, NewsError, Release
from .public_rates import PERTH
from .rates import Rates, decode_json, parse_day

PUBLIC = "data/public/brief.json"
MAX_BYTES = 12_288
LICENCE = "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/"


def week(now: datetime) -> tuple[date, date]:
    if now.utcoffset() is None:
        raise NewsError("The run needs a time zone.")
    today = now.astimezone(PERTH).date()
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday - timedelta(days=1)


def comparison(rates: Rates, sunday: date) -> tuple[date | None, date | None]:
    friday = sunday - timedelta(days=2)
    return tuple(max((day for day in rates if day <= target), default=None)
                 for target in (friday - timedelta(days=7), friday))


def priority(item: Release) -> int:
    if re.search(r"\bmonetary policy decision\b|통화정책 결정", item.title, re.I):
        return 2
    # Give broad indicators and policy records precedence over sector reports.
    if re.search(r"\b(?:monetary policy|labour force|consumer prices?|cpi|balance of payments)\b|"
                 r"통화정책|금통위|경제통계|국제수지|국민소득|수출입물가", item.title, re.I):
        return 1
    return 0


def select(releases: list[Release], *, report=None) -> list[Release]:
    ordered = sorted(releases, key=lambda r: (priority(r), r.published, r.url, r.title), reverse=True)
    identities, headlines = set(), set()
    selected = []
    for item in ordered:
        # A sign or decimal point within the headline can reverse the meaning.
        headline = item.title.casefold().rstrip(" .!?")
        if item.publisher == "ABS":
            headline = (headline, item.url.rsplit("/", 1)[-1])
        if item.identity in identities or (item.publisher != "BOK" and headline in headlines):
            if report:
                report(f"Duplicate {item.identity}")
            continue
        identities.add(item.identity)
        headlines.add(headline)
        if report:
            result = "Selected" if len(selected) < 3 else "Below limit"
            report(f"{result} (priority {priority(item)}) {item.published.isoformat()} {item.identity}")
        if len(selected) < 3:
            selected.append(item)
    return selected


def source(item: Release, end: date | None) -> dict:
    if item.publisher == "BOK":
        feed = next((key for key, labels in LABELS.items() if item.title in labels), None)
        if not feed:
            raise NewsError("Only BOK link labels are permitted.")
    elif (item.publisher in ("RBA", "ABS") and news.TOPIC.search(news.clean_title(item.title))
          and not news.ADMIN.search(item.title)):
        feed = item.publisher.lower()
    else:
        raise NewsError("Unexpected source.")
    if news.canonical(feed, item.url) != item.url or news.clean_title(item.title) != item.title:
        raise NewsError("Non-canonical release.")
    if item.publisher == "BOK":
        credit = "Bank of Korea · Link label by FX Lens"
    else:
        # In early January the Perth date can still be in December.
        owner = f"Source: RBA {item.url.split('/')[-2]}" if feed == "rba" else "Australian Bureau of Statistics"
        credit = f"{owner} · {LICENCE}"
    later = end is not None and item.published > datetime.combine(end, time(12), PERTH)
    return {
        "id": hashlib.sha256(item.identity.encode()).hexdigest()[:24],
        "publisher": item.publisher, "attribution": credit,
        "language": "ko" if item.publisher == "BOK" else "en",
        "published_at": item.published.astimezone(PERTH).isoformat(timespec="seconds"),
        "title": item.title, "url": item.url, "later": later,
    }


def completed_week(now: datetime, start: date | None) -> tuple[date, date]:
    latest, _ = week(now)
    start = start or latest
    if start.weekday() or start > latest:
        raise NewsError("Expected the Monday of a completed week.")
    return start, start + timedelta(days=6)


def edition(now: datetime, rates: Rates, releases: list[Release], incomplete: list[str],
            *, fixture: bool = False, start=None, report=None) -> dict:
    start, end = completed_week(now, start)
    before, after = comparison(rates, end)
    selected = select([r for r in releases if start <= r.published.astimezone(PERTH).date() <= end],
                      report=report)
    if incomplete and not selected:
        raise NewsError("Insufficient evidence for an empty week.")
    return {
        "schema_version": 1, "origin": "fixture" if fixture else "sources",
        "week_start": start.isoformat(), "week_end": end.isoformat(),
        "verified_at": now.astimezone(PERTH).isoformat(timespec="seconds"),
        "status": "partial" if incomplete else "complete" if selected else "empty",
        "incomplete": sorted(set(incomplete)),
        "rates_as_of": max(rates).isoformat() if rates else None,
        "rate_start": before.isoformat() if before else None,
        "rate_end": after.isoformat() if after else None,
        "sources": [source(item, after) for item in selected],
    }


def discover(now: datetime, start: date, *, reader=None, report=None) -> tuple[list[Release], list[str]]:
    """Inspect a week without certifying it. Only edition() can issue a completed week."""
    read = reader or news.fetch
    end = start + timedelta(days=6)
    boundary = datetime.combine(start, time.min, PERTH)
    close = boundary + timedelta(days=7)
    groups = defaultdict(list)
    incomplete = set()
    excluded = Counter()
    media = []

    def in_week(when):
        return boundary <= when < close and when <= now

    for index in FEEDS:
        dates = []
        pages = []
        gap = None
        quiet = False
        for feed, number, page in news.index_pages(index, start, end, read):
            if page is None:
                gap = "missing or malformed page"
                if report:
                    report(f"{feed} {number} unavailable, repeated or malformed")
                continue
            pages.append(page)
            if not page.dates or page.damaged or any(day > now for day in page.dates):
                gap = "empty, damaged or future entries"
            # Early Monday in Sydney can still be Sunday in Perth.
            ambiguous = sum(start <= day <= end + timedelta(days=1) for day in page.date_only)
            if ambiguous:
                gap = "uncertain date"
                excluded[index, "uncertain date"] += ambiguous
            if report and page.date_only:
                report(f"{feed} {number} skipped {len(page.date_only)} date-only entries, "
                       f"{ambiguous} may overlap")
            dates.extend(day for day in page.dates if day <= now)
            if report and page.dates:
                report(f"{feed} {number} {min(page.dates).date()} to {max(page.dates).date()}, "
                       f"{sum(map(in_week, page.dates))} of {len(page.dates)} in week")
            excluded.update((index, reason) for day, reason in page.excluded if in_week(day))
            media.extend(subject for day, subject in page.media if in_week(day))
            for item in page.releases:
                groups[item.identity].append((feed, item))
        if index == "rba" and not gap:
            # Apply the same timestamp preference to coverage as to selection.
            # A different RSS offset can shift a Sunday release across midnight.
            rss, *archives = pages
            by_url = {item.url: item.published for page in archives for item in page.releases}
            dates = list(by_url.values()) + [r.published for r in rss.releases if r.url not in by_url]
        if not gap and (not dates or min(dates) > boundary):
            gap = "missing start of week"
        if not gap and max(dates) < boundary:
            gap = (news.quiet_rba(pages, boundary, now, read) if index == "rba"
                   else "no recent entries")
            quiet = not gap
        if gap:
            incomplete.add(index)
            if report:
                report(f"Gap {index} ({gap})")
        elif report and quiet:
            report("Verified quiet rba")

    releases = []
    for identity, entries in groups.items():
        # Resolve the publication time before testing week membership or the rate cut-off.
        if not any(in_week(r.published) for _, r in entries):
            continue
        archive = [r for feed, r in entries if feed == "archive"]
        trusted = archive or [r for _, r in entries]
        instants = {r.published for r in trusted}
        if len(instants) != 1:
            incomplete.update("rba" if f == "archive" else f for f, _ in entries)
            if report:
                report(f"Uncertain publication time, excluded {identity}")
            continue
        item = max(trusted, key=lambda r: (priority(r), r.url, r.title))
        if report and len(entries) > 1:
            times = sorted({r.published.isoformat() for _, r in entries})
            report(f"Merged {identity} ({', '.join(times)})" +
                   (f" using archive {item.published.isoformat()}" if len(times) > 1 else ""))
        if not in_week(item.published):
            continue
        if item.publisher == "RBA" and (news.ADMIN.search(item.title) or not news.TOPIC.search(item.title)):
            excluded["rba", "administration or off-topic"] += 1
            continue
        releases.append(item)

    # An ABS media row names its underlying series and period. Only statistical
    # issues are eligible, even if a companion is listed on a different page.
    issues = {news.abs_issue(r) for r in releases if r.publisher == "ABS"}
    for subject in media:
        reason = "companion" if subject and subject in issues else "media only"
        excluded["abs", reason] += 1
    if report:
        if ("rba" not in incomplete and excluded["rba", "administration or off-topic"]
                and not any(item.publisher == "RBA" for item in releases)):
            report("Covered rba (all entries filtered)")
        for (index, reason), count in sorted(excluded.items()):
            report(f"Excluded {index} {reason} ({count})")
    return releases, sorted(incomplete)


def collect(now: datetime, rates: Rates, *, reader=None, fixture=False, start=None, report=None) -> dict:
    start, _ = completed_week(now, start)
    releases, incomplete = discover(now, start, reader=reader, report=report)
    return edition(now, rates, releases, incomplete, fixture=fixture, start=start, report=report)


def encode(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()


def validate(raw: bytes, rates: Rates, now: datetime, *, fixture=False, candidate=False, preview=False) -> dict:
    """Rebuild every field, including source IDs and the noon cut-off, at each boundary."""
    if len(raw) > MAX_BYTES:
        raise NewsError("Oversized edition.")
    data = decode_json(raw)
    try:
        verified = datetime.fromisoformat(data["verified_at"])
        if verified > now or (candidate and week(verified) != week(now)):
            raise NewsError("Unexpected verification date.")
        if (type(data["schema_version"]) is not int or not isinstance(data["sources"], list)
                or len(data["sources"]) > 3 or not isinstance(data["incomplete"], list)
                or any(key not in FEEDS for key in data["incomplete"])):
            raise NewsError("Unexpected edition fields.")
        records = []
        for item in data["sources"]:
            if type(item["later"]) is not bool or not all(isinstance(item[key], str)
                    for key in ("title", "url", "published_at", "publisher")):
                raise NewsError("Invalid release fields.")
            records.append(Release(item["publisher"], news.publication(item["published_at"], "brief"),
                                   item["title"], item["url"]))
        # A delayed Friday observation can arrive in a later daily append. Check
        # older editions against the sessions available when each was written.
        if rates:
            as_of = parse_day(data["rates_as_of"])
            if as_of not in rates or as_of > bnm.cutoff(verified) or (candidate and as_of != max(rates)):
                raise NewsError("Invalid rate snapshot date.")
            rates = {day: pair for day, pair in rates.items() if day <= as_of}
        start = parse_day(data["week_start"]) if preview and not candidate else None
        expected = edition(verified, rates, records, data["incomplete"], fixture=fixture, start=start)
        if data != expected:
            raise NewsError("Inconsistent edition.")
        return expected
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        raise NewsError("Invalid weekly edition.") from None
