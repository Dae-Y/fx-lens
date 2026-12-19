// Treat the provider's date as a calendar label in every visitor's time zone.
export const DAY = 86_400_000;

export function timestamp(day) {
  return Date.parse(day + "T00:00:00Z");
}

export function isoDay(time) {
  return new Date(time).toISOString().slice(0, 10);
}

export function isDay(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const time = timestamp(value);
  return Number.isFinite(time) && isoDay(time) === value;
}

export function malaysiaToday(now = new Date()) {
  return new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Kuala_Lumpur",
  }).format(now);
}

export function monthsBefore(day, months) {
  const end = new Date(timestamp(day));
  const month = end.getUTCMonth() - months;
  const year = end.getUTCFullYear();
  const last = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  return isoDay(Date.UTC(year, month, Math.min(last, end.getUTCDate())));
}

export function previousWeek(day) {
  const time = timestamp(day);
  const monday = time - ((new Date(time).getUTCDay() + 6) % 7) * DAY;
  return [isoDay(monday - 7 * DAY), isoDay(monday - DAY)];
}
