import json
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from scripts import build, frankfurter, public_rates, refresh_rates

FIXTURE = Path(__file__).parent / "fixtures/frankfurter-rba.json"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def unexpected_network(*args, **kwargs):
        pytest.fail("Unexpected provider connection during offline tests")

    monkeypatch.setattr(frankfurter, "HTTPSConnection", unexpected_network)


@pytest.fixture
def records():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def approved_checkout(tmp_path, monkeypatch):
    """A two-session, synthetic stand-in for an authorised data branch."""
    decision = tmp_path / public_rates.DECISION
    decision.parent.mkdir()
    policy = json.loads((build.ROOT / public_rates.DECISION).read_text("utf-8"))
    policy.update(approved=True, approved_on="2026-12-16", reuse_basis="Synthetic test only")
    decision.write_text(json.dumps(policy), encoding="utf-8")
    monkeypatch.setenv("FX_PUBLIC_RATES_ENABLED", "true")
    monkeypatch.setattr(refresh_rates, "HISTORY_START", date(2026, 12, 17))
    clock = Mock()
    clock.now.return_value = datetime(2026, 12, 18, 17, 15, tzinfo=public_rates.PERTH)
    monkeypatch.setattr(build, "datetime", clock)
    checkout = tmp_path / "published"
    checkout.mkdir()
    return checkout / public_rates.PUBLIC
