import json
from pathlib import Path

import pytest

from scripts import frankfurter

FIXTURE = Path(__file__).parent / "fixtures/frankfurter-rba.json"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def unexpected_network(*args, **kwargs):
        pytest.fail("Unexpected provider connection during offline tests")

    monkeypatch.setattr(frankfurter, "HTTPSConnection", unexpected_network)


@pytest.fixture
def records():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))
