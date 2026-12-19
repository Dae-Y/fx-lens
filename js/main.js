import { RANGES, availableRanges, chooseRange, periodFor } from "./analysis/ranges.js";
import { chooseLanguage, copy, formatters } from "./i18n/index.js";
import {
  parseAmount, renderAmount, renderEdition, renderLanguage, renderPeriod, renderView,
} from "./renderers/dashboard.js";
import { loadSnapshot } from "./utils/snapshot.js";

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
let selected;
let available;
let period;
let showTable = false;

function updatePeriod() {
  period = periodFor(snapshot.rows, selected);
  renderPeriod(period, selected, available, copy[language], fmt);
  renderView(period.rows, showTable, copy[language], fmt);
  renderAmount(period, fmt);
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
  renderEdition(snapshot, text, fmt);
  updatePeriod();
}

async function load() {
  status = "loading";
  render();
  try {
    snapshot = await loadSnapshot(mode);
    if (snapshot) {
      available = availableRanges(snapshot.rows);
      selected = chooseRange(available, preference("range"));
    } else {
      status = "unavailable";
    }
  } catch {
    status = "failed";
  }
  render();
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
amount.addEventListener("input", () => renderAmount(period, fmt));
amount.addEventListener("blur", () => {
  const value = parseAmount(amount.value);
  if (value !== null) amount.value = new Intl.NumberFormat(fmt.locale).format(value);
  renderAmount(period, fmt);
});
retry.addEventListener("click", load);
load();
