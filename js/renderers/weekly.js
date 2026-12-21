import { previousWeek } from "../utils/dates.js";
import { LICENCE, perthDay, releaseTopic } from "../utils/brief.js";

const byId = (id) => document.getElementById(id);

function releaseRow(item, index, text, fmt, demo) {
  const row = document.createElement("li");
  const date = document.createElement("time");
  date.dateTime = item.published_at;
  date.textContent = fmt.day(item.published_at.slice(0, 10));
  const publisher = document.createElement("span");
  publisher.textContent = item.publisher === "BOK" ? text.bok : item.publisher;
  const title = document.createElement(demo ? "span" : "a");
  const label = text.releases[releaseTopic(item)];
  title.textContent = label ?? item.title;
  title.lang = label ? fmt.locale : item.language;
  date.id = "release-day-" + index;
  publisher.id = "publisher-" + index;
  const description = [publisher.id, date.id];
  if (!demo) {
    title.href = item.url;
    title.hreflang = item.language;
    if (label && item.publisher !== "BOK") title.title = item.title;
    title.rel = "noreferrer";
  }
  const details = document.createElement("div");
  details.append(title);
  if (item.later) {
    const marker = document.createElement("sup");
    marker.textContent = "*";
    marker.setAttribute("aria-hidden", "true");
    details.append(marker);
    description.push("week-note");
  }
  if (demo && item.later) row.setAttribute("aria-describedby", "week-note");
  if (!demo) title.setAttribute("aria-describedby", description.join(" "));
  row.append(date, publisher, details);
  return row;
}

export function renderWeekly(edition, state, text, fmt, today = perthDay()) {
  const current = previousWeek(today);
  const data = edition?.data;
  const demo = data?.origin === "fixture";
  const dates = data ? [data.week_start, data.week_end] : current;
  byId("week-dates").textContent = fmt.interval(...dates);
  const notes = [];
  const list = byId("releases");
  const summary = byId("week-move");
  const credit = byId("week-credit");
  const note = byId("week-note");
  const direction = byId("week-direction");
  direction.hidden = true;
  direction.textContent = "";
  note.hidden = true;
  note.textContent = "";
  list.replaceChildren();
  credit.replaceChildren();
  summary.hidden = true;
  if (!data) {
    notes.push(text[state]);
  } else {
    if (!demo && data.week_end < current[1]) notes.push(text.olderWeek);
    if (demo) notes.push(text.demoWeek);
    if (data.status === "empty") notes.push(text.noReleases);
    if (data.status === "partial") notes.push(text.partialWeek);
    if (!demo) notes.push(text.checked(fmt.date(data.verified_at.slice(0, 10))));
    const { before, after } = edition;
    summary.hidden = false;
    summary.textContent = before && after && before.date !== after.date
      ? text.weekMove(fmt.interval(before.date, after.date, true), fmt.signedWon(after.aud_krw - before.aud_krw))
      : text.noWeekMove;
    list.replaceChildren(...data.sources.map((source, i) => releaseRow(source, i, text, fmt, demo)));
    if (after && data.sources.some((item) => item.later)) {
      note.textContent = text.later(fmt.day(after.date));
      note.hidden = false;
    }
    const credits = [];
    if (!demo) {
      for (const item of data.sources) {
        if (item.publisher !== "BOK") credits.push(item.attribution.split(" · ")[0]);
      }
    }
    if (credits.length) {
      const licence = document.createElement("a");
      licence.href = LICENCE;
      licence.textContent = "CC BY 4.0";
      credit.append([...new Set(credits)].join(" · ") + " · ", licence);
    }
  }
  byId("week-state").textContent = notes.join(" · ");
  if (edition?.details) renderSupplement(edition, text, fmt);
}

// Add text in place so a late response cannot move keyboard focus off a link.
export function renderSupplement({ data, details }, text, fmt) {
  const direction = byId("week-direction");
  if (!direction.hidden) return;
  const language = fmt.locale.startsWith("ko") ? "ko" : "en";
  direction.textContent = details.direction[language];
  direction.hidden = false;
  const credit = byId("week-credit");
  const rows = byId("releases").children;
  data.sources.forEach((source, i) => {
    const item = details.items.find((entry) => entry.source_id === source.id);
    if (!item) return;
    const sentence = document.createElement("p");
    sentence.textContent = item.text[language];
    rows[i].children[2].append(sentence);
    const note = document.createElement("span");
    note.textContent = " · " + item.note[language];
    if (source.publisher === "RBA") {
      credit.querySelector("a").textContent = text.decisionCredit + " · CC BY 4.0";
    }
    credit.append(note);
  });
}
