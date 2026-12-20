import json
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from scripts import bnm, build, frankfurter, news_sources, public_rates

FIXTURE = Path(__file__).parent / "fixtures/frankfurter-rba.json"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def unexpected_network(*args, **kwargs):
        pytest.fail("Unexpected provider connection during offline tests")

    monkeypatch.setattr(frankfurter, "HTTPSConnection", unexpected_network)
    monkeypatch.setattr(bnm, "HTTPSConnection", unexpected_network)
    monkeypatch.setattr(news_sources.socket, "getaddrinfo", unexpected_network)


@pytest.fixture
def records():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def bnm_csv():
    return (FIXTURE.parent / "bnm-1200.csv").read_bytes()


@pytest.fixture
def approved_checkout(tmp_path, monkeypatch):
    """A two-session, synthetic stand-in for an authorised data branch."""
    decision = tmp_path / public_rates.DECISION
    decision.parent.mkdir()
    policy = json.loads((build.ROOT / public_rates.DECISION).read_text("utf-8"))
    policy.update(approved=True, approved_on="2026-12-17", reuse_basis="Synthetic test only",
                  coverage_start="2026-12-17", reviewed_through="2026-12-17",
                  session_dates_sha256=bnm.session_digest([date(2026, 12, 17)]))
    decision.write_text(json.dumps(policy), encoding="utf-8")
    monkeypatch.setenv("FX_PUBLIC_RATES_ENABLED", "true")
    clock = Mock()
    clock.now.return_value = datetime(2026, 12, 18, 17, 15, tzinfo=public_rates.PERTH)
    monkeypatch.setattr(build, "datetime", clock)
    checkout = tmp_path / "published"
    checkout.mkdir()
    return checkout / public_rates.PUBLIC
