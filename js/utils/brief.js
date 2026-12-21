import { DAY, isDay, isoDay, previousWeek, timestamp } from "./dates.js";

export const LICENCE = "https://creativecommons.org/licenses/by/4.0/";
const files = {
  public: new URL("../../data/public/brief.json", import.meta.url),
  preview: new URL("../../data/public/brief.json", import.meta.url), // local-only
  demo: new URL("../../data/demo-brief.json", import.meta.url), // local-only
};
const boards = [
  ["P0000559", "200690", {
    "통화정책 결정": "decision", "금통위 의사록": "minutes", "기준금리": "baseRate", "통화정책 자료": "policy",
  }],
  ["B0000501", "201264", {
    "국제수지": "payments", "국민소득": "income", "수출입물가": "tradePrices",
    "통화량과 유동성": "liquidity", "경제통계 자료": "statistics",
  }],
];
const unsafeTitle = /[\p{C}<>\\@]|:\/\/|www\.|(?:javascript|data|mailto):|gh[pousr]_|github_pat_|[a-z0-9_-]{40,}/iu;

function requireValid(test) {
  if (!test) throw new Error("Invalid weekly edition");
}

function exact(value, keys) {
  requireValid(value && typeof value === "object" && !Array.isArray(value) &&
    Object.keys(value).sort().join(" ") === keys);
}

function instant(value) {
  requireValid(typeof value === "string" && isDay(value.slice(0, 10)) &&
    /^.{10}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d\+08:00$/.test(value));
  return Date.parse(value);
}

export function perthDay(now = new Date()) {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Australia/Perth" }).format(now);
}

function validLink({ publisher, title, language, url, attribution }) {
  if (typeof url !== "string" || url.length > 300 || /[\s\\]/.test(url)) return false;
  if (publisher === "BOK") {
    return language === "ko" && attribution === "Bank of Korea · Link label by FX Lens" &&
      boards.some(([board, menu, labels]) =>
        Object.hasOwn(labels, title) && url.startsWith("https://www.bok.or.kr/portal/bbs/" + board + "/view.do?") &&
        /^\?nttId=[1-9][0-9]{0,11}&menuNo=\d+$/.test(url.slice(url.indexOf("?"))) &&
        url.endsWith("&menuNo=" + menu));
  }
  const owner = publisher === "RBA" ? "Source: RBA " + url.split("/").at(-2) : "Australian Bureau of Statistics";
  if (language !== "en" || attribution !== owner + " · CC BY 4.0 " + LICENCE) return false;
  if (publisher === "RBA") {
    return /^https:\/\/www\.rba\.gov\.au\/media-releases\/\d{4}\/mr-\d{2}-\d{1,3}\.html$/.test(url);
  }
  return publisher === "ABS" && !url.endsWith("/latest-release") &&
    /^https:\/\/www\.abs\.gov\.au\/statistics\/(?:economy|labour|industry)(?:\/[a-z0-9-]+){2,6}$/.test(url);
}

export function releaseTopic({ publisher, title }) {
  if (publisher === "BOK") return boards.find(([, , labels]) => Object.hasOwn(labels, title))?.[2][title];
  if (publisher === "RBA") {
    if (/\bmonetary policy decision$/i.test(title)) return "decision";
    if (/\bmonetary policy statement$/i.test(title)) return "statement";
  }
  if (publisher === "ABS" && /\blabour force(?:, Australia| figures)?$/i.test(title)) return "labour";
  return null;
}

export function validateBrief(data, mode, rows, now = new Date()) {
  exact(data, "incomplete origin rate_end rate_start rates_as_of schema_version sources status verified_at week_end week_start");
  const demo = mode === "demo";
  requireValid((demo || mode === "public" || mode === "preview") && data.schema_version === 1 &&
    data.origin === (demo ? "fixture" : "sources"));
  const verified = instant(data.verified_at);
  const [latest] = previousWeek(data.verified_at.slice(0, 10));
  const { week_start: start, week_end: end } = data;
  requireValid((demo || verified <= now.getTime()) && isDay(start) && start <= latest &&
    (mode === "preview" || start === latest) && new Date(timestamp(start)).getUTCDay() === 1 &&
    end === isoDay(timestamp(start) + 6 * DAY));
  requireValid(isDay(data.rates_as_of) && rows.some((row) => row.date === data.rates_as_of) &&
    Date.parse(data.rates_as_of + "T12:00:00+08:00") <= verified);
  const [before, after] = [9, 2].map((offset) => {
    const target = isoDay(timestamp(end) - offset * DAY);
    return rows.findLast((row) => row.date <= target && row.date <= data.rates_as_of);
  });
  requireValid((before?.date ?? null) === data.rate_start && (after?.date ?? null) === data.rate_end);
  const { incomplete, sources } = data;
  requireValid(Array.isArray(incomplete) && incomplete.length <= 4 &&
    incomplete.every((name, i) => ["abs", "policy", "rba", "statistics"].includes(name) &&
      (!i || name > incomplete[i - 1])));
  requireValid(Array.isArray(sources) && sources.length <= 3 &&
    (sources.length || !incomplete.length) &&
    data.status === (incomplete.length ? "partial" : sources.length ? "complete" : "empty"));
  const ids = new Set();
  const urls = new Set();
  for (const item of sources) {
    exact(item, "attribution id language later published_at publisher title url");
    const published = instant(item.published_at);
    const date = item.published_at.slice(0, 10);
    const later = Boolean(after && published > Date.parse(after.date + "T12:00:00+08:00"));
    requireValid(date >= start && date <= end && item.later === later &&
      typeof item.id === "string" && /^[a-f0-9]{24}$/.test(item.id) && !ids.has(item.id) &&
      typeof item.title === "string" && item.title.trim() === item.title && item.title.length > 0 &&
      item.title.length <= 180 && !unsafeTitle.test(item.title) &&
      validLink(item));
    const identity = item.publisher === "BOK" ? item.url.match(/nttId=\d+/)[0] : item.url;
    requireValid(!urls.has(identity));
    ids.add(item.id);
    urls.add(identity);
  }
  return { data, before, after };
}

export async function loadBrief(mode, available, rows, get = fetch) {
  if (!available) return null;
  requireValid(Object.hasOwn(files, mode));
  if (mode === "preview") {
    requireValid(["127.0.0.1", "localhost", "[::1]"].includes(globalThis.location?.hostname));
  }
  const response = await get(files[mode], { mode: "same-origin", credentials: "omit", redirect: "error" });
  requireValid(response.ok);
  const edition = validateBrief(await response.json(), mode, rows);
  const pin = globalThis.document?.documentElement?.dataset.summary; // summary-only
  if (mode !== "demo" && /^[a-f0-9]{64}$/.test(pin)) { // summary-only
    edition.supplement = () => import("./summary.js").then(({ loadSummary }) => loadSummary(edition, pin, get, mode)); // summary-only
  } // summary-only
  return edition;
}
