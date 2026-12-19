import { DAY, isoDay, monthsBefore, timestamp } from "../utils/dates.js";
import { movement, percentile } from "./rates.js";

const MONTHS = { "1M": 1, "3M": 3, "6M": 6, "1Y": 12, "5Y": 60 };
export const RANGES = ["1D", "1W", ...Object.keys(MONTHS), "ALL"];

export function startIndex(rows, range) {
  if (!rows.length) return -1;
  if (range === "ALL") return 0;
  if (range === "1D") return rows.length - 2;
  const end = rows.at(-1).date;
  const target = range === "1W"
    ? isoDay(timestamp(end) - 7 * DAY)
    : monthsBefore(end, MONTHS[range]);
  // Never look ahead to a newer price if the target fell on a closed day.
  return rows.findLastIndex((row) => row.date <= target);
}

export function availableRanges(rows) {
  return RANGES.filter((range) => startIndex(rows, range) >= 0);
}

export function chooseRange(available, saved) {
  return [saved, "1M", "ALL"].find((range) => available.includes(range));
}

export function periodFor(rows, range) {
  const index = startIndex(rows, range);
  if (index < 0) throw new RangeError("Insufficient history");
  const period = rows.slice(index);
  const first = period[0];
  const last = period.at(-1);
  const analysis = movement(first, last);
  return {
    rows: period, first, last, analysis,
    change: analysis.net, percent: analysis.pair_return,
    rank: percentile(period.map((row) => row.aud_krw)),
    low: period.reduce((a, b) => a.aud_krw <= b.aud_krw ? a : b),
    high: period.reduce((a, b) => a.aud_krw >= b.aud_krw ? a : b),
  };
}
