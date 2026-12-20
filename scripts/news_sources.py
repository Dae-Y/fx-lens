"""Read only the official release indexes. Article links are for readers."""

import ipaddress
import re
import socket
import ssl
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from time import monotonic
from urllib.parse import parse_qsl, urljoin, urlsplit
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from .key_guard import SECRET
from .public_rates import PERTH

RBA = "https://www.rba.gov.au"
SYDNEY = ZoneInfo("Australia/Sydney")
BOK = "https://www.bok.or.kr"
ABS = "https://www.abs.gov.au"
BOARDS = {"policy": ("P0000559", "200690"), "statistics": ("B0000501", "201264")}
FEEDS = {
    "rba": RBA + "/rss/rss-cb-media-releases.xml",
    **{name: f"{BOK}/portal/bbs/{board}/news.rss?menuNo={menu}" for name, (board, menu) in BOARDS.items()},
    "abs": ABS + "/release-calendar/latest-releases",
}
PAGES = 4
LIMIT = 1024 * 1024
# Match titles in memory. Only our own short labels can leave the BOK reader.
LABELS = {
    "policy": {
        "금통위 의사록": r"(?:금융통화위원회|금통위).*의사록",
        "통화정책 결정": r"통화정책방향(?:\s*(?:결정|\(|$))|기준금리\s*결정",
        "기준금리": r"기준금리",
        "통화정책 자료": None,
    },
    "statistics": {
        "국제수지": r"국제수지",
        "국민소득": r"국민소득",
        "수출입물가": r"수출입물가",
        "통화량과 유동성": r"통화\s*및\s*유동성",
        "경제통계 자료": None,
    },
}
ADMIN = re.compile(r"공표\s*(?:계획|일정)|발표\s*(?:계획|일정)|회의\s*일정|"
                   r"\b(?:appointments?|release calendar|publication schedule)\b", re.I)
TOPIC = re.compile(
    r"\b(?:monetary policy|cash rate|interest rates?|inflation|consumer price\w*|producer price\w*|"
    r"prices?|cpi|wages?|employment|unemployment|jobs|job-holders|labour force|trade|exports?|imports?|"
    r"semiconductors?|foreign (?:investment|flows?)|china|chinese|iron ore|exchange rates?|"
    r"us dollar|usd|federal reserve|fed funds|balance of payments)\b|"
    r"통화정책|통화신용|기준금리|금리|물가|고용|실업|취업|수출|수입|무역|반도체|"
    r"외국인|증권투자|자본유출입|국제수지|경상수지|중국|철광석|환율|달러|미 연준|연방준비", re.I)
UNSAFE = re.compile(r"[<>\\@]|://|www\.|(?:javascript|data|mailto):|sourceMappingURL|data/private/|"
                    r"(?:api[_ -]?key|token|password|authorization)\s*[:=]|"
                    r"gh[pousr]_|github_pat_|-----BEGIN|[a-zA-Z0-9_-]{40,}", re.I)


class NewsError(ValueError):
    """Report only a fixed diagnostic, never feed text or HTTP exception details."""


@dataclass(frozen=True)
class Release:
    publisher: str
    published: datetime
    title: str
    url: str

    @property
    def identity(self):
        # BOK can list the same article on two boards.
        if self.publisher == "BOK":
            return "BOK:" + self.url.partition("nttId=")[2].partition("&")[0]
        return self.url


@dataclass
class Page:
    dates: list[datetime]
    releases: list[Release]
    damaged: bool = False
    next_link: str = ""
    excluded: list[tuple[datetime, str]] = field(default_factory=list)
    media: list[tuple[datetime, str]] = field(default_factory=list)
    date_only: list[date] = field(default_factory=list)
    listing: list[tuple[str, datetime | date]] = field(default_factory=list)
    identified: bool = False
    fresh_at: datetime | None = None


@dataclass(frozen=True)
class Retrieval:
    """Keep HTTP evidence in memory. A byte-only reader cannot certify a quiet week."""
    body: bytes = field(repr=False)
    fetched_at: datetime
    http_date: str
    age: str = "0"
    stale: bool = False
    max_age: int = 60

    def fresh_at(self) -> datetime | None:
        if self.stale or not isinstance(self.age, str) or not re.fullmatch(r"[0-9]{1,3}", self.age):
            return None
        try:
            sent = parsedate_to_datetime(self.http_date)
            apparent_age = (self.fetched_at - sent).total_seconds()
            if (sent.tzinfo != timezone.utc or format_datetime(sent, usegmt=True) != self.http_date
                    or not -5 <= apparent_age <= 60
                    or max(int(apparent_age), int(self.age)) > self.max_age):
                return None
            return min(sent, self.fetched_at - timedelta(seconds=int(self.age)))
        except (ValueError, TypeError, OverflowError):
            return None


def endpoint(feed: str, page: int = 0) -> str:
    if type(page) is not int:
        raise NewsError("Invalid page.")
    if feed == "archive" and 1000 <= page <= 9999:
        return f"{RBA}/media-releases/{page}/"
    if feed == "latest" and page == 0:
        return RBA + "/media-releases/"
    if feed not in FEEDS or not 0 <= page < PAGES or (page and feed != "abs"):
        raise NewsError("Unknown feed.")
    return FEEDS[feed] + (f"?page={page}" if page else "")


class PublicConnection(HTTPSConnection):
    def connect(self):
        # Connect to the checked address itself. Keep the original name for TLS.
        answers = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        if not answers or any(not ipaddress.ip_address(a[4][0]).is_global
                              or ipaddress.ip_address(a[4][0]).is_multicast for a in answers):
            raise NewsError("Non-public feed destination.")
        address = answers[0][4][0]
        with socket.create_connection((address, 443), timeout=self.timeout) as connection:
            self.sock = ssl.create_default_context().wrap_socket(connection, server_hostname=self.host)


def read_body(response, deadline: float) -> bytes:
    """Bound both declared and streamed lengths, including chunked responses."""
    if response.status != 200 or response.getheader("Content-Encoding", "identity") != "identity":
        raise NewsError("Response unavailable.")
    size = response.getheader("Content-Length")
    if size is not None and (not re.fullmatch(r"[0-9]{1,8}", size) or int(size) > LIMIT):
        raise NewsError("Invalid response size.")
    data = bytearray()
    while block := response.read1(65536):
        if len(data) + len(block) > LIMIT or monotonic() > deadline:
            raise NewsError("Response limit reached.")
        data.extend(block)
    if monotonic() > deadline or size and len(data) != int(size):
        raise NewsError("Incomplete response.")
    return bytes(data)


def fetch(feed: str, page: int = 0, *, clock=None) -> bytes | Retrieval:
    """Two attempts, including redirects. Never accept a URL from an article."""
    target = endpoint(feed, page)
    revalidate = feed in ("rba", "archive", "latest")
    url = target
    deadline = monotonic() + 18
    for _ in range(2):
        # Only the first ABS page has a known equivalent URL.
        if url != target and not (target == FEEDS["abs"] and url == target + "?page=0"):
            raise NewsError("Unexpected feed redirect.")
        parts = urlsplit(url)
        conn = PublicConnection(parts.hostname, timeout=6)
        try:
            headers = {"User-Agent": "FX-Lens/1.0 (weekly release links)", "Accept-Encoding": "identity"}
            if revalidate:
                headers["Cache-Control"] = "no-cache"
            conn.request("GET", url.removeprefix("https://" + parts.netloc), headers=headers)
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                if revalidate:
                    raise NewsError("Unexpected RBA redirect.")
                location = response.getheader("Location", "")
                if not location or location.startswith("//") or re.search(r"[\s\\#@]", location):
                    raise NewsError("Unsafe redirect.")
                url = urljoin(url, location)
                continue
            if response.status in (502, 503, 504):
                continue
            data = read_body(response, deadline)
            if revalidate:
                media = response.getheader("Content-Type", "").split(";")[0].strip().lower()
                allowed = ("text/xml", "application/xml", "application/rdf+xml", "application/rss+xml")
                if media not in (allowed if feed == "rba" else ("text/html",)):
                    raise NewsError("Unexpected index format.")
                cache = " ".join(response.getheader(k, "") for k in ("X-Cache", "CF-Cache-Status", "Cache-Status"))
                stale = bool(response.getheader("Warning") or re.search(r"stale|updating|expired", cache, re.I))
                lifetimes = re.findall(r"\b(?:max-age|s-maxage)\s*=\s*([0-9]{1,10})\b",
                                       response.getheader("Cache-Control", ""), re.I)
                limit = min([60, *(max(0, int(n) - 1) for n in lifetimes)])
                return Retrieval(data, (clock or datetime.now)(PERTH),
                                 response.getheader("Date", ""), response.getheader("Age", "0"), stale, limit)
            return data
        except TimeoutError:
            break
        except (OSError, HTTPException):
            if monotonic() >= deadline:
                break
        finally:
            conn.close()
    raise NewsError("Could not read the feed.")


def clean_title(value: str) -> str:
    if (not isinstance(value, str) or not 1 <= len(value) <= 180 or UNSAFE.search(value)
            or any(unicodedata.category(c).startswith("C") for c in value)
            or SECRET.search(value.encode("utf-8"))):
        raise NewsError("Invalid title.")
    text = " ".join(value.split())
    if not text:
        raise NewsError("Empty title.")
    return text


def canonical(feed: str, value: str, *, year: int | None = None) -> str:
    """Keep only reviewed destination shapes, with the board's own menu number."""
    if (not isinstance(value, str) or len(value) > 600 or not re.fullmatch(r"[!-~]+", value)
            or "\\" in value or value.startswith("//")):
        raise NewsError("Unsafe link.")
    if feed in ("archive", "latest"):
        if ".." in value.split("/") or (urlsplit(value).scheme and not value.startswith(RBA + "/")):
            raise NewsError("Invalid archive reference.")
        base = endpoint(feed, year if feed == "archive" else 0)
        value = urljoin(base, value)
        if not value.startswith(base):
            raise NewsError("Unexpected archive year.")
        feed = "rba"
    if feed in ("abs", "media") and value.startswith("/"):
        value = ABS + value
    parts = urlsplit(value)
    expected = BOK if feed in BOARDS else RBA if feed == "rba" else ABS
    if (not value.startswith(expected + "/") or parts.scheme != "https" or "%" in parts.path
            or SECRET.search(parts.path.encode())):
        raise NewsError("Unknown destination.")
    params = {}
    for key, val in parse_qsl(parts.query, strict_parsing=True, keep_blank_values=True, max_num_fields=12):
        if key.lower().startswith("utm_") or key in ("fbclid", "gclid"):
            continue
        if key in params or key not in ("nttId", "menuNo"):
            raise NewsError("Unexpected link parameter.")
        params[key] = val
    path = parts.path
    if feed in BOARDS:
        board, menu = BOARDS[feed]
        if (path == f"/portal/bbs/{board}/view.do" and params.get("menuNo", menu) == menu
                and re.fullmatch("[1-9][0-9]{0,11}", params.get("nttId", ""))):
            return f"{BOK}{path}?nttId={params['nttId']}&menuNo={menu}"
    elif not params:
        if feed == "rba" and re.fullmatch(r"/media-releases/[0-9]{2}([0-9]{2})/mr-\1-[0-9]{1,3}\.html", path):
            return RBA + path
        if (feed == "abs" and len(path) <= 250 and not path.endswith("/latest-release")
                and re.fullmatch(r"/statistics/(?:economy|labour|industry)(?:/[a-z0-9-]+){2,6}", path)):
            return ABS + path
        if feed == "media" and re.fullmatch(r"/media-centre/media-releases/[a-z0-9-]{1,200}", path):
            return ABS + path
    raise NewsError("Unsupported article link.")


def publication(value: str, feed: str) -> datetime:
    if not re.search(r"(?:Z|[+-](?:[01][0-9]|2[0-3]):?[0-5][0-9])$", value):
        raise NewsError("Invalid offset.")
    if feed in BOARDS and re.fullmatch(
            r"[A-Z][a-z]{2}, [0-9]{1,2} [A-Z][a-z]{2} [0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2} [+-][0-9]{4}", value):
        instant = parsedate_to_datetime(value)
    elif re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2})?(?:Z|[+-][0-9]{2}:[0-9]{2})", value):
        instant = datetime.fromisoformat(value)
    else:
        raise NewsError("Missing publication time or offset.")
    if instant.tzinfo is None or value.endswith("-00:00"):
        raise NewsError("Unknown publication offset.")
    return instant.astimezone(PERTH)


def abs_issue(item: Release) -> str:
    """Match the calendar's series and reference month, independent of release time."""
    period = item.url.rsplit("/", 1)[-1]
    if re.fullmatch(r"[a-z]{3}-\d{4}", period):
        try:
            period = datetime.strptime(period, "%b-%Y").strftime("%B %Y")
        except ValueError:
            return ""
    return f"{item.title}, {period}".casefold()


def bok_label(feed: str, title: str) -> str | None:
    for label, pattern in LABELS[feed].items():
        if pattern is None:
            return label if TOPIC.search(title) else None
        if re.search(pattern, title):
            return label
    return None


def add_item(page: Page, feed: str, stamp: str, title: str, link: str, *, year=None):
    try:
        when = publication(stamp, feed)
        title = clean_title(title)
        if feed in ("rba", "archive", "latest"):
            # Keep administrative entries until RSS and archive times have been reconciled.
            url = canonical(feed, link, year=year)
            if (int(url.split("/")[-2]) != when.astimezone(SYDNEY).year
                    or feed in ("archive", "latest") and not stamp.startswith(url.split("/")[-2] + "-")):
                raise NewsError("Unexpected publication year.")
            page.releases.append(Release("RBA", when, title, url))
            page.listing.append((url, when))
        elif ADMIN.search(title):
            page.excluded.append((when, "calendar"))
        elif feed in BOARDS:
            label = bok_label(feed, title)
            if label:
                page.releases.append(Release("BOK", when, label, canonical(feed, link)))
            else:
                page.excluded.append((when, "off-topic"))
        elif TOPIC.search(title):
            page.releases.append(Release("ABS", when, title, canonical(feed, link)))
        else:
            page.excluded.append((when, "off-topic"))
        page.dates.append(when)
    except (ValueError, OverflowError):
        page.damaged = True


def xml_page(feed: str, text: str) -> Page:
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.I) or "\0" in text:
        raise NewsError("Unsupported XML declaration.")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise NewsError("Invalid XML.") from None
    if feed == "rba" and root.tag == "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}RDF":
        ns = "{http://purl.org/rss/1.0/}"
        items = root.findall(ns + "item")
        date_key = "{http://purl.org/dc/elements/1.1/}date"
    elif feed in BOARDS and root.tag == "rss" and root.find("channel") is not None:
        ns = ""
        items = root.findall("channel/item")
        date_key = "pubDate"
    else:
        raise NewsError("Unexpected feed structure.")
    if len(items) > 300:
        raise NewsError("Too many entries.")
    page = Page([], [])
    for item in items:
        fields = [item.findall(key) for key in (date_key, ns + "title", ns + "link")]
        if any(len(nodes) != 1 or len(nodes[0]) for nodes in fields):
            page.damaged = True
            continue
        add_item(page, feed, *((nodes[0].text or "").strip() for nodes in fields))
        if feed == "rba" and not page.damaged:
            about = item.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about")
            if about and canonical("rba", about) != page.releases[-1].url:
                page.damaged = True
    if feed == "rba":
        rdf = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
        sequence = root.findall(f"{ns}channel/{ns}items/{rdf}Seq/{rdf}li")
        if sequence and [canonical("rba", li.get(rdf + "resource")) for li in sequence] != [
                item.url for item in page.releases]:
            page.damaged = True
    return page


class Archive(HTMLParser):
    """Read annual and latest lists. Only a complete, identified list can confirm silence."""

    def __init__(self, year: int):
        super().__init__()
        self.year = year
        self.index_name = "archive" if year else "latest"
        self.page = Page([], [])
        self.depth = 0
        self.heading = None
        self.headings = []
        self.canonicals = []
        self.lists = 0
        self.outside = False
        self.opened = False
        self.closed = False
        self.list_tags = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "html":
            self.page.damaged |= self.opened
            self.opened = True
        self.page.damaged |= self.closed
        if tag == "h1":
            self.heading = ""
        if tag == "link" and "canonical" in (fields.get("rel") or "").split():
            self.page.damaged |= len(fields) != len(attrs)
            self.canonicals.append(fields.get("href"))
        listing = tag == "div" and "list-articles" in (fields.get("class") or "").split()
        if listing:
            self.lists += 1
        if (listing or self.list_tags) and tag not in ("br", "img", "meta", "link", "hr"):
            self.list_tags.append(tag)
            if len(self.list_tags) > 32:
                raise NewsError("Excessive listing depth.")
        if tag == "article":
            if self.depth:
                raise NewsError("Nested archive article.")
            self.depth = 1
            self.outside |= not self.list_tags
            self.link = self.title = self.stamp = self.issue = ""
            self.headline = self.date = self.name = None
            self.identifier = fields.get("id")
            self.invalid = len(fields) != len(attrs)
            return
        if not self.depth:
            return
        prop = fields.get("itemprop")
        self.invalid |= len(fields) != len(attrs)
        if self.headline and tag not in ("cite", "em", "strong"):
            self.invalid = True
        if tag == "a":
            self.invalid |= bool(self.link)
            self.link = fields.get("href") or ""
        if prop == "headline":
            self.invalid |= bool(self.title or self.headline)
            self.headline = tag
        if prop == "datePublished":
            self.invalid |= bool(self.stamp or self.date)
            self.date = tag
        if prop == "name":
            self.invalid |= bool(self.issue or self.name)
            self.name = tag
        if tag == "time" and self.date:
            self.invalid |= bool(self.stamp)
            self.stamp = fields.get("datetime") or ""

    def handle_data(self, data):
        if self.heading is not None:
            self.heading += data
        if self.depth and self.headline:
            self.title += data
        if self.depth and self.name:
            self.issue += data

    def handle_endtag(self, tag):
        if self.list_tags and tag not in ("br", "img", "meta", "link", "hr"):
            self.page.damaged |= self.list_tags.pop() != tag
        if tag == "h1" and self.heading is not None:
            self.headings.append(" ".join(self.heading.split()))
            self.heading = None
        if tag == "html":
            self.closed = True
        if not self.depth:
            return
        if tag == self.headline:
            self.headline = None
        if tag == self.date:
            self.date = None
        if tag == self.name:
            self.name = None
        if tag == "article":
            self.depth = 0
            try:
                url = canonical(self.index_name, self.link, year=self.year)
                year, slug = url.split("/")[-2:]
                issue = f"{year}-{slug[:-5].split('-')[-1]}"
                if (self.invalid or self.headline or self.date or self.name
                        or self.identifier is not None and self.identifier != slug[:-5]
                        or self.issue and " ".join(self.issue.split()) not in
                        ("Media Release " + issue, "Statement " + issue)):
                    raise NewsError("Conflicting release details.")
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.stamp):
                    # A Sydney calendar date is not a timestamp.
                    day = date.fromisoformat(self.stamp)
                    if day.year != int(year):
                        raise NewsError("Unexpected release year.")
                    self.page.date_only.append(day)
                    self.page.listing.append((url, day))
                else:
                    add_item(self.page, self.index_name, self.stamp, self.title.strip(), url, year=self.year)
            except ValueError:
                self.page.damaged = True

    def close(self):
        super().close()
        expected = f"Media Releases {self.year}" if self.year else "Latest Media Releases"
        self.page.identified = (self.headings == [expected] and self.opened and self.closed and self.lists == 1
                                and not self.list_tags and not self.outside
                                and self.canonicals in ([], [endpoint(self.index_name, self.year)]))
        if self.lists or self.headings or self.canonicals:
            self.page.damaged |= not self.page.identified


class Calendar(HTMLParser):
    """Only read the first heading link and machine timestamp inside an ABS row."""

    def __init__(self):
        super().__init__()
        self.page = Page([], [])
        self.depth = 0
        self.heading = self.anchor = self.reference = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        classes = fields.get("class") or ""
        if not self.depth:
            if tag == "a" and "next" in (fields.get("rel") or "").split():
                self.page.damaged |= bool(self.page.next_link) or len(fields) != len(attrs)
                self.page.next_link = fields.get("href") or ""
                self.page.damaged |= not self.page.next_link
            if tag == "div" and "views-row" in classes.split():
                self.depth = 1
                self.stamp = self.link = self.title = self.subject = ""
                self.invalid = self.updated = False
            return
        if tag == "div":
            self.depth += 1
            if "views-field-field-abs-topic-releases" in classes.split():
                self.reference = self.depth
        if tag == "time":
            self.invalid |= bool(self.stamp) or len(fields) != len(attrs)
            self.stamp = fields.get("datetime") or ""
        if tag == "h3":
            self.heading = True
        elif tag == "a" and self.heading:
            self.invalid |= bool(self.link) or len(fields) != len(attrs)
            self.anchor = True
            self.link = fields.get("href") or ""
        elif self.anchor:
            self.invalid = True

    def handle_data(self, data):
        if self.depth:
            if self.anchor:
                self.title += data
            elif self.reference:
                self.subject += data
            elif "Updated information" in data:
                self.updated = True

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "a":
            self.anchor = False
        if tag == "h3":
            self.heading = False
        if tag != "div":
            return
        if self.depth == self.reference:
            self.reference = False
        self.depth -= 1
        if self.depth:
            return
        if self.invalid or self.anchor or self.heading:
            self.page.damaged = True
        elif self.updated or self.link.startswith(("/statistics/microdata-tablebuilder/", "/articles/")):
            try:
                when = publication(self.stamp, "abs")
                self.page.dates.append(when)
                self.page.excluded.append((when, "update" if self.updated else "non-statistical"))
            except (ValueError, OverflowError):
                self.page.damaged = True
        elif self.link.startswith(("/media-centre/", ABS + "/media-centre/")):
            try:
                when = publication(self.stamp, "abs")
                canonical("media", self.link)
                self.page.dates.append(when)
                self.page.media.append((when, " ".join(self.subject.casefold().split())))
            except (ValueError, OverflowError):
                self.page.damaged = True
        else:
            add_item(self.page, "abs", self.stamp, self.title.strip(), self.link)
        self.anchor = self.heading = False


def parse(feed: str, raw: bytes | Retrieval, number: int = 0) -> Page:
    endpoint(feed, number)
    receipt = raw if isinstance(raw, Retrieval) else None
    if receipt:
        raw = receipt.body
    if not raw or len(raw) > LIMIT:
        raise NewsError("Invalid feed.")
    text = raw.decode("utf-8-sig")
    if feed not in ("abs", "archive", "latest"):
        page = xml_page(feed, text)
    else:
        page = html_page(feed, text, number)
    if receipt:
        page.fresh_at = receipt.fresh_at()
        page.damaged |= receipt.stale or (feed == "archive" and not page.identified)
    return page


def html_page(feed: str, text: str, number: int) -> Page:
    parser = Calendar() if feed == "abs" else Archive(number)
    try:
        parser.feed(text)
        parser.close()
    except (AssertionError, RecursionError):
        raise NewsError("Invalid calendar markup.") from None
    if parser.depth or len(parser.page.dates) + len(parser.page.date_only) > (100 if feed == "abs" else 300):
        raise NewsError("Incomplete calendar.")
    if feed == "abs" and parser.page.next_link:
        query = f"?page={number + 1}"
        if parser.page.next_link not in (query, FEEDS["abs"] + query, urlsplit(FEEDS["abs"]).path + query):
            parser.page.damaged = True
            parser.page.next_link = ""
    return parser.page


def quiet_rba(pages: list[Page], start: datetime, now: datetime, read) -> str | None:
    """Return the reason for a gap, or None for a corroborated, completed quiet week."""
    close = start + timedelta(days=7)
    if now < close:
        return "week still open"

    def current(page):
        return (page.fresh_at is not None and page.fresh_at >= close
                and now - timedelta(minutes=2) <= page.fresh_at <= now + timedelta(minutes=1))

    rss, *archives = pages
    if not all(page.identified for page in archives):
        return "unidentified archive"
    if not all(map(current, pages)):
        return "unverified retrieval"
    try:
        latest = parse("latest", read("latest", 0))
    except (OSError, ValueError, OverflowError):
        return "latest index unavailable"
    if not latest.identified or latest.damaged or not current(latest) or not latest.dates:
        return "unverified latest index"
    # A row without a time could supersede the release at the head of the lists.
    newest = max(latest.dates).astimezone(SYDNEY).date()
    if (any(day >= newest for page in [*archives, latest] for day in page.date_only)
            or any(day >= start for day in latest.dates)):
        return "unresolved latest entry"
    annual = [entry for page in reversed(archives) for entry in page.listing]
    # Compare all timed entries in the years under review. The latest listing
    # also includes older years. Never infer a time for an old date-only row.
    recent = [(url, stamp) for url, stamp in latest.listing if int(url.split("/")[-2]) >= start.year]
    timed = [entry for entry in annual if isinstance(entry[1], datetime)]
    archive_dates = dict(annual)
    if (len(set(annual).intersection(recent)) < 2
            or timed != [entry for entry in recent if isinstance(entry[1], datetime)]
            or any(archive_dates.get(url, stamp) != stamp for url, stamp in recent)
            or any(len(dict(rows)) != len(rows) for rows in (annual, latest.listing, rss.listing))
            or annual[0][1] != max(day for page in archives for day in page.dates)
            or latest.listing[0][1] != max(latest.dates)
            or rss.listing[0][0] != annual[0][0] or rss.dates[0] != max(rss.dates)):
        return "conflicting or incomplete RBA lists"
    for url, when in rss.listing:
        official = archive_dates.get(url)
        if not isinstance(official, datetime) or official.astimezone(SYDNEY).date() != when.astimezone(SYDNEY).date():
            return "unmatched RSS entry"
    return None


def index_pages(index: str, start: date, end: date, read):
    """Use fixed destinations only. Report a missing page without losing earlier results."""
    pages = [(index, 0)]
    if index == "rba":
        last = datetime.combine(end, time.max, PERTH).astimezone(SYDNEY)
        pages.extend(("archive", year) for year in range(start.year, last.year + 1))
    elif index == "abs":
        pages = [("abs", n) for n in range(PAGES)]
    seen = set()
    for feed, number in pages:
        try:
            page = parse(feed, read(feed, number), number)
        except (OSError, ValueError, OverflowError):
            yield feed, number, None
            if index == "rba":
                continue
            break
        if feed == "abs":
            # Ignore pagination markup when checking whether the listing advanced.
            signature = (tuple(page.dates), tuple(page.releases), tuple(page.excluded), tuple(page.media))
            if signature in seen:
                yield feed, number, None
                break
            seen.add(signature)
        yield feed, number, page
        if feed == "abs" and (not page.dates or min(page.dates).date() < start or not page.next_link):
            break
