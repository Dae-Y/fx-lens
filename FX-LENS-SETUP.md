# Run FX Lens on WSL

From a fresh clone, you only need Python 3.11 or later with `venv` and the system time zone database to try the demo. It works offline without an API key.

```bash
cd ~/projects/fx-lens
python3 -m venv .venv
.venv/bin/python -m scripts.build --demo
.venv/bin/python -m scripts.build --demo --check
.venv/bin/python -m http.server 8003 --bind 127.0.0.1 --directory dist
```

Open [the demo](http://127.0.0.1:8003/). Look for **Demo data** or **예시 데이터**. Stop the server with Ctrl+C. Serve only the built directory. Serving the project root could expose your working files.

The demo uses a fixed seed and synthetic weekdays. Its [sample releases](docs/WEEKLY_SOURCES.md#check-a-week-locally) have no live links. Use the arrow keys on the chart to move between observations, Home or End to jump to either end, or open the daily table. The browser remembers your language and range. It discards the amounts and rates you enter.

## Preview weekly releases

In another terminal, run these commands from the project root. The preview reads the approved BNM snapshot from the local `origin/fx-data` ref and checks the [official release indexes](docs/WEEKLY_SOURCES.md). It leaves the [demo](http://127.0.0.1:8003/) running separately.

```bash
.venv/bin/python -m scripts.preview_weekly --live --week 2026-12-07 &&
.venv/bin/python -m scripts.preview_weekly --check --week 2026-12-07 &&
.venv/bin/python -m http.server 8004 --bind 127.0.0.1 --directory .cache/weekly-preview/dist
```

Open the [weekly preview](http://127.0.0.1:8004/). Look for **BNM local preview** or **BNM 로컬 미리보기**. To reopen a saved preview offline, skip the first command. The date selects the Monday of a completed Perth week. The latest rate on the chart can be newer. A fresh check needs a current local snapshot and the live indexes may have changed.

For a [bilingual preview](docs/WEEKLY_SUMMARY.md#preview-the-dashboard) on port 8005, use a checked week and its matching local evidence. The [live dashboard](https://dae-y.github.io/fx-lens/) uses the same templates. The scheduled jobs need no local files, API key or model.

## Run the checks

Use Bash, Git and Node.js 24. The first install needs a package index. The tests use local fixtures. There’s no npm install.

```bash
.venv/bin/python -m pip --isolated install --only-binary=:all: --no-deps -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
node --test
.venv/bin/python -m scripts.weekly_summary --fixture
.venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18
.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18
.venv/bin/python -m scripts.build
.venv/bin/python -m scripts.build --check
```

Run the second fixture command twice. It writes two synthetic rows to `.cache/fixtures/demo-rates.json` and reports `unchanged` on the second run. For individual JS test counts use `node --test --test-isolation=none`. If you have actionlint, run `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml`.

The plain build replaces `dist/` and shows the unavailable state. It ignores local data. Rebuild with `--demo` to get the chart back. The [Pages build](docs/FIRST_DEPLOYMENT.md) requires approved public data. Each `--check` compares the files against the allowlist, checks their contents and resolves links under `/fx-lens/`.

I bundled [ECharts 6.1.0 Common](https://github.com/apache/echarts/releases/tag/6.1.0) and [IBM Plex Sans](https://github.com/IBM/plex) Latin variable (Fontsource 5.3.1) so the demo works offline. Keep the [Apache licence](vendor/echarts-6.1.0/LICENSE), [NOTICE](vendor/echarts-6.1.0/NOTICE) and [font licence](vendor/ibm-plex-sans-5.3.1/LICENSE) with the files.

## Preview the BNM data

This optional command fetches the [noon CSV](https://storage.data.gov.my/finsector/exr/daily_1200.csv) and builds a separate [local preview](http://127.0.0.1:8002/).

```bash
.venv/bin/python -m scripts.preview_bnm --live &&
.venv/bin/python -m http.server 8002 --bind 127.0.0.1 --directory .cache/bnm-preview/dist
```

If validation fails, the previous preview stays in place and the server won’t start. Replace `--live` with `--check` to check an existing build offline. Rebuild after source or attribution changes. Keep `data/bnm-preview.json` inside the ignored preview and out of Git, artifacts and Pages.

To check the CSV in memory, run `.venv/bin/python -m scripts.bnm --live --from 2015-01-01`. Both ends are inclusive. An optional `--to YYYY-MM-DD` limits the check to a historical window. Otherwise the cut-off is the latest noon in Malaysia.

## Reproduce the figures

[Bank Negara Malaysia](https://data.gov.my/data-catalogue/exchangerates_daily_1200) quotes ringgit per unit of foreign currency. Its [dashboard](https://data.bnm.gov.my/dashboards/exchange-rates) can show a price for 100 won. The CSV already gives the price for **one won**. Dividing it by 100 again would inflate the cross-rate a hundredfold.

For each date, take the noon `rate_type=middle` row. Divide the `AUD` column by `USD` for AUD/USD and by `KRW` for AUD/KRW. The [collector](scripts/bnm.py) uses 50-digit decimal precision before converting the two results to JSON numbers. It checks USD/KRW against `USD ÷ KRW`. Buy and sell rows help detect missing middle rows. They never fill gaps.

The [v1 snapshot](scripts/rates.py) records `schema_version`, `origin`, `provider`, `source_url` and `attribution`. Each row in `rows` has a unique ascending `date`, `aud_usd` and `aud_krw` from one session. `coverage_start` and `as_of` must match the first and last dates. The public pair is `bnm` / `BNM` with a catalogue link, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and credit for FX Lens’s calculations. Synthetic data uses `fixture` / `synthetic`, a null URL and `Synthetic demo data`.

The default range is one month when available. Subtract whole calendar months and clamp to the end of short months. If there’s no quote on the target date, use the last one before it. `1D` goes back one observation and `ALL` starts at the first. Short histories disable longer ranges.

Let `a` be AUD/USD, `r` be AUD/KRW and `b = r / a` be USD/KRW. Subscripts 0 and 1 mean the first and last observations. A stronger won means fewer won per US dollar, so its return uses the inverse ratio.

| Measure | AUD | KRW |
| --- | --- | --- |
| Return against USD | `a1 / a0 − 1` | `b0 / b1 − 1` |
| Contribution in won per A$1 | `(a1 − a0) × (b0 + b1) / 2` | `(b1 − b0) × (a0 + a1) / 2` |
| Rate if only this factor moved | `a1 × b0` | `a0 × b1` |
| Required quote for a target T with the other factor fixed | `T / b` | `T / a` |

I average the two possible orders of applying the changes so neither currency gets the whole interaction. The contributions sum to `r1 − r0` before rounding. The [shared examples](tests/fixtures/analysis.json) check the [Python](scripts/analysis.py) and [JS](js/analysis/rates.js) calculations. In the two-day example, both currencies strengthen against USD. AUD adds ₩29.50 and KRW takes off ₩30.50.

Shares appear only when both contributions have the same sign, each is at least ₩0.005 in magnitude and the net move is at least ₩0.01. With at least five observations, the percentile is `100 × (days below + 0.5 × days equal) / days in range`, including the last day.

The amount comparison multiplies the Australian dollar amount by each rate and subtracts the two unrounded totals. Choose the start rate or enter your own (initially ₩930). Quick amounts are A$1,000, A$10,000 and A$50,000. Use positive amounts up to A$1 billion with two decimal places and positive rates up to 1,000,000 with eight. The simulator tries targets of ₩900, ₩950 and ₩1,000. Reset restores the full precision of the latest quotes. These are conditional calculations before fees and margins.

## Keep local files private

Install the guards once per clone. If you already use custom hooks, integrate the checks manually. The installer leaves conflicting hooks alone.

```bash
python3 scripts/key_guard.py install
git check-ignore -v --no-index .env .env.local data/private/ .cache/ .venv/ published/ dist/
git ls-files -ci --exclude-standard
git diff --cached --name-only
git diff --cached --check
python3 scripts/key_guard.py check
python3 scripts/key_guard.py history
```

Each ignored path should match. The tracked-but-ignored list should be empty. Stage only reviewed paths. The guards check the index and reachable history for known names and patterns. Check untracked files and built output separately. If a key might have leaked, stop publication, revoke and replace it, check usage and locate affected commits, artifacts and logs. Deleting the file won’t revoke the key.

The original [Frankfurter RBA collector](https://frankfurter.dev/providers/rba/) is private. With no saved history you can check two sessions using `.venv/bin/python -m scripts.refresh_rates --live --from 2026-12-17 --to 2026-12-18 --dry-run`. With history, omit the dates. A live run without `--dry-run` stores `frankfurter` / `RBA` with the official URL and attribution by year in `data/private/rates.json` only. The first full run starts on 1 Jan 2023 and ends today in Sydney. Use `--to` for the last published date if needed.

Each refresh checks the last five sessions or all available if fewer. Check revisions against [F11.1](https://www.rba.gov.au/statistics/tables/) before using `--accept-revision YYYY-MM-DD` per date. On failure, fix the input or restore a damaged snapshot from the last verified copy and rerun. Keep RBA observations and derivatives private while [redistribution rights remain unresolved](docs/PROGRESS.md#private-rba-rates).

**Optional future AI setup.** Leave this alone for the current app. Only the owner runs `scripts/fx_local.py`. Its `key` command stores a project key in `~/.config/fx-lens/.env` (directory 700, file 600), `check` works offline and `smoke` makes a potentially billable call. Never put a key in GitHub. The [Phase 6 plan](AGENTS.md#authentication) uses a separate short-lived identity.
