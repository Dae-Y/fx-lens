import { DAY, isDay, sydneyToday, timestamp } from "./dates.js";

const URLS = {
  demo: new URL("../../data/demo-rates.json", import.meta.url),
  public: new URL("../../data/public/rates.json", import.meta.url),
};
const RBA = "https://www.rba.gov.au/statistics/frequency/exchange-rates.html";

function validRate(value) {
  return Number.isFinite(value) && value > 0;
}

function requireValid(condition) {
  if (!condition) throw new Error("Invalid rates snapshot");
}

export function validateSnapshot(data, mode, today = sydneyToday()) {
  requireValid(data?.schema_version === 1 && Object.keys(data).length === 8);
  requireValid(Array.isArray(data.rows) && data.rows.length > 0);
  let previous = "";
  const years = new Set();
  for (const row of data.rows) {
    requireValid(isDay(row?.date) && row.date > previous && Object.keys(row).length === 3);
    requireValid(validRate(row.aud_usd) && validRate(row.aud_krw) &&
      validRate(row.aud_krw / row.aud_usd));
    previous = row.date;
    years.add(row.date.slice(0, 4));
  }
  requireValid(data.coverage_start === data.rows[0].date && data.as_of === previous);
  if (mode === "demo") {
    requireValid(data.origin === "fixture" && data.provider === "synthetic" &&
      data.source_url === null && data.attribution === "Synthetic demo data");
  } else {
    requireValid(mode === "public" && data.as_of <= today &&
      data.origin === "frankfurter" && data.provider === "RBA" &&
      data.source_url === RBA && data.attribution === "Source: RBA " + [...years].join(", "));
  }
  return data;
}

export async function loadSnapshot(mode, get = fetch) {
  if (mode === "unavailable") return null;
  requireValid(Object.hasOwn(URLS, mode));
  const response = await get(URLS[mode], { mode: "same-origin", credentials: "omit", redirect: "error" });
  if (!response.ok) throw new Error("Rates unavailable");
  return validateSnapshot(await response.json(), mode);
}

export function isStale(data, today = sydneyToday()) {
  return data.origin !== "fixture" && timestamp(today) - timestamp(data.as_of) > 7 * DAY;
}
