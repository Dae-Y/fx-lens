import json
from datetime import date, datetime, timezone
from unittest.mock import Mock

import pytest

from scripts import bnm, public_rates, rates

NOW = datetime(2026, 12, 18, 9, 15, tzinfo=timezone.utc)
FIRST, LAST = date(2026, 12, 17), date(2026, 12, 18)


def test_bnm_history_is_independent_of_nsw_calendar(tmp_path, approved_checkout):
    first = date(2026, 8, 3)  # NSW bank holiday
    last = date(2026, 8, 4)
    with pytest.raises(rates.RateError):
        rates.sessions(first, first, last)
    values = {first: rates.Pair(0.6, 800), last: rates.Pair(0.62, 899)}
    rates.write_snapshot(approved_checkout, values, "bnm", last)
    assert rates.read_snapshot(approved_checkout, "bnm", last) == values
    with pytest.raises(rates.RateError):
        rates.read_snapshot(approved_checkout, "frankfurter", last)


def test_no_synthetic_session_on_weekends_and_before_noon(tmp_path, approved_checkout):
    rates.write_snapshot(approved_checkout, {FIRST: rates.Pair(0.6, 800)}, "bnm", LAST)
    for instant in [NOW.replace(hour=3, minute=59), NOW.replace(day=20)]:
        result = public_rates.public_rates(tmp_path, instant)
        assert list(result) == [FIRST]
    rates.write_snapshot(approved_checkout, {
        FIRST: rates.Pair(0.6, 800), LAST: rates.Pair(0.62, 899)
    }, "bnm", LAST)
    with pytest.raises(rates.RateError):
        public_rates.public_rates(tmp_path, NOW.replace(hour=3, minute=59))


def test_persisted_won_unit_errors_cannot_be_deployed(tmp_path, approved_checkout):
    approved_checkout.parent.mkdir(parents=True)
    wrong_units = rates.snapshot({FIRST: rates.Pair(0.6, 8)}, "bnm")
    approved_checkout.write_text(json.dumps(wrong_units), encoding="utf-8")
    with pytest.raises(rates.RateError, match="units"):
        public_rates.public_rates(tmp_path, NOW)


def test_stale_and_discontinuous_snapshots_block_deployment(tmp_path, approved_checkout):
    values = {FIRST: rates.Pair(0.6, 800)}
    rates.write_snapshot(approved_checkout, values, "bnm", FIRST)
    with pytest.raises(rates.RateError, match="Out-of-date"):
        public_rates.public_rates(tmp_path, NOW.replace(day=26))
    day = date(2026, 12, 26)
    values[day] = rates.Pair(0.62, 899)
    rates.write_snapshot(approved_checkout, values, "bnm", day)
    with pytest.raises(rates.RateError, match="gap"):
        public_rates.public_rates(tmp_path, NOW.replace(day=26))


@pytest.mark.parametrize("flag", [None, "", "false", "TRUE", "1"])
def test_owner_flag_required_even_with_valid_record(tmp_path, approved_checkout, monkeypatch, flag):
    if flag is None:
        monkeypatch.delenv("FX_PUBLIC_RATES_ENABLED")
    else:
        monkeypatch.setenv("FX_PUBLIC_RATES_ENABLED", flag)
    for refresh in (False, True):
        with pytest.raises(rates.RateError, match="disabled"):
            public_rates.public_rates(tmp_path, NOW, refresh=refresh)
    assert not approved_checkout.exists()


@pytest.mark.parametrize("updates", [
    {"approved": False}, {"approved": 1}, {"provider": "other"}, {"origin": "fixture"},
    {"source_url": "https://other.invalid/"}, {"reuse_basis": None}, {"reuse_basis": "  "},
    {"session": "1700"}, {"rate_type": "buying"}, {"provider": "RBA"}, {"origin": "frankfurter"},
    {"coverage_start": None}, {"licence_url": None}, {"coverage_start": "2027-01-01"},
    {"reviewed_through": None}, {"reviewed_through": "2026-12-16"},
    {"reviewed_through": "2026-12-19"}, {"session_dates_sha256": None}, {"session_dates_sha256": "abc"},
    {"approved_on": None}, {"approved_on": "2027-01-01"},
])
def test_invalid_reuse_record_blocks_before_collection(tmp_path, approved_checkout, updates):
    decision = tmp_path / public_rates.DECISION
    policy = json.loads(decision.read_bytes()) | updates
    decision.write_text(json.dumps(policy), encoding="utf-8")
    with pytest.raises(rates.RateError):
        public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert not approved_checkout.exists()


def test_public_refresh_is_independent_and_idempotent(tmp_path, approved_checkout, monkeypatch, bnm_csv):
    private = tmp_path / "data/private/rates.json"
    private.parent.mkdir(parents=True)
    private.write_bytes(b"never read or copy this")
    brief = approved_checkout.with_name("brief.json")
    brief.parent.mkdir(parents=True)
    brief.write_bytes(b"preserve this separate file")
    fetch = Mock(return_value=bnm_csv)
    monkeypatch.setattr(bnm, "fetch", fetch)
    rates.write_snapshot(approved_checkout, {FIRST: rates.Pair(0.6, 800)}, "bnm", FIRST)
    result = public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert result == {FIRST: rates.Pair(0.6, 800), LAST: rates.Pair(0.62, 2.48 / 0.00275)}
    assert max(rates.read_snapshot(approved_checkout, "bnm", LAST)) == LAST
    stat = approved_checkout.stat()
    weekend = NOW.replace(day=20)
    assert public_rates.public_rates(tmp_path, weekend, refresh=True) == result
    assert public_rates.public_rates(tmp_path, weekend) == result
    assert fetch.call_count == 2
    assert stat.st_mtime_ns == approved_checkout.stat().st_mtime_ns
    assert stat.st_ino == approved_checkout.stat().st_ino
    assert brief.read_bytes() == b"preserve this separate file"
    assert private.read_bytes() == b"never read or copy this"
    assert not (tmp_path / public_rates.PUBLIC).exists()


def test_delayed_weekday_preserves_the_last_real_date_until_the_new_row_arrives(
        tmp_path, approved_checkout, monkeypatch, bnm_csv, capsys):
    fetch = Mock(return_value=bnm_csv)
    monkeypatch.setattr(bnm, "fetch", fetch)
    friday = public_rates.public_rates(tmp_path, NOW, refresh=True)
    original, stat = approved_checkout.read_bytes(), approved_checkout.stat()
    monday = NOW.replace(day=21)
    assert public_rates.public_rates(tmp_path, monday, refresh=True) == friday
    assert "2026-12-21" in capsys.readouterr().err
    assert approved_checkout.read_bytes() == original
    assert approved_checkout.stat().st_mtime_ns == stat.st_mtime_ns
    assert rates.decode_json(original)["as_of"] == LAST.isoformat()
    fetch.return_value += b"2026-12-21,buying,4.0,2.4,0.003\n"
    with pytest.raises(rates.RateError, match="Missing BNM middle"):
        public_rates.public_rates(tmp_path, monday, refresh=True)
    assert approved_checkout.read_bytes() == original
    fetch.return_value += b"2026-12-21,middle,4.1,2.5,0.003\n"
    updated = public_rates.public_rates(tmp_path, monday, refresh=True)
    assert friday.items() <= updated.items()
    assert rates.decode_json(approved_checkout.read_bytes())["as_of"] == monday.date().isoformat()


def test_missing_data_checkout_or_unseeded_deploy_stops_before_fetch(
        tmp_path, approved_checkout, monkeypatch):
    fetch = Mock(side_effect=AssertionError("Unexpected source request"))
    monkeypatch.setattr(bnm, "fetch", fetch)
    with pytest.raises(rates.RateError, match="bounds"):
        public_rates.public_rates(tmp_path, NOW)
    (tmp_path / "published").rmdir()
    with pytest.raises(rates.RateError, match="Missing fx-data"):
        public_rates.public_rates(tmp_path, NOW, refresh=True)
    fetch.assert_not_called()
    assert not approved_checkout.exists()


def test_outage_partial_response_and_revision_preserve_public_history(
        tmp_path, approved_checkout, monkeypatch, bnm_csv):
    base = bnm.normalise(bnm_csv, FIRST, LAST, LAST)
    rates.write_snapshot(approved_checkout, base, "bnm", LAST)
    original = approved_checkout.read_bytes()
    truncated = b"".join(line for line in bnm_csv.splitlines(keepends=True) if b"2026-12-18" not in line)
    revised = bnm_csv.replace(b"2.40,", b"2.41,")
    new = bnm_csv + b"2026-12-21,middle,4.1,2.5,0.003\n"
    fetch = Mock(side_effect=[rates.RateError("Unavailable"), b"", truncated, revised, new])
    monkeypatch.setattr(bnm, "fetch", fetch)
    now = NOW.replace(day=21)
    for _ in range(4):
        with pytest.raises(rates.RateError):
            public_rates.public_rates(tmp_path, now, refresh=True)
        assert approved_checkout.read_bytes() == original
    assert max(public_rates.public_rates(tmp_path, now, refresh=True)) == now.date()


def test_first_refresh_checks_start_before_writing(tmp_path, approved_checkout, monkeypatch, bnm_csv):
    partial = bnm_csv.replace(b"2026-12-17", b"2026-12-16")
    fetch = Mock(side_effect=[partial, bnm_csv])
    monkeypatch.setattr(bnm, "fetch", fetch)
    with pytest.raises(rates.RateError):
        public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert not approved_checkout.exists()
    result = public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert list(result) == [FIRST, LAST]
    assert rates.read_snapshot(approved_checkout, "bnm", LAST) == result


def test_reviewed_session_dates_detect_whole_day_loss_and_swaps_without_fixed_counts():
    start = date(2015, 1, 1)  # The requested lower bound has no session.
    days = [date(2015, 1, d) for d in [2, 5, 6]]
    coverage = public_rates.Coverage(start, days[-1], bnm.session_digest(days))
    values = dict.fromkeys(days, rates.Pair(0.6, 800))
    public_rates.check_history(values, coverage, days[-1])
    for day in days:
        missing = values.copy()
        del missing[day]
        with pytest.raises(rates.RateError, match="calendar"):
            public_rates.check_history(missing, coverage, days[-1])
        # Keeping the count unchanged must not mask a swapped date.
        missing[date(2015, 1, 3)] = values[day]
        with pytest.raises(rates.RateError, match="calendar"):
            public_rates.check_history(missing, coverage, days[-1])
    more = date(2015, 1, 7)
    public_rates.check_history(values | {more: values[days[0]]}, coverage, more)


def test_approved_earlier_start_extends_history_and_preserves_every_session(
        tmp_path, approved_checkout, monkeypatch, bnm_csv):
    fetch = Mock(return_value=bnm_csv)
    monkeypatch.setattr(bnm, "fetch", fetch)
    original = public_rates.public_rates(tmp_path, NOW, refresh=True)
    earlier = date(2026, 12, 16)
    decision = tmp_path / public_rates.DECISION
    policy = json.loads(decision.read_bytes())
    policy.update(coverage_start=str(earlier), session_dates_sha256=bnm.session_digest([earlier, FIRST]))
    decision.write_text(json.dumps(policy), encoding="utf-8")
    with pytest.raises(rates.RateError, match="calendar"):
        public_rates.public_rates(tmp_path, NOW)
    fetch.return_value += b"2026-12-16,middle,4.1,2.5,0.003\n"
    expanded = public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert list(expanded) == [earlier, FIRST, LAST]
    assert original.items() <= expanded.items()
    assert public_rates.public_rates(tmp_path, NOW) == expanded


def test_after_review_both_removals_and_insertions_need_review(
        tmp_path, approved_checkout, monkeypatch, bnm_csv):
    monday = b"2026-12-21,middle,4.1,2.5,0.003\n"
    fetch = Mock(return_value=bnm_csv + monday)
    monkeypatch.setattr(bnm, "fetch", fetch)
    now = NOW.replace(day=21)
    public_rates.public_rates(tmp_path, now, refresh=True)
    original = approved_checkout.read_bytes()
    fetch.return_value = b"".join(row for row in fetch.return_value.splitlines(True)
                                  if not row.startswith(b"2026-12-18,"))
    with pytest.raises(rates.RateError, match="lost"):
        public_rates.public_rates(tmp_path, now, refresh=True)
    fetch.return_value = bnm_csv + monday + b"2026-12-19,middle,4.1,2.6,0.003\n"
    with pytest.raises(rates.RateError, match="inserted"):
        public_rates.public_rates(tmp_path, now, refresh=True)
    assert approved_checkout.read_bytes() == original


def test_unverified_weekdays_are_reported_without_inventing_a_session(
        tmp_path, approved_checkout, monkeypatch, bnm_csv, capsys):
    tuesday = b"2026-12-22,middle,4.1,2.5,0.003\n"
    monkeypatch.setattr(bnm, "fetch", Mock(return_value=bnm_csv + tuesday))
    values = public_rates.public_rates(tmp_path, NOW.replace(day=22), refresh=True)
    message = capsys.readouterr().err
    assert "2026-12-21" in message and "2026-12-19" not in message and "2026-12-20" not in message
    assert list(values) == [FIRST, LAST, date(2026, 12, 22)]


def test_unsafe_public_paths_never_follow_private_links(tmp_path, approved_checkout):
    private = tmp_path / "data/private"
    private.mkdir(parents=True)
    (tmp_path / "published/data").mkdir()
    approved_checkout.parent.symlink_to(private, target_is_directory=True)
    with pytest.raises(rates.RateError, match="Unsafe"):
        public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert not list(private.iterdir())
