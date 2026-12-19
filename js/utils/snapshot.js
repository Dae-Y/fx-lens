import { DAY, isDay, malaysiaToday, timestamp } from "./dates.js";

const URLS = {
  demo: new URL("../../data/demo-rates.json", import.meta.url), // local-only
  preview: new URL("../../data/bnm-preview.json", import.meta.url), // local-only
  public: new URL("../../data/public/rates.json", import.meta.url),
};
const BNM = "https://data.gov.my/data-catalogue/exchangerates_daily_1200";
export const BNM_CREDIT = "Bank Negara Malaysia via data.gov.my · Daily Exchange Rates (1200)";
export const BNM_LICENCE = "https://creativecommons.org/licenses/by/4.0/";
const ATTRIBUTION = BNM_CREDIT + " · CC BY 4.0 " + BNM_LICENCE +
  " · FX Lens calculated cross rates from the noon middle rates.";

function validRate(value) {
  return Number.isFinite(value) && value > 0;
}

function requireValid(condition) {
  if (!condition) throw new Error("Invalid rates snapshot");
}

export function validateSnapshot(data, mode, today = malaysiaToday()) {
  const bnm = mode === "public" || mode === "preview";
  requireValid(data?.schema_version === 1 && Object.keys(data).length === 8);
  requireValid(Array.isArray(data.rows) && data.rows.length > 0);
  let previous = "";
  for (const row of data.rows) {
    requireValid(isDay(row?.date) && row.date > previous && Object.keys(row).length === 3);
    requireValid(validRate(row.aud_usd) && validRate(row.aud_krw));
    const cross = row.aud_krw / row.aud_usd;
    requireValid(validRate(cross));
    if (bnm) {
      requireValid(row.aud_usd >= 0.2 && row.aud_usd < 2 &&
        row.aud_krw >= 100 && row.aud_krw < 5_000 && cross >= 200 && cross < 5_000);
      requireValid(!previous || timestamp(row.date) - timestamp(previous) <= 7 * DAY);
    }
    previous = row.date;
  }
  requireValid(data.coverage_start === data.rows[0].date && data.as_of === previous);
  if (mode === "demo") {
    requireValid(data.origin === "fixture" && data.provider === "synthetic" &&
      data.source_url === null && data.attribution === "Synthetic demo data");
  } else {
    requireValid(bnm && data.as_of <= today &&
      data.origin === "bnm" && data.provider === "BNM" &&
      data.source_url === BNM && data.attribution === ATTRIBUTION);
  }
  return data;
}

export async function loadSnapshot(mode, get = fetch) {
  if (mode === "unavailable") return null;
  requireValid(Object.hasOwn(URLS, mode));
  if (mode === "preview") {
    requireValid(["127.0.0.1", "localhost", "[::1]"].includes(globalThis.location?.hostname));
  }
  const response = await get(URLS[mode], { mode: "same-origin", credentials: "omit", redirect: "error" });
  if (!response.ok) throw new Error("Rates unavailable");
  return validateSnapshot(await response.json(), mode);
}

export function isStale(data, today = malaysiaToday()) {
  return data.origin !== "fixture" && timestamp(today) - timestamp(data.as_of) > 7 * DAY;
}
