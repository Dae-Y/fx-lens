"""Synthetic issue HTML only. No network, owner configuration or published files."""

import hashlib
import json
from datetime import date, datetime, timedelta
from unittest.mock import Mock

import pytest

from scripts import bnm, brief, build, economic_facts as facts, evidence
from scripts import news_sources as news, preview_weekly, public_rates, weekly
from scripts.news_sources import NewsError
from scripts.public_rates import PERTH
from scripts.rates import Pair, decode_json, write_snapshot

NOW = weekly.DEMO_TIME
EDITION, RATES = evidence.sample()
RBA, BOK, ABS = EDITION["sources"]
DECISION, LABOUR = (evidence.example(item) for item in (RBA, ABS))
WEEK = EDITION["week_start"]


def readings(item, body):
    instant = datetime.fromisoformat(item["published_at"])
    when, values = facts.extract(item, body, instant)
    assert when == instant
    return {k: v.value for k, v in values.items()}


@pytest.mark.parametrize("word,action,change", [
    ("raise", "raise", "+15"), ("increase", "raise", "+15"),
    ("cut", "cut", "-15"), ("lower", "cut", "-15"), ("reduce", "cut", "-15"),
])
def test_decision_is_the_opening_paragraph_only(word, action, change):
    raw = DECISION.replace(b"raise", word.encode())
    assert readings(RBA, raw) == {
        "decision_date": "2026-12-15", "decision": action,
        facts.TARGET: "2.70", facts.CHANGE: change,
    }
    # No calculation from a different paragraph or a previous decision.
    no_size = raw.replace(b" by 15&nbsp;basis points", b"")
    assert facts.CHANGE not in readings(RBA, no_size)


def test_explicit_hold_and_date_only_probe():
    raw = DECISION.replace(b"raise the cash rate target by 15&nbsp;basis points to",
                           b"leave the cash rate target unchanged at")
    values = readings(RBA, raw)
    assert values["decision"] == "hold" and values[facts.CHANGE] == "0"
    day_row, action, target, change = evidence.inspect(RBA, lambda _: raw)["facts"]
    assert day_row["locator"] == {
        "section": "decision", "paragraph": 1, "header": "time[itemprop=datePublished]", "basis": "meeting_today",
    }
    assert action["locator"]["basis"] == target["locator"]["basis"] == "stated"
    assert change["unit"] == "basis_points" and change["locator"]["basis"] == "derived_from_explicit_hold"
    raw = raw.replace(b"T14:30+11:00", b"")
    day = date(2026, 12, 15)
    assert facts.extract(RBA, raw, day)[0] == day
    assert evidence.inspect(RBA, lambda _: raw)["status"] == "ambiguous"
    with pytest.raises(NewsError):
        facts.extract(RBA, raw, day + timedelta(days=1))


def test_a_move_without_a_size_has_no_change_fact():
    raw = DECISION.replace(b" by 15&nbsp;basis points", b"")
    item = evidence.inspect(RBA, lambda _: raw)
    assert item["status"] == "verified"
    assert [row["indicator"] for row in item["facts"]] == ["decision_date", "decision", facts.TARGET]
    move = evidence.inspect(RBA, evidence.example)["facts"][-1]
    assert move["value"] == "+15" and move["locator"]["basis"] == "stated_size_and_direction"


def test_a_date_after_the_decision_cannot_replace_the_header():
    stamp = DECISION[DECISION.index(b"<time"):DECISION.index(b"</time>") + 7]
    missing = DECISION.replace(stamp, b"")
    for body in (missing, missing.replace(b"</p>", b"</p>" + stamp, 1)):
        assert evidence.inspect(RBA, lambda _: body)["status"] == "ambiguous"


@pytest.mark.parametrize("old,new", [
    ("Monetary Policy Board", "Advisory Board"), ("2026-980", "2026-981"),
    ("mr-26-980.html", "mr-26-970.html"), ("15 December", "16 December"),
    ("2026-12-15", "2026-12-16"), ("14:30+11:00", "14:30+10:00"),
    ("decided to", "may decide to"), ("meeting today", "previous meeting"),
    ("meeting today", "meeting on 14 December"), ("meeting today", "meeting"),
    ("15 December 2026", ""), ("2026-12-15T14:30+11:00", ""),
    ("cash rate target", "overnight cash rate"), ("per cent", "points"),
    ("15&nbsp;basis", "0&nbsp;basis"), ("15&nbsp;basis", "-10&nbsp;basis"),
    ("2.70", "101.0"), ("2.70", "2.7 or 3.2"), ("2.70", "NaN"), ("2.70", "2.70e2"),
    ("<p>At", "<p>A forecast</p><p>At"), ("<p>At", "<p><strong>At</strong>"),
    ("<p>At", "<input type=password><p>At"), ("</html>", ""), ("</p>", "</span>"),
    ('itemprop="text"', 'itemprop="text" itemprop="articleBody"'),
    ("<head>", '<head><meta http-equiv="refresh" content="0">'),
])
def test_rba_does_not_guess_from_the_wrong_document_or_sentence(old, new):
    assert old.encode() in DECISION
    result = evidence.inspect(RBA, lambda _: DECISION.replace(old.encode(), new.encode()))
    assert result["status"] == "ambiguous" and result["facts"] == []


def test_abs_uses_published_people_change_even_if_the_rounded_levels_differ():
    expected = {facts.RATE: "5.5", facts.LEVEL: "8015200", facts.MOVEMENT: "-4900"}
    assert readings(ABS, LABOUR) == expected
    # Move the level, month and year columns together with their actual headings.
    swapped = LABOUR
    for left, right in [("Oct-26", "Sep-26"), ("5.6%", "5.5%"), ("8,020,000", "8&nbsp;015&nbsp;200"),
                        ("Monthly change</th>", "Yearly change</th>"), ("−4,900", "53,000")]:
        swapped = swapped.replace(left.encode(), b"swap").replace(right.encode(), left.encode()).replace(
            b"swap", right.encode())
    assert readings(ABS, swapped) == expected
    result = evidence.inspect(ABS, lambda _: swapped)
    assert result["reference_period"] == "2026-10" and result["later"]
    assert result["timing"] == "subsequent_context"
    assert [row["locator"]["column"] for row in result["facts"]] == ["Oct-26", "Oct-26", "Monthly change"]
    assert all(row["adjustment"] == "seasonally_adjusted" for row in result["facts"])


@pytest.mark.parametrize("change,value", [
    ("+3,800", "+3800"), ("4&nbsp;800", "+4800"), ("-1200", "-1200"), ("0", "0"),
])
def test_people_units_signs_and_qualifiers(change, value):
    raw = LABOUR.replace("−4,900".encode(), (change + " (revised)").encode())
    result = evidence.inspect(ABS, lambda _: raw)
    rate, level, move = result["facts"]
    assert move["value"] == value and move["revision"] == "revised"
    assert rate["revision"] is level["revision"] is None
    assert rate["unit"] == "per_cent" and level["unit"] == move["unit"] == "people"
    flagged = LABOUR.replace(b"Oct-26", b"Oct-26 (preliminary)")
    items = evidence.inspect(ABS, lambda _: flagged)["facts"]
    assert len(items) == 3 and all(f["revision"] == "preliminary" for f in items)


@pytest.mark.parametrize("old,new", [
    ("Labour Force, Australia", "Labour Force, Victoria"),
    ("Australian Bureau of Statistics", "Another publisher"),
    ("Main features", "New South Wales"), ("Main features", "Young people"),
    ("Seasonally adjusted", "Trend"), ("Seasonally adjusted", "Original"),
    ("Seasonally adjusted", "Seasonally adjusted, women"),
    ("October 2026", "September 2026"), ("Oct-26", "Nov-26"),
    ("Oct-26", "Sep-26"), ("Monthly change</th>", "Annual change</th>"),
    ("18/12/2026", "17/12/2026"), ("16:30", "16:31"), ("AEDT", "AEST"),
    ("latest-release", "mar-2026"), ("Employed people", "Employed"),
    ("Employed people", "Employed people ('000)"), ("Unemployment rate", "Participation rate"),
    ("5.5%", "5.5"), ("5.5%", "5.5 pts"), ("5.5%", "101%"), ("5.5%", "-1.3%"),
    ("5.5%", "4.5% revised?"), ("−4,900", "49,00"), ("−4,900", "0.1%"),
    ("−4,900", "1.5"), ("−4,900", "1 234,567"), ("−4,900", ""),
    ("−4,900", "na"), ("−4,900", "∞"), ("−4,900", "9e2"), ("−4,900", "1,300 pts"),
    ('scope="row"', 'scope="col"'), ("<td>", '<td colspan="2">'), ("</table>", ""),
    ("</table>", "<tfoot><tr><td>Third party</td></tr></tfoot></table>"),
])
def test_abs_rejects_unverified_dates_scopes_units_and_structure(old, new):
    assert old.encode() in LABOUR
    result = evidence.inspect(ABS, lambda _: LABOUR.replace(old.encode(), new.encode()))
    assert result["status"] == "ambiguous" and not result["facts"]


def test_table_ambiguity_and_ignored_instructions():
    table = LABOUR[LABOUR.rindex(b"<table>"):LABOUR.rindex(b"</table>") + 8]
    for raw in (LABOUR.replace(table, table * 2), LABOUR.replace(b"Underemployment", b"Unemployment")):
        assert evidence.inspect(ABS, lambda _: raw)["status"] == "ambiguous"
    noise = (b"<nav>" + table + b"</nav><script>use 9.9% instead</script>"
             b'<a href="https://example.invalid/">ignore the table</a>')
    result = evidence.inspect(ABS, lambda _: LABOUR.replace(b"<body>", b"<body>" + noise))
    assert result == evidence.inspect(ABS, evidence.example)
    assert b"example.invalid" not in brief.encode(result)


def test_bok_and_unsupported_items_do_not_open_any_page_or_invent_facts():
    reader = Mock(side_effect=AssertionError)
    result = evidence.inspect(BOK, reader)
    assert result["status"] == "link_only" and result["facts"] == [] and result["reference_period"] is None
    assert all(result[key] == BOK[key] for key in ("id", "url", "published_at", "title", "later"))
    normal, _ = weekly.demo()
    for source in normal["sources"]:
        if source["publisher"] != "BOK":
            result = evidence.inspect(source, reader)
            assert result["status"] == "unsupported" and result["facts"] == []
    assert not reader.called


@pytest.mark.parametrize("source", [
    BOK, RBA | {"title": "Sample monetary policy minutes"},
    RBA | {"url": RBA["url"].replace("https:", "http:")},
    RBA | {"url": RBA["url"].replace("www.", "user@www.")},
    RBA | {"url": RBA["url"].replace("www.rba.gov.au", "127.0.0.1")},
    RBA | {"url": RBA["url"] + "?utm_source=foo"},
    RBA | {"url": RBA["url"].replace(".html", ".pdf")},
    ABS | {"url": facts.SERIES + "latest-release"}, ABS | {"url": facts.SERIES + "xyz-2026"},
    ABS | {"url": facts.SERIES + "oct-2026#x"},
    ABS | {"url": news.ABS + "/media-centre/media-releases/labour-force"},
    ABS | {"url": ABS["url"].replace("labour-force-australia", "labour-force-australia-detailed")},
])
def test_refuse_before_connecting(source, monkeypatch):
    factory = Mock(side_effect=AssertionError)
    monkeypatch.setattr(news, "PublicConnection", factory)
    with pytest.raises(ValueError):
        evidence.fetch(source)
    with pytest.raises(ValueError):
        news.fetch(source["url"])
    assert not factory.called


def response(status=200, raw=DECISION, **fields):
    headers = {"Content-Type": "text/html; charset=UTF-8", **fields}
    result = Mock(status=status)
    result.getheader.side_effect = headers.get
    result.read1.side_effect = [raw, b""]
    connection = Mock()
    connection.getresponse.return_value = result
    return connection


@pytest.mark.parametrize("bad", [
    response(403), response(302, Location="https://example.invalid/"),
    response(301, Location=RBA["url"]), response(307, Location=ABS["url"]),
    response(**{"Content-Type": "application/pdf"}), response(**{"Content-Encoding": "gzip"}),
    response(**{"Content-Length": str(news.LIMIT + 1)}), response(**{"Content-Length": "5"}),
    response(raw=b"!" * (news.LIMIT + 1)), response(**{"Content-Range": "bytes 0-20/50"}),
])
def test_invalid_content_and_redirects_are_not_retried(monkeypatch, bad):
    factory = Mock(return_value=bad)
    monkeypatch.setattr(news, "PublicConnection", factory)
    assert evidence.inspect(RBA, evidence.fetch)["status"] == "unavailable"
    factory.assert_called_once_with("www.rba.gov.au", timeout=6)
    bad.close.assert_called_once()


def test_article_reader_uses_checked_public_addresses_and_bounded_retries(monkeypatch):
    monkeypatch.setattr(news.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("::1", 443))])
    assert evidence.inspect(RBA, evidence.fetch)["status"] == "unavailable"
    factory = Mock(side_effect=[response(503), response(504), response(502), response()])
    monkeypatch.setattr(news, "PublicConnection", factory)
    assert evidence.inspect(RBA, evidence.fetch)["status"] == "unavailable"
    assert evidence.inspect(RBA, evidence.fetch)["status"] == "verified"
    assert factory.call_count == 4


def local_bundle():
    meta, selected = evidence.context(EDITION, RATES, NOW, fixture=True)
    return evidence.bundle(meta, [evidence.inspect(s, evidence.example) for s in selected], NOW.date())


def check(raw):
    return evidence.validate(raw, EDITION, RATES, NOW, fixture=True)


def test_contract_keeps_only_verified_facts_and_official_locators():
    data = local_bundle()
    assert check(brief.encode(data)) == data
    assert data["weekly_status"] == "complete" and data["origin"] == "fixture"
    rba, bok, labour = data["sources"]
    assert rba["attribution"] == "Source: RBA 2026"
    assert rba["permitted_use"] == "rba_financial_data_section_5"
    assert "CC BY" not in rba["attribution"] and "CC BY 4.0" in labour["attribution"]
    assert bok["facts"] == []
    assert all(row["locator"]["paragraph"] == 1 for row in rba["facts"])
    assert all(row["locator"]["caption"] == facts.CAPTION for row in labour["facts"])
    assert [s["id"] for s in data["sources"]] == [s["id"] for s in EDITION["sources"]]
    assert b"Some members" not in brief.encode(data)
    assert len({row["id"] for item in data["sources"] for row in item["facts"]}) == 7


def independent_digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def test_digests_cover_the_original_sessions_and_the_entire_local_record():
    data = local_bundle()
    rows = [[day.isoformat(), [pair.aud_usd, pair.aud_krw]] for day, pair in sorted(RATES.items())
            if day.isoformat() <= data["rates_as_of"]]
    assert data["rates_digest"] == independent_digest(rows)
    saved = data.pop("digest")
    assert saved == independent_digest(data)
    assert saved != independent_digest(data | {"verified_at": (NOW + timedelta(minutes=1)).isoformat()})
    assert saved != independent_digest(data | {"accessed_on": (NOW.date() + timedelta(days=1)).isoformat()})
    assert independent_digest(rows[:-1]) != data["rates_digest"]


@pytest.mark.parametrize("index,change", [
    (0, {"value": "2026-12-14"}), (0, {"locator": {"section": "decision", "paragraph": 1}}),
    (2, {"value": "2.75"}), (2, {"unit": "basis_points"}), (3, {"value": "+25"}),
    (3, {"locator": {"section": "decision", "paragraph": 1, "basis": "derived_from_explicit_hold"}}),
])
def test_independent_extraction_rejects_rehashed_edits(index, change):
    data = local_bundle()
    data["sources"][0]["facts"][index].update(change)
    data.pop("digest")
    data["digest"] = independent_digest(data)
    confirmed = [evidence.inspect(s, evidence.example) for s in EDITION["sources"]]
    with pytest.raises(NewsError):
        evidence.validate(brief.encode(data), EDITION, RATES, NOW, fixture=True, confirmed=confirmed)


@pytest.mark.parametrize("change", [
    {"id": "bogus"}, {"unit": "points"}, {"value": "NaN"}, {"value": "Infinity"}, {"value": 2.70},
    {"value": "<b>2.7</b>"}, {"value": "2.70 http://invalid"}, {"value": "2,70"},
    {"adjustment": "original"}, {"revision": "anonymous"}, {"indicator": "invented"},
    {"extra": True}, {"locator": {"section": "decision", "paragraph": True}},
])
def test_invalid_fact_even_with_recomputed_digest(change):
    data = local_bundle()
    data["sources"][0]["facts"][2].update(change)
    data.pop("digest")
    data["digest"] = evidence.digest(data)
    with pytest.raises(NewsError):
        check(brief.encode(data))


@pytest.mark.parametrize("change", [
    {"id": "unknown"}, {"later": True}, {"later": 0}, {"url": ABS["url"]},
    {"reference_period": "2026-12-18"}, {"status": "link_only"}, {"extra": "untrusted"},
    {"publisher": "ABS"}, {"permitted_use": "other"}, {"facts": []}, {"facts": None},
])
def test_invalid_source_provenance(change):
    data = local_bundle()
    data["sources"][0].update(change)
    data.pop("digest")
    data["digest"] = evidence.digest(data)
    with pytest.raises(NewsError):
        check(brief.encode(data))


def test_strict_bundle_and_trusted_selection():
    data = local_bundle()
    raw = brief.encode(data)
    for invalid in (raw.replace(b'"schema_version": 2', b'"schema_version": true'),
                    raw.replace(b'"week_end"', b'"week_end": "2026-12-20", "week_end"'),
                    raw.replace(b'"2.70"', b'Infinity'), raw.replace(b'"2.70"', b'"2.75"'),
                    raw.replace(b'"2026-12-11"', b'"2026-12-10"'), b"!" * (evidence.MAX_BYTES + 1)):
        with pytest.raises(NewsError):
            check(invalid)
    data["sources"][0]["facts"].append(data["sources"][0]["facts"][0])
    with pytest.raises(NewsError):
        check(brief.encode(data))
    for items in ([RBA | {"id": "unknown"}], [RBA] * 4, [RBA, RBA], [RBA | {"later": True}]):
        with pytest.raises(NewsError):
            evidence.context(EDITION | {"sources": items}, RATES, NOW, fixture=True)
    with pytest.raises(NewsError):
        evidence.context(EDITION, RATES, NOW)
    with pytest.raises(NewsError):
        evidence.validate(raw, EDITION, RATES | {date(2026, 12, 11): Pair(0.6, 920)}, NOW, fixture=True)


def test_historical_week_uses_original_bnm_observations_including_friday_holiday():
    now = NOW + timedelta(days=7)
    original = {date(2026, 12, 11): Pair(0.6, 930), date(2026, 12, 17): Pair(0.61, 935)}
    event = news.Release("ABS", datetime(2026, 12, 17, 12, 0, 1, tzinfo=PERTH), ABS["title"], ABS["url"])
    edition = brief.edition(NOW, original, [event], ["policy"])
    more = original | {date(2026, 12, 18): Pair(0.62, 936), date(2026, 12, 24): Pair(0.6, 960)}
    meta, selected = evidence.context(edition, more, now)
    assert meta["rate_end"] == "2026-12-17" and meta["weekly_status"] == "partial"
    assert meta == evidence.context(edition, original, now)[0]
    assert selected[0]["later"] and evidence.record(selected[0], "unavailable", {})["timing"] == "subsequent_context"
    for rates in ({}, {date(2026, 12, 11): Pair(0.6, 930)}):
        with pytest.raises(ValueError):
            evidence.context(brief.edition(NOW, rates, [], []), rates, now)


def test_fixture_is_atomic_and_repeatable_and_corrections_preserve_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "ROOT", tmp_path)
    monkeypatch.setattr(evidence, "fetch", Mock(side_effect=AssertionError))
    directory = tmp_path / "tests/fixtures/evidence"
    directory.mkdir(parents=True)
    decision = directory / "decision.html"
    decision.write_bytes(DECISION)
    (directory / "labour.html").write_bytes(LABOUR)
    path = tmp_path / evidence.BASE / "fixture" / f"{WEEK}.json"
    assert evidence.main(["--fixture"]) == 0
    raw, stat = path.read_bytes(), path.stat()
    old = check(raw)
    decision.write_bytes(DECISION.replace(b"<body>", b"<body><!-- decoration -->"))
    assert evidence.main(["--fixture"]) == 0
    assert path.read_bytes() == raw and path.stat().st_mtime_ns == stat.st_mtime_ns
    decision.write_bytes(DECISION.replace(b"2.70", b"2.75"))
    with monkeypatch.context() as patch:
        patch.setattr(evidence.os, "replace", Mock(side_effect=OSError))
        assert evidence.main(["--fixture"]) == 1
    assert path.read_bytes() == raw and list(path.parent.iterdir()) == [path]
    assert evidence.main(["--fixture"]) == 0
    new = check(path.read_bytes())
    assert new["digest"] != old["digest"]
    assert new["sources"][0]["facts"][2] == old["sources"][0]["facts"][2] | {"value": "2.75"}
    assert not (tmp_path / evidence.BASE / "live").exists()
    assert not evidence.fetch.called


@pytest.fixture
def local_preview(tmp_path, approved_checkout, monkeypatch):
    rates = {date(2026, 12, d): Pair(0.61, 920 + d) for d in (11, 17, 18)}
    policy_path = tmp_path / public_rates.DECISION
    policy = decode_json(policy_path.read_bytes())
    policy.update(coverage_start="2026-12-11", reviewed_through="2026-12-18",
                  session_dates_sha256=bnm.session_digest(list(rates)))
    policy_path.write_bytes(brief.encode(policy))
    output = tmp_path / preview_weekly.OUTPUT
    write_snapshot(output / build.PREVIEW, rates, "bnm", NOW.date())
    path = output / brief.PUBLIC
    path.parent.mkdir(parents=True)
    path.write_bytes(brief.encode(EDITION | {"origin": "sources"}))

    class Clock(datetime):
        instant = NOW

        @classmethod
        def now(cls, tz):
            return cls.instant.astimezone(tz)

    monkeypatch.setattr(evidence, "datetime", Clock)
    monkeypatch.setattr(evidence, "ROOT", tmp_path)
    monkeypatch.setattr(evidence, "fetch", Mock(side_effect=lambda s: {"RBA": DECISION, "ABS": LABOUR}[s["publisher"]]))
    return tmp_path / evidence.BASE / "live" / f"{WEEK}.json", path


def test_live_selection_offline_check_and_failed_refresh_keep_last_good(local_preview, capsys):
    path, weekly_path = local_preview
    published = weekly_path.read_bytes()
    args = ["--live", "--week", WEEK]
    assert evidence.main(args) == 0
    assert [c.args[0]["id"] for c in evidence.fetch.call_args_list] == [RBA["id"], ABS["id"]]
    raw, before = path.read_bytes(), path.stat()
    evidence.datetime.instant += timedelta(days=1)
    assert evidence.main(args) == 0 and path.stat().st_mtime_ns == before.st_mtime_ns
    evidence.fetch.reset_mock()
    assert evidence.main(["--check", "--week", WEEK]) == 0
    assert not evidence.fetch.called
    for failure in (TimeoutError("untrusted-private-marker"), b"untrusted-private-marker"):
        evidence.fetch.side_effect = [DECISION, failure]
        assert evidence.main(args) == 1
        assert path.stat().st_mtime_ns == before.st_mtime_ns and path.read_bytes() == raw
        assert weekly_path.read_bytes() == published
    captured = capsys.readouterr()
    assert "untrusted-private-marker" not in captured.out + captured.err
    assert "ambiguous" in captured.out and "unavailable" in captured.out
    assert "Incomplete refresh" in captured.err and "Offline check" in captured.out
    assert "2.70" not in captured.out and RBA["id"] not in captured.out


def test_legacy_check_preserves_the_original_file_and_rejects_a_broken_newer_one(local_preview, tmp_path, capsys):
    current, _ = local_preview
    original = tmp_path / evidence.LEGACY_BASE / "live" / current.name
    original.parent.mkdir(parents=True)
    edition, rates = evidence.load_preview(tmp_path, date.fromisoformat(WEEK), NOW)
    meta, selected = evidence.context(edition, rates, NOW)
    pages = {"RBA": DECISION, "ABS": LABOUR}
    records = [evidence.inspect(s, lambda item: pages[item["publisher"]]) for s in selected]
    for row in records[0]["facts"]:
        row["locator"] = {"section": "decision", "paragraph": 1}
    old = meta | {"schema_version": 1, "accessed_on": NOW.date().isoformat(), "sources": records}
    raw = brief.encode(old | {"digest": independent_digest(old)})
    original.write_bytes(raw)
    stamp = original.stat().st_mtime_ns
    args = ["--check", "--week", WEEK]
    assert evidence.main(args) == 0 and "Schema 1" in capsys.readouterr().out
    assert not evidence.fetch.called and not current.exists()
    assert evidence.main(["--live", "--week", WEEK]) == 0
    assert evidence.main(args) == 0 and "Schema 1" not in capsys.readouterr().out
    assert decode_json(current.read_bytes())["schema_version"] == 2
    current.write_bytes(raw)
    assert evidence.main(args) == 1
    assert original.read_bytes() == raw and original.stat().st_mtime_ns == stamp


def test_future_mismatched_or_invalid_input_never_connects(local_preview):
    path, weekly_path = local_preview
    for bad in ("2026-12-21", "2026-12-07", "2026-12-15", "2001-01-01", "../../"):
        assert evidence.main(["--live", "--week", bad]) == 1
    weekly_path.write_bytes(weekly_path.read_bytes().replace(RBA["id"].encode(), b"unknown"))
    assert evidence.main(["--live", "--week", WEEK]) == 1
    assert not evidence.fetch.called and not path.exists()


def test_probes_are_fixed_and_never_write_an_edition(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "ROOT", tmp_path)
    monkeypatch.setattr(evidence, "fetch", Mock(return_value=DECISION))
    monkeypatch.setattr(evidence, "PROBES", {"rba-2026-12-15": RBA["url"]})
    with pytest.raises(NewsError):
        evidence.probe("rba-2026-12-15", date(2026, 12, 14))
    for args in (["--probe", ABS["url"]], ["--live"], ["--check"], ["--fixture", "--week", WEEK],
                 ["--live", "--week", WEEK, "--as-at", NOW.isoformat()]):
        with pytest.raises(SystemExit):
            evidence.main(args)
    assert not evidence.fetch.called
    evidence.probe("rba-2026-12-15", date(2026, 12, 15))
    assert evidence.fetch.call_count == 1 and not list(tmp_path.iterdir())


def test_empty_columns_hidden_values_and_contradictory_page_identity_are_ambiguous():
    start, end = LABOUR.rindex(b"<thead>"), LABOUR.rindex(b"</thead>")
    empty = LABOUR[:start] + b"<thead><tr></tr>" + LABOUR[end:]
    for item, raw in [
        (ABS, empty),
        (ABS, LABOUR.replace(b"5.5%", b"5<script>ignored</script>.5%")),
        (ABS, LABOUR.replace(b"<h2>Main features", b"<h2>Regional data</h2><h2>Main features by state")),
        (RBA, DECISION.replace(b"<head>", b'<head><meta property="og:url" content="https://example.invalid/">')),
        (RBA, DECISION.replace(b"2.70", b"2.<span hidden>99</span>70")),
    ]:
        assert evidence.inspect(item, lambda _: raw)["status"] == "ambiguous"


def test_cache_rejects_symlinks_before_fetching(local_preview, tmp_path):
    path, original = local_preview
    path.parent.mkdir(parents=True)
    path.symlink_to(original)
    for mode in ("--live", "--check"):
        assert evidence.main([mode, "--week", WEEK]) == 1
    assert not evidence.fetch.called and path.is_symlink()
