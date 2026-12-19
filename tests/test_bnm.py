from contextlib import nullcontext
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from scripts import bnm
from scripts.analysis import movement
from scripts.rates import Pair, RateError

START = date(2026, 12, 17)
END = date(2026, 12, 18)
CSV = (Path(__file__).parent / "fixtures/bnm-1200.csv").read_bytes()


def parse(raw):
    return bnm.normalise(raw, START, END, END)


def test_same_middle_row_per_unit_with_no_early_rounding():
    rates = parse(b"\xef\xbb\xbf" + CSV)
    assert list(rates) == [START, END]
    assert rates[START] == Pair(0.6, 800)
    assert rates[END] == Pair(0.62, float(Decimal("2.48") / Decimal("0.002750")))
    analysis = movement(rates[START], rates[END])
    assert analysis["end_usd_krw"] == pytest.approx(4 / 0.00275, abs=1e-12)
    assert analysis["net"] == pytest.approx(
        analysis["aud_contribution"] + analysis["krw_contribution"], abs=1e-12)
    assert bnm.normalise(CSV, START, START, END) == {START: rates[START]}


def test_duplicate_bnm_sessions_are_reported_even_if_the_prices_match():
    with pytest.raises(RateError, match="Duplicate"):
        parse(CSV + b"2026-12-17,middle,4.0,2.4,0.003\n")
    with pytest.raises(RateError, match="Conflicting"):
        parse(CSV + b"2026-12-17,middle,8.0,4.8,0.006\n")
    with pytest.raises(RateError, match="Duplicate"):
        parse(CSV + b"2026-12-18,selling,4.10,2.59,0.002900\n")


def test_window_counts_and_source_division_are_independent_of_ambient_precision():
    with localcontext(prec=4):
        raw_rows, rates = bnm.read_csv(CSV, START, END, END)
    assert raw_rows == 4 and len(rates) == 2
    assert rates == parse(CSV)
    assert bnm.read_csv(CSV, END, END, END).raw_rows == 3
    assert bnm.session_digest([END, START]) == bnm.session_digest(rates)


@pytest.mark.parametrize("bad", [b"", b"0", b"-1", b"NaN", b"Infinity", b"0.1e-3", b"3,14", b" "])
@pytest.mark.parametrize("quote", [b"4.00", b"2.48", b"0.002750"])
def test_invalid_selected_quotes_fail(quote, bad):
    with pytest.raises(RateError):
        parse(CSV.replace(quote, bad))


@pytest.mark.parametrize("old,new", [
    (b"USD", b"AUD"), (b"KRW", b"KRW100"), (b"rate_type", b"session"),
    (b"2026-12-18", b"2026-02-30"), (b"2026-12-18", b"2026-12-19"),
    (b"middle", b"other"), (b"middle", b"buying"), (b"2.48,", b""),
    (b"2.48", b"\xff"), (b"2.48", b'"2.48'),
])
def test_invalid_structure_missing_session_and_future_dates(old, new):
    with pytest.raises(RateError):
        parse(CSV.replace(old, new))


def test_range_and_response_bounds(monkeypatch):
    with pytest.raises(RateError):
        bnm.normalise(CSV, START, END, START)
    with pytest.raises(RateError):
        bnm.normalise(CSV, END, START, END)
    with pytest.raises(RateError):
        parse(b"")
    monkeypatch.setattr(bnm, "MAX_BYTES", len(CSV) - 1)
    with pytest.raises(RateError):
        parse(CSV)


@pytest.mark.parametrize("bad", [
    CSV.replace(b"0.002750", b"0.2750"),
    CSV.replace(b"2.48", b"248"),
    CSV.replace(b"4.00", b"0.40"),
    CSV.replace(b"4.00,2.48,0.002750", b"400,248,0.275"),
])
def test_wrong_quote_units_fail_closed(bad):
    with pytest.raises(RateError, match="units"):
        parse(bad)


def test_cli_has_explicit_modes_and_never_calls_provider_for_fixtures(capsys):
    window = ["--from", "2026-12-17", "--to", "2026-12-18"]
    with pytest.raises(SystemExit):
        bnm.main(window)
    assert bnm.main(["--fixture", *window]) == 0
    output = capsys.readouterr().out
    assert "Synthetic fixture" in output and "4 raw rows, 2 sessions" in output
    assert bnm.session_digest([START, END]) in output
    assert "AUD/KRW 901.81818182" in output


def test_bounded_outage_does_not_leak_provider_diagnostics(monkeypatch, capsys):
    transport = Mock(side_effect=TimeoutError("private-canary"))
    monkeypatch.setattr(bnm, "HTTPSConnection", transport)
    monkeypatch.setattr(bnm.time, "sleep", Mock())
    assert bnm.main(["--live", "--from", "2003-01-01"]) == 1
    assert transport.call_count == 3
    output = capsys.readouterr()
    assert not output.out and "private-canary" not in output.err


def response(status, body=CSV, length=None):
    return nullcontext(Mock(status=status, length=length, read=Mock(return_value=body)))


def test_fixed_https_get_retries_only_transient_errors(monkeypatch):
    transport, sleep = Mock(), Mock()
    monkeypatch.setattr(bnm, "HTTPSConnection", transport)
    monkeypatch.setattr(bnm.time, "sleep", sleep)
    client = transport.return_value
    client.getresponse.side_effect = [TimeoutError(), response(429), response(200, length=len(CSV))]
    assert bnm.fetch() == CSV
    assert transport.call_args_list == [call("storage.data.gov.my", timeout=15)] * 3
    assert client.request.call_args_list == [
        call("GET", "/finsector/exr/daily_1200.csv", headers={"Accept": "text/csv"})
    ] * 3
    assert sleep.call_args_list == [call(1), call(2)]
    assert client.close.call_count == 3


@pytest.mark.parametrize("status,length", [(301, None), (403, None), (200, 1), (200, bnm.MAX_BYTES + 1)])
def test_reject_redirects_and_truncated_or_large_bodies(monkeypatch, status, length):
    transport = Mock()
    monkeypatch.setattr(bnm, "HTTPSConnection", transport)
    transport.return_value.getresponse.return_value = response(status, length=length)
    with pytest.raises(RateError):
        bnm.fetch()
    assert transport.call_count == 1
