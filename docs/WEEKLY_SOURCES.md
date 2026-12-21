# Weekly economic releases

FX Lens shows up to three official releases. Changing the chart range leaves the week alone. The timing of a release can’t tell us why the exchange rate moved.

## Check a week locally

Use the [local preview](../FX-LENS-SETUP.md#preview-weekly-releases) to open real links on port 8004. To check the collector on its own, run these commands from the project root.

```bash
.venv/bin/python -m scripts.weekly --fixture
.venv/bin/python -m scripts.weekly --fixture
.venv/bin/python -m scripts.weekly --check-live --as-at 2026-12-14T07:15:00+08:00
```

The first two runs use synthetic data in `.cache/fixtures/demo-brief.json`. The second should report `unchanged`. The last command reads public indexes and reports coverage, duplicates, exclusions and selection. It writes nothing. The optional `--as-at` selects a week. It can’t restore entries that have dropped out of a feed or change the actual check time.

At 07:15 on Monday in Perth, the previous week runs from Monday to Sunday. FX Lens compares the last BNM observations on or before the two most recent Fridays. It needs two distinct dates. An asterisk marks releases after the final observation at Malaysian noon, including weekend announcements. A Friday holiday moves that cut-off to the actual observation day.

## How the sources differ

**RBA** checks combine [RSS](https://www.rba.gov.au/rss/rss-cb-media-releases.xml) with the [archive](https://www.rba.gov.au/media-releases/2026/) for each year in the week. On 19 Dec 2026 RSS had already dropped the [8 Dec decision](https://www.rba.gov.au/media-releases/2026/mr-26-33.html). For the [10 Dec release](https://www.rba.gov.au/media-releases/2026/mr-26-35.html), RSS gave 15:45 +10:00. The archive and release page agreed on 15:45 +11:00, or 12:45 in Perth. The reader merges canonical URLs and prefers the archive time. Unresolved conflicts or missing times that could affect the week leave a gap. [RBA attribution](https://www.rba.gov.au/copyright/) uses the original publication year.

If the newest release predates Monday and the week has closed, the reader also checks [Latest Media Releases](https://www.rba.gov.au/media-releases/). All three checks need fresh HTTP dates after the week closed. The two HTML lists must agree on the latest release and their overlapping dates and links. RSS must start with that release. A missing page, stale response or unresolved date leaves a gap. The check includes the Sydney year at the end of Sunday in Perth. A week with only administrative releases counts as covered before filtering.

**Bank of Korea** [policy](https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690) and [statistics](https://www.bok.or.kr/portal/bbs/B0000501/news.rss?menuNo=201264) feeds each held 100 items. Both covered the week. Under the bank’s [link policy](https://www.bok.or.kr/portal/main/contents.do?menuNo=200228), FX Lens writes its own labels, discards original titles and matches articles by `nttId` across boards. Publication calendars are excluded.

**ABS** listings reached 15 Dec on [page one](https://www.abs.gov.au/release-calendar/latest-releases) and 4 Dec on [page two](https://www.abs.gov.au/release-calendar/latest-releases?page=1). The reader stops once it covers the week, encounters a repeat or failure, or reaches four pages. It pairs media items by series and period, linking only to the [statistical issue](https://www.abs.gov.au/how-cite-abs-sources) with its [licence](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer#copyright-and-creative-commons). Updates and microdata stay out.

The [reader](../scripts/news_sources.py) accepts only the reviewed HTTPS indexes and page variants. It checks destinations before connecting and limits each page to two attempts including redirects, a six-second socket timeout, an 18-second read budget and 1 MiB. The [summary reader](EVIDENCE.md) can also request a selected, dated RBA decision or ABS labour issue. It rejects redirects. Raw responses stay in memory.

After removing duplicates, [selection](../scripts/brief.py) favours policy decisions, then broad indicators and policy records, then narrower reports. The newest item wins a tie, followed by URL and title. There are no publisher quotas. Topic labels describe the subject only. Unrecognised eligible RBA and ABS titles stay in English.

## What gets published

The optional `data/public/brief.json` uses schema version 1. The [validator](../scripts/brief.py) checks the week, verification time, comparison dates, snapshot date, status and source records. It rejects unknown or repeated fields, unsafe links and files over 12 KiB. Times use Perth’s `+08:00` offset. Later daily updates leave the original comparison intact.

Each index must span the start of the week unless the extra RBA check confirms a quiet week. A successful check produces links (`complete`) or no eligible releases (`empty`). Gaps with links give `partial` and name the affected indexes. Gaps without links leave the previous edition in place. Unchanged runs keep the original verification time.

[Weekly publication](FIRST_DEPLOYMENT.md#weekly-publication) can also write a [bilingual summary](WEEKLY_SUMMARY.md). The RBA decision statement carries a CC BY 4.0 credit. Section 5 of the [RBA terms](https://www.rba.gov.au/copyright/) covers the cash rate target separately. The ABS credit includes the table and access date. Bank of Korea rows stay link-only. Releases after the final noon observation keep their timing marker and link.

If a stored file fails validation, follow the [recovery steps](FIRST_DEPLOYMENT.md#if-something-goes-wrong) before deploying.
