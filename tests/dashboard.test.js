import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";
import { promisify } from "node:util";

import "../vendor/echarts-6.1.0/echarts.common.min.js";
import { parseAmount } from "../js/analysis/rates.js";
import { RANGES, availableRanges, chooseRange, periodFor } from "../js/analysis/ranges.js";
import { loadBrief, validateBrief, perthDay } from "../js/utils/brief.js";
import { loadSummary, validateSummary } from "../js/utils/summary.js";
import { renderWeekly } from "../js/renderers/weekly.js";
import { chooseLanguage, copy, formatters } from "../js/i18n/index.js";
import { chartOptions } from "../js/renderers/chart.js";
import { renderAmount, renderSimulator } from "../js/renderers/calculators.js";
import { renderEdition, renderPeriod } from "../js/renderers/dashboard.js";
import { DAY, malaysiaToday, monthsBefore, previousWeek, timestamp } from "../js/utils/dates.js";
import { BNM_LICENCE, isStale, loadSnapshot, validateSnapshot } from "../js/utils/snapshot.js";

// Exercise the same Python output as the offline CLI, without a pre-existing cache.
const { stdout } = await promisify(execFile)("python3", ["-c", `
import json
from datetime import date
from pathlib import Path
from scripts import bnm, weekly
from scripts.demo_rates import demo_rates
from scripts.frankfurter import normalise
from scripts.rates import snapshot
raw = Path("tests/fixtures/frankfurter-rba.json").read_bytes()
data = normalise(raw, [date(2026, 12, 17), date(2026, 12, 18)])
last = date(2026, 12, 18)
middle = bnm.normalise(Path("tests/fixtures/bnm-1200.csv").read_bytes(), date(2026, 12, 17), last, last)
print(json.dumps([snapshot(data, "fixture"), json.loads(demo_rates()), snapshot(middle, "bnm"), weekly.demo()[0]]))
`], { cwd: new URL("../", import.meta.url) });
const [sample, demo, publicShape, demoBrief] = JSON.parse(stdout);

// Use the same Python serializer, with invented issues and quotes only.
async function displayFixture() {
  const { stdout } = await promisify(execFile)("python3", ["-c", `
import json
from scripts import brief, evidence, preview_summary, public_summary, weekly, weekly_summary
edition, rates = evidence.sample()
edition["origin"] = "sources"
edition["sources"][1].update(published_at="2026-12-16T10:00:00+08:00", later=False)
edition["sources"][1:] = reversed(edition["sources"][1:])
meta, sources = evidence.context(edition, rates, weekly.DEMO_TIME)
def read(s):
    return evidence.example(s).replace(b"raise the cash rate target by 15&nbsp;basis points to",
                                       b"leave the cash rate target unchanged at")
records = [evidence.inspect(s, read) for s in sources]
bundle = evidence.bundle(meta, records, weekly.DEMO_TIME.date())
result = weekly_summary.summarise(edition, rates, brief.encode(bundle), weekly.DEMO_TIME)
raw, pin = preview_summary.display(result, rates)
evidence.fetch = read
data, inputs = public_summary.unpack(public_summary.collect(edition), rates, weekly.DEMO_TIME)
published = public_summary.render(data, rates, inputs, weekly.DEMO_TIME)
print(json.dumps([edition, raw.decode(), pin, published.decode(), public_summary.pin(published, data, rates)]))
`], { cwd: new URL("../", import.meta.url) });
  return JSON.parse(stdout);
}

const [weekData, displayRaw, displayPin, publicRaw, publicPin] = await displayFixture();
const displayData = JSON.parse(displayRaw);
const checkedWeek = (rows = demo.rows) =>
  validateBrief(weekData, "preview", rows, new Date("2026-12-21T04:00Z"));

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
      append(...values) { this.rows.push(...values); },
    }]));
  Object.defineProperty(fields.releases, "children", { get() { return this.rows; } });
  fields["week-credit"].querySelector = (tag) => fields["week-credit"].rows.find((node) => node.tag === tag);
  fields.ranges.querySelectorAll = () => [];
  fields.amount.value = "1,000";
  fields.reference.value = "930";
  fields.quick = [1000, 10000, 50000].map((value) => ({
    value, setAttribute(key, value) { this[key] = String(value); },
  }));
  globalThis.document = {
    getElementById: (id) => fields[id],
    querySelectorAll: (selector) => selector === ".quick button" ? fields.quick : [],
    createElement: (tag) => ({
      tag, cells: [], children: [],
      setAttribute(key, value) { this[key] = String(value); },
      append(...cells) {
        this.children.push(...cells);
        this.cells.push(...cells.map((c) => c.textContent));
      },
    }),
  };
  t.after(() => { delete globalThis.document; });
  return fields;
}

test("Korean and Australian English have matching interface keys and range labels", () => {
  assert.deepEqual(Object.keys(copy.ko).sort(), Object.keys(copy.en).sort());
  assert.deepEqual(Object.keys(copy.ko.explanations).sort(), Object.keys(copy.en.explanations).sort());
  assert.deepEqual(Object.keys(copy.ko.releases).sort(), Object.keys(copy.en.releases).sort());
  for (const key of Object.keys(copy.ko)) assert.equal(typeof copy.ko[key], typeof copy.en[key], key);
  assert.match(html, /class="conversion"[\s\S]+id="weekly"[\s\S]+id="simulator"/);
  assert.doesNotMatch(html, /<details[^>]*\bopen\b/);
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

for (const weekly of ["absent", "invalid", "available"]) {
  test("1M → 6M → 1M with weekly releases " + weekly, (t) => exerciseRanges(t, weekly));
}

function dashboardFields(t, dataset) {
  const fields = textFields(t);
  const buttons = [];
  const events = { addEventListener(type, fn) { this[type] = fn; } };
  for (const field of [...Object.values(fields), ...fields.quick]) Object.assign(field, events);
  document.documentElement = { dataset };
  const languages = ["ko", "en"].map((language) => ({
    ...events, dataset: { language }, setAttribute: fields.plot.setAttribute,
  }));
  const query = document.querySelectorAll;
  document.querySelectorAll = (selector) => selector === "[data-language]" ? languages : query(selector);
  const create = document.createElement;
  document.createElement = (tag) => ({ ...create(tag), ...events, setAttribute: fields.plot.setAttribute });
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
  return { fields, buttons, settings, languages };
}

async function exerciseRanges(t, weekly) {
  // Synthetic quotes switch from opposing effects to two negative contributions.
  const quotes = {
    "2026-06-18": [0.70, 1120], "2026-11-18": [0.65, 910], "2026-12-18": [0.60, 900],
  };
  const rows = demo.rows.filter((row) => row.date >= "2026-06-17").map(({ date }, i) => {
    const [aud_usd, aud_krw] = quotes[date] ?? [0.60, 850 + i];
    return { date, aud_usd, aud_krw };
  });
  const data = { ...publicShape, coverage_start: rows[0].date, rows };
  const { fields, buttons, settings } = dashboardFields(t, {
    snapshot: weekly === "available" ? "demo" : "public",
    weekly: weekly === "absent" ? undefined : "available",
  });
  const fetch = t.mock.method(globalThis, "fetch", async (url) => ({
    ok: true, json: () => {
      if (url.pathname.endsWith("brief.json")) return weekly === "available" ? demoBrief : { invalid: true };
      return weekly === "available" ? { ...demo, rows, coverage_start: rows[0].date } : data;
    },
  }));
  let points;
  t.mock.method(globalThis.echarts, "init", () => ({
    resize() {}, setOption(option) { points = option.series[0].data; },
  }));
  await import("../js/main.js?weekly=" + weekly);
  await new Promise((resolve) => setImmediate(resolve));

  const fmt = formatters("ko");
  const value = (id) => fields[id].textContent;
  const click = (range) => buttons.find((button) => button.value === range).click();
  const originalRows = fields.releases.rows;
  for (const [index, range] of ["1M", "6M", "1M"].entries()) {
    if (index) click(range);
    if (weekly === "available") {
      assert.equal(value("week-dates"), "2026년 12월 14일–20일");
      assert.equal(fields.releases.rows, originalRows);
      assert.equal(value("week-state"), "예시 자료 · 원문 링크 없음");
      assert.equal(value("week-note"), "* 12월 18일 환율 기준 시점 이후 발표");
      assert.equal(fields.releases.rows.length, 3);
      const initial = rows.find((r) => r.date === "2026-12-11").aud_krw;
      assert.equal(value("week-move"), "주간 변동 · 12월 11일 → 18일 · A$1당 " + fmt.signedWon(900 - initial));
    } else {
      assert.equal(value("week-state"), weekly === "absent" ? copy.ko.noWeek : copy.ko.weekFailed);
    }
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
  assert.equal(fetch.mock.callCount(), weekly === "absent" ? 1 : 2);
}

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


test("weekly links keep the source language, dates and credits in both interfaces", (t) => {
  const fields = textFields(t);
  const data = { ...demoBrief, origin: "sources", status: "partial", incomplete: ["rba"] };
  const edition = validateBrief(data, "public", demo.rows, new Date("2026-12-21T00:00:00Z"));
  for (const lang of ["ko", "en"]) {
    const fmt = formatters(lang);
    const text = copy[lang];
    renderWeekly(edition, "noWeek", text, fmt, "2026-12-29");
    assert.equal(fields["week-dates"].textContent, lang === "ko" ? "2026년 12월 14일–20일" : "14–20 Dec 2026");
    const labels = lang === "ko" ? ["수출입물가", "통화정책 성명", "고용동향"] :
      ["Export and import prices", "Monetary policy statement", "Labour force"];
    assert.equal(fields["week-note"].hidden, false);
    assert.equal(fields["week-note"].textContent, lang === "ko"
      ? "* 12월 18일 환율 기준 시점 이후 발표" : "* Published after the 18 Dec rate was recorded.");
    const notes = fields["week-state"].textContent;
    for (const part of [text.olderWeek, text.partialWeek, fmt.date("2026-12-21")]) assert.ok(notes.includes(part));
    for (const [index, row] of fields.releases.rows.entries()) {
      const source = data.sources[index];
      const [date, publisher, details] = row.children;
      const [link, later] = details.children;
      assert.equal(date.dateTime, source.published_at);
      assert.equal(publisher.textContent, index ? source.publisher : text.bok);
      assert.equal(link.tag, "a");
      assert.equal(link.lang, fmt.locale);
      assert.equal(link.hreflang, source.language);
      assert.equal(link.title, index ? source.title : undefined);
      assert.equal(link.textContent, labels[index]);
      assert.equal(link.href, source.url);
      assert.equal(link.rel, "noreferrer");
      assert.equal(link["aria-describedby"], publisher.id + " " + date.id + (source.later ? " week-note" : ""));
      assert.equal(later?.tag, source.later ? "sup" : undefined);
      assert.equal(later?.["aria-hidden"], source.later ? "true" : undefined);
      assert.equal(later?.textContent, source.later ? "*" : undefined);
    }
    assert.match(fields["week-credit"].rows[0], /Source: RBA 2026.*Australian Bureau of Statistics/);
    assert.equal(fields["week-credit"].rows[1].href, BNM_LICENCE);
    const empty = validateBrief({ ...data, status: "empty", sources: [], incomplete: [] },
      "public", demo.rows, new Date("2026-12-21T00:00:00Z"));
    renderWeekly(empty, "noWeek", text, fmt, "2026-12-21");
    assert.ok(fields["week-state"].textContent.includes(text.noReleases));
    assert.equal(fields.releases.rows.length, 0);
    assert.equal(fields["week-note"].hidden, true);
    assert.equal(fields["week-note"].textContent, "");
    const alone = validateBrief({ ...demoBrief, rates_as_of: "2026-12-11", rate_start: "2026-12-11", rate_end: "2026-12-11",
      sources: demoBrief.sources.map((item) => ({ ...item, later: true })) },
      "demo", demo.rows.filter((r) => r.date <= "2026-12-11"));
    renderWeekly(alone, "noWeek", text, fmt);
    assert.equal(fields["week-move"].textContent, text.noWeekMove);
    assert.ok(fields.releases.rows.every((r) => !r.children[2].children[0].href));
    const noBaseline = validateBrief({ ...demoBrief, rate_start: null, rate_end: null,
      rates_as_of: "2026-12-21", verified_at: "2026-12-21T17:00:00+08:00",
      sources: [{ ...demoBrief.sources[0], later: false }] }, "demo", [{ date: "2026-12-21" }]);
    renderWeekly(noBaseline, "noWeek", text, fmt);
    assert.equal(fields.releases.rows[0].children[2].children.length, 1);
    assert.equal(fields["week-note"].hidden, true);
  }
});

test("weekly loading stays under the project path and skips absent files", async () => {
  assert.equal(perthDay(new Date("2026-12-20T16:00:00Z")), "2026-12-21");
  assert.equal(await loadBrief("public", false, demo.rows, () => assert.fail("unexpected request")), null);
  await assert.rejects(loadBrief("public", true, demo.rows, async (url, options) => {
    assert.equal(url.href, new URL("../data/public/brief.json", import.meta.url).href);
    assert.deepEqual(options, { mode: "same-origin", credentials: "omit", redirect: "error" });
    return { ok: false };
  }));
  const edition = await loadBrief("demo", true, demo.rows, async (url) => {
    assert.equal(url.href, new URL("../data/demo-brief.json", import.meta.url).href);
    return { ok: true, json: () => demoBrief };
  });
  assert.deepEqual(edition.data, demoBrief);
});

test("unsafe weekly data is rejected before creating any anchors", () => {
  const check = (data) => validateBrief(data, "demo", demo.rows);
  for (const edit of [
    { extra: true }, { status: "empty" }, { week_start: "2026-12-15" }, { rate_end: "2026-12-21" },
    { verified_at: "2026-12-20T19:00:00Z" }, { incomplete: ["rba"] }, { origin: "sources" },
    { sources: [...demoBrief.sources, demoBrief.sources[0]] },
  ]) assert.throws(() => check({ ...demoBrief, ...edit }));
  for (const edit of [
    { url: "javascript:alert(1)" }, { url: "https://www.bok.or.kr.invalid/" },
    { url: demoBrief.sources[0].url.replace("www.", "owner@www.") },
    { url: demoBrief.sources[0].url + "&next=evil" }, { title: "Unapproved title" }, { language: "en" },
    { later: false }, { id: 1 }, { published_at: "2026-12-21T11:00:00+08:00" }, { body: "unsafe" },
  ]) assert.throws(() => check({ ...demoBrief, sources: [{ ...demoBrief.sources[0], ...edit }] }));
  for (const title of ["<img src=x>", "unsafe\u202e", "https://bad.invalid", ""]) {
    assert.throws(() => check({ ...demoBrief, sources: [{ ...demoBrief.sources[1], title }] }));
  }
});

test("weekly intervals retain both months and years where needed", () => {
  const ko = formatters("ko");
  const en = formatters("en");
  assert.equal(ko.interval("2026-11-30", "2026-12-06"), "2026년 11월 30일–12월 6일");
  assert.equal(en.interval("2026-11-30", "2026-12-06"), "30 Nov–6 Dec 2026");
  assert.equal(ko.interval("2026-12-28", "2027-01-03"), "2026년 12월 28일–2027년 1월 3일");
  assert.equal(en.interval("2026-12-28", "2027-01-03"), "28 Dec 2026–3 Jan 2027");
  assert.equal(ko.interval("2026-12-25", "2027-01-01", true), "2026년 12월 25일 → 2027년 1월 1일");
  assert.equal(en.interval("2026-11-27", "2026-12-04", true), "27 Nov → 4 Dec");
});

test("synthetic releases are plain text with one shared note and no verification date", (t) => {
  const fields = textFields(t);
  const edition = validateBrief(demoBrief, "demo", demo.rows);
  for (const lang of ["ko", "en"]) {
    renderWeekly(edition, "noWeek", copy[lang], formatters(lang), "2027-01-25");
    assert.equal(fields["week-state"].textContent, lang === "ko"
      ? "예시 자료 · 원문 링크 없음" : "Sample releases · Links disabled");
    assert.equal(fields["week-move"].textContent, lang === "ko"
      ? "주간 변동 · 12월 11일 → 18일 · A$1당 −0.57원" : "Weekly change · 11 → 18 Dec · −₩0.57 per A$1");
    assert.deepEqual(fields["week-credit"].rows, []);
    for (const [i, row] of fields.releases.rows.entries()) {
      const [label, marker] = row.children[2].children;
      assert.equal(label.tag, "span");
      assert.ok(!label.href);
      assert.equal(row["aria-describedby"], i < 2 ? "week-note" : undefined);
      assert.equal(marker?.tag, i < 2 ? "sup" : undefined);
    }
  }
  assert.equal(html.match(/id="week-note"/g).length, 1);
});

test("a missing Friday moves the shared note to the last actual noon", (t) => {
  const fields = textFields(t);
  const data = { ...demoBrief, rate_end: "2026-12-17", rates_as_of: "2026-12-17" };
  const edition = validateBrief(data, "demo", demo.rows.slice(0, -1));
  renderWeekly(edition, "noWeek", copy.en, formatters("en"));
  assert.equal(fields["week-note"].textContent, "* Published after the 17 Dec rate was recorded.");
  for (const [time, later] of [["11:59:59", false], ["12:00:00", false], ["12:00:01", true]]) {
    const item = { ...data.sources[1], published_at: "2026-12-17T" + time + "+08:00", later };
    const check = (row) => validateBrief({ ...data, sources: [row] }, "demo", demo.rows);
    renderWeekly(check(item), "noWeek", copy.en, formatters("en"));
    assert.equal(fields["week-note"].hidden, !later);
    assert.throws(() => check({ ...item, later: !later }));
  }
});

test("source topics use independent labels and preserve unknown English headlines", (t) => {
  const fields = textFields(t);
  const [bok, rba] = demoBrief.sources;
  const sources = [
    { ...rba, title: "Example board monetary policy decision" },
    { ...bok, title: "국민소득" },
    { ...bok, title: "국제수지", id: "0".repeat(24), url: bok.url.replace("99000002", "99000003") },
  ];
  const check = (entries) => validateBrief({ ...demoBrief, origin: "sources", sources: entries },
    "public", demo.rows, new Date("2026-12-21T00:00:00Z"));
  for (const lang of ["ko", "en"]) {
    renderWeekly(check(sources), "noWeek", copy[lang], formatters(lang));
    assert.deepEqual(fields.releases.rows.map((r) => r.children[2].children[0].textContent),
      lang === "ko" ? ["통화정책 결정", "국민소득", "국제수지"] :
        ["Monetary policy decision", "National income", "Balance of payments"]);
  }
  const title = "Sample exchange rates " + "and other indicators ".repeat(7).trim();
  renderWeekly(check([{ ...rba, title }]), "noWeek", copy.ko, formatters("ko"));
  const link = fields.releases.rows[0].children[2].children[0];
  assert.equal(link.textContent, title);
  assert.equal(link.lang, "en");
  assert.equal(link.href, rba.url);
  assert.throws(() => check([{ ...bok, title: "기준금리" }]));
  assert.throws(() => check([bok, { ...sources[2], url: bok.url.replace("B0000501", "P0000559")
    .replace("201264", "200690"), title: "기준금리" }]));
});

test("only local previews can check an older week later, and never a future week", async (t) => {
  const date = new Date("2027-01-02T10:00:00Z");
  const data = { ...demoBrief, origin: "sources", verified_at: "2026-12-29T10:00:00+08:00" };
  assert.equal(validateBrief(data, "preview", demo.rows, date).data, data);
  assert.throws(() => validateBrief(data, "public", demo.rows, date));
  assert.throws(() => validateBrief({ ...data, verified_at: "2026-12-19T10:00:00+08:00" }, "preview", demo.rows, date));
  assert.throws(() => validateBrief(data, "preview", demo.rows, new Date("2026-12-28T12:00:00Z")));
  globalThis.location = { hostname: "example.invalid" };
  t.after(() => { delete globalThis.location; });
  const read = t.mock.fn(async () => ({ ok: false }));
  await assert.rejects(loadBrief("preview", true, demo.rows, read));
  assert.equal(read.mock.callCount(), 0);
  globalThis.location.hostname = "127.0.0.1";
  await assert.rejects(loadBrief("preview", true, demo.rows, read));
  assert.equal(read.mock.calls[0].arguments[0].href, new URL("../data/public/brief.json", import.meta.url).href);
});

test("display data is bound to exact comparison quotes, links, timing and bilingual text", async () => {
  const newer = [...demo.rows, { date: "2026-12-21", aud_krw: 910, aud_usd: 0.70 }];
  assert.deepEqual(await validateSummary(displayRaw, checkedWeek(newer), displayPin), displayData);
  const [decision, later, bok] = weekData.sources;
  const [item] = displayData.items;
  assert.equal(item.source_id, decision.id);
  for (const edit of [
    { week_start: "2026-12-07" }, { extra: "" }, { schema_version: 2 }, { direction: { ko: "한글", en: "English" } },
    { items: [item, item] }, { items: [{ ...item, source_id: bok.id }] },
    { items: [{ ...item, source_id: later.id }] }, { items: [{ ...item, extra: 1 }] },
    { items: [{ ...item, text: { ko: item.text.en, en: item.text.ko } }] },
    { items: [{ ...item, text: { ...item.text, en: "<script>unsafe</script>" } }] },
    { items: [{ ...item, text: { ...item.text, en: "Visit https://invalid.example" } }] },
    { items: [{ ...item, text: { ...item.text, en: item.text.en.replace("2.70", "2.75") } }] },
  ]) {
    await assert.rejects(validateSummary(JSON.stringify({ ...displayData, ...edit }) + "\n", checkedWeek(), displayPin));
  }
  for (const raw of ["", "{}", "x".repeat(8193), displayRaw.replace("{", '{"schema_version":1,')]) {
    await assert.rejects(validateSummary(raw, checkedWeek(), displayPin));
  }
  for (const edit of [
    (e) => { e.before.aud_usd += 0.0000001; }, (e) => { e.after.aud_krw += 0.0000001; },
    (e) => { e.data.sources[0].later = true; }, (e) => { e.data.sources[1].url += "1"; },
    (e) => { e.data.status = "partial"; }, (e) => { e.data.origin = "fixture"; },
    (e) => { e.data.sources.reverse(); },
  ]) {
    const edition = structuredClone(checkedWeek());
    edit(edition);
    await assert.rejects(validateSummary(displayRaw, edition, displayPin));
  }
});

test("optional data is never requested off loopback, across origins or without the preview marker", async (t) => {
  globalThis.location = { hostname: "example.org", origin: "null" };
  t.after(() => { delete globalThis.location; });
  await assert.rejects(loadSummary(checkedWeek(), displayPin, assert.fail));
  globalThis.location = { hostname: "localhost", origin: "http://localhost:8005" };
  await assert.rejects(loadSummary(checkedWeek(), displayPin, assert.fail));
  const get = async () => ({ ok: true, json: () => weekData });
  const edition = await loadBrief("preview", true, demo.rows, get);
  assert.equal(edition.supplement, undefined);
  assert.equal((await loadBrief("public", true, demo.rows, get)).supplement, undefined);
  assert.equal(await loadBrief("preview", false, demo.rows, assert.fail), null);
});

for (const [mode, raw, pin, file] of [
  ["preview", displayRaw, displayPin, "weekly-summary.json"],
  ["public", publicRaw, publicPin, "public/summary.json"],
]) for (const outcome of ["valid", "malformed", "older", "missing", "mismatched"]) {
  test(mode + " weekly text, KO → EN → KO, 1M → 6M → 1M: " + outcome, async (t) => {
    const { fields, languages, buttons } = dashboardFields(t, {
      snapshot: mode, weekly: "available", summary: pin,
    });
    // Imported files use the Node file origin. The transport below never opens a socket.
    globalThis.location = { hostname: "127.0.0.1", origin: new URL(import.meta.url).origin };
    t.after(() => { delete globalThis.location; });
    const responses = [];
    const snapshot = { ...publicShape, rows: demo.rows, coverage_start: demo.coverage_start };
    const get = t.mock.method(globalThis, "fetch", async (url, options) => {
      if (url.pathname.endsWith("/data/" + file)) {
        assert.equal(url.href, new URL("../data/" + file, import.meta.url).href);
        assert.equal(options.mode, "same-origin");
        assert.equal(options.redirect, "error");
        assert.equal(options.credentials, "omit");
        return new Promise((resolve) => responses.push((raw) => resolve({
          ok: Boolean(raw), url: url.href, headers: new Headers(), text: () => raw,
        })));
      }
      return { ok: true, json: () => url.pathname.endsWith("/brief.json") ? weekData : snapshot };
    });
    t.mock.method(globalThis.echarts, "init", () => ({ resize() {}, setOption() {} }));
    await import("../js/main.js?details=" + mode + outcome);
    async function until(done) {
      for (let i = 0; !done() && i < 100; i++) await new Promise((r) => setTimeout(r, 2));
      assert.ok(done());
    }
    await until(() => responses.length === 1);
    const direction = fields["week-direction"];
    const row = (i) => fields.releases.children[i].children[2].children;
    const range = (value) => buttons.find((button) => button.value === value);
    assert.ok(direction.hidden);
    assert.equal(row(0).length, 1);
    assert.equal(row(1)[0].href, weekData.sources[1].url);
    assert.equal(row(1)[1].textContent, "*");
    if (outcome === "older") {
      const pending = fields.retry.click();
      await until(() => responses.length === 2);
      responses[1]("");
      await pending;
    }
    fields.reference.value = "941";
    fields.reference.input();
    fields.amount.value = "15,000";
    fields.amount.input();
    range("6M").click();
    languages[1].click();
    const link = row(0)[0];
    assert.equal(link.textContent, copy.en.releases.decision);
    const payload = { malformed: "{", missing: "", mismatched: raw.replace("2.70%", "7.00%") };
    responses[0](payload[outcome] ?? raw);
    if (outcome === "valid") {
      await until(() => !direction.hidden);
      assert.equal(row(0)[0], link);
      assert.equal(row(0)[1].textContent, "The cash rate target stayed at 2.70%.");
      assert.equal(row(1).length, 2);
      assert.equal(row(2).length, 1);
      assert.equal(direction.textContent, displayData.direction.en);
      assert.match(fields["week-credit"].rows[1].textContent, /Decision statement/);
    } else {
      await new Promise((r) => setTimeout(r, 15));
      assert.ok(direction.hidden);
      assert.equal(row(0).length, 1);
    }
    languages[0].click();
    assert.equal(range("6M")["aria-pressed"], "true");
    range("1M").click();
    assert.equal(fields.reference.value, "941");
    assert.equal(fields.amount.value, "15,000");
    assert.equal(fields["custom-mode"].checked, true);
    assert.equal(row(0)[0].href, weekData.sources[0].url);
    assert.equal(fields.releases.children.length, 3);
    assert.equal(row(0).length, outcome === "valid" ? 2 : 1);
    if (outcome === "valid") {
      assert.equal(direction.textContent, displayData.direction.ko);
      assert.equal(row(0)[1].textContent, "기준금리 목표치를 2.70%로 동결했습니다.");
    }
    assert.equal(get.mock.callCount(), outcome === "older" ? 6 : 3);
  });
}
