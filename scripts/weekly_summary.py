"""Generate offline bilingual text from one checked week. No model is used for releases."""

import argparse
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from . import analysis, brief, economic_facts as facts, evidence, summary_archive, weekly
from .public_rates import PERTH, ROOT
from .rates import Rates, parse_day


@dataclass(frozen=True)
class Text:
    ko: str
    en: str


@dataclass(frozen=True)
class Event:
    source_id: str
    fact_ids: tuple[str, ...]
    sentence: Text
    credit: str
    row: Text
    note: Text


@dataclass(frozen=True)
class Summary:
    edition: dict
    change: dict | None
    direction: Text | None
    events: tuple[Event, ...]
    omissions: dict[str, str]
    status: str


def direction(change: dict) -> Text:
    """Use currency returns against USD, including the inverse return for the won."""
    def move(value):
        if abs(value) < 1e-12:
            return "", "보합", "was unchanged"
        amount = f"{abs(value) * 100:.2f}%"
        ko, en = ("상승", "rose") if value > 0 else ("하락", "fell")
        if amount == "0.00%":
            return "0.01% 미만", ko, f"{en} less than 0.01%"
        return amount, ko, f"{en} {amount}"

    a, av, aud = move(change["aud_return"])
    k, kv, won = move(change["krw_return"])
    if not a and not k:
        return Text("두 통화 모두 미 달러 대비 변동이 없었습니다.",
                    "Both currencies were unchanged against the US dollar.")
    if av == kv:
        ko = f"호주 달러는 {a}, 원화는 {k} {kv}했습니다."
    else:
        first = f"{a} {av}했고" if a else "보합이었고"
        last = f"{k} {kv}했습니다" if k else "보합이었습니다"
        ko = f"호주 달러는 {first} 원화는 {last}."
    return Text(f"미 달러 대비 {ko}", f"Against the US dollar, the Australian dollar {aud} and the won {won}.")


def decision(values: dict[str, str], *, row=False) -> Text:
    target = values[facts.TARGET] + "%"
    if values["decision"] == "hold":
        en = "The cash rate target stayed" if row else "held its cash rate target"
        return Text(f"기준금리 목표치를 {target}로 동결했습니다.", f"{en} at {target}.")
    up = values["decision"] == "raise"
    ko, en = ("인상", "raised") if up else ("인하", "lowered")
    points = values.get(facts.CHANGE)
    by, size = "", ""
    if points:
        count = abs(int(points))
        by = f" by {count} basis point" + ("s" if count != 1 else "")
        size = f"{count}bp "
    subject = f"{en} its cash rate target"
    if row:
        subject = "The cash rate target rose" if up else "The cash rate target fell"
    return Text(f"기준금리 목표치를 {target}로 {size}{ko}했습니다.", f"{subject}{by} to {target}.")


def labour(values: dict[str, str], month: date, revision: str | None, *, row=False) -> Text:
    ko_label, en_label = {None: ("", ""), "revised": ("수정치 기준 ", "revised "),
                          "preliminary": ("잠정치 기준 ", "preliminary ")}[revision]
    rate = values[facts.RATE]
    change = int(values[facts.MOVEMENT])
    count = f"{abs(change):,}"
    en = "rose" if change > 0 else "fell"
    if row:
        previous = month.replace(day=1) - timedelta(days=1)
        ko = "늘었습니다" if change > 0 else "줄었습니다"
        people = f"보다 {count}명 {ko}" if change else "과 같았습니다"
        move = f"{en} by {count}" if change else "was unchanged"
        return Text(f"{month.month}월 호주의 {ko_label}계절조정 실업률은 {rate}%였으며, 취업자 수는 전월{people}.",
                    f"In {month:%B}, Australia’s {en_label}seasonally adjusted unemployment rate was {rate}% "
                    f"and employment {move} from {previous:%B}.")
    level = int(values[facts.LEVEL])
    if change:
        ko = "늘어난" if change > 0 else "줄어든"
        employment = f"전월보다 {count}명 {ko} {level:,}명"
        movement = f"{en} by {count} people from the previous month to {level:,}"
    else:
        employment = f"전월과 같은 {level:,}명"
        movement = f"was unchanged from the previous month at {level:,}"
    return Text(f"{month.year}년 {month.month}월 호주의 {ko_label}계절조정 실업률은 {rate}%, 취업자 수는 {employment}",
                f"Australia’s {en_label}seasonally adjusted unemployment rate was {rate}% in {month:%B %Y} "
                f"and employment {movement}")


def dashboard_row(source, values, revision, accessed):
    kind = facts.adapter(source)
    if kind == "decision":
        row = decision(values, row=True)
        note = Text("기준금리 목표치 이용 조건 · RBA 제5항", "Cash rate target terms · RBA section 5")
    elif kind == "labour":
        month = facts.issue_month(source["url"])
        row = labour(values, month, revision, row=True)
        day = parse_day(accessed)
        note = Text(f"주요 통계(계절조정) · {day.year}년 {day.month}월 {day.day}일 확인 · 번역 및 요약",
                    f"{facts.CAPTION} · accessed {day.day} {day:%b %Y} · translated and summarised")
    else:
        raise brief.NewsError("No approved release template.")
    return row, note


def event_for(item: dict, accessed: str) -> Event | None:
    """Only called on reconstructed v2 records. Never merge different revision labels."""
    readings = item["facts"]
    values = {row["indicator"]: row["value"] for row in readings}
    published = parse_day(item["published_at"][:10])
    ko_date = f"{published.month}월 {published.day}일"
    en_date = f"{published.day} {published:%B}"
    kind = facts.adapter(item)
    if kind == "decision":
        body = decision(values)
        sentence = Text(f"{ko_date} 호주중앙은행은 {body.ko}", f"On {en_date}, the RBA {body.en}")
        credit = item["attribution"] + " · Cash rate target · RBA section 5"
        row, note = dashboard_row(item, values, None, accessed)
    elif kind == "labour":
        flags = {row["revision"] for row in readings}
        if len(flags) != 1:
            return None
        month = facts.issue_month(item["url"])
        revision = flags.pop()
        body = labour(values, month, revision)
        sentence = Text(f"{ko_date} 호주 통계청 발표에 따르면 {body.ko}이었습니다.",
                        f"On {en_date}, the ABS reported that {body.en}.")
        credit = (f"Australian Bureau of Statistics · {facts.LABOUR} · {month:%B %Y} · {facts.CAPTION} · "
                  f"accessed {accessed} · translated and summarised · {brief.LICENCE}")
        row, note = dashboard_row(item, values, revision, accessed)
    else:
        return None
    return Event(item["id"], tuple(fact["id"] for fact in readings), sentence, credit, row, note)


def summarise(edition: dict, rates: Rates, raw: bytes | None, now: datetime, *, fixture=False) -> Summary:
    trusted = brief.validate(brief.encode(edition), rates, now, fixture=fixture, preview=True)
    start, end = trusted["rate_start"], trusted["rate_end"]
    change = None
    if start and end and start < end:
        change = analysis.movement(rates[parse_day(start)], rates[parse_day(end)])
    status = trusted["status"]
    records = {}
    if status == "complete":
        if not change:
            status = "missing comparison"
        elif raw is None:
            status = "missing evidence"
        else:
            try:
                data = evidence.validate(raw, trusted, rates, now, fixture=fixture)
                records = {item["id"]: item for item in data["sources"]}
                status = "verified"
            except (ValueError, OverflowError):
                status = "invalid evidence"
    events, omitted = [], {}
    for source in trusted["sources"]:
        key = source["id"]
        record = records.get(key)
        if source["later"]:
            omitted[key] = "subsequent context"
        elif source["publisher"] == "BOK":
            omitted[key] = "link only"
        elif record is None:
            omitted[key] = status
        elif record["status"] != "verified":
            omitted[key] = record["status"]
        elif event := event_for(record, data["accessed_on"]):
            events.append(event)
        else:
            omitted[key] = "ambiguous revision"
    return Summary(trusted, change, direction(change) if change else None, tuple(events), omitted, status)


def load(root, start: date, now: datetime):
    edition, rates, raw = summary_archive.inputs(root, start, now)
    return summarise(edition, rates, raw, now), rates


def sample(case="raise"):
    """Exercise the production validators using the two invented issue files."""
    edition, rates = evidence.sample()
    if case == "empty":
        edition = brief.edition(weekly.DEMO_TIME, rates, [], [], fixture=True)
    elif case == "partial":
        edition.update(status="partial", incomplete=["abs"])
    elif case == "holiday":
        rates.pop(parse_day(edition["rate_end"]))
        edition.update(rates_as_of=max(rates).isoformat(), rate_end=max(rates).isoformat())
    elif case == "labour":
        # Move the synthetic release and its HTML header together to before noon.
        edition["sources"][-1].update(published_at="2026-12-18T08:30:00+08:00", later=False)

    def read(source):
        body = evidence.example(source)
        if case == "hold":
            return body.replace(b"raise the cash rate target by 15&nbsp;basis points to",
                                b"leave the cash rate target unchanged at")
        if case == "cut":
            return body.replace(b"raise the cash rate", b"lower the cash rate")
        if case == "labour":
            return body.replace(b"16:30", b"11:30").replace(b"4:30pm", b"11:30am")
        return body

    meta, sources = evidence.context(edition, rates, weekly.DEMO_TIME, fixture=True)
    results = [evidence.inspect(s, read) for s in sources]
    data = evidence.bundle(meta, results, weekly.DEMO_TIME.date())
    if case == "invalid":
        data["digest"] = "invalid"
    return summarise(edition, rates, brief.encode(data), weekly.DEMO_TIME, fixture=True)


def signed(value: float, ko: bool):
    sign = "" if abs(value) < 0.005 else "−" if value < 0 else "+"
    number = f"{abs(value):,.2f}"
    return sign + (number + "원" if ko else "₩" + number)


def report(result: Summary):
    edition = result.edition
    print(f"{edition['week_start']} – {edition['week_end']} · {edition['origin']} · {result.status}")
    if result.change:
        print(f"Comparison {edition['rate_start']} → {edition['rate_end']} · per A$1")
        if edition["origin"] == "sources":
            from .rates import BNM_ATTRIBUTION, BNM_SOURCE_URL
            print(BNM_ATTRIBUTION, BNM_SOURCE_URL)
    else:
        print("No two distinct observations available.")
    for lang in ("ko", "en"):
        if result.change:
            a, k, net = [signed(result.change[key], lang == "ko")
                         for key in ("aud_contribution", "krw_contribution", "net")]
            print(f"{lang} · AUD {a} · KRW {k} · AUD/KRW {net}")
            print(getattr(result.direction, lang))
        for event in result.events:
            print(getattr(event.sentence, lang))
    credits = {event.source_id: event.credit for event in result.events}
    for source in edition["sources"]:
        key = source["id"]
        note = credits.get(key) or result.omissions[key]
        print(f"{source['published_at'][:10]} · {source['publisher']} · {source['title']} · {note}")
        if edition["origin"] == "sources":
            print(source["url"])
    print("External model requests: 0")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--preview", action="store_true", help="Read a closed week offline.")
    group.add_argument("--fixture", action="store_true", help="Replay invented evidence offline.")
    group.add_argument("--mock", action="store_true", help="Simulate a fixed synthetic trial offline.")
    group.add_argument("--owner-trial", action="store_true", help="Owner only. One paid synthetic trial.")
    parser.add_argument("--week", help="Perth Monday, YYYY-MM-DD.")
    args = parser.parse_args(argv)
    if args.preview != (args.week is not None):
        parser.error("Only --preview takes a required --week.")
    if args.mock or args.owner_trial:
        from . import summary_trial
        return summary_trial.main(mock=args.mock)
    try:
        if args.fixture:
            for case in ("raise", "hold", "cut", "labour", "partial", "invalid", "holiday", "empty"):
                print(f"Synthetic example · {case}")
                report(sample(case))
        else:
            report(load(ROOT, parse_day(args.week), datetime.now(PERTH))[0])
        return 0
    except (OSError, ValueError, OverflowError):
        print("No matching validated edition. External model requests: 0", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
