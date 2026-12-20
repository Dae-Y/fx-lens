import { BNM_CREDIT, BNM_LICENCE, isStale } from "../utils/snapshot.js";
import { createChart } from "./chart.js";

const byId = (id) => document.getElementById(id);

export function renderLanguage(language, text, fmt, demo) {
  document.documentElement.lang = fmt.locale;
  document.querySelectorAll("[data-copy]").forEach((node) => {
    node.textContent = text[node.dataset.copy];
  });
  document.querySelectorAll("[data-label]").forEach((node) => {
    node.setAttribute("aria-label", text[node.dataset.label]);
  });
  document.querySelectorAll("[data-language]").forEach((button) => {
    button.setAttribute("aria-pressed", button.dataset.language === language);
  });
  byId("demo").hidden = !demo;
  document.title = (demo ? text.demo + " · " : "") + "AUD/KRW · FX Lens";
}

export function renderEdition(snapshot, text, fmt, mode) {
  const demo = snapshot.origin === "fixture";
  const day = byId("as-of");
  day.hidden = false;
  day.dateTime = snapshot.as_of;
  const label = mode === "preview" ? text.preview : "BNM";
  day.textContent = (demo ? "" : label + " · ") + text.asOf(fmt.date(snapshot.as_of));
  byId("stale").hidden = !isStale(snapshot);
  byId("provenance").textContent = demo ? text.demoNote : text.publicNote;
  const licence = byId("licence");
  licence.hidden = demo;
  if (!demo) licence.href = BNM_LICENCE;
  const source = byId("source");
  source.hidden = !snapshot.source_url;
  if (snapshot.source_url) {
    source.href = snapshot.source_url;
    source.textContent = BNM_CREDIT;
  }
}

function direction(value) {
  return value > 0 ? "up" : value < 0 ? "down" : "flat";
}

export function explanationKey(aud, krw, net) {
  // A positive KRW contribution corresponds to a weaker won against USD.
  if (!aud && !krw) return "flat";
  if (!krw) return aud > 0 ? "audUp" : "audDown";
  if (!aud) return krw > 0 ? "wonDown" : "wonUp";
  if (Math.sign(aud) === Math.sign(krw)) {
    if (Math.abs(net) < 0.01) return "small";
    return net > 0 ? "bothLift" : "bothLower";
  }
  if (net === 0) return "offset";
  if (Math.abs(net) < 0.01) return "nearOffset";
  if (aud > 0) return net > 0 ? "audStrength" : "wonStrength";
  return net > 0 ? "wonWeakness" : "audWeakness";
}

function renderAnalysis({ analysis, first, last, rows }, text, fmt) {
  const single = rows.length === 1;
  byId("aud-usd").textContent = fmt.usd(last.aud_usd);
  byId("usd-krw").textContent = fmt.number(analysis.end_usd_krw);
  byId("aud-previous").textContent = fmt.usd(first.aud_usd);
  byId("krw-previous").textContent = fmt.number(analysis.start_usd_krw);
  for (const key of ["aud-previous", "krw-previous"]) byId(key).parentElement.hidden = single;
  byId("contributions").hidden = single;
  byId("single-factors").hidden = single;
  byId("shares").hidden = !analysis.shares;
  if (single) return;

  // Ignore last-bit noise from dividing two quotes for an unchanged cross rate.
  const tolerance = 4 * Number.EPSILON * Math.max(first.aud_krw, last.aud_krw);
  const aud = analysis.aud_contribution;
  const krw = Math.abs(analysis.krw_contribution) < tolerance ? 0 : analysis.krw_contribution;
  const scale = Math.max(0.01, Math.abs(aud), Math.abs(krw));
  for (const [key, effect, change] of [
    ["aud", aud, analysis.aud_return], ["krw", krw, krw ? analysis.krw_return : 0],
  ]) {
    const rate = byId(key + "-return");
    rate.textContent = fmt.percent(change);
    rate.dataset.direction = direction(change);
    const value = byId(key + "-effect");
    value.textContent = fmt.signedWon(effect);
    value.dataset.direction = direction(effect);
    const bar = byId(key + "-bar");
    bar.dataset.direction = direction(effect);
    bar.style.width = (50 * (Math.abs(effect) / scale)) + "%";
  }
  byId("explanation").textContent = text.explanations[explanationKey(aud, krw, analysis.net)];
  byId("single-factors").textContent = text.factors(fmt.won(analysis.aud_only), fmt.won(analysis.krw_only));
  byId("shares").textContent = analysis.shares
    ? text.shares(...analysis.shares.map((fraction) => fmt.decimal(fraction * 100) + "%")) : "";
}

export function renderPeriod(period, selected, available, text, fmt) {
  const { first, last, change, percent, rows } = period;
  const single = rows.length === 1;
  byId("spot").textContent = fmt.number(last.aud_krw);
  byId("change").hidden = single;
  const key = direction(change);
  byId("change").dataset.direction = key;
  byId("change").textContent = text[key] + " " + fmt.signedWon(change) + " (" + fmt.percent(percent) + ")";
  byId("since").textContent = single ? text.single : text.since(fmt.date(first.date));
  const start = fmt.date(first.date);
  const end = fmt.date(last.date);
  byId("period-dates").textContent = single ? end
    : fmt.compactDate(first.date) + " → " + fmt.compactDate(last.date);
  byId("period-label").textContent = single ? end : text.period(start, end);

  byId("ranges").querySelectorAll("button").forEach((button, index) => {
    button.disabled = !available.includes(button.value);
    button.setAttribute("aria-pressed", selected === button.value);
    button.setAttribute("aria-label", button.value + " · " + text.ranges[index]);
    button.title = text.ranges[index];
  });
  const includeYear = first.date.slice(0, 4) !== last.date.slice(0, 4);
  for (const key of ["low", "high"]) {
    byId(key).textContent = fmt.won(period[key].aud_krw);
    const date = byId(key + "-date");
    date.dateTime = period[key].date;
    date.textContent = includeYear ? fmt.date(period[key].date) : fmt.day(period[key].date);
    date.title = fmt.date(period[key].date);
  }

  renderAnalysis(period, text, fmt);
  byId("history").hidden = period.rank === null;
  if (period.rank !== null) {
    byId("rank").textContent = text.rank(fmt.decimal(period.rank));
    byId("window").textContent = text.window(start + " → " + end, fmt.integer(rows.length));
  }
}

function renderTable(rows, fmt) {
  const body = document.createDocumentFragment();
  for (let i = rows.length - 1; i >= 0; i--) {
    const row = rows[i];
    const tr = document.createElement("tr");
    for (const value of [fmt.date(row.date), fmt.number(row.aud_krw), fmt.usd(row.aud_usd)]) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.append(td);
    }
    body.append(tr);
  }
  byId("daily").replaceChildren(body);
  byId("table-wrap").scrollTop = 0;
}

const charts = new WeakMap();
export function renderView(rows, showTable, text, fmt) {
  const tableOnly = rows.length < 2 || !globalThis.echarts;
  const table = tableOnly || showTable;
  const toggle = byId("toggle");
  toggle.hidden = tableOnly;
  toggle.querySelector("span").textContent = table ? text.chart : text.table;
  toggle.setAttribute("aria-label", table ? text.chart : text.table);
  toggle.title = table ? text.chart : text.table;
  byId("table-icon").toggleAttribute("hidden", table);
  byId("chart-icon").toggleAttribute("hidden", !table);
  byId("table-wrap").hidden = !table;
  byId("plot").hidden = table;
  if (table) {
    renderTable(rows, fmt);
  } else {
    const container = byId("chart");
    if (!charts.has(container)) charts.set(container, createChart(container, byId("plot")));
    charts.get(container)(rows, fmt);
  }
}
