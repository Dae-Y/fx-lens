import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { compareAmount, movement, parseAmount, parseRate, percentile, simulate } from "../js/analysis/rates.js";
import { copy, formatters } from "../js/i18n/index.js";
import { explanationKey } from "../js/renderers/dashboard.js";

const cases = JSON.parse(readFileSync(new URL("./fixtures/analysis.json", import.meta.url), "utf8"));
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-12, `${a} ≠ ${b}`);

for (const { case: key, last, expected } of cases.movements) {
  test("shared currency example — " + key, () => {
    const result = movement(cases.first, last);
    for (const [field, value] of Object.entries(expected)) {
      if (value === null) assert.equal(result[field], null);
      else if (Array.isArray(value)) value.forEach((v, i) => close(result[field][i], v));
      else close(result[field], value);
    }
    const { aud_contribution: aud, krw_contribution: krw, net } = result;
    close(aud + krw, net);
    close(net, last.aud_krw - cases.first.aud_krw);
    close((1 + result.aud_return) / (1 + result.krw_return), 1 + result.pair_return);
    close(result.aud_only, last.aud_usd * cases.first.aud_krw / cases.first.aud_usd);
    close(result.krw_only, cases.first.aud_usd * last.aud_krw / last.aud_usd);
    assert.equal(explanationKey(aud, krw, net), key);
    for (const language of Object.values(copy)) assert.ok(language.explanations[key]);
  });
}

test("all direction combinations have a matching explanation in both languages", () => {
  const combinations = [
    [0, 0, "flat"], [2, 0, "audUp"], [-2, 0, "audDown"], [0, -2, "wonUp"], [0, 2, "wonDown"],
    [2, 2, "bothLift"], [-2, -2, "bothLower"], [3, -1, "audStrength"], [1, -3, "wonStrength"],
    [-3, 1, "audWeakness"], [-1, 3, "wonWeakness"], [2, -2, "offset"], [-2, 2, "offset"],
    [-2, 1.999, "nearOffset"], [0.001, 0.001, "small"],
  ];
  for (const [aud, krw, key] of combinations) {
    assert.equal(explanationKey(aud, krw, aud + krw), key);
    for (const text of Object.values(copy)) assert.ok(text.explanations[key]);
  }
});

test("local amounts and signed display rounding are symmetric and never show negative zero", () => {
  const fmt = formatters("ko");
  for (const item of cases.amounts) {
    const result = compareAmount(item.amount, item.latest, item.reference);
    for (const key of ["converted", "comparison", "difference"]) close(result[key], item[key]);
    if (Math.abs(item.difference) === 0.5) {
      assert.equal(fmt.signedWon(result.difference, 0), item.difference > 0 ? "+1원" : "−1원");
    }
  }
  assert.equal(fmt.signedWon(-0.499, 0), "0원");
  assert.equal(fmt.signedWon(-0.5, 0), "−1원");
  assert.equal(fmt.signedWon(0.5, 0), "+1원");
  assert.equal(fmt.signedWon(-0), "0.00원");
  assert.equal(fmt.signedWon(0.0001), "+0.0001원");
  assert.equal(fmt.percent(-0.00001), "−0.001%");
});

test("conditional targets and ties use the shared reference values", () => {
  const { aud_usd: a, usd_krw: b, aud_krw: r, targets } = cases.simulation;
  const result = simulate(a, b);
  assert.equal(result.aud_krw, r);
  assert.deepEqual(result.targets, targets);
  for (const row of result.targets) {
    close(row.aud_usd * b, row.target);
    close(row.usd_krw * a, row.target);
  }
  for (const item of cases.ranks) assert.equal(percentile(item.rates), item.rank);
});

test("malformed inputs, invalid rates and non-finite calculations are rejected", () => {
  for (const bad of [0, -1, true, null, NaN, Infinity, "1"]) {
    assert.throws(() => movement(cases.first, { ...cases.first, aud_usd: bad }), RangeError);
    assert.throws(() => movement({ ...cases.first, aud_krw: bad }, cases.first), RangeError);
    assert.throws(() => simulate(bad, 1500), RangeError);
    assert.throws(() => simulate(0.6, bad), RangeError);
    assert.throws(() => compareAmount(bad, 899, 930), RangeError);
    assert.throws(() => compareAmount(1000, 899, bad), RangeError);
    assert.throws(() => percentile([900, bad]), RangeError);
  }
  for (const bad of ["", "0", "1e2", "-1", "0.123456789", "1,5", "1 000", "1000001", "Infinity", 930]) {
    assert.equal(parseRate(bad), null);
  }
  assert.equal(parseRate("1,500.12345678"), 1500.12345678);
  assert.equal(parseAmount(1000), null);
  assert.throws(() => compareAmount(1_000_000_001, 899, 930), RangeError);
  assert.throws(() => movement(cases.first, { aud_usd: 1e-310, aud_krw: 1e300 }), RangeError);
  assert.throws(() => simulate(1e300, 1e300), RangeError);
});
