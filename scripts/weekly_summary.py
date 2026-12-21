"""Generate offline bilingual text from one checked week. No model is used for releases."""

import argparse
import sys
from dataclasses import dataclass
from datetime import date, datetime
from math import isclose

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


@dataclass(frozen=True)
class Summary:
    edition: dict
    change: dict | None
    direction: Text | None
    events: tuple[Event, ...]
    omissions: dict[str, str]
    status: str


def direction(change: dict) -> Text:
    aud, krw = change["aud_return"], change["krw_return"]
    if abs(aud) < 1e-12:
        aud = 0
    if abs(krw) < 1e-12:
        krw = 0
    if not aud and not krw:
        return Text("두 통화 모두 미 달러 대비 변동이 없었습니다.",
                    "Both currencies were unchanged against the US dollar.")
    if aud * krw > 0:
        ko, en = ("강세", "strengthened") if aud > 0 else ("약세", "weakened")
        if isclose(aud, krw, rel_tol=1e-10):
            return Text(f"두 통화 모두 미 달러 대비 같은 폭으로 {ko}를 보였습니다.",
                        f"Both currencies {en} equally against the US dollar.")
        subject, name = (("호주 달러가", "the Australian dollar") if abs(aud) > abs(krw)
                         else ("원화가", "the won"))
        verb, past = ("올랐습니다", "rose") if aud > 0 else ("내렸습니다", "fell")
        return Text(f"두 통화 모두 미 달러 대비 {ko}였지만 {subject} 더 큰 폭으로 {verb}.",
                    f"Both currencies {en} against the US dollar, but {name} {past} further.")

    def words(value):
        if value == 0:
            return "보합", "was unchanged"
        return ("강세", "strengthened") if value > 0 else ("약세", "weakened")

    a, b = words(aud), words(krw)
    ending = "이었습니다" if krw == 0 else "였습니다"
    return Text(f"미 달러 대비 호주 달러는 {a[0]}, 원화는 {b[0]}{ending}.",
                f"Against the US dollar, the Australian dollar {a[1]} and the won {b[1]}.")


def decision(values: dict[str, str]) -> Text:
    target = values[facts.TARGET] + "%"
    if values["decision"] == "hold":
        return Text(f"기준금리 목표치를 {target}로 동결했습니다.", f"held its cash rate target at {target}.")
    up = values["decision"] == "raise"
    ko, en = ("인상", "raised") if up else ("인하", "lowered")
    points = values.get(facts.CHANGE)
    by, size = "", ""
    if points:
        count = abs(int(points))
        by = f" by {count} basis point" + ("s" if count != 1 else "")
        size = f"{count}bp "
    return Text(f"기준금리 목표치를 {target}로 {size}{ko}했습니다.", f"{en} its cash rate target{by} to {target}.")


def labour(values: dict[str, str], month: date, revision: str | None) -> Text:
    ko_label, en_label = {None: ("", ""), "revised": ("수정치 기준 ", "revised "),
                          "preliminary": ("잠정치 기준 ", "preliminary ")}[revision]
    rate = values[facts.RATE]
    level, change = int(values[facts.LEVEL]), int(values[facts.MOVEMENT])
    if change:
        ko, en = ("늘어난 ", "rose") if change > 0 else ("줄어든 ", "fell")
        count = f"{abs(change):,}"
        employment = f"전월보다 {count}명 {ko}{level:,}명"
        movement = f"{en} by {count} people from the previous month to {level:,}"
    else:
        employment = f"전월과 같은 {level:,}명"
        movement = f"was unchanged from the previous month at {level:,}"
    return Text(f"{month.year}년 {month.month}월 호주의 {ko_label}계절조정 실업률은 {rate}%, 취업자 수는 {employment}",
                f"Australia’s {en_label}seasonally adjusted unemployment rate was {rate}% in {month:%B %Y} "
                f"and employment {movement}")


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
    elif kind == "labour":
        flags = {row["revision"] for row in readings}
        if len(flags) != 1:
            return None
        month = facts.issue_month(item["url"])
        body = labour(values, month, flags.pop())
        sentence = Text(f"{ko_date} 호주 통계청 발표에 따르면 {body.ko}이었습니다.",
                        f"On {en_date}, the ABS reported that {body.en}.")
        credit = (f"Australian Bureau of Statistics · {facts.LABOUR} · {month:%B %Y} · {facts.CAPTION} · "
                  f"accessed {accessed} · translated and summarised · {brief.LICENCE}")
    else:
        return None
    return Event(item["id"], tuple(row["id"] for row in readings), sentence, credit)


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
