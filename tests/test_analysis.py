import json
from pathlib import Path

import pytest

from scripts.analysis import compare_amount, movement, percentile, simulate
from scripts.rates import Pair, RateError

CASES = json.loads((Path(__file__).parent / "fixtures/analysis.json").read_text("utf-8"))
FIRST = Pair(**CASES["first"])


@pytest.mark.parametrize("case", CASES["movements"], ids=lambda case: case["case"])
def test_movement(case):
    last = Pair(**case["last"])
    result = movement(FIRST, last)
    for key, expected in case["expected"].items():
        if expected is None:
            assert result[key] is None
        else:
            assert result[key] == pytest.approx(expected, abs=1e-12)

    aud = result["aud_contribution"]
    krw = result["krw_contribution"]
    assert aud + krw == pytest.approx(last.aud_krw - FIRST.aud_krw, abs=1e-12)
    assert result["net"] == last.aud_krw - FIRST.aud_krw
    # Independently average the changes along the two hypothetical paths.
    assert aud == pytest.approx(((result["aud_only"] - FIRST.aud_krw) +
                                 (last.aud_krw - result["krw_only"])) / 2, abs=1e-12)
    assert krw == pytest.approx(((result["krw_only"] - FIRST.aud_krw) +
                                 (last.aud_krw - result["aud_only"])) / 2, abs=1e-12)
    assert (1 + result["aud_return"]) / (1 + result["krw_return"]) == pytest.approx(
        1 + result["pair_return"], abs=1e-14)
    reverse = movement(last, FIRST)
    assert reverse["aud_contribution"] == -aud
    assert reverse["krw_contribution"] == -krw
    if result["shares"]:
        assert sum(result["shares"]) == pytest.approx(1, abs=1e-12)


@pytest.mark.parametrize("case", CASES["amounts"])
def test_amount_before_display_rounding(case):
    result = compare_amount(case["amount"], case["latest"], case["reference"])
    for key in ("converted", "comparison", "difference"):
        assert result[key] == pytest.approx(case[key], abs=1e-12)


def test_conditional_targets():
    case = CASES["simulation"]
    a, b = case["aud_usd"], case["usd_krw"]
    result = simulate(a, b)
    assert result["aud_krw"] == case["aud_krw"]
    for row, expected in zip(result["targets"], case["targets"], strict=True):
        assert row == pytest.approx(expected, abs=1e-12)
        assert row["aud_usd"] * b == pytest.approx(row["target"], abs=1e-12)
        assert row["usd_krw"] * a == pytest.approx(row["target"], abs=1e-12)


@pytest.mark.parametrize("case", CASES["ranks"])
def test_midrank_including_latest(case):
    assert percentile(case["rates"]) == case["rank"]


@pytest.mark.parametrize("bad", [0, -1, False, "1", None, float("nan"), float("inf")])
def test_invalid_inputs(bad):
    for function, args in (
        (movement, (FIRST, Pair(bad, 899))), (movement, (Pair(0.6, bad), FIRST)),
        (simulate, (bad, 1500)), (simulate, (0.6, bad)),
        (compare_amount, (bad, 900, 930)), (compare_amount, (1000, 900, bad)),
        (percentile, ([900, bad],)),
    ):
        with pytest.raises(RateError):
            function(*args)


def test_out_of_range_results():
    with pytest.raises(RateError):
        compare_amount(1_000_000_001, 900, 930)
    with pytest.raises(RateError):
        movement(FIRST, Pair(1e-310, 1e300))
    with pytest.raises(RateError):
        simulate(1e300, 1e300)
