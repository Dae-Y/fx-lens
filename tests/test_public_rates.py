import json
from datetime import date, datetime, timezone
from unittest.mock import Mock

import pytest

from scripts import frankfurter, public_rates, rates

NOW = datetime(2026, 12, 18, 9, 15, tzinfo=timezone.utc)
FIRST, LAST = date(2026, 12, 17), date(2026, 12, 18)


@pytest.mark.parametrize("instant, expected", [
    ("2026-06-08T09:15:00+00:00", "2026-06-05"),  # NSW King's Birthday
    ("2026-08-03T09:15:00+00:00", "2026-07-31"),  # NSW bank holiday
    ("2026-12-18T09:14:00+00:00", "2026-12-17"),
    ("2026-12-18T09:15:00+00:00", "2026-12-18"),
    ("2026-12-18T23:00:00+00:00", "2026-12-18"),
    ("2026-12-21T03:00:00+00:00", "2026-12-18"),
    ("2026-12-28T09:15:00+00:00", "2026-12-24"),
    ("2027-01-01T09:15:00+00:00", "2026-12-31"),
])
def test_due_session_uses_perth_cutoff_and_rba_calendar(instant, expected):
    first, last = public_rates.publication_window(datetime.fromisoformat(instant))
    assert first == date(2023, 1, 3)
    assert last.isoformat() == expected


def test_unknown_calendar_fails_closed():
    with pytest.raises(rates.RateError, match="calendar"):
        public_rates.publication_window(datetime(2028, 1, 4, 10, tzinfo=timezone.utc))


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
    {"approved_on": None}, {"approved_on": "2027-01-01"},
])
def test_invalid_reuse_record_blocks_before_collection(tmp_path, approved_checkout, updates):
    decision = tmp_path / public_rates.DECISION
    policy = json.loads(decision.read_bytes()) | updates
    decision.write_text(json.dumps(policy), encoding="utf-8")
    with pytest.raises(rates.RateError):
        public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert not approved_checkout.exists()


def test_public_refresh_is_independent_and_idempotent(tmp_path, approved_checkout, monkeypatch, records):
    private = tmp_path / "data/private/rates.json"
    private.parent.mkdir(parents=True)
    private.write_bytes(b"never read or copy this")
    brief = approved_checkout.with_name("brief.json")
    brief.parent.mkdir(parents=True)
    brief.write_bytes(b"preserve this separate file")
    fetch = Mock(side_effect=[json.dumps(records[:2]).encode(), json.dumps(records).encode(),
                              json.dumps(records).encode()])
    monkeypatch.setattr(frankfurter, "fetch", fetch)
    initial = NOW.replace(day=17)
    public_rates.public_rates(tmp_path, initial, refresh=True)
    fetch.assert_called_once_with(FIRST, FIRST)
    assert max(rates.read_snapshot(approved_checkout, "frankfurter", LAST)) == FIRST
    result = public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert result == {FIRST: rates.Pair(0.6, 900), LAST: rates.Pair(0.62, 899)}
    fetch.assert_called_with(FIRST, LAST)
    stat = approved_checkout.stat()
    weekend = NOW.replace(day=20)
    assert public_rates.public_rates(tmp_path, weekend, refresh=True) == result
    fetch.assert_called_with(FIRST, LAST)
    assert public_rates.public_rates(tmp_path, weekend) == result
    assert fetch.call_count == 3
    assert stat.st_mtime_ns == approved_checkout.stat().st_mtime_ns
    assert stat.st_ino == approved_checkout.stat().st_ino
    assert brief.read_bytes() == b"preserve this separate file"
    assert private.read_bytes() == b"never read or copy this"
    assert not (tmp_path / public_rates.PUBLIC).exists()


def test_outage_partial_response_and_revision_preserve_public_history(
        tmp_path, approved_checkout, monkeypatch, records):
    rates.write_snapshot(approved_checkout, {FIRST: rates.Pair(0.6, 900)}, "frankfurter", LAST)
    original = approved_checkout.read_bytes()
    good = json.dumps(records).encode()
    partial = json.dumps(records[:-1]).encode()
    records[0]["rate"] = records[0]["providers"][0]["rate"] = 901
    revision = json.dumps(records).encode()
    fetch = Mock(side_effect=[rates.RateError("Unavailable"), b"[]", partial, revision, good])
    monkeypatch.setattr(frankfurter, "fetch", fetch)
    for _ in range(4):
        with pytest.raises(rates.RateError):
            public_rates.public_rates(tmp_path, NOW, refresh=True)
        assert approved_checkout.read_bytes() == original
    assert max(public_rates.public_rates(tmp_path, NOW, refresh=True)) == LAST


def test_unsafe_public_paths_never_follow_private_links(tmp_path, approved_checkout):
    private = tmp_path / "data/private"
    private.mkdir(parents=True)
    (tmp_path / "published/data").mkdir()
    approved_checkout.parent.symlink_to(private, target_is_directory=True)
    with pytest.raises(rates.RateError, match="Unsafe"):
        public_rates.public_rates(tmp_path, NOW, refresh=True)
    assert not list(private.iterdir())
