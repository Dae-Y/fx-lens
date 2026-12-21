# Check economic figures locally

The [reader](../scripts/evidence.py) checks up to three releases already selected for a [weekly preview](WEEKLY_SOURCES.md). The weekly collector uses the same parsers in memory. Only the local commands below write evidence records.

## Run a check

Run the synthetic example twice from the project root. The second run should say `unchanged`.

```bash
.venv/bin/python -m scripts.evidence --fixture
.venv/bin/python -m scripts.evidence --fixture
```

For a completed week, use its Monday in Perth. The first command prepares a local preview from public indexes and the local `origin/fx-data` rates. Skip it if that week is already in the preview.

```bash
.venv/bin/python -m scripts.preview_weekly --live --week 2026-12-07
.venv/bin/python -m scripts.evidence --live --week 2026-12-07
.venv/bin/python -m scripts.evidence --check --week 2026-12-07
```

Both evidence commands need the matching preview. The offline check tests internal consistency. A digest alone can’t authenticate a figure if someone rewrites the value and its digest together. Check the dated issue again before relying on a figure. Rolling indexes can lose older releases, and the preview won’t replace a newer week with an older one.

These fixed checks read one issue each. They save nothing and can’t certify a week.

```bash
.venv/bin/python -m scripts.evidence --probe rba-2026-12-08
.venv/bin/python -m scripts.evidence --probe rba-2026-11-03
.venv/bin/python -m scripts.evidence --probe rba-2025-08-12
.venv/bin/python -m scripts.evidence --probe abs-2026-12-17
```

## What the figures cover

**Reserve Bank of Australia.** The [parser](../scripts/economic_facts.py) checks the Board and issue. The visible date, `datePublished` and weekly release time must agree. Paragraph 1 must place the meeting that day. It supplies the decision and target. Only an explicit hold implies zero basis points. A rise or cut without a stated size has no change figure. A date alone works only in a standalone check.

Under [RBA sections 2–5](https://www.rba.gov.au/copyright/), we treat target figures as financial data under section 5, outside the general CC BY licence. Section 4 covers the actual overnight rate, which we exclude. Use `Source: RBA [year]` without implying endorsement.

**Australian Bureau of Statistics.** The national, seasonally adjusted table in *Labour Force, Australia* supplies the unemployment rate, employed people and published monthly change in people. Rounded levels can’t establish an exact change. The reader keeps explicit preliminary and revised labels in the table. [CC BY 4.0](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer#copyright-and-creative-commons) applies to these ABS figures. [Cite](https://www.abs.gov.au/how-cite-abs-sources) the ABS, reference month, table, dated issue and access date. Both Australian readers exclude third-party material.

**Bank of Korea.** The [link policy](https://www.bok.or.kr/portal/main/contents.do?menuNo=200228) permits deep links. FX Lens keeps its own labels and never fetches the articles or attachments. The public catalogues list free, unrestricted datasets. [Balance of payments](https://www.data.go.kr/data/15059631/openapi.do) links to a live service and [ECOS](https://ecos.bok.or.kr/api/) offers API key registration. [Export and import prices](https://www.data.go.kr/data/15014289/fileData.do) lists a CSV. Neither entry documents keyless access to the exact figures available on the release date. Later revisions can differ.

## Read a saved week

Local schema 2 adds the RBA header and the basis for each figure to the relevant `locator`. Values remain strings to preserve signs and decimal places. Anything after the final BNM observation at Malaysian noon carries `later: true` and stays separate as subsequent context.

Only `verified` records contain facts. A complete week can still have only links. An `unavailable` or `ambiguous` issue stops the refresh and preserves the previous file and access date. HTML stays in memory. Keep local records out of Git, logs, model requests and builds.

New files go under `.cache/evidence/v2/{fixture,live}/`. If there’s no v2 file, `--check` can verify the original `.cache/evidence/live/` record with its paragraph-only locations. A corrupt v2 file fails the check. Run `--live` with the same week to create a separate v2 record. The original stays intact.

## Reproduce the 7–13 December 2026 check

The preview checked the week on 19 December (`verified_at`). The reader accessed the RBA decision on 20 December (`accessed_on`). The [public edition](https://github.com/Dae-Y/fx-lens/blob/f9fbef042a8458e9e54247214c3873ff920ae918/data/public/brief.json) was checked independently on 20 December. Only `verified_at` differs between the two editions. Both compare 4 and 11 December. All three IDs, links, publication times and cut-off flags agree.

The [8 December decision](https://www.rba.gov.au/media-releases/2026/mr-26-33.html) was issued at 14:30 in Sydney, 11:30 in Perth. The Board held the target at 4.85% (Source: RBA 2026). The two Korean releases have no figures or assumed reference period.

The public file and preview have identical bytes, including metadata and whitespace. `rates_digest` covers only the ordered sessions through `rates_as_of` (18 December). `digest` covers the entire local record except itself, including both local dates, source order, locations and `rates_digest`. Both use compact UTF-8 JSON with sorted object keys and no trailing newline.

Run this offline with the original preview and schema 1 record. It prints only the public file hash and the normalised rates hash.

```bash
.venv/bin/python - <<'PY'
import hashlib, json, subprocess
from pathlib import Path

def digest(obj):
    text = json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

ref = "f9fbef042a8458e9e54247214c3873ff920ae918:data/public/rates.json"
raw = subprocess.check_output(["git", "show", ref])
assert raw == Path(".cache/weekly-preview/dist/data/bnm-preview.json").read_bytes()
record = json.loads(Path(".cache/evidence/live/2026-12-07.json").read_bytes())
rows = sorted([r["date"], [r["aud_usd"], r["aud_krw"]]] for r in json.loads(raw)["rows"]
              if r["date"] <= record["rates_as_of"])
assert digest(rows) == record["rates_digest"]
saved = record.pop("digest")
assert digest(record) == saved
print(hashlib.sha256(raw).hexdigest(), digest(rows))
PY
```
