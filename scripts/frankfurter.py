"""Fetch a single RBA time series via Frankfurter v2, without credentials."""

import time
from contextlib import closing
from datetime import date
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

from .rates import Pair, RateError, Rates, decode_json, parse_day, positive_rate

HOST = "api.frankfurter.dev"
MAX_BYTES = 2 * 1024 * 1024
RETRYABLE = {408, 429, 500, 502, 503, 504}


def fetch(start: date, end: date) -> bytes:
    params = {
        "base": "AUD",
        "quotes": "USD,KRW",
        "providers": "RBA",
        "from": start.isoformat(),
        "to": end.isoformat(),
        "expand": "providers",
    }
    path = "/v2/rates?" + urlencode(params, safe=",")
    for delay in (0, 1, 2):
        if delay:
            time.sleep(delay)
        try:
            # No redirect following, implicit netrc credentials or proxy discovery.
            with closing(HTTPSConnection(HOST, timeout=10)) as connection:
                connection.request("GET", path, headers={"Accept": "application/json"})
                with connection.getresponse() as response:
                    if response.status == 200:
                        body = response.read(MAX_BYTES + 1)
                        if len(body) > MAX_BYTES:
                            raise RateError("Provider response too large.")
                        return body
                    if response.status not in RETRYABLE:
                        raise RateError("Provider rejected the request.")
        except (OSError, HTTPException):
            continue
    raise RateError("Provider unavailable after three attempts.")


def normalise(raw: bytes, expected: list[date]) -> Rates:
    records = decode_json(raw)
    if not isinstance(records, list) or not records:
        raise RateError("Expected a non-empty provider array.")

    grouped = {}
    for item in records:
        if not isinstance(item, dict) or set(item) != {"date", "base", "quote", "rate", "providers"}:
            raise RateError("Unexpected provider record.")
        day = parse_day(item["date"])
        quote = item["quote"]
        if item["base"] != "AUD" or quote not in ("USD", "KRW"):
            raise RateError("Unexpected currency pair.")
        rate = positive_rate(item["rate"])
        # The expanded observations must also belong to this publication date.
        sources = item["providers"]
        if sources != [{"key": "RBA", "date": item["date"], "rate": rate}]:
            raise RateError("Expected one matching RBA observation.")
        positive_rate(sources[0]["rate"])
        legs = grouped.setdefault(day, {})
        if quote in legs and legs[quote] != rate:
            raise RateError(f"Conflicting {quote} observations on {day}.")
        legs[quote] = rate

    if sorted(grouped) != expected:
        raise RateError("Unexpected or missing RBA session in requested range.")
    rates = {}
    for day in expected:
        if set(grouped[day]) != {"USD", "KRW"}:
            raise RateError(f"Incomplete RBA observation on {day}.")
        rates[day] = Pair(grouped[day]["USD"], grouped[day]["KRW"])
    return rates
