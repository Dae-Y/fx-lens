"""Synthetic releases, Perth time boundaries and the read-only to writer handoff."""

import base64
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from unittest.mock import Mock

import pytest

from scripts import brief, news_sources as news, public_summary, weekly
from scripts.news_sources import NewsError, Release
from scripts.public_rates import PERTH
from scripts.rates import Pair

NOW = weekly.DEMO_TIME
START, END = date(2026, 12, 14), date(2026, 12, 20)
FIRST, LAST = date(2026, 12, 11), date(2026, 12, 18)
RATES = {FIRST: Pair(0.6, 900), LAST: Pair(0.62, 899)}
RBA = news.RBA + "/media-releases/2026/mr-26-900.html"


def release(when, title="Sample interest rates", url=RBA):
    return Release("RBA", datetime.fromisoformat(when).astimezone(PERTH), title, url)


def verified():
    return brief.collect(NOW, RATES, reader=weekly.sample)


def test_perth_monday_and_release_boundaries():
    assert brief.week(NOW) == brief.week(NOW.astimezone(timezone.utc)) == (START, END)
    assert brief.week(datetime.fromisoformat("2026-12-20T15:59:59+00:00")) == (
        date(2026, 12, 7), date(2026, 12, 13))
    with pytest.raises(NewsError):
        brief.week(NOW.replace(tzinfo=None))
    for moment, included in [
        ("2026-12-13T15:59:59+00:00", False), ("2026-12-13T16:00:00+00:00", True),
        ("2026-12-20T15:59:59+00:00", True), ("2026-12-20T16:00:00+00:00", False),
    ]:
        data = brief.edition(NOW, RATES, [release(moment)], [])
        assert bool(data["sources"]) is included
        assert data["status"] == ("complete" if included else "empty")


def test_actual_fridays_holiday_missing_and_same_session():
    later_monday = RATES | {date(2026, 12, 21): Pair(0.7, 1000)}
    assert brief.comparison(later_monday, END) == (FIRST, LAST)
    thursday = LAST - timedelta(days=1)
    assert brief.comparison({FIRST: 1, thursday: 2}, END) == (FIRST, thursday)
    assert brief.comparison({FIRST: 1}, END) == (FIRST, FIRST)
    assert brief.comparison({LAST: 1}, END) == (None, LAST)
    assert brief.comparison({}, END) == (None, None)
    for stamp, later in [("2026-12-17T04:00:00+00:00", False), ("2026-12-17T13:00:01+09:00", True),
                         ("2026-12-18T06:00:00+08:00", True), ("2026-12-20T06:00:00+08:00", True)]:
        data = brief.edition(NOW, {FIRST: 1, thursday: 2}, [release(stamp)], [])
        assert data["sources"][0]["later"] is later


def test_feeds_and_pagination_keep_local_time_and_only_permitted_text():
    reader = Mock(side_effect=weekly.sample)
    data = brief.collect(NOW, RATES, reader=reader)
    assert [c.args for c in reader.call_args_list] == [
        ("rba", 0), ("archive", 2026), ("policy", 0), ("statistics", 0), ("abs", 0), ("abs", 1)]
    assert data["rate_start"] == "2026-12-11" and data["rate_end"] == "2026-12-18"
    bok, rba, abs_item = data["sources"]
    assert [s["publisher"] for s in data["sources"]] == ["BOK", "RBA", "ABS"]
    assert bok["title"] == "수출입물가" and bok["language"] == "ko" and bok["later"]
    assert bok["url"].endswith("?nttId=99000002&menuNo=201264")
    assert bok["published_at"] == "2026-12-19T11:00:00+08:00"
    assert rba["url"] == RBA and rba["later"]
    assert abs_item["published_at"] == "2026-12-17T08:30:00+08:00" and not abs_item["later"]
    raw = brief.encode(data)
    assert b"utm_" not in raw and b"Ignored" not in raw and "예시 수출입".encode() not in raw
    assert brief.validate(raw, RATES, NOW) == data
    assert brief.validate(raw, RATES, NOW + timedelta(days=15)) == data
    with pytest.raises(NewsError):
        brief.validate(raw, RATES, NOW + timedelta(days=15), candidate=True)


def test_same_id_on_different_boards_and_distinct_releases():
    policy = news.parse("policy", weekly.sample("policy", 0)).releases[0]
    stat = news.parse("statistics", weekly.sample("statistics", 0)).releases[0]
    overlap = Release("BOK", stat.published, stat.title, stat.url.replace("99000002", "99000001"))
    assert brief.source(overlap, LAST)["id"] == brief.source(policy, LAST)["id"]
    assert len(brief.select([policy, stat, overlap])) == 2
    second = Release("BOK", stat.published, stat.title, stat.url.replace("99000002", "99000003"))
    assert len(brief.select([second, stat])) == 2
    assert news.canonical("rba", RBA + "?gclid=example#section") == RBA


def test_order_and_syndication_do_not_silence_a_conflicting_release():
    up = release("2026-12-15T12:00+08:00", "Sample prices rise")
    down = release("2026-12-16T12:00+08:00", "Sample prices fall", RBA.replace("900", "901"))
    similar = release("2026-12-15T11:00+08:00", "Sample prices rise!", RBA.replace("900", "902"))
    values = [up, similar, down, up]
    assert brief.select(values) == brief.select(values[::-1]) == [down, up]
    assert len(brief.edition(NOW, RATES, values, [])["sources"]) == 2


@pytest.mark.parametrize("bad", [
    "http://www.rba.gov.au/media-releases/2026/mr-26-900.html",
    "https://www.rba.gov.au.invalid/media-releases/2026/mr-26-900.html",
    "https://name@www.rba.gov.au/media-releases/2026/mr-26-900.html",
    "https://www.rba.gov.au:8080/media-releases/2026/mr-26-900.html",
    "https://127.0.0.1/example", "https://[::1]/", "file:///tmp/something", "//internal/",
    RBA + "?redirect=https://example.invalid", RBA + "?nttId=1", RBA + "/%2e%2e",
    RBA + "\\bad", RBA + "\n", "javascript:alert(1)",
])
def test_only_curated_direct_urls(bad):
    with pytest.raises(ValueError):
        news.canonical("rba", bad)


@pytest.mark.parametrize("bad", ["", "2026-12-15", "2026-12-15T08:00", "2026-02-30T01:00+09:00",
                                  "Tue, 15 Dec 2026 10:00:00", "Tue, 15 Dec 2026 10:00:00 -0000"])
def test_reject_invalid_ambiguous_or_missing_dates(bad):
    with pytest.raises(ValueError):
        news.publication(bad, "policy")


def test_missing_date_dtd_and_markup_do_not_reach_the_site():
    rdf = weekly.sample("rba", 0)
    for bad in (rdf.replace(b"dc:date", b"dc:missing"),
                rdf.replace(b"Sample", b"<script>bogus</script>Sample"),
                rdf.replace(b"Sample", b"&lt;img src=x&gt;Sample"),
                rdf.replace(b"Sample", b"javascript:Sample"),
                rdf.replace(b"Sample", b"sk-" + b"X" * 32),
                rdf.replace(b"Sample", "\u202eSample".encode())):
        page = news.parse("rba", bad)
        assert page.damaged and not page.releases
    for bad in (b"<!DOCTYPE rdf>" + rdf, b"<!ENTITY e SYSTEM 'file:///test'>", b"<rdf>", b"\xff",
                b"x" * (news.LIMIT + 1)):
        with pytest.raises(ValueError):
            news.parse("rba", bad)
    html = weekly.sample("abs", 0)
    for bad in (html.replace(b"Sample", b"<img>Sample"), html.replace(b"datetime=", b"missing="),
                html.replace(b"/statistics/", b"//internal/")):
        page = news.parse("abs", bad)
        assert page.damaged and not page.releases
    assert not news.parse("abs", html.replace(b"</time>", b"</time>Updated information")).releases


def test_complete_empty_partial_and_failed_fetches(tmp_path):
    def quiet(feed, number):
        return weekly.sample(feed, number).replace(b"monetary policy", b"other").replace(
            "기준금리".encode(), b"other").replace("수출입물가".encode(), b"other").replace(
            b"labour force", b"other")

    data = brief.collect(NOW, RATES, reader=quiet)
    assert data["status"] == "empty" and not data["sources"]
    assert brief.validate(brief.encode(data), RATES, NOW) == data
    good = brief.encode(verified())
    weekly.persist(tmp_path, good, RATES, NOW)
    path = tmp_path / "published" / brief.PUBLIC
    for reader in (Mock(side_effect=TimeoutError("internal")), lambda *_: b"",
                   lambda *_: b"<rss><channel/></rss>", lambda *_: b"bad data"):
        with pytest.raises(NewsError):
            brief.collect(NOW, RATES, reader=reader)
        assert path.read_bytes() == good
    with pytest.raises(NewsError):
        brief.collect(NOW + timedelta(days=7), RATES, reader=weekly.sample)
    for unavailable in (("rba", 0), ("abs", 1)):
        def partial(feed, number):
            if (feed, number) == unavailable:
                raise TimeoutError
            return weekly.sample(feed, number)
        result = brief.collect(NOW, RATES, reader=partial)
        assert result["status"] == "partial" and result["incomplete"] == [unavailable[0]]
        with pytest.raises(NewsError):
            weekly.persist(tmp_path, brief.encode(result), RATES, NOW)
    assert path.read_bytes() == good


@pytest.mark.parametrize("change", [
    {"schema_version": True}, {"origin": "fixture"}, {"extra": 0}, {"status": "failed"},
    {"rate_end": "2026-12-21"}, {"rate_start": None}, {"week_end": "2026-12-21"},
    {"verified_at": "2026-12-22T12:00:00+08:00"}, {"incomplete": ["fake"]},
    {"sources": []}, {"sources": [None]}, {"sources": "list"},
])
def test_strict_edition(change):
    with pytest.raises(ValueError):
        brief.validate(brief.encode(verified() | change), RATES, NOW)


@pytest.mark.parametrize("change", [
    {"id": "fake"}, {"title": "unapproved Korean title"}, {"later": 1}, {"later": False},
    {"url": "https://example.invalid/"}, {"language": "en"}, {"body": "text"},
    {"published_at": "2026-12-21T00:00:00+08:00"}, {"publisher": []},
])
def test_strict_source(change):
    data = verified()
    data["sources"][0].update(change)
    with pytest.raises(NewsError):
        brief.validate(brief.encode(data), RATES, NOW)


def test_writer_preserves_rates_and_unchanged_bytes_and_recovers(tmp_path, monkeypatch):
    rates = tmp_path / "published/data/public/rates.json"
    rates.parent.mkdir(parents=True)
    rates.write_bytes(b"stand-in for approved rates")
    data = verified()
    assert weekly.persist(tmp_path, brief.encode(data), RATES, NOW)
    path = rates.with_name("brief.json")
    stat = path.stat()
    later = NOW + timedelta(hours=3)
    repeat = brief.collect(later, RATES, reader=weekly.sample)
    assert not weekly.persist(tmp_path, brief.encode(repeat), RATES, later)
    assert path.read_bytes() == brief.encode(data) and path.stat().st_mtime_ns == stat.st_mtime_ns
    for raw in (b"{}", b"bad", b"a" * (brief.MAX_BYTES + 1), brief.encode(data).replace(
            b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1')):
        with pytest.raises(ValueError):
            weekly.persist(tmp_path, raw, RATES, NOW)
    newer = brief.encode(brief.edition(NOW + timedelta(days=7), RATES, [], []))
    with monkeypatch.context() as patch:
        patch.setattr(weekly.os, "replace", Mock(side_effect=OSError))
        with pytest.raises(OSError):
            weekly.persist(tmp_path, newer, RATES, NOW + timedelta(days=7))
    assert path.read_bytes() == brief.encode(data) and len(list(path.parent.iterdir())) == 2
    assert weekly.persist(tmp_path, newer, RATES, NOW + timedelta(days=7))
    assert rates.read_bytes() == b"stand-in for approved rates"


def test_offline_cli_and_trusted_writer(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(weekly, "ROOT", tmp_path)
    monkeypatch.setattr(weekly, "sample", lambda feed, n: fixtures[feed, n])
    monkeypatch.setattr(weekly, "public_rates", lambda *_: RATES)
    monkeypatch.setattr(weekly, "datetime", Mock(now=lambda *_: NOW))
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("FX_WEEKLY_NEWS_ENABLED", "TRUE")
    assert weekly.main(["--candidate"]) == 1 and not output.exists()
    monkeypatch.setenv("FX_WEEKLY_NEWS_ENABLED", "true")
    monkeypatch.setattr(news, "fetch", weekly.sample)
    assert weekly.main(["--candidate"]) == 0
    report = capsys.readouterr().out
    assert "Selected IDs: " + ", ".join(s["id"] for s in verified()["sources"]) in report
    assert "Excluded abs companion (1)" in report and "Sample monetary" not in report
    name, encoded = output.read_text().strip().split("=", 1)
    assert name == "candidate" and len(output.read_text().splitlines()) == 1
    assert public_summary.unpack(base64.b64decode(encoded), RATES, NOW) == (verified(), {})
    monkeypatch.setattr(news, "fetch", Mock(side_effect=AssertionError))
    monkeypatch.setenv("NEWS_CANDIDATE", encoded)
    assert weekly.main(["--persist"]) == 0
    assert weekly.main(["--persist"]) == 0
    path = tmp_path / "published" / brief.PUBLIC
    monkeypatch.setenv("NEWS_CANDIDATE", base64.b64encode(b'{"bogus":"secret-marker"}').decode())
    assert weekly.main(["--persist"]) == 1
    assert path.read_bytes() == brief.encode(verified())
    captured = capsys.readouterr()
    assert "secret-marker" not in captured.err + captured.out and "unchanged" in captured.out
    assert not news.fetch.called


fixtures = {(key, 0): weekly.sample(key, 0) for key in news.FEEDS}
fixtures["archive", 2026] = weekly.sample("archive", 2026)
fixtures["abs", 1] = weekly.sample("abs", 1)


def response(status=200, body=b"sample", **headers):
    result = Mock(status=status)
    result.getheader.side_effect = headers.get
    result.read1.side_effect = [body, b""]
    connection = Mock()
    connection.getresponse.return_value = result
    return connection


@pytest.mark.parametrize("destination", [
    "http://www.abs.gov.au/release-calendar/latest-releases", "https://[::1]/", "//localhost/",
    "https://www.abs.gov.au.invalid/", "https://user@www.abs.gov.au/", "https://10.0.0.1/",
    "/unapproved", news.FEEDS["rba"], "javascript:void(0)",
])
def test_redirect_rejected_before_second_request(monkeypatch, destination):
    conn = response(302, Location=destination)
    factory = Mock(return_value=conn)
    monkeypatch.setattr(news, "PublicConnection", factory)
    with pytest.raises(NewsError):
        news.fetch("abs")
    assert conn.request.call_count == 1 and factory.call_count == 1


def test_bounded_redirect_retry_and_response(monkeypatch):
    for first in (response(302, Location="?page=0"), response(503)):
        factory = Mock(side_effect=[first, response()])
        monkeypatch.setattr(news, "PublicConnection", factory)
        assert news.fetch("abs") == b"sample"
        assert all(call.kwargs["timeout"] == 6 for call in factory.call_args_list)
    for bad in (response(body=b"x" * (news.LIMIT + 1)), response(**{"Content-Length": str(news.LIMIT + 1)}),
                response(**{"Content-Length": "100"}), response(**{"Content-Encoding": "gzip"}), response(403)):
        monkeypatch.setattr(news, "PublicConnection", Mock(return_value=bad))
        with pytest.raises(NewsError):
            news.fetch("policy")
    factory = Mock(side_effect=[response(503), response(503)])
    monkeypatch.setattr(news, "PublicConnection", factory)
    with pytest.raises(NewsError):
        news.fetch("abs")
    assert factory.call_count == 2
    with pytest.raises(NewsError):
        news.fetch("abs", news.PAGES)


@pytest.mark.parametrize("bad", ["127.0.0.1", "0.0.0.0", "192.168.0.1", "169.254.169.254", "::1",
                                 "ff02::1", "::ffff:10.0.0.1"])
def test_dns_rejects_private_answers_before_connect(monkeypatch, bad):
    monkeypatch.setattr(news.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", (bad, 443))])
    connect = Mock()
    monkeypatch.setattr(news.socket, "create_connection", connect)
    with pytest.raises(NewsError):
        news.fetch("rba")
    assert not connect.called


def test_late_friday_does_not_rewrite_the_week_or_block_daily_builds():
    thursday = LAST - timedelta(days=1)
    old = {FIRST: RATES[FIRST], thursday: Pair(0.61, 899)}
    data = brief.collect(NOW, old, reader=weekly.sample)
    assert data["rate_end"] == thursday.isoformat()
    assert data["sources"][-1]["later"] is False
    raw = brief.encode(data)
    updated = old | RATES | {date(2026, 12, 21): Pair(0.63, 1000)}
    assert brief.validate(raw, updated, NOW + timedelta(hours=8)) == data
    with pytest.raises(NewsError):
        brief.validate(raw, updated, NOW + timedelta(hours=8), candidate=True)
    new = brief.collect(NOW + timedelta(hours=8), updated, reader=weekly.sample)
    assert new["rate_end"] == LAST.isoformat()
    assert new["rate_start"] == FIRST.isoformat()


def test_distinct_signs_and_strict_credit():
    up = release("2026-12-15T10:00+08:00", "Sample prices +1%")
    down = release("2026-12-15T10:00+08:00", "Sample prices −1%", RBA.replace("900", "901"))
    assert len(brief.select([up, down])) == 2
    data = verified()
    data["sources"][1]["attribution"] = "other"
    with pytest.raises(NewsError):
        brief.validate(brief.encode(data), RATES, NOW)


def test_partial_and_failed_week_keep_their_dates(tmp_path):
    def read(key, page):
        if key in ("rba", "archive"):
            raise TimeoutError("untrusted response")
        return weekly.sample(key, page)
    partial = brief.collect(NOW, RATES, reader=read)
    path = tmp_path / "published" / brief.PUBLIC
    assert weekly.persist(tmp_path, brief.encode(partial), RATES, NOW)
    assert partial["status"] == "partial"
    with pytest.raises(NewsError):
        brief.collect(NOW + timedelta(days=7), RATES, reader=Mock(side_effect=TimeoutError))
    assert path.read_bytes() == brief.encode(partial)
    assert weekly.persist(tmp_path, brief.encode(verified()), RATES, NOW)
    assert path.read_bytes() == brief.encode(verified())


def test_stale_and_empty_feeds_do_not_prove_an_empty_week():
    def stale(key, n):
        if key in ("rba", "archive"):
            return weekly.sample(key, n).replace(b"2026-12-18", b"2026-12-09")
        return weekly.sample(key, n)
    result = brief.collect(NOW, RATES, reader=stale)
    assert result["status"] == "partial" and result["incomplete"] == ["rba"]
    assert all(item["publisher"] != "RBA" for item in result["sources"])
    assert not news.parse("policy", b"<rss><channel/></rss>").dates


def test_historical_mode_and_failed_live_check_only_log_status(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(weekly, "ROOT", tmp_path)
    monkeypatch.setattr(news, "fetch", Mock(side_effect=OSError("never-log-this")))
    assert weekly.main(["--check-live", "--as-at", "2020-01-06T07:15:00+08:00"]) == 1
    assert weekly.main(["--check-live", "--as-at", "2020-01-06T07:15:00"]) == 1
    captured = capsys.readouterr()
    assert "never-log-this" not in captured.out + captured.err
    assert list(tmp_path.iterdir()) == []


def article(path, stamp, title="Sample interest rates"):
    return (f'<article><a itemprop="url" href="{path}"><span itemprop="headline">{title}</span></a>'
            f'<span itemprop="datePublished"><time datetime="{stamp}"></time></span></article>').encode()


def with_pages(overrides):
    def read(feed, number):
        return overrides.get((feed, number), fixtures.get((feed, number), b""))
    return read


def test_short_rss_is_supplemented_even_if_successful_and_offset_conflicts_are_local():
    rdf = fixtures["rba", 0].replace(b"14:01+10", b"15:45+10")
    archive = fixtures["archive", 2026].replace(b"15:01+11", b"15:45+11")
    policy = article("mr-26-898.html", "2026-12-15T14:30+11:00", "Example monetary policy decision")
    archive += policy + policy.replace(b'.html"', b'.html?utm_campaign=example#header"')
    archive += article("mr-26-901.html", "2026-12-19T09:00+11:00", "Appointment to monetary policy board")
    archive += article("mr-26-902.html", "2026-12-20T09:00+11:00", "Sample payments consultation")
    log = []
    read = with_pages({("rba", 0): rdf, ("archive", 2026): archive})
    data = brief.collect(NOW, RATES, reader=read, report=log.append)
    assert data["status"] == "complete"
    first = data["sources"][0]
    assert first["url"].endswith("/mr-26-898.html")
    assert first["published_at"] == "2026-12-15T11:30:00+08:00"
    assert sum(item["id"] == first["id"] for item in data["sources"]) == 1
    assert [row["published_at"] for row in data["sources"] if row["url"] == RBA] == [
        "2026-12-18T12:45:00+08:00"]
    assert any("13:45:00" in line and "using archive" in line and "12:45:00" in line for line in log)
    assert any("administration or off-topic (2)" in line for line in log)
    assert b"13:45:00" not in brief.encode(data)
    assert not any("Sample monetary" in line or "Ignored" in line for line in log)
    # Losing an index cannot cause a blanket offset adjustment.
    broken = brief.collect(NOW, RATES, reader=with_pages({("rba", 0): rdf, ("archive", 2026): b""}))
    assert broken["incomplete"] == ["rba"]
    assert next(i for i in broken["sources"] if i["url"] == RBA)["published_at"].endswith("13:45:00+08:00")
    recovered = brief.collect(NOW, RATES, reader=with_pages({("rba", 0): b"<rdf>", ("archive", 2026): archive}))
    assert recovered["incomplete"] == ["rba"] and recovered["sources"] == data["sources"]


@pytest.mark.parametrize("stamp,later", [
    ("2026-12-18T14:59:59+11:00", False), ("2026-12-18T15:00:00+11:00", False),
    ("2026-12-18T15:00:01+11:00", True), ("2026-12-19T06:30+08:00", True),
])
def test_actual_noon_cutoff_uses_the_archive_instead_of_rss(stamp, later):
    archive = fixtures["archive", 2026].replace(b"2026-12-18T15:01+11:00", stamp.encode())
    data = brief.collect(NOW, RATES, reader=with_pages({("archive", 2026): archive}))
    assert next(s for s in data["sources"] if s["publisher"] == "RBA")["later"] is later


@pytest.mark.parametrize("other", ["2026-12-13T23:59+08:00", "2026-12-18T11:59+08:00"])
def test_conflicting_equal_authority_times_are_excluded_with_a_gap(other):
    log = []
    archive = fixtures["archive", 2026] + article("mr-26-900.html", other)
    data = brief.collect(NOW, RATES, reader=with_pages({("archive", 2026): archive}), report=log.append)
    assert data["status"] == "partial" and data["incomplete"] == ["rba"]
    assert all(item["url"] != RBA for item in data["sources"])
    assert any("Uncertain publication time" in line for line in log)


def test_archive_time_can_move_a_feed_item_outside_the_week():
    archive = fixtures["archive", 2026].replace(b"2026-12-18T15:01+11:00", b"2026-12-14T01:00+11:00")
    data = brief.collect(NOW, RATES, reader=with_pages({("archive", 2026): archive}))
    assert all(item["url"] != RBA for item in data["sources"])


@pytest.mark.parametrize("stamp,partial", [
    ("2026-01-20", False), ("2026-12-20", True), ("2026-12-21", True),
    ("2026-12-18T10:00", True), ("2026-12-18T10:00-00:00", True),
])
def test_date_without_resolved_offset_never_creates_a_release(stamp, partial):
    extra = article("mr-26-905.html", stamp, "Example monetary policy decision")
    read = with_pages({("archive", 2026): fixtures["archive", 2026] + extra})
    data = brief.collect(NOW, RATES, reader=read)
    assert ("rba" in data["incomplete"]) is partial
    assert all("905.html" not in item["url"] for item in data["sources"])


@pytest.mark.parametrize("path", [
    "https://example.invalid/media-releases/2026/mr-26-901.html", "//127.0.0.1/", "javascript:mr-26-901.html",
    "https://a@www.rba.gov.au/media-releases/2026/mr-26-901.html", "../2026/mr-26-901.html",
    "/media-releases/2025/mr-25-902.html", "mr-26-901.html?target=other", "mr-26-901.html%00",
])
def test_archive_rejects_untrusted_or_out_of_year_paths(path):
    page = news.parse("archive", article(path, "2026-12-18T15:45+11:00"), 2026)
    assert page.damaged and not page.releases


def test_archive_requires_the_separate_publication_field_and_safe_structure(monkeypatch):
    valid = article("mr-26-902.html", "2026-12-16T12:00+08:00")
    for raw in (valid.replace(b"datePublished", b"dateModified"),
                valid.replace(b"Sample", b"<script>bad</script>Sample"),
                valid.replace(b"<time", b'<time datetime="2026-12-16T13:00+08:00"')):
        assert news.parse("archive", raw, 2026).damaged
    for raw in (valid[:-11], b"<article>" + valid, valid * 301):
        with pytest.raises(NewsError):
            news.parse("archive", raw, 2026)
    redirect = response(302, Location="/media-releases/2025/")
    monkeypatch.setattr(news, "PublicConnection", Mock(return_value=redirect))
    with pytest.raises(NewsError):
        news.fetch("archive", 2026)
    assert redirect.request.call_count == 1


def test_new_year_reads_only_the_two_relevant_archive_pages():
    now = datetime(2027, 1, 4, 7, 15, tzinfo=PERTH)
    assert brief.week(now) == (date(2026, 12, 28), date(2027, 1, 3))
    archive = article("mr-26-905.html", "2026-12-30T12:00+11:00", "Sample monetary policy decision")
    read = Mock(side_effect=with_pages({
        ("archive", 2026): fixtures["archive", 2026] + archive,
        ("archive", 2027): article("mr-27-901.html", "2027-01-01T01:00+11:00", "Sample prices"),
    }))
    data = brief.collect(now, RATES, reader=read)
    assert [c.args for c in read.call_args_list if c.args[0] == "archive"] == [
        ("archive", 2026), ("archive", 2027)]
    assert [s["published_at"] for s in data["sources"]] == [
        "2026-12-30T09:00:00+08:00", "2026-12-31T22:00:00+08:00"]
    assert data["sources"][1]["attribution"].startswith("Source: RBA 2027")
    assert news.endpoint("archive", 2027) == news.RBA + "/media-releases/2027/"
    assert brief.validate(brief.encode(data), RATES, now) == data


def test_korean_topics_discard_headlines_and_calendars_but_keep_both_ids():
    raw = fixtures["statistics", 0]
    template = raw[raw.index(b"<item>"):raw.index(b"</item>") + 7]

    def item(topic, number):
        return template.replace("수출입물가".encode(), topic.encode()).replace(b"99000002", str(number).encode())

    entries = item("국제수지", 91001) + item("국민소득", 91002) + item("국민소득 공표 일정", 91003)
    stats = raw.replace(template, entries)
    log = []
    data = brief.collect(NOW, RATES, reader=with_pages({("statistics", 0): stats}), report=log.append)
    korean = [s for s in data["sources"] if s["publisher"] == "BOK"]
    assert [s["title"] for s in korean] == ["국민소득", "국제수지"]
    assert [s["url"].split("?")[-1] for s in korean] == [
        "nttId=91002&menuNo=201264", "nttId=91001&menuNo=201264"]
    assert "예시" not in brief.encode(data).decode() + str(log)
    assert "Excluded statistics calendar (1)" in log
    assert any("Below limit" in line for line in log)
    assert brief.validate(brief.encode(data), RATES, NOW) == data


def test_abs_media_match_is_by_series_and_period_across_pages():
    first, second = fixtures["abs", 0], fixtures["abs", 1]
    media_start = first.index(b'<div class="views-row">', first.index(b"sample-labour-force"))
    next_link = first.index(b'<a href="?page')
    media = first[media_start:next_link]
    stat = first[first.index(b"<div"):media_start]
    earlier = stat.replace(b"nov-2026", b"oct-2026")
    other = stat.replace(b"sample-labour-force", b"other-jobs").replace(b"labour force", b"jobs")
    read = with_pages({
        ("abs", 0): first[:media_start] + earlier + other + first[next_link:],
        ("abs", 1): media + media.replace(b"November", b"December").replace(b"sample-jobs", b"separate") + second,
    })
    log = []
    items, missing = brief.discover(NOW, START, reader=read, report=log.append)
    selected = brief.select([item for item in items if item.publisher == "ABS"])
    assert not missing
    assert len(selected) == 3 and all("/statistics/" in r.url for r in selected)
    assert {r.url.split("/")[-1] for r in selected} == {"oct-2026", "nov-2026"}
    assert "Excluded abs companion (1)" in log and "Excluded abs media only (1)" in log
    assert all(r.published.hour == 8 for r in selected)


@pytest.mark.parametrize("case,count", [
    ("cap", news.PAGES), ("repeat", 2), ("timeout", 2), ("external", 1), ("wrong-page", 1),
])
def test_abs_listing_stops_early_or_at_cap_and_marks_incomplete(case, count):
    calls = []

    def read(feed, n):
        if feed != "abs":
            return weekly.sample(feed, n)
        calls.append(n)
        raw = fixtures["abs", 0]
        if case == "timeout" and n:
            raise TimeoutError
        if case == "external":
            return raw.replace(b"?page=1", b"https://example.invalid/?page=1")
        if case == "wrong-page":
            return raw.replace(b"?page=1", b"?page=2")
        if case == "cap":
            return raw.replace(b"?page=1", f"?page={n + 1}".encode()).replace(
                b"sample-labour-force", f"sample-labour-force-{n}".encode())
        return raw

    data = brief.collect(NOW, RATES, reader=read)
    assert calls == list(range(count))
    assert data["incomplete"] == ["abs"] and data["status"] == "partial"


def test_inspection_cannot_issue_an_unfinished_week_or_backdate_a_preview():
    today = NOW - timedelta(days=2)
    read = Mock(side_effect=weekly.sample)
    with pytest.raises(NewsError):
        brief.collect(today, RATES, start=START, reader=read)
    assert not read.called
    # A later local check retains the real verification time. The writer only
    # accepts the previous completed week at the time of the job.
    later = NOW + timedelta(days=7)
    data = brief.collect(later, RATES, start=START, reader=read)
    assert data["verified_at"] == later.isoformat()
    raw = brief.encode(data)
    assert brief.validate(raw, RATES, later, preview=True) == data
    for options in ({}, {"candidate": True}, {"preview": True, "candidate": True}):
        with pytest.raises(NewsError):
            brief.validate(raw, RATES, later, **options)
    with pytest.raises(NewsError):
        brief.validate(brief.encode(data | {"verified_at": today.isoformat()}), RATES, today, preview=True)


def listing(year, rows):
    heading = f"Media Releases {year}" if year else "Latest Media Releases"
    return (f'<html><h1>{heading}</h1><div class="list-articles">'.encode()
            + b"".join(rows) + b"</div></html>")


def quiet_pages():
    # The short RSS and both HTML indexes stop on the same Thursday.
    articles = [article(f"/media-releases/2026/mr-26-{issue}.html", f"2026-12-{day}T15:45+11:00")
                for day, issue in (("10", 900), ("09", 899), ("08", 898))]
    return {
        ("rba", 0): fixtures["rba", 0].replace(b"18T14:01", b"10T15:45"),
        ("archive", 2026): listing(2026, articles),
        ("latest", 0): listing(None, articles),
        ("policy", 0): fixtures["policy", 0].replace("기준금리 발표".encode(), "금통위 의사록".encode()).replace(
            b"Thu, 17 Dec 2026 10", b"Tue, 15 Dec 2026 16"),
        ("statistics", 0): fixtures["statistics", 0].replace(b"Sat, 19 Dec 2026 12", b"Tue, 15 Dec 2026 06"),
    }


def test_closed_week_with_fresh_matching_indexes_is_complete(monkeypatch):
    pages = quiet_pages()
    calls = []

    def read(feed, number):
        calls.append((feed, number))
        if feed in ("rba", "archive", "latest"):
            body = pages[feed, number]
            headers = {"Date": format_datetime(NOW.astimezone(timezone.utc), usegmt=True),
                       "Content-Type": "text/xml" if feed == "rba" else "text/html"}
            monkeypatch.setattr(news, "PublicConnection", Mock(return_value=response(body=body, **headers)))
            return news.fetch(feed, number, clock=lambda _: NOW)
        return with_pages(pages)(feed, number)

    rates = {FIRST: Pair(0.6, 905), LAST: Pair(0.62, 909.34)}
    data = brief.collect(NOW, rates, reader=read)
    assert (data["status"], data["incomplete"]) == ("complete", [])
    assert [s["title"] for s in data["sources"]] == ["Sample labour force figures", "금통위 의사록", "수출입물가"]
    assert [data["rate_start"], data["rate_end"]] == ["2026-12-11", "2026-12-18"]
    assert rates[LAST].aud_krw - rates[FIRST].aud_krw == pytest.approx(4.34)
    assert calls.count(("latest", 0)) == 1
    assert brief.validate(brief.encode(data), rates, NOW, candidate=True) == data


def receipts():
    return {key: news.Retrieval(raw, NOW, format_datetime(NOW.astimezone(timezone.utc), usegmt=True))
            if key[0] in ("rba", "archive", "latest") else raw for key, raw in quiet_pages().items()}


@pytest.mark.parametrize("name", ["latest", "archive", "rba"])
@pytest.mark.parametrize("change", [
    {"age": "300"}, {"age": "-1"}, {"stale": True}, {"http_date": ""},
    {"http_date": "Sun, 20 Dec 2026 23:00:00 GMT"}, {"http_date": "Mon, 21 Dec 2026 00:00:00 GMT"},
    {"fetched_at": NOW - timedelta(days=1)}, {"body": b""},
])
def test_quiet_needs_fresh_retrieval_per_index(name, change):
    pages = receipts()
    key = (name, 2026 if name == "archive" else 0)
    pages[key] = replace(pages[key], **change)
    log = []
    data = brief.collect(NOW, RATES, reader=with_pages(pages), report=log.append)
    assert (data["status"], data["incomplete"]) == ("partial", ["rba"])
    assert any(line.startswith("Gap rba") for line in log)


@pytest.mark.parametrize("feed,old,new", [
    ("latest", b"Latest Media Releases", b"Media Releases 2026"),
    ("archive", b"Media Releases 2026", b"Media Releases 2025"),
    ("latest", b"mr-26-900", b"mr-26-901"), ("rba", b"mr-26-900", b"mr-26-899"),
    ("latest", b"mr-26-899", b"mr-26-900"), ("latest", b"mr-26-898", b"mr-25-898"),
    ("archive", b"mr-26-899", b"mr-26-897"), ("latest", b"15:45", b"14:45"),
    ("latest", b"12-09T15:45+11:00", b"12-20"), ("archive", b"12-08T15:45+11:00", b"12-21"),
    ("archive", b"datePublished", b"dateModified"), ("latest", b"</div>", b""),
    ("archive", b"</html>", b""), ("latest", b"<article>", b'<article id="mr-26-858">'),
])
def test_malformed_and_disagreeing_indexes_do_not_prove_silence(feed, old, new):
    pages = receipts()
    key = feed, 2026 if feed == "archive" else 0
    pages[key] = replace(pages[key], body=pages[key].body.replace(old, new))
    data = brief.collect(NOW, RATES, reader=with_pages(pages))
    assert data["incomplete"] == ["rba"]


def test_quiet_ignores_only_irrelevant_older_records_and_preserves_other_gaps():
    pages = receipts()
    older = article("/media-releases/2025/mr-25-800.html", "2025-11-03")
    old_date = article("/media-releases/2026/mr-26-800.html", "2026-01-03")
    page = pages["latest", 0]
    pages["latest", 0] = replace(page, body=page.body.replace(b"</div>", old_date + older + b"</div>"))
    for other in ("abs", "statistics", "policy"):
        read = with_pages(pages | {(other, 0): b""})
        data = brief.collect(NOW, RATES, reader=read)
        assert data["status"] == "partial" and data["incomplete"] == [other]
    for raw in (listing(None, []), listing(None, [older]),
                listing(None, [article("/media-releases/2026/mr-26-900.html", "2026-12-10T15:45+11:00")])):
        pages["latest", 0] = replace(page, body=raw)
        assert brief.collect(NOW, RATES, reader=with_pages(pages))["incomplete"] == ["rba"]


@pytest.mark.parametrize("key", [("archive", 2026), ("latest", 0)])
def test_date_only_row_cannot_hide_a_newer_release(key):
    pages = receipts()
    row = article("/media-releases/2026/mr-26-901.html", "2026-12-13")
    page = pages[key]
    pages[key] = replace(page, body=page.body.replace(b"</div>", row + b"</div>"))
    assert brief.collect(NOW, RATES, reader=with_pages(pages))["incomplete"] == ["rba"]


def test_missing_confirmation_rejects_empty_week_and_cannot_downgrade(tmp_path):
    pages = receipts()
    read = with_pages(pages)

    def no_topics(feed, number):
        raw = read(feed, number)
        if isinstance(raw, bytes):
            return raw.replace("금통위 의사록".encode(), b"other").replace(
                "수출입물가".encode(), b"other").replace(b"labour force", b"other")
        return raw

    log = []
    empty = brief.collect(NOW, RATES, reader=no_topics, report=log.append)
    assert empty["status"] == "empty" and empty["sources"] == [] and not empty["incomplete"]
    assert "Verified quiet rba" in log
    complete = brief.collect(NOW, RATES, reader=read)
    del pages["latest", 0]
    partial = brief.collect(NOW, RATES, reader=read)
    assert partial["status"] == "partial" and partial["sources"] == complete["sources"]
    assert weekly.persist(tmp_path, brief.encode(partial), RATES, NOW)
    assert weekly.persist(tmp_path, brief.encode(complete), RATES, NOW)
    assert not weekly.persist(tmp_path, brief.encode(complete), RATES, NOW)
    with pytest.raises(NewsError):
        weekly.persist(tmp_path, brief.encode(partial), RATES, NOW)
    with pytest.raises(NewsError):
        brief.collect(NOW, RATES, reader=no_topics)
    assert (tmp_path / "published" / brief.PUBLIC).read_bytes() == brief.encode(complete)


def test_no_extra_check_for_open_week_or_covered_filtered_week():
    pages = receipts()
    read = Mock(side_effect=with_pages(pages))
    _, gaps = brief.discover(NOW - timedelta(days=1), START, reader=read)
    assert gaps == ["rba"]
    for stamp in ("2026-12-20T12:00+11:00", "2026-12-21T03:00+11:00"):
        rows = [article("mr-26-901.html", stamp, "Appointment to monetary policy board"),
                article("mr-26-900.html", "2026-12-10T15:45+11:00")]
        pages["archive", 2026] = listing(2026, rows)
        log = []
        data = brief.collect(NOW, RATES, reader=read, report=log.append)
        assert data["status"] == "complete" and not any(s["publisher"] == "RBA" for s in data["sources"])
        assert ("Covered rba (all entries filtered)" in log) == stamp.startswith("2026-12-20")
    assert not any(c.args[0] == "latest" for c in read.call_args_list)


def test_sydney_new_year_before_perth_monday_needs_next_archive():
    now = datetime(2024, 1, 1, 7, 15, tzinfo=PERTH)
    pages = {
        ("rba", 0): fixtures["rba", 0].replace(b"2026", b"2023").replace(b"mr-26-", b"mr-23-"),
        ("archive", 2023): article("mr-23-900.html", "2023-12-18T15:01+11:00"),
        ("archive", 2024): article("mr-24-901.html", "2024-01-01T02:59+11:00"),
    }
    records, gaps = brief.discover(now, brief.week(now)[0], reader=with_pages(pages))
    assert "rba" not in gaps and records[0].published.isoformat() == "2023-12-31T23:59:00+08:00"
    del pages["archive", 2024]
    assert "rba" in brief.discover(now, brief.week(now)[0], reader=with_pages(pages))[1]


def test_latest_endpoint_revalidates_and_rejects_redirects_and_cache_warnings(monkeypatch):
    assert "latest" not in news.FEEDS
    assert news.endpoint("latest") == news.RBA + "/media-releases/"
    for headers in ({"Warning": "110 stale"}, {"X-Cache": "STALE"}, {"CF-Cache-Status": "expired"}):
        conn = response(**{"Content-Type": "text/html", **headers})
        monkeypatch.setattr(news, "PublicConnection", Mock(return_value=conn))
        assert news.fetch("latest").stale
        assert conn.request.call_args.kwargs["headers"]["Cache-Control"] == "no-cache"
    conn = response(301, Location="/media-releases/2026/")
    monkeypatch.setattr(news, "PublicConnection", Mock(return_value=conn))
    with pytest.raises(NewsError):
        news.fetch("latest")
    assert conn.request.call_count == 1


def test_previous_week_recovers_one_policy_decision_from_archive():
    start = date(2026, 12, 7)
    pages = quiet_pages()
    pages["archive", 2026] = listing(2026, [
        article("mr-26-900.html", "2026-12-10T15:45+11:00", "Sample appointment"),
        article("mr-26-899.html", "2026-12-09T11:30+11:00", "Other sample"),
        article("mr-26-898.html", "2026-12-08T14:30+11:00", "Sample monetary policy decision"),
        article("mr-26-897.html", "2026-11-17T10:30+11:00"),
    ])
    pages["abs", 1] = fixtures["abs", 1].replace(b"2026-12-11", b"2026-12-04")
    for feed in ("policy", "statistics"):
        pages[feed, 0] = pages[feed, 0].replace(b"07 Dec", b"30 Nov")
    raw = pages["statistics", 0]
    item = raw[raw.index(b"<item>"):raw.index(b"</item>") + 7]
    income = item.replace("수출입물가".encode(), "국민소득".encode()).replace(b"Tue, 15", b"Wed, 09")
    balance = income.replace("국민소득".encode(), "국제수지".encode()).replace(
        b"Wed, 09", b"Tue, 08").replace(b"99000002", b"99000003")
    pages["statistics", 0] = raw.replace(item, income + balance)
    rates = {date(2026, 12, 4): Pair(0.61, 905.22), **RATES}
    read = Mock(side_effect=with_pages(pages))
    data = brief.collect(NOW, rates, reader=read, start=start)
    assert data["status"] == "complete"
    assert [s["title"] for s in data["sources"]] == ["Sample monetary policy decision", "국민소득", "국제수지"]
    assert data["sources"][0]["published_at"] == "2026-12-08T11:30:00+08:00"
    a, b = (date.fromisoformat(data[k]) for k in ("rate_start", "rate_end"))
    assert rates[b].aud_krw - rates[a].aud_krw == pytest.approx(-5.22)
    assert brief.validate(brief.encode(data), rates, NOW, preview=True) == data
    assert not any(c.args[0] == "latest" for c in read.call_args_list)


def test_rss_offset_across_monday_cannot_confirm_coverage_by_itself():
    pages = receipts()
    for key in (("rba", 0), ("archive", 2026), ("latest", 0)):
        page = pages[key]
        pages[key] = replace(page, body=page.body.replace(b"10T15:45", b"14T02:30"))
    read = Mock(side_effect=with_pages(pages))
    data = brief.collect(NOW, RATES, reader=read)
    assert data["status"] == "complete" and all(s["publisher"] != "RBA" for s in data["sources"])
    assert ("latest", 0) in [c.args for c in read.call_args_list]
    del pages["latest", 0]
    assert brief.collect(NOW, RATES, reader=read)["incomplete"] == ["rba"]


def test_revalidation_needs_a_current_http_date_and_no_expired_cached_response(monkeypatch):
    meta = {"Content-Type": "text/html", "Cache-Control": "max-age=30",
            "Date": format_datetime(NOW.astimezone(timezone.utc), usegmt=True)}
    expired = format_datetime((NOW - timedelta(seconds=30)).astimezone(timezone.utc), usegmt=True)
    for extra in ({"Age": "30"}, {"Age": "300"}, {"X-Cache": "TCP_STALE"}, {"Date": ""},
                  {"Date": expired}, {"Date": expired, "Age": "1"}):
        conn = response(body=quiet_pages()["latest", 0], **(meta | extra))
        monkeypatch.setattr(news, "PublicConnection", Mock(return_value=conn))
        assert news.fetch("latest", clock=lambda _: NOW).fresh_at() is None
    pages = receipts()
    just_closed = NOW.replace(hour=0, minute=0, second=5)
    for key, page in pages.items():
        if isinstance(page, news.Retrieval):
            pages[key] = replace(page, fetched_at=just_closed, http_date=format_datetime(
                just_closed.astimezone(timezone.utc), usegmt=True), age="6")
    assert brief.collect(just_closed, RATES, reader=with_pages(pages))["incomplete"] == ["rba"]


def test_candidate_and_preview_use_the_same_confirmation_and_log_a_timeout(tmp_path, monkeypatch):
    pages = receipts()
    read = with_pages(pages)
    monkeypatch.setattr(news, "fetch", read)
    monkeypatch.setattr(weekly, "public_rates", lambda *_: RATES)
    monkeypatch.setattr(weekly, "datetime", Mock(now=lambda *_: NOW))
    monkeypatch.setenv("FX_WEEKLY_NEWS_ENABLED", "true")
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert weekly.main(["--candidate"]) == 0
    raw = base64.b64decode(output.read_text().split("=", 1)[1])
    preview = brief.collect(NOW, RATES, start=START)
    assert preview["status"] == "complete"
    assert public_summary.unpack(raw, RATES, NOW)[0] == brief.validate(
        brief.encode(preview), RATES, NOW, preview=True)

    def timeout(feed, number):
        if feed == "latest":
            raise TimeoutError("unsafe response")
        return read(feed, number)

    log = []
    partial = brief.collect(NOW, RATES, reader=timeout, report=log.append)
    assert partial["status"] == "partial" and partial["incomplete"] == ["rba"]
    assert "Gap rba (latest index unavailable)" in log and "unsafe response" not in str(log)
