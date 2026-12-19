import { previousWeek } from "../utils/dates.js";
import { isStale } from "../utils/snapshot.js";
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

export function renderEdition(snapshot, text, fmt) {
  const day = byId("as-of");
  day.hidden = false;
  day.dateTime = snapshot.as_of;
  day.textContent = text.asOf(fmt.date(snapshot.as_of));
  byId("stale").hidden = !isStale(snapshot);
  const demo = snapshot.origin === "fixture";
  byId("provenance").textContent = demo ? text.demoNote : text.publicNote;
  const source = byId("source");
  source.hidden = !snapshot.source_url;
  if (snapshot.source_url) {
    source.href = snapshot.source_url;
    source.textContent = snapshot.attribution;
  }
  // There is no published news edition yet. Only the demo has a sample week.
  byId("week").hidden = !demo;
  if (demo) byId("week").textContent = previousWeek(snapshot.as_of).map(fmt.date).join(" – ");
}

function movement(node, delta, label, text) {
  const key = delta > 0 ? "up" : delta < 0 ? "down" : "flat";
  node.dataset.direction = key;
  node.textContent = text[key] + " " + label;
}

function pair(currentId, previousId, end, start, format, text, single) {
  byId(currentId).textContent = format(end);
  const previous = byId(previousId);
  previous.parentElement.hidden = single;
  previous.textContent = format(start);
  const delta = end - start;
  const sign = delta > 0 ? "+" : delta < 0 ? "−" : "";
  movement(previous.nextElementSibling, delta, sign + format(Math.abs(delta)), text);
}

export function renderPeriod(period, selected, available, text, fmt) {
  const { first, last, change, percent, rows } = period;
  const single = rows.length === 1;
  byId("spot").textContent = fmt.number(last.aud_krw);
  byId("change").hidden = single;
  movement(byId("change"), change, fmt.signedWon(change) + " (" + fmt.percent(percent) + ")", text);
  byId("since").textContent = single ? text.single : text.since(fmt.date(first.date));
  byId("period").textContent = single ? fmt.date(last.date)
    : fmt.date(first.date) + " → " + fmt.date(last.date);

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

  pair("aud-usd", "aud-previous", last.aud_usd, first.aud_usd, fmt.usd, text, single);
  pair("usd-krw", "krw-previous", last.aud_krw / last.aud_usd,
    first.aud_krw / first.aud_usd, fmt.number, text, single);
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

let drawChart;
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
    drawChart ??= createChart(byId("chart"), byId("plot"));
    drawChart(rows, fmt);
  }
}

export function parseAmount(value) {
  if (!/^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(value)) return null;
  const amount = Number(value.replaceAll(",", ""));
  return amount > 0 && amount <= 1_000_000_000 ? amount : null;
}

export function renderAmount(period, fmt) {
  const input = byId("amount");
  const amount = parseAmount(input.value);
  input.setAttribute("aria-invalid", amount === null);
  byId("invalid").hidden = amount !== null;
  const canCompare = amount !== null && period.rows.length > 1;
  byId("converted").textContent = amount === null ? "—" : fmt.won(amount * period.last.aud_krw, 0);
  byId("comparison").textContent = canCompare ? fmt.won(amount * period.first.aud_krw, 0) : "—";
  const difference = canCompare ? Math.sign(period.change) * Math.round(amount * Math.abs(period.change)) : 0;
  byId("difference").textContent = canCompare ? fmt.signedWon(difference, 0) : "—";
  byId("difference").dataset.direction = difference > 0 ? "up" : difference < 0 ? "down" : "flat";
}
