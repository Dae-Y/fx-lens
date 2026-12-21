import { releaseTopic } from "./brief.js";

const files = {
  public: new URL("../../data/public/summary.json", import.meta.url),
  preview: new URL("../../data/weekly-summary.json", import.meta.url), // local-only
};
const encode = (value) => new TextEncoder().encode(value);

function check(ok) {
  if (!ok) throw new Error("Invalid weekly text");
}

function fields(value, names) {
  check(value && typeof value === "object" && !Array.isArray(value));
  const keys = Object.keys(value);
  check(keys.length === names.length && keys.every((key) => names.includes(key)));
}

function bilingual(pair) {
  fields(pair, ["ko", "en"]);
  for (const line of [pair.ko, pair.en]) {
    check(typeof line === "string" && line.length <= 280 && line.trim() === line &&
      /^[\p{L}\p{N} .,·%()’'-]+$/u.test(line) && !/www\.|[a-z]\.[a-z]/i.test(line));
  }
  check(/[가-힣]/u.test(pair.ko) && /^[a-z]/i.test(pair.en) && !/[가-힣]/u.test(pair.en));
}

export async function validateSummary(raw, { data, before, after }, pin) {
  check(typeof raw === "string" && encode(raw).length <= 8192);
  const result = JSON.parse(raw);
  // Canonical encoding also rejects duplicate JSON keys before display.
  check(JSON.stringify(result) + "\n" === raw);
  const dates = ["week_start", "week_end", "rate_start", "rate_end"];
  const published = Object.hasOwn(result, "edition_id");
  fields(result, [...dates, "schema_version", "direction", "items", ...(published ? ["edition_id"] : [])]);
  check(result.schema_version === 1 && data.origin === "sources" &&
    dates.every((key) => result[key] === data[key]) && before.date === result.rate_start &&
    after.date === result.rate_end && before.date < after.date);
  bilingual(result.direction);
  check(Array.isArray(result.items) && result.items.length <= 3 &&
    (data.status === "complete" || result.items.length === 0));
  const seen = new Set();
  for (const item of result.items) {
    fields(item, ["source_id", "text", "note", ...(published ? ["inputs"] : [])]);
    const source = data.sources.find((s) => s.id === item.source_id);
    check(source && !source.later && !seen.has(source.id) &&
      ((source.publisher === "RBA" && releaseTopic(source) === "decision") ||
       (source.publisher === "ABS" && releaseTopic(source) === "labour")));
    if (published) {
      fields(item.inputs, source.publisher === "ABS" ? ["values", "accessed_on", "revision"] : ["values"]);
      const values = item.inputs.values;
      if (source.publisher === "ABS") {
        fields(values, ["unemployment_rate", "employment_monthly_change"]);
      } else {
        const change = Object.hasOwn(values, "cash_rate_change") ? ["cash_rate_change"] : [];
        fields(values, ["decision_date", "decision", "cash_rate_target", ...change]);
      }
    }
    seen.add(source.id);
    bilingual(item.text);
    bilingual(item.note);
  }

  // Bind the exact approved sentences to the displayed links and two full-precision quotes.
  // A later daily append does not change this comparison.
  const links = data.sources.map((s) => [s.id, s.publisher, s.published_at, s.title, s.url, s.later]);
  const pair = (row) => [row.aud_usd, row.aud_krw];
  const binding = JSON.stringify([data.verified_at, data.status, pair(before), pair(after), links]);
  async function digest(value) {
    const hash = await crypto.subtle.digest("SHA-256", encode(value));
    return Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, "0")).join("");
  }
  if (published) check(result.edition_id === await digest(binding));
  check(pin === await digest(raw + binding));
  return result;
}

export async function loadSummary(edition, pin, get = fetch, mode = "preview") {
  const page = globalThis.location;
  const target = files[mode];
  check(Object.hasOwn(files, mode) && target.origin === page?.origin);
  if (mode === "preview") check(["127.0.0.1", "localhost", "[::1]"].includes(page.hostname)); // local-only
  const response = await get(target, {
    credentials: "omit", mode: "same-origin", redirect: "error", cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  check(response.ok && !response.redirected && response.url === target.href &&
    Number(response.headers.get("Content-Length") || 0) <= 8192);
  const result = await validateSummary(await response.text(), edition, pin);
  check((mode === "public") === Object.hasOwn(result, "edition_id"));
  return result;
}
