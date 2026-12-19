import { compareAmount, parseAmount, parseRate, simulate, TARGETS } from "../analysis/rates.js";

const byId = (id) => document.getElementById(id);

export function renderAmount(period, text, fmt) {
  const start = byId("start-mode");
  const custom = byId("custom-mode");
  start.disabled = period.rows.length < 2;
  if (start.disabled) custom.checked = true;
  const { first, last } = period;
  byId("start-label").textContent = start.disabled ? text.single
    : text.startRate(fmt.date(first.date), fmt.won(first.aud_krw));
  byId("previous-label").textContent = custom.checked ? text.customValue : text.comparison;

  const amount = parseAmount(byId("amount").value);
  const reference = custom.checked ? parseRate(byId("reference").value) : first.aud_krw;
  byId("amount").setAttribute("aria-invalid", amount === null);
  byId("invalid").hidden = amount !== null;
  byId("reference").setAttribute("aria-invalid", reference === null);
  byId("invalid-reference").hidden = reference !== null;
  for (const button of document.querySelectorAll(".quick button")) {
    button.setAttribute("aria-pressed", amount === Number(button.value));
  }

  const result = amount !== null && reference !== null
    ? compareAmount(amount, last.aud_krw, reference) : null;
  byId("converted").textContent = amount === null ? "—" : fmt.won(result?.converted ?? amount * last.aud_krw, 0);
  byId("comparison").textContent = result ? fmt.won(result.comparison, 0) : "—";
  const difference = byId("difference");
  difference.textContent = result ? fmt.signedWon(result.difference, 0) : "—";
  const delta = result?.difference ?? 0;
  difference.dataset.direction = Math.abs(delta) < 0.5 ? "flat" : delta > 0 ? "up" : "down";
}

function scenarioInput(id, latest, format, reset) {
  const input = byId(id);
  if (reset) delete input.dataset.edited;
  // An untouched or reset field represents the full quote behind its display.
  if (!input.dataset.edited) input.value = format(latest);
  const value = input.dataset.edited ? parseRate(input.value) : latest;
  input.setAttribute("aria-invalid", value === null);
  return value;
}

export function renderSimulator(period, fmt, reset = false) {
  const a = scenarioInput("sim-aud", period.last.aud_usd, fmt.usd, reset);
  const b = scenarioInput("sim-krw", period.analysis.end_usd_krw, fmt.number, reset);
  const result = a !== null && b !== null ? simulate(a, b) : null;
  byId("invalid-simulation").hidden = Boolean(result);
  byId("implied").textContent = result ? fmt.won(result.aud_krw) : "—";
  const rows = TARGETS.map((target, index) => {
    const tr = document.createElement("tr");
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = fmt.won(target, 0);
    const usd = document.createElement("td");
    const won = document.createElement("td");
    const rates = result?.targets[index];
    usd.textContent = rates ? fmt.usd(rates.aud_usd) : "—";
    won.textContent = rates ? fmt.number(rates.usd_krw) : "—";
    tr.append(heading, usd, won);
    return tr;
  });
  byId("targets").replaceChildren(...rows);
}
