"""Read a decision paragraph or national labour table in memory, without network access."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

from . import news_sources as news
from .news_sources import NewsError, SYDNEY

DECISION = "Statement by the Monetary Policy Board: Monetary Policy Decision"
LABOUR = "Labour Force, Australia"
SERIES = news.ABS + "/statistics/labour/employment-and-unemployment/labour-force-australia/"
CAPTION = "Key statistics - Seasonally adjusted"
EMPLOYED = "Employed people"
UNEMPLOYMENT = "Unemployment rate"
MONTHLY = "Monthly change"
TARGET = "cash_rate_target"
CHANGE = "cash_rate_change"
RATE = "unemployment_rate"
LEVEL = "employment"
MOVEMENT = "employment_monthly_change"


def require(condition):
    if not condition:
        raise NewsError("Ambiguous publication.")


def one(items):
    values = list(items)
    require(len(values) == 1)
    return values[0]


def adapter(source: dict) -> str:
    """The dated issue and the weekly subject must agree before any request."""
    publisher, title, url = (source[k] for k in ("publisher", "title", "url"))
    if publisher == "BOK":
        return "link_only"
    if publisher not in ("ABS", "RBA") or news.canonical(publisher.lower(), url) != url:
        raise NewsError("Invalid publication.")
    if publisher == "RBA" and title == DECISION:
        return "decision"
    if publisher == "ABS" and title == LABOUR and url.startswith(SERIES):
        if re.fullmatch(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)-[0-9]{4}", url[len(SERIES):]):
            return "labour"
    return "unsupported"


class Document(HTMLParser):
    """Build a bounded, non-executing tree. Never resolve external references."""

    VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
    IGNORE = frozenset("script style noscript nav template svg footer aside iframe".split())

    def __init__(self, raw: bytes):
        super().__init__()
        require(isinstance(raw, bytes) and 0 < len(raw) <= news.LIMIT and b"\0" not in raw)
        self.tree = ET.TreeBuilder()
        self.tree.start("document", {})
        self.tags = []
        self.nodes = 0
        self.ignored = None
        try:
            self.feed(raw.decode("utf-8-sig"))
            self.close()
            require(not self.tags)
            self.tree.end("document")
            self.root = self.tree.close()
        except (ValueError, AssertionError, RecursionError, OverflowError):
            raise NewsError("Invalid publication markup.") from None
        html = one(self.root)
        require(html.tag == "html")
        head = one(html.findall("head"))
        self.body = one(html.findall("body"))
        self.heading = one(self.body.iter("h1"))
        self.canonical = one(e.get("href") for e in head.iter("link") if e.get("rel") == "canonical")
        require(all(e.get("content") == self.canonical for e in head.iter("meta") if e.get("property") == "og:url"))

    def handle_starttag(self, tag, attrs):
        self.nodes += 1
        require(len(self.tags) < 100 and self.nodes <= 50_000)
        fields = {k: v or "" for k, v in attrs}
        require(not (tag == "input" and fields.get("type", "").lower() == "password"))
        require(not (tag == "meta" and fields.get("http-equiv", "").lower() == "refresh"))
        if tag not in self.VOID:
            self.tags.append(tag)
        if self.ignored is not None:
            return
        if tag in self.IGNORE or "hidden" in fields or fields.get("aria-hidden") == "true":
            # Never join two fragments of a number across discarded markup.
            self.tree.data(" ")
            if tag not in self.VOID:
                self.ignored = len(self.tags)
            return
        require(len(fields) == len(attrs))
        self.tree.start(tag, fields)
        if tag in self.VOID:
            self.tree.end(tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        require(self.tags and self.tags[-1] == tag)
        if self.ignored is None:
            self.tree.end(tag)
        elif self.ignored == len(self.tags):
            self.ignored = None
        self.tags.pop()

    def handle_data(self, data):
        if self.ignored is None:
            self.tree.data(data)

    def meta(self, key):
        return one(e.get("content") for e in self.root.iter("meta") if key in (e.get("name"), e.get("property")))


def text(node):
    return " ".join("".join(node.itertext()).split())


def plain(node):
    require(not len(node) and not node.get("style"))
    return text(node)


@dataclass(frozen=True)
class Reading:
    value: str
    revision: str | None = None


def decision(doc: Document, url: str):
    year, filename = url.split("/")[-2:]
    slug = filename.removesuffix(".html")
    page = one(e for e in doc.body.iter("div") if "page-media-release" in e.get("class", "").split())
    require(doc.canonical == url and page.get("id", slug) == slug)
    require(one(page.iter("h1")) is doc.heading)
    require(plain(one(doc.heading.findall(".//*[@itemprop='headline']"))) == DECISION)
    issue = one(page.findall(".//*[@itemprop='issueNumber']"))
    require(plain(issue) == year + "-" + slug.split("-")[-1])
    published = one(page.findall(".//time[@itemprop='datePublished']"))
    stamp = published.get("datetime", "")
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", stamp):
        instant = day = date.fromisoformat(stamp)
    else:
        instant = news.publication(stamp, "rba")
        day = instant.astimezone(SYDNEY).date()
        require(datetime.fromisoformat(stamp).utcoffset() == instant.astimezone(SYDNEY).utcoffset())
    require(str(day.year) == year and plain(published) == day.strftime("%-d %B %Y"))

    body = one(page.findall(".//div[@itemprop='text']"))
    # The header supplies the calendar day. The opening decision must tie the meeting to it.
    elements = list(page.iter())
    require(elements.index(published) < elements.index(body))
    require("rss-mr-content" in body.get("class", "").split() and len(body) and body[0].tag == "p")
    require(not (body.text or "").strip())
    # Only the opening decision counts. Later paragraphs may describe another vote.
    sentence = plain(body[0])
    prefix = r"At its meeting today, the (?:Monetary Policy )?Board decided to "
    hold = re.fullmatch(prefix + r"leave the cash rate target unchanged at ([0-9.]+) per cent\.", sentence)
    move = re.fullmatch(prefix + r"(increase|raise|lower|reduce|cut) the cash rate target"
                        r"(?: by ([0-9]+) basis points?)? to ([0-9.]+) per cent\.", sentence)
    if hold:
        # Only an explicit hold establishes a zero change.
        action, target, points = "hold", hold[1], "0"
    else:
        require(move)
        action = "raise" if move[1] in ("raise", "increase") else "cut"
        target = move[3]
        points = (("+" if action == "raise" else "-") + move[2]) if move[2] else None
    values = {"decision_date": Reading(day.isoformat()), "decision": Reading(action), TARGET: Reading(target)}
    if points is not None:
        values[CHANGE] = Reading(points)
    return instant, values


def marked(value):
    """Only carry explicit revision labels from the selected header, row or cell."""
    match = re.fullmatch(r"(.+?)\s*\((preliminary|revised)\)", value, re.I)
    return (match[1], match[2].lower()) if match else (value, None)


def people(value: str, *, signed=False) -> str:
    value = value.replace("−", "-")
    # Accept one grouping convention throughout the number.
    match = re.fullmatch(r"([+-]?)(?:0|[1-9][0-9]{0,8}|[1-9][0-9]{0,2}([, ])[0-9]{3}(?:\2[0-9]{3})?)", value)
    require(match and (signed or not match[1]))
    number = int(value.replace(",", "").replace(" ", ""))
    require(number != 0 or not match[1])
    return f"{number:+d}" if signed and number else str(number)


def issue_month(url):
    return datetime.strptime(url.removeprefix(SERIES), "%b-%Y").date()


def field(doc, label):
    pairs = (e for e in doc.body.iter("div") if "field__label" in e.get("class", "").split() and text(e) == label)
    key = one(pairs)
    parent = one(e for e in doc.body.iter() if key in e)
    return plain(one(e for e in parent if "field__item" in e.get("class", "").split()))


def national_table(doc):
    tables = []
    heading = ""
    for element in doc.body.iter():
        if element.tag in ("h2", "h3", "h4", "h5", "h6"):
            heading = text(element) if element.tag == "h2" else ""
        if element.tag == "table" and heading == "Main features":
            for caption in element.findall("caption"):
                name, revision = marked(text(caption))
                if name == CAPTION:
                    require(len(element.findall("caption")) == 1 and not len(caption))
                    tables.append((element, revision))
    return one(tables)


def labour(doc: Document, url: str):
    month = issue_month(url)
    # The dated page can advertise the moving alias. Never request that alias.
    require(doc.canonical in (url, SERIES + "latest-release") and plain(doc.heading) == LABOUR)
    require(doc.meta("og:site_name") == "Australian Bureau of Statistics")
    period = month.strftime("%B %Y")
    require(doc.meta("dcterms.temporal") == field(doc, "Reference period") == period)
    release = field(doc, "Release date and time")
    local = datetime.strptime(release.rpartition(" ")[0], "%d/%m/%Y %I:%M%p").replace(tzinfo=SYDNEY)
    require(release.endswith(" " + local.tzname()) and local.date().replace(day=1) > month)
    require(field(doc, "Released") == local.strftime("%d/%m/%Y"))
    require(doc.meta("dcterms.issued") == local.strftime("%a, %d/%m/%Y - %H:%M"))

    table, revision = national_table(doc)
    require([child.tag for child in table] == ["caption", "thead", "tbody"])
    header = one(table[1])
    require(header.tag == "tr" and all(c.tag == "th" and c.get("scope") == "col" for c in header))
    require(not any("colspan" in e.attrib or "rowspan" in e.attrib for e in table.iter()))
    columns = [marked(plain(cell)) for cell in header]
    names = [name for name, _ in columns]
    current = month.strftime("%b-%y")
    previous = (month - timedelta(days=1)).strftime("%b-%y")
    require(names and names[0] == "" and previous in names and current in names and MONTHLY in names
            and len(set(names)) == len(names))
    level, change = names.index(current), names.index(MONTHLY)
    rows = {}
    for row in table[2]:
        require(row.tag == "tr" and len(row) == len(names) and row[0].tag == "th"
                and row[0].get("scope") == "row" and all(c.tag == "td" for c in row[1:]))
        label, flag = marked(plain(row[0]))
        require(label not in rows)
        rows[label] = row, flag

    def read(label, index):
        require(label in rows)
        row, row_flag = rows[label]
        value, cell_flag = marked(plain(row[index]))
        flags = {revision, row_flag, cell_flag, columns[index][1], columns[level][1]} - {None}
        require(len(flags) <= 1)
        if label == UNEMPLOYMENT:
            require(value.endswith("%"))
            value = value[:-1].rstrip()
        else:
            value = people(value, signed=index == change)
        return Reading(value, next(iter(flags), None))

    return local.astimezone(news.PERTH), {
        RATE: read(UNEMPLOYMENT, level), LEVEL: read(EMPLOYED, level), MOVEMENT: read(EMPLOYED, change),
    }


def check_values(kind, period, values, *, display=False):
    """Validate the same constrained vocabulary on extraction and offline replay."""
    require(all(isinstance(v.value, str) and v.revision in (None, "preliminary", "revised")
                for v in values.values()))
    if kind == "decision":
        keys = {"decision_date", "decision", TARGET}
        require(set(values) in (keys, keys | {CHANGE}) and not any(v.revision for v in values.values()))
        require(values["decision_date"].value == period)
        action = values["decision"].value
        require(action in ("hold", "raise", "cut"))
        if action == "hold":
            require(values.get(CHANGE) == Reading("0"))
        elif CHANGE in values:
            points = values[CHANGE].value
            require(re.fullmatch(r"[+-][1-9][0-9]{0,3}", points) and (points[0] == "+") == (action == "raise"))
        percentage = values[TARGET].value
    else:
        expected = {RATE, MOVEMENT} if display else {RATE, LEVEL, MOVEMENT}
        require(kind == "labour" and set(values) == expected)
        require(re.fullmatch(r"0|[+-][1-9][0-9]{0,8}", values[MOVEMENT].value))
        if not display:
            require(re.fullmatch(r"[1-9][0-9]{0,8}", values[LEVEL].value))
            require(int(values[LEVEL].value) > int(values[MOVEMENT].value))
        percentage = values[RATE].value
    require(re.fullmatch(r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,4})?", percentage)
            and Decimal(percentage) <= 100)


def extract(source: dict, raw: bytes, expected: date) -> tuple[date, dict[str, Reading]]:
    """A date-only expectation is for standalone probes. Editions require an exact instant."""
    kind = adapter(source)
    require(kind in ("decision", "labour"))
    parser = decision if kind == "decision" else labour
    when, values = parser(Document(raw), source["url"])
    day = when.astimezone(SYDNEY).date() if isinstance(when, datetime) else when
    require(when == expected if isinstance(expected, datetime) else day == expected)
    period = day.isoformat() if kind == "decision" else issue_month(source["url"]).strftime("%Y-%m")
    check_values(kind, period, values)
    return when, values
