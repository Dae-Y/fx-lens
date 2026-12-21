# Bilingual weekly summaries

The [weekly jobs](FIRST_DEPLOYMENT.md#weekly-publication) run the [Python templates](../scripts/weekly_summary.py) on a fresh checkout. The collector reads the selected [official figures](EVIDENCE.md). The writer checks the release IDs, periods, units and values again, then computes both currency returns against USD from the weekly BNM observations.

The optional [summary](https://dae-y.github.io/fx-lens/data/public/summary.json) holds the comparison, bilingual rows, credits and the display values needed to reproduce them. The build recreates each sentence and checks the edition against the ordered links and two full-precision quotes. The page checks the file against a checksum in the HTML. A later rates update leaves those checks intact.

A temporary outage can keep a verified row for the same edition. Ambiguous figures leave the link alone. A new week starts with its own links and comparison. No model, local archive or database is needed.

## Check a week offline

Run these commands from the repository root. They work offline with the standard environment. The mock uses a temporary database and one fake send.

```bash
.venv/bin/python -m scripts.weekly_summary --fixture
.venv/bin/python -m scripts.weekly_summary --mock
.venv/bin/python -m scripts.summary_archive --check --week 2026-12-07
.venv/bin/python -m scripts.weekly_summary --preview --week 2026-12-07
.venv/bin/python -m scripts.summary_archive --check --week 2026-12-14
.venv/bin/python -m scripts.weekly_summary --preview --week 2026-12-14
```

Choose a completed Monday–Sunday in Perth. The reader uses that week's archive or a matching [weekly preview](WEEKLY_SOURCES.md). It validates the two public v1 files and the local [v2 record](EVIDENCE.md). The comparison uses unrounded BNM observations on or before the two Fridays. Each displayed number rounds independently. The movement describes the two currencies against the US dollar. It cannot tell us why the rate moved.

The same Python function returns both languages. It checks the evidence again before choosing a sentence. Unavailable or inconsistent evidence leaves the dated links and comparison in place. Partial coverage, subsequent releases and mixed revision labels also suppress affected summaries. Bank of Korea releases stay link-only.

## Preview the dashboard

Build the selected week offline, check its files and serve only the dedicated directory on loopback.

```bash
.venv/bin/python -m scripts.preview_summary --build --week 2026-12-07
.venv/bin/python -m scripts.preview_summary --check --week 2026-12-07
.venv/bin/python -m http.server 8005 --bind 127.0.0.1 --directory .cache/summary-preview/dist
```

Open [the local dashboard](http://127.0.0.1:8005/). To view 14–20 December, repeat the first two commands in another terminal with `2026-12-14` and refresh the page. The server can keep running. Selecting a chart period or changing a calculator input leaves the weekly comparison alone.

The preview reads `data/weekly-summary.json` on loopback. Pages reads `data/public/summary.json` on the same origin. Both load dated links independently so they remain usable if the extra file is missing or invalid.

The build checks all 24 files before exchanging directories on WSL/Linux. Repeating the same build preserves file times. A failed check leaves the previous preview in place. The older rates and weekly preview directories are separate.

## Recover a missing archive

Only the following two dated issues are enabled for recovery. These commands read public data and write to ignored storage. Run them only when the corresponding local archive is missing.

```bash
.venv/bin/python -m scripts.summary_archive --recover --week 2026-12-07 --commit f9fbef042a8458e9e54247214c3873ff920ae918
.venv/bin/python -m scripts.summary_archive --recover --week 2026-12-14 --commit 6cb39dcaf52276e18204393850b2918ccbdf2b84 --github
```

By default Git reads two local blobs at one full commit ID. Use `--github` to read both from the same public commit over HTTPS if it is absent locally. The dates and original verification time come from that edition. The reader checks the historical BNM calendar before accepting either pair. It reads only the [8 December RBA decision](https://www.rba.gov.au/media-releases/2026/mr-26-33.html) or [17 December ABS labour force issue](https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/nov-2026) where selected. The publisher must supply the figures and publication time. The access date records when the reader checked the issue.

Keep `.cache/summary-inputs/` and `.cache/evidence/v2/archive/` outside Git and all web assets. Recovery preserves the original preview and older evidence. A conflicting pair requires review. An offline digest detects inconsistency but cannot authenticate a replacement of both a file and its digest.

## Optional synthetic trial

Real releases use templates. No model is involved. To test SDK serialisation, install `requirements.txt` and `requirements-summary.txt` in a separate temporary virtual environment and run `python -m pytest -q tests/test_summary_trial.py`. The [official SDK](https://github.com/openai/openai-python) serialises a [structured response request](https://developers.openai.com/api/docs/guides/structured-outputs) to an in-memory HTTP transport. The normal environment skips those transport tests when the SDK is absent.

Only the owner can explicitly choose the paid `--owner-trial` option at a local terminal. It accepts no input or week. It uses the [fixed model](https://developers.openai.com/api/docs/models/gpt-6-luna) and two invented examples. See the [design and limits](AI_BRIEFS.md). Missing configuration or CI prevents sending. A SQLite reservation under `~/.local/state/fx-lens/` commits before the request. It covers one persistent installation. A different input, rejection, timeout or interruption cannot release the slot. Keep this directory intact and review uncertain outcomes before any further action. No real trial is part of verification.
