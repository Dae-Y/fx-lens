import json
from datetime import date

import pytest

from scripts.frankfurter import normalise
from scripts.rates import Pair, RateError, parse_day, sessions, snapshot

THU = date(2026, 12, 17)
FRI = date(2026, 12, 18)
DAYS = [THU, FRI]


def encode(records):
    return json.dumps(records).encode()


def test_order_duplicates_direction_and_precision(records):
    assert normalise(encode(records[::-1] + records[:1]), DAYS) == {
        THU: Pair(0.60, 900.0),
        FRI: Pair(0.62, 899.0),
    }
    records[0]["rate"] = records[0]["providers"][0]["rate"] = 900.1234567
    assert normalise(encode(records), DAYS)[THU].aud_krw == 900.1234567


def test_conflicting_duplicate(records):
    other = dict(records[0], rate=800, providers=[dict(records[0]["providers"][0], rate=800)])
    with pytest.raises(RateError, match="Conflicting"):
        normalise(encode([*records, other]), DAYS)


@pytest.mark.parametrize("value", [None, 0, -1, True, "0.60", float("inf"), float("nan"), 10**500])
def test_invalid_number(records, value):
    records[1]["rate"] = records[1]["providers"][0]["rate"] = value
    with pytest.raises(RateError):
        normalise(encode(records), DAYS)


@pytest.mark.parametrize("value", ["20261217", "2026-02-29", "2026-12-17T00:00Z", None, 17])
def test_bad_date(value):
    with pytest.raises(RateError):
        parse_day(value)


@pytest.mark.parametrize("raw", [b"", b"[]", b"{}", b"null", b"[1]", b"\xff", b'[{"date":1,"date":2}]'])
def test_bad_payload(raw):
    with pytest.raises(RateError):
        normalise(raw, DAYS)


@pytest.mark.parametrize("field,value", [
    ("base", "USD"), ("quote", "EUR"), ("providers", []), ("date", "2026-02-30"),
])
def test_unexpected_record(records, field, value):
    records[0][field] = value
    with pytest.raises(RateError):
        normalise(encode(records), DAYS)


@pytest.mark.parametrize("change", [
    {"key": "ECB"}, {"rate": 901.0}, {"date": "2026-12-16"}, {"excluded": True},
])
def test_mismatched_source(records, change):
    records[0]["providers"][0].update(change)
    with pytest.raises(RateError):
        normalise(encode(records), DAYS)


def test_multiple_sources(records):
    records[0]["providers"].append({"key": "ECB", "date": THU.isoformat(), "rate": 900.0})
    with pytest.raises(RateError):
        normalise(encode(records), DAYS)


def test_missing_leg_and_truncated_period(records):
    for part in (records[:3], records[1:], records[:2], records[2:]):
        with pytest.raises(RateError):
            normalise(encode(part), DAYS)


def test_future_observation_and_unverified_calendar(records):
    with pytest.raises(RateError):
        normalise(encode(records), [THU])
    with pytest.raises(RateError):
        sessions(THU, FRI, today=THU)
    with pytest.raises(RateError):
        sessions(FRI, THU, today=FRI)
    with pytest.raises(RateError):
        sessions(date(2022, 12, 30), THU, today=FRI)


def test_weekend_bank_holiday_and_attribution():
    fri, mon = date(2026, 7, 31), date(2026, 8, 3)
    tue = date(2026, 8, 4)
    assert sessions(fri, mon, today=FRI) == [fri]
    assert sessions(fri, tue, today=FRI) == [fri, tue]
    assert sessions(date(2024, 2, 29), date(2024, 2, 29), today=FRI) == [date(2024, 2, 29)]
    days = sessions(date(2025, 12, 31), date(2026, 1, 2), today=FRI)
    data = snapshot({d: Pair(0.6, 850) for d in days}, "frankfurter")
    assert data["attribution"] == "Source: RBA 2025, 2026"
    assert [row["date"] for row in data["rows"]] == ["2025-12-31", "2026-01-02"]


def test_reference_calendar_through_december_18():
    days = sessions(date(2023, 1, 1), FRI, today=FRI)
    assert days[0] == date(2023, 1, 3) and days[-1] == FRI
    assert [sum(d.year == y for d in days) for y in range(2023, 2027)] == [250, 252, 251, 244]


def test_december_and_january_closures():
    end = date(2027, 1, 4)
    assert sessions(date(2026, 12, 24), end, today=end) == [
        date(2026, 12, 24), date(2026, 12, 29), date(2026, 12, 30),
        date(2026, 12, 31), end,
    ]
