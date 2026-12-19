import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";
import { promisify } from "node:util";

import "../vendor/echarts-6.1.0/echarts.common.min.js";
import { parseAmount } from "../js/analysis/rates.js";
import { RANGES, availableRanges, chooseRange, periodFor } from "../js/analysis/ranges.js";
import { chooseLanguage, copy, formatters } from "../js/i18n/index.js";
import { chartOptions } from "../js/renderers/chart.js";
import { renderAmount, renderSimulator } from "../js/renderers/calculators.js";
import { renderEdition, renderPeriod } from "../js/renderers/dashboard.js";
import { DAY, malaysiaToday, monthsBefore, previousWeek, timestamp } from "../js/utils/dates.js";
import { isStale, loadSnapshot, validateSnapshot } from "../js/utils/snapshot.js";

// Exercise the same Python output as the offline CLI, without a pre-existing cache.
const { stdout } = await promisify(execFile)("python3", ["-c", `
import json
from datetime import date
from pathlib import Path
from scripts import bnm
from scripts.demo_rates import demo_rates
from scripts.frankfurter import normalise
from scripts.rates import snapshot
raw = Path("tests/fixtures/frankfurter-rba.json").read_bytes()
data = normalise(raw, [date(2026, 12, 17), date(2026, 12, 18)])
last = date(2026, 12, 18)
middle = bnm.normalise(Path("tests/fixtures/bnm-1200.csv").read_bytes(), date(2026, 12, 17), last, last)
print(json.dumps([snapshot(data, "fixture"), json.loads(demo_rates()), snapshot(middle, "bnm")]))
`], { cwd: new URL("../", import.meta.url) });
const [sample, demo, publicShape] = JSON.parse(stdout);

const privateShape = {
  ...sample, origin: "frankfurter", provider: "RBA", attribution: "Source: RBA 2026",
  source_url: "https://www.rba.gov.au/statistics/frequency/exchange-rates.html",
};

const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");

function textFields(t) {
  // Only text, attributes and rows used by the renderers. No browser or DOM library.
  const fields = Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(([, id]) =>
    [id, {
      dataset: {}, style: {}, parentElement: {},
      setAttribute(key, value) { this[key] = String(value); },
      replaceChildren(...rows) { this.rows = rows; },
    }]));
  fields.ranges.querySelectorAll = () => [];
  fields.amount.value = "1,000";
  fields.reference.value = "930";
  fields.quick = [1000, 10000, 50000].map((value) => ({
    value, setAttribute(key, value) { this[key] = String(value); },
  }));
  globalThis.document = {
    getElementById: (id) => fields[id],
    querySelectorAll: (selector) => selector === ".quick button" ? fields.quick : [],
    createElement: () => ({ cells: [], append(...cells) { this.cells.push(...cells.map((c) => c.textContent)); } }),
  };
  t.after(() => { delete globalThis.document; });
  return fields;
}

test("Korean and Australian English have matching interface keys and range labels", () => {
  assert.deepEqual(Object.keys(copy.ko).sort(), Object.keys(copy.en).sort());
  assert.deepEqual(Object.keys(copy.ko.explanations).sort(), Object.keys(copy.en.explanations).sort());
  for (const key of Object.keys(copy.ko)) assert.equal(typeof copy.ko[key], typeof copy.en[key], key);
  assert.doesNotMatch(html, /class="news"|id="weekly"|<details[^>]*\bopen\b/);
  assert.deepEqual([...html.matchAll(/<button type="button" value="(\d+)"/g)].map((m) => Number(m[1])),
    [1000, 10000, 50000]);
  assert.match(html, /id="reference" value="930"/);
  for (const text of Object.values(copy)) {
    assert.equal(text.ranges.length, RANGES.length);
    for (const [, key] of html.matchAll(/data-(?:copy|label)="([^"]+)"/g)) {
      assert.equal(typeof text[key], "string", key);
      assert.ok(text[key].length);
    }
  }
  assert.equal(chooseLanguage(null, "ko-KR"), "ko");
  assert.equal(chooseLanguage("en", "ko"), "en");
  assert.equal(chooseLanguage("bad", "fr"), "en");
  assert.equal(chooseLanguage("ko", "en-AU"), "ko");
  assert.equal(copy.ko.demo, "예시 데이터");
  assert.equal(copy.en.demo, "Demo data");
  assert.equal(formatters("ko").signedWon(-1), "−1.00원");
  assert.equal(formatters("en").signedWon(1), "+₩1.00");
  assert.equal(formatters("en").date("2026-12-18"), "18 Dec 2026");
  assert.equal(formatters("ko").date("2026-12-18"), "2026년 12월 18일");
});

test("the shared loader accepts both fixture sizes and never falls back to them", async () => {
  for (const source of [sample, demo]) {
    const data = await loadSnapshot("demo", async (url, options) => {
      assert.equal(url.href, new URL("../data/demo-rates.json", import.meta.url).href);
      assert.equal(options.credentials, "omit");
      assert.equal(options.mode, "same-origin");
      assert.equal(options.redirect, "error");
      return { ok: true, json: () => source };
    });
    assert.equal(data.source_url, null);
    assert.equal(data.rows.length, source.rows.length);
    await assert.rejects(loadSnapshot("public", () => ({ ok: true, json: () => source })));
  }
  assert.equal(await loadSnapshot("unavailable", assert.fail), null);
  await assert.rejects(loadSnapshot("demo", () => ({ ok: false })));
  await assert.rejects(loadSnapshot("demo", () => ({ ok: true, json: () => publicShape })));
  await assert.rejects(loadSnapshot("unknown", assert.fail), /Invalid rates/);
});

test("invalid dates, prices, order, coverage and extra fields are rejected", () => {
  for (const change of [
    { rows: [] }, { rows: [...sample.rows].reverse() }, { rows: [sample.rows[0], ...sample.rows] },
    { coverage_start: "2026-12-16" }, { as_of: "2026-12-19" }, { extra: 1 },
    { source_url: "https://example.org" }, { attribution: "other" }, { schema_version: 2 },
  ]) assert.throws(() => validateSnapshot({ ...sample, ...change }, "demo"));
  for (const change of [
    { aud_krw: null }, { aud_krw: -5 }, { aud_usd: Infinity }, { aud_usd: 0 },
    { aud_usd: "0.60" }, { aud_usd: true }, { extra: "value" }, { date: "2026-02-29" },
  ]) {
    const first = { ...sample.rows[0], ...change };
    assert.throws(() => validateSnapshot({
      ...sample, coverage_start: first.date, rows: [first, sample.rows[1]],
    }, "demo"));
  }
});

test("public data uses the BNM session and refuses private or substituted sources", async (t) => {
  const fields = textFields(t);
  const data = await loadSnapshot("public", async (url) => {
    assert.equal(url.href, new URL("../data/public/rates.json", import.meta.url).href);
    return { ok: true, json: () => publicShape };
  });
  assert.equal(data.rows[0].aud_krw, 800);
  for (const bad of [privateShape, { ...data, source_url: "https://example.org/" },
    { ...data, rows: data.rows.map((row) => ({ ...row, aud_krw: row.aud_krw / 100 })) },
    { ...data, attribution: "other" }, { ...data, origin: "fixture" }]) {
    assert.throws(() => validateSnapshot(bad, "public", "2026-12-18"));
  }
  for (const lang of ["ko", "en"]) {
    renderEdition(data, copy[lang], formatters(lang), "public");
    assert.equal(fields["as-of"].textContent, "BNM · " + copy[lang].asOf(formatters(lang).date(data.as_of)));
    assert.equal(fields.source.href, "https://data.gov.my/data-catalogue/exchangerates_daily_1200");
    assert.equal(fields.source.textContent, "Bank Negara Malaysia via data.gov.my · Daily Exchange Rates (1200)");
    assert.ok(data.attribution.startsWith(fields.source.textContent));
    assert.ok(data.attribution.includes("CC BY 4.0 " + fields.licence.href));
    assert.ok(data.attribution.includes("FX Lens calculated cross rates"));
    assert.equal(fields.licence.href, "https://creativecommons.org/licenses/by/4.0/");
    assert.equal(fields.licence.hidden, false);
    assert.equal(fields.provenance.textContent, copy[lang].publicNote);
    renderEdition(sample, copy[lang], formatters(lang));
    assert.equal(fields.licence.hidden, true);
    assert.equal(fields.source.hidden, true);
  }
});

test("the BNM preview is loopback-only and never falls back to private or demo data", async (t) => {
  const fields = textFields(t);
  globalThis.location = { hostname: "dae-y.github.io" };
  t.after(() => { delete globalThis.location; });
  await assert.rejects(loadSnapshot("preview", assert.fail), /Invalid rates/);
  globalThis.location.hostname = "127.0.0.1";
  const data = await loadSnapshot("preview", async (url, options) => {
    assert.equal(url.href, new URL("../data/bnm-preview.json", import.meta.url).href);
    assert.deepEqual(options, { mode: "same-origin", credentials: "omit", redirect: "error" });
    return { ok: true, json: () => publicShape };
  });
  for (const bad of [demo, privateShape, { ...data, attribution: "other" },
    { ...data, rows: data.rows.map((row) => ({ ...row, aud_usd: 60, aud_krw: 80_000 })) }]) {
    await assert.rejects(loadSnapshot("preview", () => ({ ok: true, json: () => bad })));
  }
  for (const lang of ["ko", "en"]) {
    const fmt = formatters(lang);
    renderEdition(data, copy[lang], fmt, "preview");
    assert.match(fields["as-of"].textContent, /^BNM /);
    assert.ok(fields["as-of"].textContent.includes(fmt.date(data.as_of)));
    assert.equal(fields["as-of"].dateTime, data.as_of);
    assert.equal(fields.licence.hidden, false);
    assert.equal(fields.source.href, data.source_url);
  }
});

test("ALL and its chart include every BNM session when history is extended", () => {
  const rows = [];
  for (let time = timestamp("2014-12-29"); time <= timestamp("2026-12-18"); time += 3 * DAY) {
    rows.push({ date: new Date(time).toISOString().slice(0, 10), aud_usd: 0.6, aud_krw: 800 + rows.length / 100 });
  }
  for (const history of [rows.slice(2), rows]) {
    const input = { ...publicShape, coverage_start: history[0].date, as_of: history.at(-1).date, rows: history };
    const snapshot = validateSnapshot(input, "public", input.as_of);
    const all = periodFor(snapshot.rows, "ALL");
    assert.ok(all.rows.length > periodFor(snapshot.rows, "5Y").rows.length);
    assert.deepEqual(all.rows, history);
    assert.equal(all.first.date, input.coverage_start);
    assert.equal(all.last.date, input.as_of);
    assert.equal(chartOptions(all.rows, formatters("ko"), 710).series[0].data.length, history.length);
  }
});

test("session dates and stale warnings are independent of visitor time and demo age", () => {
  assert.equal(malaysiaToday(new Date("2026-12-17T13:05:00Z")), "2026-12-17");
  assert.equal(malaysiaToday(new Date("2026-12-17T16:00:00Z")), "2026-12-18");
  assert.equal(isStale(sample, "2027-01-01"), false);
  assert.equal(isStale(publicShape, "2026-12-25"), false);
  assert.equal(isStale(publicShape, "2026-12-26"), true);
  assert.throws(() => validateSnapshot(publicShape, "public", "2026-12-17"));
  assert.equal(validateSnapshot(publicShape, "public", "2026-12-18"), publicShape);
});

test("clamped month ends, leap days and closed dates use the preceding observation", () => {
  assert.equal(monthsBefore("2024-03-31", 1), "2024-02-29");
  assert.equal(monthsBefore("2025-03-31", 1), "2025-02-28");
  assert.equal(monthsBefore("2024-02-29", 12), "2023-02-28");
  const rows = ["2026-04-02", "2026-04-07", "2026-04-13"].map((date) => ({ date, aud_usd: 0.6, aud_krw: 900 }));
  assert.equal(periodFor(rows, "1W").first.date, "2026-04-02");
  assert.equal(periodFor(rows, "1D").first.date, "2026-04-07");
  assert.equal(periodFor(rows, "1W").percent, 0);
});

test("unsupported ranges cannot be selected or restored", () => {
  assert.deepEqual(availableRanges([]), []);
  assert.throws(() => periodFor([], "ALL"), RangeError);
  const available = availableRanges(sample.rows);
  assert.deepEqual(available, ["1D", "ALL"]);
  assert.equal(chooseRange(available, "1M"), "ALL");
  assert.equal(chooseRange(available, "1D"), "1D");
  assert.throws(() => periodFor(sample.rows, "1M"), RangeError);
  assert.deepEqual(availableRanges(sample.rows.slice(1)), ["ALL"]);
  const result = periodFor(sample.rows, "ALL");
  assert.equal(result.change, -1);
  assert.equal(result.percent, 899 / 900 - 1);
});

test("all eight demo windows match the Python reference before formatting", async () => {
  const periods = RANGES.map((range) => periodFor(demo.rows, range));
  const { stdout } = await promisify(execFile)("python3", ["-c", `
import json, sys
from scripts.analysis import movement, percentile
from scripts.demo_rates import demo_rates
from scripts.rates import Pair
def calculate(rows):
    first, last = (Pair(row['aud_usd'], row['aud_krw']) for row in (rows[0], rows[-1]))
    return [movement(first, last), percentile([row['aud_krw'] for row in rows])]
rows = json.loads(demo_rates())['rows']
print(json.dumps([calculate(rows[-int(n):]) for n in sys.argv[1:]], allow_nan=False))
`, ...periods.map((period) => String(period.rows.length))], { cwd: new URL("../", import.meta.url) });
  const reference = JSON.parse(stdout);
  periods.forEach((period, index) => assert.deepEqual([period.analysis, period.rank], reference[index]));
});

test("each demo period has its own dates, extremes and delta, with an independent week", () => {
  assert.deepEqual(availableRanges(demo.rows), RANGES);
  assert.equal(chooseRange(RANGES, null), "1M");
  assert.equal(chooseRange(RANGES, "5Y"), "5Y");
  const starts = ["2026-12-17", "2026-12-11", "2026-11-18", "2026-09-18",
    "2026-06-18", "2025-12-18", "2021-12-17", "2020-12-18"];
  RANGES.forEach((range, i) => {
    const { first, last, change, low, high, rows } = periodFor(demo.rows, range);
    assert.equal(first.date, starts[i]);
    assert.equal(last.date, demo.as_of);
    assert.equal(change, last.aud_krw - first.aud_krw);
    assert.ok(rows.every((row) => low.aud_krw <= row.aud_krw && row.aud_krw <= high.aud_krw));
    assert.deepEqual(previousWeek(last.date), ["2026-12-07", "2026-12-13"]);
  });
  assert.deepEqual(previousWeek("2026-12-14"), ["2026-12-07", "2026-12-13"]);
  assert.deepEqual(previousWeek("2026-12-13"), ["2026-11-30", "2026-12-06"]);
});

test("amounts accept grouped dollars and cents and reject ambiguous or invalid input", () => {
  assert.equal(parseAmount("1,000.25"), 1000.25);
  assert.equal(parseAmount("10000"), 10000);
  for (const bad of ["", "-2", "+1", "0", "1e3", "1,00", "NaN", "1.222", "1000000001"]) {
    assert.equal(parseAmount(bad), null);
  }
});

test("only the movement panel shortens the range and keeps a spoken date label", (t) => {
  const fields = textFields(t);
  const period = periodFor(demo.rows, "1M");
  for (const [lang, compact, spoken] of [
    ["ko", "2026.11.18 → 2026.12.18", "2026년 11월 18일부터 2026년 12월 18일까지"],
    ["en", "18/11/2026 → 18/12/2026", "18 Nov 2026 to 18 Dec 2026"],
  ]) {
    renderPeriod(period, "1M", RANGES, copy[lang], formatters(lang));
    assert.equal(fields["period-dates"].textContent, compact);
    assert.equal(fields["period-label"].textContent, spoken);
  }
  assert.match(html, /id="period-dates" aria-hidden="true"/);
  assert.match(html, /aria-labelledby="pairs-title period"/);
});

test("each range refreshes quotes, contributions, historical amounts, period and rank", (t) => {
  const fields = textFields(t);
  for (const lang of ["ko", "en"]) {
    const fmt = formatters(lang);
    for (const source of [sample, demo]) {
      renderEdition(source, copy[lang], fmt);
      assert.equal(fields.source.hidden, true);
      assert.equal(fields["as-of"].dateTime, source.as_of);
      const available = availableRanges(source.rows);
      for (const range of available) {
        const period = periodFor(source.rows, range);
        renderPeriod(period, range, available, copy[lang], fmt);
        renderAmount(period, copy[lang], fmt);
        const { first, last, analysis, rank } = period;
        assert.equal(fields.since.textContent, copy[lang].since(fmt.date(first.date)));
        assert.equal(fields.spot.textContent, fmt.number(last.aud_krw));
        assert.equal(fields["aud-previous"].textContent, fmt.usd(first.aud_usd));
        assert.equal(fields["krw-previous"].textContent, fmt.number(first.aud_krw / first.aud_usd));
        assert.equal(fields["usd-krw"].textContent, fmt.number(last.aud_krw / last.aud_usd));
        assert.equal(fields["aud-return"].textContent, fmt.percent(analysis.aud_return));
        assert.equal(fields["krw-return"].textContent, fmt.percent(analysis.krw_return));
        assert.equal(fields["aud-effect"].textContent, fmt.signedWon(analysis.aud_contribution));
        assert.equal(fields["krw-effect"].textContent, fmt.signedWon(analysis.krw_contribution));
        assert.equal(fields.shares.hidden, !analysis.shares);
        assert.equal(fields.history.hidden, rank === null);
        if (rank !== null) {
          assert.equal(fields.rank.textContent, copy[lang].rank(fmt.decimal(rank)));
          const dates = fmt.date(first.date) + " → " + fmt.date(last.date);
          assert.equal(fields.window.textContent, copy[lang].window(dates, fmt.integer(period.rows.length)));
        }
        assert.equal(fields["start-label"].textContent, copy[lang].startRate(fmt.date(first.date), fmt.won(first.aud_krw)));
        assert.equal(fields["previous-label"].textContent, copy[lang].comparison);
        assert.equal(fields.converted.textContent, fmt.won(last.aud_krw * 1000, 0));
        assert.equal(fields.comparison.textContent, fmt.won(first.aud_krw * 1000, 0));
        assert.equal(fields.difference.textContent, fmt.signedWon(period.change * 1000, 0));
      }
    }
  }
});

test("the range buttons switch 1M → 6M → 1M without retaining the previous window", async (t) => {
  // Synthetic quotes switch from opposing effects to two negative contributions.
  const quotes = {
    "2026-06-18": [0.70, 1120], "2026-11-18": [0.65, 910], "2026-12-18": [0.60, 900],
  };
  const rows = demo.rows.filter((row) => row.date >= "2026-06-17").map(({ date }, i) => {
    const [aud_usd, aud_krw] = quotes[date] ?? [0.60, 850 + i];
    return { date, aud_usd, aud_krw };
  });
  const data = { ...publicShape, coverage_start: rows[0].date, rows };
  const fields = textFields(t);
  const buttons = [];
  const events = { addEventListener(type, fn) { this[type] = fn; } };
  for (const field of [...Object.values(fields), ...fields.quick]) Object.assign(field, events);
  document.documentElement = { dataset: { snapshot: "public" } };
  const create = document.createElement;
  document.createElement = () => ({ ...create(), ...events, setAttribute: fields.plot.setAttribute });
  document.createDocumentFragment = () => ({ rows: [], append(row) { this.rows.push(row.cells); } });
  fields.ranges.append = (button) => buttons.push(button);
  fields.ranges.querySelectorAll = () => buttons;
  fields.toggle.querySelector = () => ({});
  fields["chart-icon"].toggleAttribute = fields["table-icon"].toggleAttribute = () => {};
  fields.chart.clientWidth = 710;
  const settings = new Map([["fx-lens.language", "ko"]]);
  for (const [name, value] of Object.entries({
    localStorage: { getItem: (key) => settings.get(key), setItem: (k, v) => settings.set(k, v) },
    ResizeObserver: class { observe() {} },
  })) {
    const original = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { configurable: true, value });
    t.after(() => original ? Object.defineProperty(globalThis, name, original) : delete globalThis[name]);
  }
  const fetch = t.mock.method(globalThis, "fetch", async () => ({ ok: true, json: () => data }));
  let points;
  t.mock.method(globalThis.echarts, "init", () => ({
    resize() {}, setOption(option) { points = option.series[0].data; },
  }));
  await import("../js/main.js");
  await new Promise((resolve) => setImmediate(resolve));

  const fmt = formatters("ko");
  const value = (id) => fields[id].textContent;
  const click = (range) => buttons.find((button) => button.value === range).click();
  for (const [index, range] of ["1M", "6M", "1M"].entries()) {
    if (index) click(range);
    const six = range === "6M";
    const window = rows.filter((row) => row.date >= (six ? "2026-06-18" : "2026-11-18"));
    const first = window[0];
    const rates = window.map((row) => row.aud_krw);
    const rank = 100 * rates.reduce((n, r) => n + (r < 900 ? 1 : r === 900 ? 0.5 : 0), 0) / rates.length;
    assert.deepEqual(buttons.filter((b) => b["aria-pressed"] === "true").map((b) => b.value), [range]);
    assert.equal(settings.get("fx-lens.range") ?? "1M", range);
    assert.deepEqual(points, window.map((row) => [timestamp(row.date), row.aud_krw]));
    assert.equal(fields.plot["aria-valuemax"], String(window.length));
    assert.equal(value("spot"), "900.00");
    assert.equal(value("since"), copy.ko.since(fmt.date(first.date)));
    assert.equal(value("change"), six ? "하락 −220.00원 (−19.64%)" : "하락 −10.00원 (−1.10%)");
    assert.equal(value("low"), fmt.won(Math.min(...rates)));
    assert.equal(value("high"), fmt.won(Math.max(...rates)));
    assert.equal(value("aud-return"), six ? "−14.29%" : "−7.69%");
    assert.equal(value("krw-return"), six ? "+6.67%" : "−6.67%");
    assert.equal(value("aud-effect"), six ? "−155.00원" : "−72.50원");
    assert.equal(value("krw-effect"), six ? "−65.00원" : "+62.50원");
    assert.equal(fields["krw-bar"].dataset.direction, six ? "down" : "up");
    assert.equal(value("explanation"), copy.ko.explanations[six ? "bothLower" : "audWeakness"]);
    assert.equal(fields.shares.hidden, !six);
    assert.equal(value("shares"), six ? copy.ko.shares("70.5%", "29.5%") : "");
    assert.equal(value("single-factors"), copy.ko.factors(fmt.won(six ? 960 : 840), fmt.won(six ? 1050 : 975)));
    assert.equal(value("rank"), copy.ko.rank(fmt.decimal(rank)));
    assert.equal(value("window"), copy.ko.window(fmt.date(first.date) + " → " + fmt.date(data.as_of), fmt.integer(window.length)));
    assert.equal(value("comparison"), fmt.won(first.aud_krw * 1000, 0));
    assert.equal(value("difference"), six ? "−220,000원" : "−10,000원");
    assert.equal(value("implied"), "900.00원");
  }
  fields.toggle.click();
  fields["custom-mode"].checked = true;
  click("6M");
  const table = fields.daily.rows[0].rows;
  assert.equal(table.length, rows.length - 1);
  assert.equal(table.at(-1)[0], fmt.date("2026-06-18"));
  assert.equal(value("difference"), "−30,000원");
  assert.equal(fetch.mock.callCount(), 1);
});

test("opposite effects share a scale and a stronger won lowers the AUD/KRW quote", (t) => {
  const fields = textFields(t);
  const fmt = formatters("ko");
  const show = (rows) => renderPeriod(periodFor(rows, "ALL"), "ALL", ["ALL"], copy.ko, fmt);
  show(sample.rows);
  assert.equal(fields["aud-effect"].textContent, "+29.50원");
  assert.equal(fields["krw-effect"].textContent, "−30.50원");
  assert.equal(fields["krw-return"].textContent, "+3.45%");
  assert.equal(fields["aud-bar"].dataset.direction, "up");
  assert.equal(fields["krw-bar"].dataset.direction, "down");
  assert.equal(fields["krw-bar"].style.width, "50%");
  assert.ok(Math.abs(parseFloat(fields["aud-bar"].style.width) - 50 * 29.5 / 30.5) < 1e-12);
  assert.equal(fields.explanation.textContent, copy.ko.explanations.wonStrength);
  assert.equal(fields["single-factors"].textContent, copy.ko.factors("930.00원", "870.00원"));
  assert.equal(fields.shares.hidden, true);
  show([sample.rows[0], { ...sample.rows[0], date: sample.as_of }]);
  assert.equal(fields["aud-bar"].style.width, "0%");
  assert.equal(fields["krw-bar"].style.width, "0%");
  assert.equal(fields.explanation.textContent, copy.ko.explanations.flat);
  show(sample.rows.slice(-1));
  assert.equal(fields["period-dates"].textContent, fmt.date(sample.as_of));
  assert.equal(fields["period-label"].textContent, fmt.date(sample.as_of));
  assert.equal(fields.contributions.hidden, true);
  assert.equal(fields.history.hidden, true);
  assert.equal(fields["single-factors"].hidden, true);
});

test("custom comparisons stay independent of range and recover from invalid inputs", (t) => {
  const fields = textFields(t);
  const show = (period) => renderAmount(period, copy.ko, formatters("ko"));
  fields["custom-mode"].checked = true;
  const period = periodFor(sample.rows, "1D");
  show(period);
  assert.equal(fields.converted.textContent, "899,000원");
  assert.equal(fields.comparison.textContent, "930,000원");
  assert.equal(fields.difference.textContent, "−31,000원");
  assert.equal(fields["previous-label"].textContent, copy.ko.customValue);
  for (const { value } of fields.quick) {
    fields.amount.value = String(value);
    for (const range of RANGES) {
      show(periodFor(demo.rows, range));
      assert.equal(fields.comparison.textContent, formatters("ko").won(value * 930, 0));
      assert.equal(fields.quick.find((b) => b["aria-pressed"] === "true").value, value);
    }
  }
  fields.reference.value = "1e3";
  show(period);
  assert.equal(fields["invalid-reference"].hidden, false);
  assert.equal(fields.converted.textContent, "44,950,000원");
  assert.equal(fields.difference.textContent, "—");
  fields["custom-mode"].checked = false;
  show(period);
  assert.equal(fields["invalid-reference"].hidden, true);
  assert.equal(fields.difference.textContent, "−50,000원");
  fields.amount.value = "0";
  show(period);
  assert.equal(fields.invalid.hidden, false);
  assert.equal(fields.converted.textContent, "—");
  fields.amount.value = "1,000";
  fields.reference.value = "899";
  show(periodFor(sample.rows.slice(-1), "ALL"));
  assert.equal(fields["start-mode"].disabled, true);
  assert.equal(fields["custom-mode"].checked, true);
  assert.equal(fields.difference.textContent, "0원");
});

test("simulator recomputes both conditional paths, rejects blanks and resets without rounding the cross", (t) => {
  const fields = textFields(t);
  const period = periodFor(demo.rows, "1M");
  const fmt = formatters("en");
  renderSimulator(period, fmt);
  assert.equal(fields.implied.textContent, fmt.won(period.last.aud_krw));
  fields["sim-aud"].dataset.edited = "true";
  fields["sim-krw"].dataset.edited = "true";
  fields["sim-aud"].value = "0.60";
  fields["sim-krw"].value = "1,500";
  renderSimulator(period, fmt);
  assert.equal(fields.implied.textContent, "₩900.00");
  assert.deepEqual(fields.targets.rows.map((r) => r.cells), [
    ["₩900", "0.6000", "1,500.00"], ["₩950", "0.6333", "1,583.33"], ["₩1,000", "0.6667", "1,666.67"],
  ]);
  fields["sim-krw"].value = "";
  renderSimulator(period, fmt);
  assert.equal(fields["invalid-simulation"].hidden, false);
  assert.equal(fields.implied.textContent, "—");
  assert.equal(fields.targets.rows[0].cells[1], "—");
  renderSimulator(period, fmt, true);
  assert.equal(fields["invalid-simulation"].hidden, true);
  assert.equal(fields["sim-aud"].value, fmt.usd(period.last.aud_usd));
  assert.equal(fields["sim-krw"].value, fmt.number(period.analysis.end_usd_krw));
  assert.equal(fields.implied.textContent, fmt.won(period.last.aud_krw));
  // A change to one input keeps the unedited leg at full precision.
  fields["sim-aud"].dataset.edited = "true";
  fields["sim-aud"].value = "10";
  renderSimulator(period, fmt);
  assert.equal(fields.implied.textContent, "₩13,478.86");
  fields["sim-krw"].dataset.edited = "true";
  renderSimulator(period, fmt);
  assert.equal(fields.implied.textContent, "₩13,478.90");
});

test("ECharts time scale preserves weekends and localises the actual observation tooltip", () => {
  assert.equal(globalThis.echarts.version, "6.1.0");
  const { rows } = periodFor(demo.rows, "1W");
  const fmt = formatters("ko");
  const options = chartOptions(rows, fmt, 700);
  const data = options.series[0].data;
  assert.equal(options.xAxis.type, "time");
  assert.equal(data[1][0] - data[0][0], 3 * DAY);
  assert.equal(data[2][0] - data[1][0], DAY);
  assert.equal(data[1][0], timestamp(rows[1].date));
  assert.equal(options.tooltip.formatter([{ dataIndex: 1 }]),
    fmt.date(rows[1].date) + "\n" + fmt.won(rows[1].aud_krw));
});

test("chart ticks keep month boundaries clear without repeating dates in either language", () => {
  const { rows } = periodFor(demo.rows, "1M");
  for (const language of ["ko", "en"]) {
    const fmt = formatters(language);
    const { xAxis, tooltip } = chartOptions(rows, fmt, 710);
    const labels = xAxis.axisLabel.customValues.map(xAxis.axisLabel.formatter);
    assert.deepEqual(labels, language === "ko"
      ? ["11월 18일", "24일", "12월 1일", "7일", "14일", "18일"]
      : ["18 Nov", "24", "1 Dec", "7", "14", "18"]);
    assert.ok(tooltip.formatter([{ dataIndex: 0 }]).startsWith(fmt.date(rows[0].date)));
  }
});

test("the pinned chart engine accepts all ranges at narrow and wide widths without a browser", () => {
  for (const [width, lang] of [[288, "ko"], [710, "en"]]) {
    const chart = globalThis.echarts.init(null, null, { renderer: "svg", ssr: true, width, height: 210 });
    try {
      for (const rows of [sample.rows, ...RANGES.map((range) => periodFor(demo.rows, range).rows)]) {
        const options = chartOptions(rows, formatters(lang), width);
        chart.setOption(options, { notMerge: true });
        for (const point of options.series[0].data) {
          const [x, y] = chart.convertToPixel({ seriesIndex: 0 }, point);
          assert.ok(x >= 0 && x <= width && y >= 0 && y <= 210);
        }
        assert.equal(chart.getOption().series[0].data.length, rows.length);
      }
    } finally {
      chart.dispose();
    }
  }
});
