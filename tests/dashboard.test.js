import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";
import { promisify } from "node:util";

import "../vendor/echarts-6.1.0/echarts.common.min.js";
import { RANGES, availableRanges, chooseRange, periodFor } from "../js/analysis/ranges.js";
import { chooseLanguage, copy, formatters } from "../js/i18n/index.js";
import { chartOptions } from "../js/renderers/chart.js";
import { parseAmount, renderAmount, renderEdition, renderPeriod } from "../js/renderers/dashboard.js";
import { DAY, monthsBefore, previousWeek, sydneyToday, timestamp } from "../js/utils/dates.js";
import { isStale, loadSnapshot, validateSnapshot } from "../js/utils/snapshot.js";

// Exercise the same Python output as the offline CLI, without a pre-existing cache.
const { stdout } = await promisify(execFile)("python3", ["-c", `
import json
from datetime import date
from pathlib import Path
from scripts.demo_rates import demo_rates
from scripts.frankfurter import normalise
from scripts.rates import snapshot
raw = Path("tests/fixtures/frankfurter-rba.json").read_bytes()
data = normalise(raw, [date(2026, 12, 17), date(2026, 12, 18)])
print(json.dumps([snapshot(data, "fixture"), json.loads(demo_rates())]))
`], { cwd: new URL("../", import.meta.url) });
const [sample, demo] = JSON.parse(stdout);

const publicShape = {
  ...sample, origin: "frankfurter", provider: "RBA", attribution: "Source: RBA 2026",
  source_url: "https://www.rba.gov.au/statistics/frequency/exchange-rates.html",
};

test("Korean and Australian English have matching interface keys and range labels", () => {
  assert.deepEqual(Object.keys(copy.ko).sort(), Object.keys(copy.en).sort());
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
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

test("session dates and stale warnings are independent of visitor time and demo age", () => {
  assert.equal(sydneyToday(new Date("2026-12-17T13:05:00Z")), "2026-12-18");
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
  const rows = ["2026-04-02", "2026-04-07", "2026-04-13"].map((date) => ({ date, aud_krw: 900 }));
  assert.equal(periodFor(rows, "1W").first.date, "2026-04-02");
  assert.equal(periodFor(rows, "1D").first.date, "2026-04-07");
  assert.equal(periodFor(rows, "1W").percent, 0);
});

test("unsupported ranges cannot be selected or restored", () => {
  const available = availableRanges(sample.rows);
  assert.deepEqual(available, ["1D", "ALL"]);
  assert.equal(chooseRange(available, "1M"), "ALL");
  assert.equal(chooseRange(available, "1D"), "1D");
  assert.throws(() => periodFor(sample.rows, "1M"), RangeError);
  assert.deepEqual(availableRanges(sample.rows.slice(1)), ["ALL"]);
  const result = periodFor(sample.rows, "ALL");
  assert.equal(result.change, -1);
  assert.equal(result.percent, -1 / 900);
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

test("changing the range refreshes the quotes and amount while the news dates stay fixed", (t) => {
  // Minimal text destinations for the renderers. No browser or DOM library needed.
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const fields = Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(([, id]) =>
    [id, { dataset: {}, setAttribute() {}, parentElement: {}, nextElementSibling: { dataset: {} } }]));
  fields.ranges.querySelectorAll = () => [];
  fields.amount.value = "1,000";
  globalThis.document = { getElementById: (id) => fields[id] };
  t.after(() => { delete globalThis.document; });
  for (const lang of ["ko", "en"]) {
    const fmt = formatters(lang);
    for (const source of [sample, demo]) {
      renderEdition(source, copy[lang], fmt);
      assert.equal(fields.source.hidden, true);
      assert.equal(fields["as-of"].dateTime, source.as_of);
      const week = fields.week.textContent;
      const available = availableRanges(source.rows);
      for (const range of available) {
        const period = periodFor(source.rows, range);
        renderPeriod(period, range, available, copy[lang], fmt);
        renderAmount(period, fmt);
        const { first, last } = period;
        assert.equal(fields.week.textContent, week);
        assert.equal(fields.since.textContent, copy[lang].since(fmt.date(first.date)));
        assert.equal(fields.spot.textContent, fmt.number(last.aud_krw));
        assert.equal(fields["aud-previous"].textContent, fmt.usd(first.aud_usd));
        assert.equal(fields["krw-previous"].textContent, fmt.number(first.aud_krw / first.aud_usd));
        assert.equal(fields["usd-krw"].textContent, fmt.number(last.aud_krw / last.aud_usd));
        assert.equal(fields.converted.textContent, fmt.won(last.aud_krw * 1000, 0));
        assert.equal(fields.comparison.textContent, fmt.won(first.aud_krw * 1000, 0));
        assert.equal(fields.difference.textContent, fmt.signedWon(period.change * 1000, 0));
      }
    }
  }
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
