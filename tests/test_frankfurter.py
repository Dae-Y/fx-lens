from contextlib import nullcontext
from datetime import date
from unittest.mock import Mock, call
from urllib.parse import parse_qs, urlsplit

import pytest

from scripts import frankfurter
from scripts.rates import RateError

START = date(2026, 12, 17)
END = date(2026, 12, 18)


def response(status, body=b""):
    return nullcontext(Mock(status=status, read=Mock(return_value=body)))


@pytest.fixture
def transport(monkeypatch):
    connection = Mock()
    sleep = Mock()
    monkeypatch.setattr(frankfurter, "HTTPSConnection", connection)
    monkeypatch.setattr(frankfurter.time, "sleep", sleep)
    return connection, sleep


def test_filtered_get_retries_then_recovers(transport):
    connection, sleep = transport
    client = connection.return_value
    client.getresponse.side_effect = [TimeoutError(), response(429), response(200, b"data")]
    assert frankfurter.fetch(START, END) == b"data"
    assert connection.call_args_list == [call("api.frankfurter.dev", timeout=10)] * 3
    assert sleep.call_args_list == [call(1), call(2)]
    assert client.close.call_count == 3
    method, target = client.request.call_args.args
    assert method == "GET"
    assert urlsplit(target).path == "/v2/rates"
    assert parse_qs(urlsplit(target).query) == {
        "base": ["AUD"], "quotes": ["USD,KRW"], "providers": ["RBA"],
        "from": ["2026-12-17"], "to": ["2026-12-18"], "expand": ["providers"],
    }


def test_bounded_outage_sanitises_errors(transport):
    connection, _ = transport
    connection.return_value.getresponse.side_effect = [
        response(503), TimeoutError("internal details"), ConnectionError("internal details")
    ]
    with pytest.raises(RateError, match="unavailable") as error:
        frankfurter.fetch(START, END)
    assert "internal details" not in str(error.value)
    assert connection.call_count == 3


@pytest.mark.parametrize("status", [302, 400, 403, 404, 422])
def test_no_redirect_or_retry_on_permanent_failure(transport, status):
    connection, sleep = transport
    connection.return_value.getresponse.return_value = response(status)
    with pytest.raises(RateError):
        frankfurter.fetch(START, END)
    assert connection.call_count == 1
    sleep.assert_not_called()


def test_response_limit(transport):
    connection, _ = transport
    connection.return_value.getresponse.return_value = response(200, b"x" * (frankfurter.MAX_BYTES + 1))
    with pytest.raises(RateError, match="too large"):
        frankfurter.fetch(START, END)
