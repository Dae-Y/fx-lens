"""Exercise both weekly jobs and the actual Pages builder using invented data only."""

from datetime import date, timedelta
from shutil import copyfile
from unittest.mock import Mock

import pytest

from scripts import bnm, brief, build, economic_facts as facts, evidence, public_rates, weekly, weekly_summary
from scripts import public_summary as summary
from scripts.rates import Pair, decode_json, write_snapshot

NOW = weekly.DEMO_TIME
FIRST, LAST = date(2026, 12, 11), date(2026, 12, 18)
RATES = {FIRST: Pair(0.65, 950), date(2026, 12, 17): Pair(0.64, 945), LAST: Pair(0.647611, 954.336)}


def releases(now=NOW, rates=RATES):
    data = weekly_summary.sample("labour").edition
    data.update(origin="sources", verified_at=now.isoformat(), rates_as_of=max(rates).isoformat())
    return brief.validate(brief.encode(data), rates, now, candidate=True)


def read(source):
    return evidence.example(source).replace(b"16:30", b"11:30").replace(b"4:30pm", b"11:30am")


@pytest.fixture
def candidate(monkeypatch):
    fetch = Mock(side_effect=read)
    monkeypatch.setattr(evidence, "fetch", fetch)
    raw = summary.collect(releases())
    assert [call.args[0]["publisher"] for call in fetch.call_args_list] == ["RBA", "ABS"]
    assert all(word not in raw for word in (b"locator", b"html>", b"summary_ko", b"digest"))
    monkeypatch.setattr(evidence, "fetch", Mock(side_effect=AssertionError))
    return raw


def persist(root, raw, rates=RATES, now=NOW):
    edition, inputs = summary.unpack(raw, rates, now)
    return weekly.persist(root, brief.encode(edition), rates, now, inputs=inputs)


def test_first_summary_only_then_repeat_outage_correction_and_later_session(tmp_path, candidate):
    folder = tmp_path / "published/data/public"
    folder.mkdir(parents=True)
    links, text = folder / "brief.json", folder / "summary.json"
    links.write_bytes(brief.encode(releases()))
    stamp = links.stat().st_mtime_ns
    assert persist(tmp_path, candidate)
    raw = text.read_bytes()
    assert links.stat().st_mtime_ns == stamp
    assert not persist(tmp_path, candidate)
    data = decode_json(raw)
    rba, labour = data["items"]
    assert "2.70%" in rba["text"]["ko"] and "section 5" in rba["note"]["en"]
    assert "4,900" in labour["text"]["en"] and b"8015200" not in raw
    assert not any(key in raw for key in (b"https", b"evidence", b"locator", b"trial", b"digest"))
    later = NOW + timedelta(days=1)
    rates = RATES | {NOW.date(): Pair(0.7, 920)}
    update = decode_json(candidate)
    update["brief"] = releases(later, rates)
    assert not persist(tmp_path, summary.compact(update), rates, later)
    outage = update | {"reports": dict.fromkeys(update["reports"], "unavailable")}
    assert not persist(tmp_path, summary.compact(outage), rates, later)
    assert raw == text.read_bytes() and stamp == links.stat().st_mtime_ns
    values = update["reports"][labour["source_id"]]["values"]
    values[facts.MOVEMENT] = "-1050"
    assert persist(tmp_path, summary.compact(update), rates, later)
    assert b"fell by 1,050" in text.read_bytes() and b"22 Dec" in text.read_bytes()
    assert stamp == links.stat().st_mtime_ns and links.read_bytes() == brief.encode(releases())


@pytest.mark.parametrize("error", ["id", "bok", "extra", "level", "sign", "revision", "period", "late",
                                   "changed-link", "future", "missing", "markup", "malformed", "too-big"])
def test_writer_refuses_untrusted_handoff(tmp_path, candidate, error):
    data = decode_json(candidate)
    reports = data["reports"]
    decision, labour = reports.values()
    if error == "id":
        reports["x"] = decision
    elif error == "bok":
        reports[data["brief"]["sources"][1]["id"]] = labour
    elif error == "extra":
        labour["url"] = "https://example.invalid/"
    elif error == "level":
        labour["values"][facts.LEVEL] = "-1"
    elif error == "sign":
        decision["values"][facts.CHANGE] = "-15"
    elif error == "revision":
        labour["revision"] = "unconfirmed"
    elif error == "period":
        labour["period"] = "2026-12"
    elif error == "late":
        data["brief"] = evidence.sample()[0] | {"origin": "sources"}
    elif error == "changed-link":
        data["brief"]["sources"][0]["url"] += "?x"
    elif error == "future":
        data["brief"]["verified_at"] = (NOW + timedelta(days=1)).isoformat()
    elif error == "missing":
        del labour["values"][facts.RATE]
    elif error == "markup":
        decision["values"][facts.TARGET] = "<script>"
    raw = {"malformed": b"{", "too-big": b" " * brief.MAX_BYTES + candidate}.get(error, summary.compact(data))
    with pytest.raises(ValueError):
        persist(tmp_path, raw)
    assert not (tmp_path / "published").exists()


def test_failed_extraction_late_release_and_same_week_recovery(tmp_path, candidate, monkeypatch):
    late = evidence.sample()[0] | {"origin": "sources"}
    fetch = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(evidence, "fetch", fetch)
    assert persist(tmp_path, summary.collect(late))
    assert fetch.call_count == 1
    path = tmp_path / "published" / summary.PUBLIC
    assert decode_json(path.read_bytes())["items"] == []
    assert persist(tmp_path, candidate)
    assert len(decode_json(path.read_bytes())["items"]) == 2
    assert not persist(tmp_path, summary.collect(releases()))
    fetch.side_effect = lambda source: b"<html>Ambiguous data</html>"
    assert persist(tmp_path, summary.collect(releases()))
    assert decode_json(path.read_bytes())["items"] == []
    assert persist(tmp_path, candidate)
    new = NOW + timedelta(days=7)
    rates = RATES | {date(2026, 12, 24): Pair(0.62, 910)}
    links = brief.edition(new, rates, [], [])
    assert persist(tmp_path, summary.collect(links), rates, new)
    assert decode_json(path.read_bytes())["items"] == []
    with pytest.raises(ValueError):
        persist(tmp_path, candidate)
    # No independent observation in the following week. Drop the old companion.
    new += timedelta(days=7)
    assert persist(tmp_path, summary.collect(brief.edition(new, rates, [], [])), rates, new)
    assert not path.exists()


def test_delayed_friday_reselects_anchors_and_later_flags(tmp_path, candidate, monkeypatch):
    early = {k: v for k, v in RATES.items() if k < LAST}
    edition = releases()
    edition.update(rates_as_of="2026-12-17", rate_end="2026-12-17")
    edition["sources"][-1]["later"] = True
    monkeypatch.setattr(evidence, "fetch", read)
    assert persist(tmp_path, summary.collect(edition), early)
    path = tmp_path / "published" / summary.PUBLIC
    old = path.read_bytes()
    assert len(decode_json(old)["items"]) == 1
    summary.validate(old, edition, RATES, NOW)
    assert persist(tmp_path, candidate)
    assert decode_json(path.read_bytes())["rate_end"] == "2026-12-18"
    with pytest.raises(ValueError):
        summary.validate(old, releases(), RATES, NOW)


@pytest.fixture
def site(tmp_path, approved_checkout, candidate):
    for name in (*build.WEB, *build.VENDOR, build.SUMMARY_MODULE):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        copyfile(build.ROOT / name, path)
    policy = tmp_path / public_rates.DECISION
    decision = decode_json(policy.read_bytes())
    decision.update(coverage_start=FIRST.isoformat(), reviewed_through=LAST.isoformat(),
                    session_dates_sha256=bnm.session_digest(sorted(RATES)))
    policy.write_bytes(brief.encode(decision))
    build.datetime.now.return_value = NOW
    write_snapshot(approved_checkout, RATES, "bnm", NOW.date())
    assert persist(tmp_path, candidate)
    return tmp_path


def test_public_build_keeps_week_after_append_and_excludes_private_files(site, approved_checkout):
    dist = site / "dist"
    for name in (".cache/summary-inputs/brief.json", "FX-LENS-PHASE-6E-CODEX.md", "trial.sqlite3"):
        path = site / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(b"private-canary")
    assert build.build(site, False, require_public=True) == 24
    before = build.assets(site, False, True)
    assert b'data-summary="' in before["index.html"]
    for body in before.values():
        assert not any(s in body for s in (b"private-canary", b"weekly-summary.json", b"demo-rates.json",
                                          b"bnm-preview.json", b"trial.sqlite3", b"gpt-6-luna", b"local-only"))
    later = NOW + timedelta(hours=10)
    build.datetime.now.return_value = later
    write_snapshot(approved_checkout, RATES | {later.date(): Pair(0.6, 930)}, "bnm", later.date())
    assert build.build(site, False, require_public=True) == build.build(site, False, True, require_public=True) == 24
    assert [name for name, body in before.items() if (dist / name).read_bytes() != body] == [build.PUBLIC]
    approved_checkout.with_name("summary.json").unlink()
    assert build.build(site, False, require_public=True) == 22
    assert not (dist / build.SUMMARY_MODULE).exists()
    assert b"data-summary=" not in (dist / "index.html").read_bytes()


@pytest.mark.parametrize("error", ["orphan", "symlink", "extra", "id", "credit", "sentence", "input",
                                   "precision", "empty", "oversized"])
def test_damaged_optional_data_blocks_deployment_and_preserves_existing_site(site, approved_checkout, error):
    build.build(site, False, require_public=True)
    path = approved_checkout.with_name("summary.json")
    before = path.read_bytes()
    data = decode_json(before)
    item = data["items"][0]
    if error == "orphan":
        path.with_name("brief.json").unlink()
    elif error == "symlink":
        path.unlink()
        path.symlink_to(site / "dist" / summary.PUBLIC)
    elif error == "precision":
        write_snapshot(approved_checkout, RATES | {FIRST: Pair(0.650000001, 950)}, "bnm", NOW.date())
    elif error in ("empty", "oversized"):
        path.write_bytes(b"" if error == "empty" else before + b" " * 8192)
    else:
        if error == "extra":
            item["url"] = "https://example.invalid/"
        elif error == "id":
            item["source_id"] = data["items"][1]["source_id"]
        elif error == "credit":
            item["note"]["ko"] += "more"
        elif error == "input":
            item["inputs"]["values"][facts.TARGET] = "7.00"
        else:
            data["direction"]["en"] = "Unsourced."
        path.write_bytes(summary.compact(data) + b"\n")
    with pytest.raises(ValueError):
        build.build(site, False, require_public=True)
    assert (site / "dist" / summary.PUBLIC).read_bytes() == before
