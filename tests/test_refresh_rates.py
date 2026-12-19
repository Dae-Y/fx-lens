import json
from datetime import date
from unittest.mock import Mock

import pytest

from scripts import frankfurter, rates, refresh_rates

TODAY = date(2026, 12, 18)
WINDOW = ["--from", "2026-12-17", "--to", "2026-12-18"]


@pytest.fixture(autouse=True)
def workspace(monkeypatch, tmp_path):
    monkeypatch.setattr(refresh_rates, "ROOT", tmp_path)
    clock = Mock()
    clock.now.return_value.date.return_value = TODAY
    monkeypatch.setattr(refresh_rates, "datetime", clock)


@pytest.fixture
def sample(tmp_path, records):
    source = tmp_path / "input.json"
    source.write_text(json.dumps(records), encoding="utf-8")
    return ["--fixture", str(source), *WINDOW]


def test_fixture_cli_is_offline_and_idempotent(tmp_path, sample, capsys):
    path = tmp_path / ".cache/fixtures/demo-rates.json"
    assert refresh_rates.main(sample) == 0
    before = path.read_bytes()
    stat = path.stat()
    assert json.loads(before) == {
        "schema_version": 1,
        "provider": "synthetic",
        "source_url": None,
        "origin": "fixture",
        "attribution": "Synthetic demo data",
        "coverage_start": "2026-12-17",
        "as_of": "2026-12-18",
        "rows": [
            {"date": "2026-12-17", "aud_usd": 0.60, "aud_krw": 900.0},
            {"date": "2026-12-18", "aud_usd": 0.62, "aud_krw": 899.0},
        ],
    }
    assert refresh_rates.main(sample) == 0
    assert "unchanged" in capsys.readouterr().out
    assert path.read_bytes() == before
    assert (path.stat().st_ino, path.stat().st_mtime_ns) == (stat.st_ino, stat.st_mtime_ns)
    assert not (tmp_path / "data").exists()


def test_explicit_mode_required(sample):
    for argv in ([], sample[:2], [*sample, "--live"]):
        with pytest.raises(SystemExit) as error:
            refresh_rates.main(argv)
        assert error.value.code == 2


def test_demo_does_not_overwrite_old_fixture_cache(tmp_path, sample):
    old = tmp_path / ".cache/fixtures/rates.json"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"old cache")
    assert refresh_rates.main(sample) == 0
    assert old.read_bytes() == b"old cache"
    assert (old.parent / "demo-rates.json").is_file()


def test_weekend_keeps_friday_as_of(tmp_path, sample):
    refresh_rates.datetime.now.return_value.date.return_value = date(2026, 12, 20)
    assert refresh_rates.main([*sample[:-1], "2026-12-20"]) == 0
    data = json.loads((tmp_path / ".cache/fixtures/demo-rates.json").read_bytes())
    assert data["as_of"] == "2026-12-18"
    assert len(data["rows"]) == 2


def test_empty_initial_response_never_falls_back_to_sample(tmp_path, sample, monkeypatch):
    assert refresh_rates.main(sample) == 0
    monkeypatch.setattr(frankfurter, "fetch", Mock(return_value=b"[]"))
    assert refresh_rates.main(["--live", *WINDOW]) == 1
    assert not (tmp_path / "data/private/rates.json").exists()


def test_no_fixture_writes_through_symlink(tmp_path, sample):
    public = tmp_path / "data/public"
    public.mkdir(parents=True)
    (tmp_path / ".cache").mkdir()
    (tmp_path / ".cache/fixtures").symlink_to(public)
    assert refresh_rates.main(sample) == 1
    assert not list(public.iterdir())


def test_live_dry_run_and_separate_fixture(tmp_path, sample, monkeypatch, records):
    path = tmp_path / "data/private/rates.json"
    fetch = Mock(return_value=json.dumps(records).encode())
    monkeypatch.setattr(frankfurter, "fetch", fetch)
    assert refresh_rates.main(["--live", *WINDOW, "--dry-run"]) == 0
    fetch.assert_called_once_with(date(2026, 12, 17), TODAY)
    assert not path.exists()
    assert refresh_rates.main(["--live", *WINDOW]) == 0
    original = path.read_bytes()
    data = json.loads(original)
    assert data["origin"] == "frankfurter"
    assert data["provider"] == "RBA"
    assert data["source_url"] == rates.SOURCE_URL
    assert data["attribution"] == "Source: RBA 2026"
    assert not (tmp_path / "data/public").exists()
    assert refresh_rates.main(sample) == 0
    assert path.read_bytes() == original
    path.write_bytes((tmp_path / ".cache/fixtures/demo-rates.json").read_bytes())
    assert refresh_rates.main(["--live"]) == 1
    assert fetch.call_count == 2


def test_incremental_outage_truncation_and_recovery(tmp_path, monkeypatch, records, capsys):
    path = tmp_path / "data/private/rates.json"
    initial = []
    for day in (10, 11, 14, 15, 16, 17):
        stamp = f"2026-12-{day}"
        for item in records[:2]:
            source = dict(item["providers"][0], date=stamp)
            initial.append(dict(item, date=stamp, providers=[source]))
    updated = initial[2:] + records[2:]
    failures = [
        rates.RateError("Provider unavailable after three attempts."),
        b"[]",
        b"not-json",
        json.dumps(updated[2:]).encode(),
        json.dumps(updated[:4] + updated[6:]).encode(),
        json.dumps(updated[:-1]).encode(),
    ]
    fetch = Mock(side_effect=[json.dumps(initial).encode(), *failures, json.dumps(updated).encode()])
    monkeypatch.setattr(frankfurter, "fetch", fetch)
    assert refresh_rates.main(["--live", "--from", "2026-12-10", "--to", "2026-12-17"]) == 0
    original = path.read_bytes()
    assert json.loads(original)["as_of"] == "2026-12-17"
    assert refresh_rates.main(["--live", *WINDOW]) == 1
    assert fetch.call_count == 1
    for _ in failures:
        assert refresh_rates.main(["--live"]) == 1
        fetch.assert_called_with(date(2026, 12, 11), TODAY)
        assert path.read_bytes() == original
    assert "not-json" not in capsys.readouterr().err
    assert refresh_rates.main(["--live"]) == 0
    data = json.loads(path.read_bytes())
    assert data["as_of"] == "2026-12-18"
    assert [row["date"] for row in data["rows"]] == [
        f"2026-12-{day}" for day in (10, 11, 14, 15, 16, 17, 18)
    ]


def test_revision_requires_exact_date(tmp_path, sample, records, capsys):
    assert refresh_rates.main(sample) == 0
    path = tmp_path / ".cache/fixtures/demo-rates.json"
    original = path.read_bytes()
    records[0]["rate"] = records[0]["providers"][0]["rate"] = 864.01
    (tmp_path / "input.json").write_text(json.dumps(records), encoding="utf-8")
    assert refresh_rates.main(sample) == 1
    assert "2026-12-17" in capsys.readouterr().err
    assert refresh_rates.main([*sample, "--accept-revision", "2026-12-18"]) == 1
    assert path.read_bytes() == original
    assert refresh_rates.main([*sample, "--accept-revision", "2026-12-17"]) == 0
    assert json.loads(path.read_bytes())["rows"][0]["aud_krw"] == 864.01


@pytest.mark.parametrize("fault", [
    "version", "as_of", "order", "duplicate", "extra", "rate", "coverage_start", "truncated_head",
])
def test_invalid_existing_snapshot_is_preserved(tmp_path, sample, fault):
    assert refresh_rates.main(sample) == 0
    path = tmp_path / ".cache/fixtures/demo-rates.json"
    data = json.loads(path.read_bytes())
    if fault == "version":
        data["schema_version"] = True
    elif fault == "coverage_start":
        data["coverage_start"] = "2026-12-16"
    elif fault == "truncated_head":
        del data["rows"][0]
    elif fault == "as_of":
        data["as_of"] = "2026-12-17"
    elif fault == "order":
        data["rows"].reverse()
    elif fault == "duplicate":
        data["rows"].append(data["rows"][0])
    elif fault == "extra":
        data["extra"] = "unexpected"
    else:
        data["rows"][0]["aud_usd"] = -1
    invalid = json.dumps(data).encode()
    path.write_bytes(invalid)
    assert refresh_rates.main(sample) == 1
    assert path.read_bytes() == invalid


def test_existing_live_history_cannot_lose_the_first_day(tmp_path, monkeypatch):
    path = tmp_path / "data/private/rates.json"
    days = rates.sessions(date(2026, 12, 10), TODAY, TODAY)
    original = rates.snapshot({day: rates.Pair(0.60, 900.0) for day in days}, "frankfurter")
    del original["rows"][0]
    damaged = json.dumps(original).encode()
    path.parent.mkdir(parents=True)
    path.write_bytes(damaged)
    fetch = Mock()
    monkeypatch.setattr(frankfurter, "fetch", fetch)
    assert refresh_rates.main(["--live"]) == 1
    fetch.assert_not_called()
    assert path.read_bytes() == damaged
    assert not (tmp_path / "data/public").exists()


def test_failed_atomic_replace_cleans_up(tmp_path, sample, records, monkeypatch, capsys):
    path = tmp_path / ".cache/fixtures/demo-rates.json"
    assert refresh_rates.main(sample) == 0
    original = path.read_bytes()
    records[3]["rate"] = records[3]["providers"][0]["rate"] = 0.65
    (tmp_path / "input.json").write_text(json.dumps(records), encoding="utf-8")
    replacement = Mock(side_effect=OSError("internal filesystem details"))
    monkeypatch.setattr(rates.os, "replace", replacement)
    assert refresh_rates.main([*sample, "--accept-revision", "2026-12-18"]) == 1
    replacement.assert_called_once()
    assert "internal filesystem details" not in capsys.readouterr().err
    assert path.read_bytes() == original
    assert list(path.parent.iterdir()) == [path]


def test_validate_temporary_file_before_replace(tmp_path, sample):
    path = tmp_path / ".cache/fixtures/demo-rates.json"
    assert refresh_rates.main(sample) == 0
    original = path.read_bytes()
    new = rates.read_snapshot(path, "fixture", TODAY)
    new[TODAY] = rates.Pair(0, 870.25)
    with pytest.raises(rates.RateError):
        rates.write_snapshot(path, new, "fixture", TODAY)
    assert path.read_bytes() == original
    assert list(path.parent.iterdir()) == [path]
