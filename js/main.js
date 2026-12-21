import { RANGES, availableRanges, chooseRange, periodFor } from "./analysis/ranges.js";
import { parseAmount } from "./analysis/rates.js";
import { chooseLanguage, copy, formatters } from "./i18n/index.js";
import { renderAmount, renderSimulator } from "./renderers/calculators.js";
import { renderEdition, renderLanguage, renderPeriod, renderView } from "./renderers/dashboard.js";
import { loadSnapshot } from "./utils/snapshot.js";
import { loadBrief } from "./utils/brief.js";
import { renderSupplement, renderWeekly } from "./renderers/weekly.js";

function preference(name) {
  try {
    return localStorage.getItem("fx-lens." + name);
  } catch {
    return null;
  }
}

function remember(name, value) {
  try {
    localStorage.setItem("fx-lens." + name, value);
  } catch {
    // The controls still work when browser storage is disabled.
  }
}

const mode = document.documentElement.dataset.snapshot;
const amount = document.getElementById("amount");
const retry = document.getElementById("retry");
const ranges = document.getElementById("ranges");
let language = chooseLanguage(preference("language"), navigator.language);
let fmt = formatters(language);
let status = "loading";
let snapshot;
let edition;
let weeklyState = "loadingWeek";
let generation = 0;
let selected;
let available;
let period;
let showTable = false;

function updateAmount() {
  renderAmount(period, copy[language], fmt);
}

function updatePeriod() {
  period = periodFor(snapshot.rows, selected);
  renderPeriod(period, selected, available, copy[language], fmt);
  renderView(period.rows, showTable, copy[language], fmt);
  updateAmount();
  renderSimulator(period, fmt);
}

function render() {
  const text = copy[language];
  renderLanguage(language, text, fmt, mode === "demo");
  document.getElementById("state").hidden = Boolean(snapshot);
  document.getElementById("dashboard").hidden = !snapshot;
  document.getElementById("notes").hidden = !snapshot;
  retry.hidden = status !== "failed";
  if (!snapshot) {
    document.getElementById("message").textContent = text[status];
    return;
  }
  renderEdition(snapshot, text, fmt, mode);
  updatePeriod();
  renderWeekly(edition, weeklyState, text, fmt);
}

async function load() {
  const current = ++generation;
  snapshot = edition = undefined;
  weeklyState = "loadingWeek";
  status = "loading";
  render();
  try {
    const next = await loadSnapshot(mode);
    if (current !== generation) return;
    snapshot = next;
    if (snapshot) {
      available = availableRanges(snapshot.rows);
      selected = chooseRange(available, preference("range"));
    } else {
      status = "unavailable";
    }
  } catch {
    if (current !== generation) return;
    status = "failed";
  }
  render();
  if (!snapshot) return;
  try {
    const available = document.documentElement.dataset.weekly === "available";
    const next = await loadBrief(mode, available, snapshot.rows);
    if (current !== generation) return;
    edition = next;
    weeklyState = "noWeek";
  } catch {
    if (current !== generation) return;
    weeklyState = "weekFailed";
  }
  renderWeekly(edition, weeklyState, copy[language], fmt);
  if (!edition?.supplement) return;
  try {
    const details = await edition.supplement();
    if (current !== generation) return;
    edition.details = details;
    renderSupplement(edition, copy[language], fmt);
  } catch {
    // The dated links and comparison are already usable.
  }
}

for (const range of RANGES) {
  const button = document.createElement("button");
  button.type = "button";
  button.value = range;
  button.textContent = range;
  button.addEventListener("click", () => {
    selected = range;
    remember("range", selected);
    updatePeriod();
  });
  ranges.append(button);
}

document.querySelectorAll("[data-language]").forEach((button) => {
  button.addEventListener("click", () => {
    language = button.dataset.language;
    fmt = formatters(language);
    remember("language", language);
    render();
  });
});

document.getElementById("toggle").addEventListener("click", () => {
  showTable = !showTable;
  renderView(period.rows, showTable, copy[language], fmt);
});

amount.addEventListener("focus", () => {
  if (parseAmount(amount.value) !== null) amount.value = amount.value.replaceAll(",", "");
  amount.select();
});
amount.addEventListener("input", updateAmount);
amount.addEventListener("blur", () => {
  const value = parseAmount(amount.value);
  if (value !== null) amount.value = new Intl.NumberFormat(fmt.locale).format(value);
  updateAmount();
});
document.querySelectorAll(".quick button").forEach((button) => {
  button.addEventListener("click", () => {
    amount.value = fmt.integer(Number(button.value));
    updateAmount();
  });
});
document.querySelectorAll('input[name="basis"]').forEach((radio) => {
  radio.addEventListener("change", updateAmount);
});
document.getElementById("reference").addEventListener("input", () => {
  document.getElementById("custom-mode").checked = true;
  updateAmount();
});
document.querySelectorAll(".scenario input").forEach((input) => {
  input.addEventListener("input", () => {
    input.dataset.edited = "true";
    renderSimulator(period, fmt);
  });
});
document.getElementById("reset").addEventListener("click", () => renderSimulator(period, fmt, true));
retry.addEventListener("click", load);
load();
