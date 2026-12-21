"""Checked links and rates are independent of the optional evidence and SDK."""

from datetime import date, timedelta
from shutil import copyfile
from unittest.mock import Mock

import pytest

from scripts import analysis, bnm, brief, build, evidence, fx_local, public_rates, summary_archive as archive
from scripts import preview_summary, summary_trial, weekly, weekly_summary as summary
from scripts.rates import Pair, decode_json

NOW = weekly.DEMO_TIME
START = date(2026, 12, 14)
REF = "a" * 40


@pytest.mark.parametrize("case,ko,en", [
    ("hold", "2.70%로 동결", "held its cash rate target at 2.70%"),
    ("raise", "15bp 인상", "raised its cash rate target by 15 basis points to 2.70%"),
    ("cut", "15bp 인하", "lowered its cash rate target by 15 basis points to 2.70%"),
])
def test_one_decision(case, ko, en):
    result = summary.sample(case)
    event, = result.events
    assert ko in event.sentence.ko and en in event.sentence.en
    assert "12월 15일" in event.sentence.ko and "15 December" in event.sentence.en
    assert len(event.fact_ids) == len(set(event.fact_ids)) == 4
    assert "0bp" not in event.sentence.ko and "0 basis" not in event.sentence.en
    assert event.credit.startswith("Source: RBA 2026") and "CC BY" not in event.credit
    assert len(result.omissions) == 2


def test_labour_period_previous_month_and_seasonal_adjustment():
    result = summary.sample("labour")
    _, event = result.events
    ko, en = event.sentence.ko, event.sentence.en
    assert "12월 18일" in ko and "2026년 10월" in ko and "계절조정" in ko
    assert "18 December" in en and "October 2026" in en and "seasonally adjusted" in en
    assert "4,900명 줄어든" in ko and "fell by 4,900 people" in en
    assert all(value in ko and value in en for value in ("8,015,200", "5.5%"))
    assert "CC BY 4.0" in event.credit and "accessed" in event.credit
    assert "unemployment rate fell" not in en


@pytest.mark.parametrize("amount,ko,en", [("+100", "늘어난", "rose"), ("0", "같은", "unchanged")])
def test_revision_and_monthly_sign(amount, ko, en):
    source = summary.sample("labour").edition["sources"][-1]
    body = evidence.example(source).replace(b"16:30", b"11:30").replace(b"4:30pm", b"11:30am")
    body = body.replace("−4,900".encode(), amount.encode()).replace(b"Oct-26", b"Oct-26 (revised)")
    record = evidence.inspect(source, lambda _: body)
    event = summary.event_for(record, "2026-12-21")
    assert "수정치" in event.sentence.ko and "revised" in event.sentence.en
    assert ko in event.sentence.ko and en in event.sentence.en
    record["facts"][0]["revision"] = None
    assert summary.event_for(record, "2026-12-21") is None


@pytest.mark.parametrize("case,status", [("partial", "partial"), ("invalid", "invalid evidence"), ("empty", "empty")])
def test_fallback_keeps_existing_rates_links(case, status):
    result = summary.sample(case)
    assert result.status == status and not result.events and result.change
    assert len(result.edition["sources"]) == len(result.omissions) == (0 if case == "empty" else 3)


def test_holiday_release_and_weekend_are_subsequent_context():
    result = summary.sample("holiday")
    assert result.edition["rate_end"] == "2026-12-17"
    assert list(result.omissions.values()) == ["subsequent context", "subsequent context"]
    assert len(result.events) == 1


@pytest.mark.parametrize("aud,krw,ko,en", [
    (0, 0, "변동이 없", "unchanged"),
    (-0.02, -0.01, "호주 달러는 2.00%, 원화는 1.00% 하락", "dollar fell 2.00% and the won fell 1.00%"),
    (0.01, 0.02, "원화는 2.00% 상승", "won rose 2.00%"),
    (-0.1, 0.1, "10.00% 하락했고 원화는 10.00% 상승", "won rose 10.00%"),
    (0.02, -0.01, "2.00% 상승했고 원화는 1.00% 하락", "dollar rose 2.00% and the won fell 1.00%"),
    (0, -0.1, "보합", "dollar was unchanged"), (0.1, -0.0, "보합", "won was unchanged"),
    (0.000001, -0.000001, "0.01% 미만 하락", "won fell less than 0.01%"),
])
def test_usd_directions(aud, krw, ko, en):
    text = summary.direction({"aud_return": aud, "krw_return": krw})
    assert ko in text.ko and en in text.en
    assert "fell 0.00%" not in text.en and "−" not in text.ko and "-0.00%" not in text.en


def test_net_is_independent_of_rounded_contributions():
    # Invented levels with the same rounding boundary as a real comparison.
    change = analysis.movement((0.65, 950), (0.647611, 954.336))
    assert [summary.signed(change[key], False) for key in ("aud_contribution", "krw_contribution", "net")] == [
        "−₩3.51", "+₩7.84", "+₩4.34"]
    assert change["aud_contribution"] + change["krw_contribution"] == pytest.approx(change["net"], abs=1e-10)


@pytest.fixture
def archived(tmp_path, approved_checkout, monkeypatch):
    rates = {date(2026, 12, d): Pair(0.61, 920 + d) for d in (11, 17, 18)}
    policy = tmp_path / public_rates.DECISION
    decision = decode_json(policy.read_bytes())
    decision.update(coverage_start="2026-12-11", reviewed_through="2026-12-18",
                    session_dates_sha256=bnm.session_digest(list(rates)))
    policy.write_bytes(brief.encode(decision))
    edition = evidence.sample()[0] | {"origin": "sources"}
    files = {"rates.json": build.bnm_json(rates), "brief.json": brief.encode(edition)}
    monkeypatch.setattr(archive, "pinned", Mock(return_value=files))
    monkeypatch.setattr(archive, "ISSUES", {s["url"] for s in edition["sources"] if s["publisher"] != "BOK"})
    monkeypatch.setattr(evidence, "fetch", Mock(side_effect=evidence.example))
    return tmp_path / archive.BUNDLES / f"{START}.json"


def test_recovery_is_repeatable_without_touching_legacy_or_network_on_replay(archived, tmp_path, monkeypatch):
    legacy = tmp_path / evidence.LEGACY_BASE / "live" / archived.name
    legacy.parent.mkdir(parents=True)
    legacy.write_bytes(b"unchanged")
    result = archive.recover(tmp_path, START, NOW, REF)
    assert result["schema_version"] == 2
    assert [call.args[0]["publisher"] for call in evidence.fetch.call_args_list] == ["RBA", "ABS"]
    stamp = archived.stat().st_mtime_ns
    raw = archived.read_bytes()
    evidence.fetch.reset_mock()
    assert archive.recover(tmp_path, START, NOW + timedelta(days=1), REF) == result
    assert archived.stat().st_mtime_ns == stamp and archived.read_bytes() == raw
    assert legacy.read_bytes() == b"unchanged"
    monkeypatch.setattr(fx_local, "read_config", Mock(side_effect=AssertionError))
    monkeypatch.setattr(summary_trial, "database", Mock(side_effect=AssertionError))
    monkeypatch.setattr(summary_trial, "sdk_send", Mock(side_effect=AssertionError))
    replay, rates = summary.load(tmp_path, START, NOW)
    assert len(replay.events) == 1 and replay.status == "verified"
    assert rates[START + timedelta(days=4)] == (0.61, 938)
    evidence.fetch.assert_not_called()
    fx_local.read_config.assert_not_called()
    summary_trial.database.assert_not_called()
    summary_trial.sdk_send.assert_not_called()


@pytest.mark.parametrize("field", ["id", "indicator", "locator", "value", "unit", "revision", "adjustment"])
def test_bad_fact_falls_back_even_if_digest_is_recalculated(archived, tmp_path, field):
    data = archive.recover(tmp_path, START, NOW, REF)
    data["sources"][0]["facts"][0][field] = "invalid"
    data.pop("digest")
    data["digest"] = evidence.digest(data)
    archived.write_bytes(brief.encode(data))
    result, _ = summary.load(tmp_path, START, NOW)
    assert result.status == "invalid evidence" and not result.events and result.direction
    assert len(result.edition["sources"]) == 3


def test_outage_retains_checked_links_and_can_recover_later(archived, tmp_path):
    evidence.fetch.side_effect = TimeoutError
    with pytest.raises(ValueError):
        archive.recover(tmp_path, START, NOW, REF)
    result, _ = summary.load(tmp_path, START, NOW)
    assert result.status == "missing evidence" and len(result.edition["sources"]) == 3
    assert result.change and not result.events and "missing evidence" in result.omissions.values()
    assert not archived.exists()
    evidence.fetch.side_effect = evidence.example
    archive.recover(tmp_path, START, NOW, REF)
    assert archived.is_file()


def test_recovery_rejects_wrong_week_and_never_overwrites_a_different_archive(archived, tmp_path):
    with pytest.raises(ValueError):
        archive.recover(tmp_path, START - timedelta(days=7), NOW, REF)
    evidence.fetch.assert_not_called()
    archive.recover(tmp_path, START, NOW, REF)
    before = archived.read_bytes()
    archive.pinned.return_value["rates.json"] += b" "
    with pytest.raises(ValueError):
        archive.recover(tmp_path, START, NOW, REF)
    assert archived.read_bytes() == before


def test_request_requires_pin_and_closed_week(tmp_path):
    for bad in ("main", "-h", "../main", "a" * 39):
        with pytest.raises(ValueError):
            archive.pinned(tmp_path, bad, True)
    with pytest.raises(ValueError):
        archive.recover(tmp_path, NOW.date(), NOW, REF)
    with pytest.raises(SystemExit):
        archive.main(["--check", "--week", str(START), "--github"])
    assert summary.main(["--preview", "--week", "2099-01-05"]) == 1


def test_open_week_and_mismatch_never_authenticate_a_summary():
    edition, rates = evidence.sample()
    assert summary.summarise(edition, rates, None, NOW, fixture=True).status == "missing evidence"
    with pytest.raises(ValueError):
        summary.summarise(edition, rates, None, NOW)
    with pytest.raises(ValueError):
        summary.summarise(edition, rates, None, NOW - timedelta(days=1), fixture=True)


@pytest.fixture
def local_dashboard(tmp_path, archived):
    for name in (*build.WEB, *build.VENDOR, build.SUMMARY_MODULE):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True, parents=True)
        copyfile(build.ROOT / name, path)
    archive.recover(tmp_path, START, NOW, REF)
    evidence.fetch.reset_mock()
    return tmp_path / preview_summary.OUTPUT


def fingerprint(folder):
    return {p.relative_to(folder): (p.stat().st_mtime_ns, p.read_bytes()) for p in folder.rglob("*") if p.is_file()}


def test_dedicated_preview_exact_files_content_and_read_only_replay(local_dashboard, tmp_path, monkeypatch):
    output = local_dashboard
    monkeypatch.setattr(fx_local, "read_config", Mock(side_effect=AssertionError))
    monkeypatch.setattr(summary_trial, "database", Mock(side_effect=AssertionError))
    with pytest.raises(ValueError):
        preview_summary.preview(tmp_path, START, NOW, check_only=True)
    assert not output.exists()
    assert preview_summary.preview(tmp_path, START, NOW, check_only=False) == 24
    before = fingerprint(output)
    assert {str(p) for p in before} == preview_summary.ALLOWED
    for check in [True, False, True]:
        assert preview_summary.preview(tmp_path, START, NOW, check_only=check) == 24
        assert fingerprint(output) == before
    assert b'data-summary="' in (output / "index.html").read_bytes()
    raw = (output / preview_summary.DISPLAY).read_bytes()
    data = decode_json(raw)
    assert set(data) == {"schema_version", "week_start", "week_end", "rate_start", "rate_end", "direction", "items"}
    row, = data["items"]
    assert set(row) == {"source_id", "text", "note"}
    assert row["text"]["ko"] == "기준금리 목표치를 2.70%로 15bp 인상했습니다."
    assert row["text"]["en"] == "The cash rate target rose by 15 basis points to 2.70%."
    assert all(term not in raw for term in (b"http", b"digest", b"evidence", b".cache", b"locator", b"trial"))
    assert all(b"gpt-6-luna" not in value[1] for value in before.values())
    evidence.fetch.assert_not_called()
    fx_local.read_config.assert_not_called()
    summary_trial.database.assert_not_called()


@pytest.mark.parametrize("issue", ["week", "evidence", "asset", "escape", "symlink", "extra", "exchange"])
def test_failed_week_or_build_preserves_previous_preview(local_dashboard, archived, tmp_path, monkeypatch, issue):
    output = local_dashboard
    preview_summary.preview(tmp_path, START, NOW, check_only=False)
    week = START
    module = tmp_path / build.SUMMARY_MODULE
    if issue == "week":
        week -= timedelta(days=7)
    elif issue == "evidence":
        archived.write_bytes(b'{}')
    elif issue == "asset":
        module.write_bytes(b"sk-" + b"X" * 36)
    elif issue == "escape":
        module.write_bytes(module.read_bytes().replace(b"../../data/", b"../../../data/"))
    elif issue == "symlink":
        module.rename(module.with_suffix(".other"))
        module.symlink_to(module.with_suffix(".other"))
    elif issue == "extra":
        (output / "debug.json").write_bytes(b"{}")
    else:
        module.write_bytes(module.read_bytes() + b"\n")
        monkeypatch.setattr(preview_summary.ctypes, "CDLL", lambda *args, **kwargs: object())
    before = fingerprint(output)
    with pytest.raises((ValueError, OSError)):
        preview_summary.preview(tmp_path, week, NOW, check_only=False)
    assert fingerprint(output) == before


def test_later_daily_rows_leave_verified_text_and_comparison_intact(local_dashboard, tmp_path):
    first = preview_summary.assemble(tmp_path, START, NOW)
    path = tmp_path / archive.BASE / str(START) / "rates.json"
    raw = decode_json(path.read_bytes())
    raw["as_of"] = "2026-12-21"
    raw["rows"].append({"date": raw["as_of"], "aud_usd": .7, "aud_krw": 999})
    path.write_bytes(brief.encode(raw))
    later = preview_summary.assemble(tmp_path, START, NOW + timedelta(hours=6))
    assert {k for k in later if later[k] != first[k]} == {build.PREVIEW}
    raw["rows"][0]["aud_krw"] += 0.01
    path.write_bytes(brief.encode(raw))
    with pytest.raises(build.BuildError):
        preview_summary.assemble(tmp_path, START, NOW + timedelta(hours=6))


def test_only_the_short_labour_row_and_its_credit_leave_the_builder():
    result = summary.sample("labour")
    rates = evidence.sample()[1]
    raw, _ = preview_summary.display(result, rates)
    decision, labour = decode_json(raw)["items"]
    assert "In October," in labour["text"]["en"] and "10월" in labour["text"]["ko"]
    assert "4,900" in labour["text"]["en"] and "4,900" in labour["text"]["ko"]
    assert "18 December" not in labour["text"]["en"] and "ABS reported" not in labour["text"]["en"]
    assert "from September." in labour["text"]["en"] and "8,015,200" not in str(labour["text"])
    assert "accessed 21 Dec 2026" in labour["note"]["en"]
    assert "section 5" in decision["note"]["en"]


def test_check_detects_changed_summary_without_repair(local_dashboard, tmp_path):
    preview_summary.preview(tmp_path, START, NOW, check_only=False)
    payload = local_dashboard / preview_summary.DISPLAY
    payload.write_bytes(b"{}")
    with pytest.raises(build.BuildError):
        preview_summary.preview(tmp_path, START, NOW, check_only=True)
    assert payload.read_bytes() == b"{}"
    preview_summary.preview(tmp_path, START, NOW, check_only=False)
    assert decode_json(payload.read_bytes())["items"]


@pytest.mark.parametrize("value,ko,en", [
    ("+200", "200명 늘었습니다", "rose by 200"), ("-200", "200명 줄었습니다", "fell by 200"),
    ("0", "전월과 같았습니다", "was unchanged"),
])
def test_compact_january_row_uses_december_and_omits_level(value, ko, en):
    values = {"employment": "8000000", "unemployment_rate": "5.2", "employment_monthly_change": value}
    row = summary.labour(values, date(2026, 1, 1), None, row=True)
    assert ko in row.ko and "1월 호주의 계절조정 실업률은 5.2%" in row.ko
    assert f"{en} from December." in row.en and "In January" in row.en
    assert "8,000,000" not in str(row)


def test_missing_weekly_observations_omit_the_comparison():
    edition = brief.edition(NOW, {}, [], [], fixture=True)
    assert summary.summarise(edition, {}, None, NOW, fixture=True).direction is None
