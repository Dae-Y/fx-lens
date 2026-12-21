# Development notes

Dates and times are in Perth. The newest entry comes first. The [setup guide](../FX-LENS-SETUP.md) and [deployment guide](FIRST_DEPLOYMENT.md) have the current commands. Older entries describe what worked at the time.

## 21 Dec 2026 · v1.0.0 released

[FX Lens v1.0.0](https://github.com/Dae-Y/fx-lens/releases/tag/v1.0.0) shipped with the Phase 6D dashboard (`4850dc2`) and Phase 6E automation (`81f6886`). Development is complete and the project has moved into maintenance.

The [push](https://github.com/Dae-Y/fx-lens/actions/runs/50729078003) passed CI and deployed the existing links. The manual [news check](https://github.com/Dae-Y/fx-lens/actions/runs/50729305663) confirmed three releases for 14–20 December. [Weekly publication](https://github.com/Dae-Y/fx-lens/actions/runs/50729442943) added only `summary.json` to `fx-data` (`924c662`). All 24 files on [GitHub Pages](https://dae-y.github.io/fx-lens/) matched a clean build byte for byte. The manual [rates refresh](https://github.com/Dae-Y/fx-lens/actions/runs/50729739213) confirmed 2,931 observations through 18 December and left the weekly files intact. No further commit or deployment was needed.

GitHub Actions checks BNM rates at 5.15 pm on weekdays and publishes weekly economic releases at 7.15 am on Mondays. Python templates generate the Korean and English summaries. Live OpenAI API calls remain on hold. The first scheduled runs on this version were still pending at release.

## 21 Dec 2026 · Phase 6E weekly publication

The [weekly jobs](FIRST_DEPLOYMENT.md#weekly-publication) now check dated releases, validate the handover and publish bilingual templates with the existing links. The daily writer still owns only rates. A missing summary can be added on its own. Later rates and unchanged figures preserve the original comparison and access date.

The [repeatable checks](#repeatable-checks) passed locally. Python passed 639 tests and skipped nine optional SDK tests. The isolated suite passed all 648 with mock transport. Both Node modes passed (two files, 56 tests). The two December previews, fixtures, mock, plain and demo builds, actionlint 1.7.12, whitespace and Git guards passed. No model requests.

A separate checkout of the public inputs at `6cb39dc` passed `scripts.build --require-public` and `--check` with 22 files. A live read-only check selected the ABS labour release and two Bank of Korea links for 14–20 December. A local replay added only the summary, passed the 24-file checks and made no changes on repeat. Next, verify the deployed files and manual runs before tagging v1.0.0. The next scheduled run remains untested.

## 21 Dec 2026 · Phase 6D local dashboard

The local commits are `2d85f0e` (6B design) and `0731d07` (6C implementation). A clean export of the second commit passed 605 Python and 44 Node tests. The [dashboard commands](WEEKLY_SUMMARY.md#preview-the-dashboard) then built and checked both December weeks twice. Identical inputs preserved file times. Python and JS agreed on both comparisons and the bilingual text. Each edition kept two Korean links without inferred figures. On port 8005 all 24 files matched over HTTP for each week and nine excluded paths returned 404. The server was left on 7–13 Dec.

The [offline checks](#repeatable-checks) passed for plain and demo builds (20 and 22 files), publication fixtures, whitespace, JS syntax and Git guards. The standard Python suite passed 607 tests and skipped nine optional SDK tests. The isolated suite passed all 616. Temporary public builds with and without weekly links passed the allowlist and private marker checks. Both Node modes passed (two files, 50 tests). Delayed, invalid, stale and missing responses kept links usable through language and period changes.

The final copy gives AUD and KRW returns against USD to two decimals. The ABS row keeps the month, unemployment rate and employment change. The full local record retains the level. Both pinned weeks matched the archived blobs. The rendered KO and EN rows matched each comparison. The final checks passed 611 Python tests plus nine in the isolated SDK environment, 50 Node tests, actionlint 1.7.12, builds and Git guards. Next, publish the checked templates through the weekly jobs.

## 21 Dec 2026 · Phase 6C local summaries

The [offline commands and recovery steps](WEEKLY_SUMMARY.md) passed. The 7–13 Dec edition came from local `f9fbef0`. Public HTTPS supplied both files at `6cb39dc` for 14–20 Dec. All 2,931 BNM sessions matched. The dated RBA decision and ABS labour table passed live checks on 21 Dec. Separate v2 records preserved the original preview and v1 evidence. Rechecking both kept bytes and modification times unchanged.

Both bilingual previews matched the sources. The 8 Dec hold was 4.85% (Source: RBA 2026). The 17 Dec ABS release gave November seasonally adjusted unemployment of 4.8% and employment of 14,731,100, up 17,900. Four Korean links stayed link-only. Both currencies weakened against USD. AUD fell further in the first comparison (−₩5.22 per A$1) and the won in the second (+₩4.34).

The [repeatable checks](#repeatable-checks) passed for Python (596 passed, nine optional SDK tests skipped), Node (44), plain and demo builds (20 and 22 files), fixtures and Git guards. The isolated SDK environment passed all 605 Python tests, including HTTP serialisation, errors and redirects. SQLite blocked a second process and restarts after crashes around a simulated send. The mock sent once locally. No external model request, owner state, workflow or deployment. Next, integrate the verified text into the local weekly preview.

## 21 Dec 2026 · Phase 6C verification on hold

At `77debed`, the working tree and local history have no `scripts.weekly_summary` module or equivalent tests. Its `--help`, `--preview --week 2026-12-07`, `--fixture` and `--mock` commands failed at import. The bilingual output, SDK serialisation and SQLite safeguards against concurrent or interrupted requests remain unverified. Recover the 6C implementation, tests and matching schema 2 evidence before repeating the checks. No commit, 6D work or server on port 8005.

**Offline checks.** With `.venv/bin/python -m`, both `scripts.preview_weekly` and `scripts.evidence` passed `--check --week 2026-12-07`. Only schema 1 was available for that week. All 2,931 BNM sessions matched local `origin/fx-data`. The two editions differed only in verification time. The 4–11 Dec change was −₩5.22 per A$1 (AUD −₩15.49, KRW +₩10.27). The RBA held its target at 4.85% and both Korean releases remained links only.

Two `--fixture` runs each for `scripts.weekly` and `scripts.evidence` left their synthetic files unchanged. The [repeatable checks](#repeatable-checks) passed for the existing Python and Node suites (535 and 44 tests), plain and demo builds (20 and 22 files), whitespace and both Git guards. No live requests or deployment.

## 20 Dec 2026 · Phase 6B, local design

The [proposal](AI_BRIEFS.md) uses a template for the 8 Dec decision. An in-memory Python check matched the bilingual example, three links and the −₩5.22 move (AUD −₩15.49, KRW +₩10.27). Synthetic checks covered mixed, link-only, late, holiday, incomplete and unapproved cases. The revised ABS example passed and 17 altered outputs failed. Both cost estimates and the reuse inputs checked out.

Part B (`77debed`) is local only. No SDK, model request, account change or workflow change. Review reuse permissions and how to reserve a single paid attempt before considering integration.

## 20 Dec 2026 · Phase 6A deployment

[Push run 50608031737](https://github.com/Dae-Y/fx-lens/actions/runs/50608031737) verified, built and deployed `74bc022`. Collection and both writers were skipped. All 22 files in artifact `17358224894` matched the tested code and [unchanged data](https://github.com/Dae-Y/fx-lens/commit/f9fbef042a8458e9e54247214c3873ff920ae918). The site and both JSON files returned HTTP 200. The pre-push and served SHA-256 hashes matched.

| File | Coverage | SHA-256 |
| --- | --- | --- |
| `rates.json` | Through 18 Dec | `f1dedab15145cb841dacff8a6aacfd00eca7f09c4651a3d2cf89dc2bd2894560` |
| `brief.json` | 7–13 Dec, complete | `b36cc6fc3fea08ba31306ed64fda9231b02c5b77272379e21d0e6b2dfe19d1e3` |

`gh api` showed no scheduled run yet. Check the 14–20 Dec week after Monday 21 Dec at 07:15 AWST. Confirm the run includes the fix and check the published dates.

## 20 Dec 2026 · Phase 6A Part B, local figures

**Local figures.** The [evidence commands](EVIDENCE.md#run-a-check) passed with the synthetic example and the 7–13 Dec preview. Repeats preserved bytes and modification times. The open week failed both live and offline checks as expected. The [8 Dec RBA decision](https://www.rba.gov.au/media-releases/2026/mr-26-33.html) held the target at 4.85%. The two Korean items stayed link-only. Separate probes confirmed a 25 bp rise on 3 Nov 2026 and a 25 bp cut on 12 Aug 2025. The latter had no release time. The [ABS November issue](https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/nov-2026) gave seasonally adjusted unemployment of 4.8%, employment of 14,731,100 and a monthly gain of 17,900.

**Offline checks.** `.venv/bin/python -m pytest -q tests/test_evidence.py` passed 128 tests. The [repeatable checks](#repeatable-checks) passed with 519 Python and 44 Node tests, actionlint 1.7.12, Git guards and separate working file scans. Plain and demo builds verified 20 and 22 files. Temporary public builds verified 21 files without a brief and 22 with one. The private marker stayed out of all four builds and the preview.

**Independent check.** The [digest replay](EVIDENCE.md#reproduce-the-713-december-2026-check) matched all 2,931 sessions through 18 Dec. The public file hash starts with `f1dedab15145` and the normalised rates hash with `7f5d50ef284a`. Reconstructing the local record with the 19 Dec preview time and 20 Dec access date reproduced its digest. Using the public verification time failed. The four dated RBA and ABS issues matched the readings above. Both Korean links remain without a verified release vintage.

Before and after the change, `.venv/bin/python -m scripts.evidence --check --week 2026-12-07` passed offline. `.venv/bin/python -m scripts.evidence --fixture` wrote a separate v2 record and left it unchanged on repeat. The original records stayed in place. The new locations distinguish a stated change from zero inferred from a hold. The evidence suite passed 142 tests. The full [offline checks](#repeatable-checks) passed with 535 Python tests, 44 Node tests and 20/22 files. Next, review the bilingual design locally. No model or deployment ran for Part B.

## 20 Dec 2026 · Phase 6A Part A, RBA coverage

**Weekly coverage.** The [RBA check](WEEKLY_SOURCES.md#how-the-sources-differ) fixed a failing synthetic replay at 07:15 on 21 Dec. The same three links changed from `partial` (RBA) to `complete`. A timeout on the latest index still gave `partial`. With no links, the gap blocked replacement. `.venv/bin/python -m pytest -q tests/test_weekly.py` passed 151 tests. Two weekly fixture runs were unchanged.

The live weekly check and [preview](../FX-LENS-SETUP.md#preview-weekly-releases) for 7–13 Dec kept the RBA decision and both Korean releases, with −₩5.22 from 4 to 11 Dec. The 35 annual entries matched the start of the 97-entry latest list. RSS had only the 10 Dec release. On 20 Dec, 14–20 Dec was still open. The in-memory check found the ABS labour force issue, Korean policy minutes and trade prices, with +₩4.34 from 11 to 18 Dec. No edition was issued for that week.

**Independent replay.** At `34e19b0` a synthetic week with three links and no RBA releases was `partial`. The same week passed with three fresh indexes after close. An expired HTTP date with no Age header and a newer row without a time both exposed gaps in the first fix. The reader now rejects both. All 153 weekly tests passed, including the year boundary, a Friday holiday and releases after noon. The live week of 14–20 Dec is still open. Check the scheduled run after 07:15 on 21 Dec.

An export of the staged files passed the [offline checks](#repeatable-checks) without the local evidence tools. Python passed 392 tests and Node passed 44. Both weekly fixture runs, the 20-file plain build, the 22-file demo, actionlint and the Git guards passed.

## 20 Dec 2026 · Phase 5B, first weekly publication

I pushed `770328f`, `35a93fc` and [`34e19b0`](https://github.com/Dae-Y/fx-lens/commit/34e19b0ada5a030032f2faf4c648bad460597688) by fast-forward. The [push](https://github.com/Dae-Y/fx-lens/actions/runs/50594475597) passed CI and deployed 21 files from `43d5075` without writing data. The [local live check](WEEKLY_SOURCES.md#check-a-week-locally) found three links. Both manual news modes require the weekly flag, so I set only `FX_WEEKLY_NEWS_ENABLED` from absent to `true`.

The read-only [news-check](https://github.com/Dae-Y/fx-lens/actions/runs/50594794030) matched the source IDs and exclusions. The manual [news-publish](https://github.com/Dae-Y/fx-lens/actions/runs/50594882727) passed verification, collection, revalidation, writing, build and deployment at 15:11 AWST. Both runs skipped the daily writer. [`f9fbef0`](https://github.com/Dae-Y/fx-lens/commit/f9fbef042a8458e9e54247214c3873ff920ae918) added only [brief.json](https://dae-y.github.io/fx-lens/data/public/brief.json). The complete 7–13 Dec edition links the RBA decision and the Bank of Korea releases on national income and the balance of payments. All three links returned HTTP 200. The change from 4 to 11 Dec was −₩5.22 per A$1.

The [repeatable checks](#repeatable-checks) passed with 342 Python and 44 Node tests, actionlint 1.7.12, the fixture replay, Git guards and plain, demo and temporary public builds. Both Pages artifacts matched clean rebuilds and live HTTPS responses. Deployment `8700653235` served all 22 files from artifact `17353471157`. The rates blob stayed `3b38588359e251cef912d221a3287a21bd6357a7` with 2,931 sessions through 18 Dec. Offline replay preserved both files and the verification time. Node checks kept the week fixed across 1M and 6M in both languages.

`gh api` confirmed all three publication flags were `true` and both environments still allowed only `main`. Next, check the first scheduled runs on 21 Dec at 07:15 AWST for news (20 Dec 23:15 UTC) and 17:15 AWST for rates (21 Dec 09:15 UTC). Only manual and push runs have been verified.

## 19 Dec 2026 · Phase 5A, local review

The [weekly section](WEEKLY_SOURCES.md) now has shorter dates, bilingual subjects and one shared note for releases after the last BNM noon. The [preview on 8004](../FX-LENS-SETUP.md#preview-weekly-releases) uses the approved data in local `origin/fx-data`. Its 2,931 rates matched the [launch file](https://raw.githubusercontent.com/Dae-Y/fx-lens/43d507538bb5e5e6bae831429e571bc764fafca5/data/public/rates.json) byte for byte. I subtracted the unrounded rates before rounding each change.

**Public checks.** Before the change, `.venv/bin/python -m scripts.weekly --check-live` found only the [8 Dec balance of payments](https://www.bok.or.kr/portal/bbs/B0000501/view.do?nttId=11067545&menuNo=201264). The RBA feed had dropped the [policy decision](https://www.rba.gov.au/media-releases/2026/mr-26-33.html). The Korean filter missed [9 Dec national income](https://www.bok.or.kr/portal/bbs/B0000501/view.do?nttId=11067596&menuNo=201264).

- **7–13 Dec.** Repeating the check with `--as-at 2026-12-14T07:15:00+08:00` found all three. The decision appeared once at 11:30 Perth. Payments consultation, appointments and the Korean release calendar were excluded. [Multiple job-holders](https://www.abs.gov.au/statistics/labour/jobs/multiple-job-holders/sep-2026) ranked fourth. The change from 4 to 11 Dec was −₩5.22 per A$1.
- **14–20 Dec, still open.** An in-memory check with `brief.discover` paired the [17 Dec labour force issue](https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/nov-2026) with its [media release](https://www.abs.gov.au/media-centre/media-releases/unemployment-rate-falls-48). The other leading candidates were Korean policy minutes and export and import prices. RBA coverage stopped at 10 Dec. The change from 11 to 18 Dec was +₩4.34. No edition was written. The 8003 demo still shows a synthetic −₩0.57.

**Local checks.** The [repeatable checks](#repeatable-checks) passed with 339 Python tests and 44 Node tests. A separate `.venv/bin/python -m pytest -q tests/test_weekly.py tests/test_build.py tests/test_workflows.py` passed 157 tests. Plain and demo builds verified 20 and 22 files. Temporary `require_public=True` builds verified 21 files without a brief and 22 with one, including a private marker check. Both [fixture and preview reruns](WEEKLY_SOURCES.md#check-a-week-locally) kept the same hash and modification time. HTTP checks matched 22 files on each port. Node loaded both builds in both languages. Actionlint 1.7.12, Git guards, whitespace, untracked files and output scans passed.

Next, review both screens locally. The ABS page limit and rolling feeds can leave gaps. Scheduled news remains off. No GitHub run or deployment took place.

## 19 Dec 2026 · Phase 5, local checks

The RBA feed held one release. The first ABS page missed Monday. I added a [coverage check](WEEKLY_SOURCES.md) so an incomplete search can’t turn into a claim that nothing happened.

`.venv/bin/python -m scripts.weekly --check-live` found one eligible link for 7–13 Dec and marked the week partial. The two Korean feeds each returned 100 items. The ABS calendar needed a second page. I kept only counts and coverage notes from the live check.

The synthetic 21 Dec run covered 14–20 Dec and compared 11 and 18 Dec. Running `.venv/bin/python -m scripts.weekly --fixture` twice preserved the file hash, inode and modification time. A delayed Friday quote exposed a reason to keep `rates_as_of` in the edition. A later daily append must leave the original comparison intact.

| Offline check | Result |
| --- | --- |
| `.venv/bin/python -m pytest -q` | 305 passed. The weekly, workflow and build files also passed separately (123 tests). Temporary repositories exercised both commit steps twice. |
| `node --test` and `node --test --test-isolation=none` | Two files, 39 tests. Both languages and 1M → 6M → 1M passed with absent, invalid and available weekly data. |
| [Build commands and guards](#repeatable-checks) | 20 plain files and 22 demo files. Temporary approved builds passed with 21 files for rates alone and 22 with links. An invalid edition blocked replacement. The port 8003 HTTP check matched all 22 demo files. |
| `actionlint` 1.7.12, `node --check`, `pip check`, Git whitespace, index and history checks | Passed. Separate checks covered untracked source files, built output, a synthetic private marker and local Markdown links. The approval JSON matched the launch version byte for byte. |

The [Monday route](FIRST_DEPLOYMENT.md#weekly-publication) remains disabled by default. No workflow ran on GitHub for Phase 5. Next, review the local demo in both languages and check the first scheduled rate refresh separately. Weekly publication needs its own decision.

## 19 Dec 2026 · Documentation

I kept the launch evidence in `770328f962451cf4805c440c7098512a1881f8ca` before rewriting the guides in English. The distinction that matters for the next release is that an unchanged refresh won’t deploy anything. A manual deploy can reuse that same file.

The [offline checks](#repeatable-checks) passed with 225 Python and 34 Node tests, actionlint 1.7.12, 18 plain files and 19 demo files. Both two-day fixtures passed. A loopback HTTP check on port 8003 matched all 19 demo files byte for byte. The publication decision stayed unchanged. The first scheduled run and the full bilingual screen check still need evidence.

## 19 Dec 2026 · Phase 4C

### First Pages deployment

The [first deployment](https://github.com/Dae-Y/fx-lens/actions/runs/50472280869) ran from 17:44:17 to 17:45:00 AWST. Both publication flags were `true`. The [dashboard](https://dae-y.github.io/fx-lens/) showed ₩868.68 per A$1 for 18 Dec. That’s the launch figure.

| Launch evidence | Value |
| --- | --- |
| Code on `main` | [305063192e10aa0eccd0247070fac15d0a4d1e0f](https://github.com/Dae-Y/fx-lens/commit/305063192e10aa0eccd0247070fac15d0a4d1e0f) |
| Published `fx-data` | [43d507538bb5e5e6bae831429e571bc764fafca5](https://github.com/Dae-Y/fx-lens/commit/43d507538bb5e5e6bae831429e571bc764fafca5) |
| Deployment and artifact | `8685034022` and `17303154035` |
| [Rates](https://dae-y.github.io/fx-lens/data/public/rates.json) | v1, 2,931 observations from 2 Jan 2015 to 18 Dec 2026, 330,753 bytes |
| Rates SHA-256 | `f1dedab15145cb841dacff8a6aacfd00eca7f09c4651a3d2cf89dc2bd2894560` |

`gh workflow run refresh.yml --repo Dae-Y/fx-lens --ref main -f mode=deploy` reused the snapshot. `verify / test`, `build` and `deploy` passed. `refresh` skipped. The log showed the approved data SHA and `Verified as_of 2026-12-18`. Checks with `gh api` before and after found the same branch tips, HTTPS enforced, Pages set to GitHub Actions and both environments restricted to `main`.

I rebuilt from those two commits in a temporary directory with `scripts.build.build(..., require_public=True)` and `check_only=True`. The ZIP from `gh api repos/Dae-Y/fx-lens/actions/artifacts/17303154035/zip` matched GitHub’s SHA-256. All 19 regular files matched the rebuild and the deployed bytes. Python’s `http.client.HTTPSConnection` returned 200 for `/fx-lens/` and all files, including two stylesheets, nine JS modules, ECharts, the font, SVG, licences and NOTICE. `check_paths` resolved the project subpath. HEAD requests for the demo, preview and private rate files returned 404. The allowlist, `key_guard` and `scripts.build.BLOCKED` checks found no private material, CSV, RBA observations or extra files.

`read_snapshot` and `check_history` confirmed the dates, session digest, latest pair, BNM credit, licence and description of the cross-rates. Offline checks passed with 225 Python tests (15 workflow tests rerun separately), 34 Node tests, the Git guards and `git fsck --full --no-reflogs --no-dangling`.

At launch the only cron was `15 9 * * 1-5`. `ZoneInfo("Australia/Perth")` confirmed weekdays at 17:15. The first expected [scheduled run](https://github.com/Dae-Y/fx-lens/actions/workflows/refresh.yml?query=event%3Aschedule) was Monday 21 Dec. The manual run doesn’t verify the schedule.

### First BNM publication

I paused the first refresh when `gh api` showed both flags on. Pages had no deployments and `has_pages=false`, but a changed file would still qualify for a build. After approval, `gh api --method PATCH repos/Dae-Y/fx-lens/actions/variables/FX_PAGES_ENABLED -f name=FX_PAGES_ENABLED -f value=false` turned off Pages alone. The list and individual variable checks agreed before and after. The remote approval and `main` matched the local copies.

`.venv/bin/python -m scripts.bnm --live --from 2015-01-01` matched the [approved sessions](rates-publication.json). Independent `Fraction` calculations matched all 5,862 rates and the latest [BNM display](https://data.bnm.gov.my/dashboards/exchange-rates) after accounting for its 100-won unit.

The [first refresh](https://github.com/Dae-Y/fx-lens/actions/runs/50470828103) published 2,931 observations. Running `gh workflow run refresh.yml --repo Dae-Y/fx-lens --ref main -f mode=refresh` [again](https://github.com/Dae-Y/fx-lens/actions/runs/50471064221) left `fx-data` at `43d5075`. Both runs passed verification and refresh, skipped build and deploy and produced no artifacts. Afterwards Pages reported `has_pages=true`, `build_type=workflow` and `status=null` with zero deployments. Site approval came separately.

<details>
<summary>Branch checks and the missing empty tree</summary>

GitHub’s commit, recursive tree and file APIs agreed with the following commands.

```bash
git fetch --no-tags origin refs/heads/fx-data:refs/remotes/origin/fx-data
git ls-remote --heads origin refs/heads/main refs/heads/fx-data
git rev-list --parents origin/fx-data
git ls-tree -rl origin/fx-data
git show origin/fx-data:data/public/rates.json
```

Two commits, one regular file. `read_snapshot`, `check_history` and Node’s `loadSnapshot("public")` verified the file. No duplicates, missing dates or weekends appeared. The longest interval was six days. Recomputing the JSON from the CSV matched every byte. `cmp` confirmed the repeat.

Local `git fsck` reported a missing empty tree. A separate `git clone --single-branch --no-tags --branch fx-data` passed `git fsck --full --no-reflogs` and both guards. In the original clone, `git fetch --refetch --no-tags --no-auto-maintenance origin refs/heads/fx-data:refs/remotes/origin/fx-data` fixed the missing object. `git fsck --full --no-reflogs --no-dangling` passed without changing history.

Python passed 225 tests and Node passed 34. Both guards passed. A separate `.venv/bin/python -m pytest -q tests/test_workflows.py tests/test_public_rates.py tests/test_bnm.py` passed 104 tests, including unchanged refresh and manual deployment.

</details>

### Approval and the data branch

On 19 Dec I approved only the derived BNM noon middle rates from 1 Jan 2015. The [record](rates-publication.json) changed to `approved=true` and `approved_on=2026-12-19`. The reviewed end date, 18 Dec, and session digest stayed fixed. The [catalogue](https://data.gov.my/data-catalogue/exchangerates_daily_1200) and [attribution terms](https://creativecommons.org/licenses/by/4.0/legalcode.en#s3a) supported publishing the derived data with credit, source, licence and an explanation in both languages.

The [push](https://github.com/Dae-Y/fx-lens/actions/runs/50453061246) and [manual dry run](https://github.com/Dae-Y/fx-lens/actions/runs/50453124214) for `1bc423e` passed `verify / test` only. No artifacts. Both flags and `has_pages` were false. `deployment-branch-policies` showed only `main` for `fx-rates` and `github-pages`, with no tags or required reviewers.

The original bootstrap would have copied the app’s history. After `git fetch --no-tags origin` and `git ls-remote --heads origin refs/heads/fx-data` confirmed the branch was absent, I used `git worktree add --orphan -b fx-data`, `git commit --allow-empty` and `git push origin refs/heads/fx-data:refs/heads/fx-data`. The [root commit](https://github.com/Dae-Y/fx-lens/commit/74a6b2974eb71439493f16485529656b1fa308c0) had no parent or files. The empty tree API returned 404. A separate clone confirmed one commit with `git rev-list --count HEAD`, zero files with `git ls-tree -r --name-only HEAD` and clean fsck and guard results.

[Ruleset 29971805](https://github.com/Dae-Y/fx-lens/rules/29971805) blocked deletion and force pushes on `fx-data` with no bypass. Required PRs and checks on `main` and repository-wide SHA enforcement were off. The workflows themselves pinned every action.

The offline suite passed 225 Python tests including 15 workflow checks and 34 Node tests. `python3 -m pip --isolated --no-cache-dir check`, actionlint 1.7.12, both fixtures, builds (18 and 19 files) and guards passed. Both publication commands exited 1 as expected with the local gate off. `bash -n` passed five guide blocks. A temporary Git repo rejected a second bootstrap and empty deployment. The actual sparse checkout and commit steps added only the synthetic rate file and skipped an unchanged repeat. The 19-file build passed. The snapshot check accepted one valid case and rejected seven.

### Before the first code push

Approval covered a code push and a dry run only. `git remote get-url`, `git fetch origin`, `git rev-list --left-right --count origin/main...main` and `git merge-base --is-ancestor origin/main main` confirmed `Dae-Y/fx-lens` at `8a23fe4`, zero remote-only commits and five local commits before 4C. `gh api` showed just `main`, both flags off and no runs, artifacts or Pages history. The approval was still `false` with no date.

The previous checks passed again (225 Python, 15 workflow, 34 Node, both fixtures, both builds and the offline preview). Both publication commands refused to run. `git ls-tree -r` and `git cat-file` on the five commits and index found only synthetic fixtures and no private files, ZIPs or live snapshots. Next came the [push](https://github.com/Dae-Y/fx-lens/actions/workflows/refresh.yml?query=branch%3Amain+event%3Apush) and [manual](https://github.com/Dae-Y/fx-lens/actions/workflows/refresh.yml?query=branch%3Amain+event%3Aworkflow_dispatch) checks above.

### Preparing for Pages

Phase 4B commit `642ad8756e8cab1dc5c4fb8d1c5ca7d711801d5d` contained 22 reviewed files. Guards passed before and after. The public GitHub API confirmed the SSH target’s default branch at `8a23fe4`, unprotected with no visible rulesets, environments or Pages site. Admin settings and token write access were still unknown.

I kept the [publication proposal](rates-publication.json) off while checking the [licence](https://creativecommons.org/licenses/by/4.0/legalcode.en). The v1 attribution gained the licence URL and calculation credit. Only the preview accepts the old wording for migration. Rebuilding offline preserved every observation. Plain and Pages builds dropped local captions and paths. The workflow now checks lowercase `true` in addition to [Actions expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions), which ignore case.

Offline results were 225 Python, 15 workflow and 34 Node tests, actionlint 1.7.12, both fixtures, 18 plain, 19 demo and 19 preview files. The two publication gates exited 1. Temporary data tests blocked empty, late and incomplete input, then recovered to a 19-file build. `node --experimental-vm-modules --input-type=module` resolved nine JS modules under `/fx-lens/` and rejected the next session until the simulated date advanced. One public URL, no fallback. The seven pinned actions matched their tags. Checks covered 14 working files, local links, five shell blocks and two simulated deployment checks. Mismatched dates or bytes, demo or preview files and missing credit all failed. No live deployment at this point.

## 19 Dec 2026 · Phase 4B

### Final comparison

After the local preview design and figures were approved, I recalculated the three cross-rates and both application orders independently with 60-digit `Decimal`. All 2,931 sessions and the date digest matched. Shares and percentiles display one decimal place.

For 18 Dec 2026, 1M began on 18 Nov (23 observations) and 6M on 18 Jun (128). Six observations were below the latest 6M rate and one equalled it. `node --input-type=module` reproduced 1M → 6M → 1M, including dates, extremes and calculations, within 10⁻¹² before rounding. The synthetic button test now exercises chart, table, contributions, text, scenarios, ranks and both comparison modes.

The final check passed 220 Python tests, 34 Node tests across two files, JS syntax, pinned dependencies, actionlint 1.7.12, both fixtures, the 18/19/19-file builds and guards on 22 working files. Rebuilding the preview from the saved CSV matched all bytes. The public commands stayed blocked pending separate approval.

### Choosing the publication window

`.venv/bin/python -m scripts.bnm --live --from 2015-01-01 --to 2026-12-18` and an independent count agreed on the requested window. I kept the query start separate from the first observation so a holiday on 1 January wouldn’t look like lost data.

| Check | Result |
| --- | --- |
| Dates | 2 Jan 2015 to 18 Dec 2026, no weekends, longest interval six days |
| CSV | 8,793 rows, 2,931 each for middle, buy and sell. No duplicate or missing middle rows |
| Calendar | 31 BNM observations since 2023 coincided with NSW closures. All retained |
| Independent 50-digit calculation | Both AUD pairs matched after conversion. USD/KRW error below ₩10⁻¹². Latest AUD/USD and USD/KRW matched at six decimals and AUD/KRW at two |
| Python and JS | Eight ranges matched, including both languages’ chart counts. ALL had 2,931 sessions and 5Y had 1,226 |

`.venv/bin/python -m scripts.preview_bnm --live` produced a separate preview with only `data/bnm-preview.json` for rates. An unchanged rerun preserved inode and mtime. `.venv/bin/python -m scripts.preview_bnm --check` passed. With `.venv/bin/python -m http.server 8002 --bind 127.0.0.1 --directory .cache/bnm-preview/dist`, the root and 19 files returned 200 with matching contents. Seven off-path requests returned 404. The server stopped after the check.

At this point 220 Python (14 workflow) and 33 Node tests passed, with actionlint 1.7.12, six pins checked via `importlib.metadata`, both fixtures, all three builds and guards on 22 files. Local publication stayed blocked. A completely absent new weekday still needs a holiday or release check. The CSV alone can’t distinguish a closure from a delay.

### Initial investigation

Phase 4 commit `b6aa9dba8049e215ada22ff4cb62839f206bad3c` contained 14 files and passed both guards. I tested the catalogue’s history from 2003 separately from the longest usable series. The [CSV](https://storage.data.gov.my/finsector/exr/daily_1200.csv) returned HTTP 200 with 3,904,967 bytes, SHA-256 `5b0bc3481753a03e2267e121e3b90dbc25a66bb4f7394af7c68c648280a9aab5`. It stayed outside the repository.

| Window | What the file contained |
| --- | --- |
| 2 Jan 1997 to 18 Dec 2026 | 29 columns, 18,984 rows, 7,384 middle and 5,800 each buy and sell. No repeated date/type. All 244 middle rows in 1997 lacked AUD and KRW |
| `.venv/bin/python -m scripts.bnm --live --from 2003-01-01 --to 2026-12-18` | 5,895 sessions from 2 Jan 2003, no weekends |
| `bnm.normalise` from 1 Jan 1998 to 18 Dec 2026 | 7,140 sessions from 2 Jan 1998, including four Saturdays in 2002 |

Both windows passed `check_history` with no missing or invalid legs and a maximum interval of seven days. Independent 50-digit calculations matched both AUD rates. USD/KRW and adjacent contribution sums differed by less than ₩2.3 × 10⁻¹³. Node accepted all 7,140 rows in memory and matched Python for eight ranges.

The public path now accepted BNM alone. The private collector, synthetic demo and dashboard layout stayed separate. Offline checks passed 204 Python and 31 Node tests, both fixtures, 18/19 files, actionlint 1.7.12, pins and scans on 20 files. Only temporary synthetic inputs exercised successful public builds.

## 19 Dec 2026 · Phase 4

### Before committing

Two regression tests caught quoted credential fields in JSON. The writer and uploader now check each branch lookup separately. Otherwise two failed lookups could compare equal as empty strings. The rerun passed 156 Python and 30 Node tests, seven tracked-path cases, five simulated branch lookups and the remaining checks below. Public release stayed off while I looked for a source with clear reuse terms.

### First workflow tests

After screen approval I committed the 19 Phase 3 files as `393e05988098be9a142972ace9ded712ca927e52`. I chose a separate `fx-data` branch to keep routine updates away from protected app code. The initial workflow reused the private collector’s in-memory validation. BNM came later. The ignored checkout was `published/`. Nothing had been pushed.

[CI](../.github/workflows/ci.yml) had read access on PRs and reusable calls. The [refresh workflow](../.github/workflows/refresh.yml) accepted trusted pushes, manual runs and the weekday schedule. Only the writer had contents write access. The build read contents and Pages. The separate deployment job could write Pages and request identity. A run and attempt number tied the artifact to the build. I checked [Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) and [schedule semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) and compared tags and `action.yml` for [checkout v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1), [setup-python v7.1.0](https://github.com/actions/setup-python/releases/tag/v7.1.0), [setup-node v7.2.0](https://github.com/actions/setup-node/releases/tag/v7.2.0), [configure-pages v6.0.0](https://github.com/actions/configure-pages/releases/tag/v6.0.0), [upload-pages-artifact v5.0.1](https://github.com/actions/upload-pages-artifact/releases/tag/v5.0.1), [deploy-pages v5.0.1](https://github.com/actions/deploy-pages/releases/tag/v5.0.1) and the nested [upload-artifact](https://github.com/actions/upload-artifact/commit/043fb46d1a93c77aae656e7c1c64a875d1fc6a0a).

Actionlint rejected `queue: max`. I kept the default queue with `cancel-in-progress: false`. I also replaced the old approval constant in tests and used an external copy to test hard links on input and output separately. The initial blanket data rule blocked recovery PRs. Seven temporary Git cases confirmed the narrower exception for `data/public/rates.json` on `fx-data` and blocked data on `main`, ZIPs, private files, builds and nested checkouts.

The first pass had 154 Python tests, including YAML, Bash syntax, permissions, both Perth conversions, holidays, revisions and failure routes. Only weekdays were scheduled. Node passed 30 tests. The fixture dry run returned two sessions. Plain and demo checks passed with 18 and 19 files. The two gated commands exited 1 and a temporary approved build passed with 19 files. A sparse checkout accepted the first file without committing or pushing.

<details>
<summary>Dependency and path checks</summary>

```bash
.venv/bin/python -m pip --isolated install --disable-pip-version-check --no-index --no-cache-dir --no-deps --only-binary=:all: -r requirements.txt
.venv/bin/python -m pip --isolated --no-cache-dir check
git check-ignore -v --no-index published/data/public/rates.json data/private/rates.json .cache/ .env .venv/ dist/
```

PyYAML 6.0.5 brought the total to six pinned packages. All six paths were ignored. The actionlint 1.7.12 archive matched the published SHA-256. The working tree, index and history checks passed.

</details>

## 19 Dec 2026 · Phase 3

The final screen review approved the calculations and the analysis panel’s date range (`2026.11.18 → 2026.12.18` or `18/11/2026 → 18/12/2026`). Screen readers get a sentence. Rerunning the suite gave 104 Python and 30 Node tests, including single dates, and 18/19 files.

Before that, Phase 2 commit `edd3cf68c029b284213aba7e4ef382bb0ed5aa63` included 23 reviewed files. The first analysis pass used [the same examples](../tests/fixtures/analysis.json) in Python and JS. I added a common zero to the bars, adjusted the axis labels and hid the empty news area. The calculator and methodology start collapsed. The [calculation notes](../FX-LENS-SETUP.md#reproduce-the-figures) give the thresholds and formulae.

A$50 at rates ₩0.01 apart sometimes showed a zero difference. Subtracting the unrounded converted amounts before display fixed it. Tests cover both signs. Synchronous Python calls from Node hit `EPERM` in the sandbox and passed outside. Switching the comparison to the existing asynchronous approach let both suites run inside it.

The first pass had 104 Python tests and 29 Node tests across two files. All eight demo periods matched before rounding. `node --input-type=module` with simulated controls made zero data requests in the 18-file plain build and one in the 19-file demo. It checked both languages, quick amounts, manual rates, simulator reset and preference storage. Syntax, whitespace, working files and both guards passed.

## 19 Dec 2026 · Phase 2

Phase 1 commit `f89719822037a7d8e4eaa05beb75f7d76e05dad4` excluded the local ZIP. The desktop layout passed personal review. The demo used a fixed seed for 1,566 weekdays from 18 Dec 2020 to 18 Dec 2026. It shared the public loader, labelled synthetic data, kept the empty weekly period independent and warned about real rates older than seven days. Only language and range persisted.

I checked the npm SHA-512 digests for ECharts 6.1.0 Common and IBM Plex Sans (Fontsource 5.3.1). The build checks SHA-256 on the vendored files, licences and NOTICE. Python passed 75 tests (64 existing and 11 build checks). Node passed 11 tests in `tests/dashboard.test.js` including dates, staleness and chart coordinates at 288 and 710 px without a browser. Plain and demo builds had 16 and 17 files. Loopback checks confirmed status 200, bytes and media types for all 17. Separate tests checked `/fx-lens/`. Both suites and builds passed again before commit, along with JS syntax and the Git checks.

## 19 Dec 2026 · Phase 1 review

I unpacked `fx-lens-phase1-fixes.zip` in a temporary directory and compared eight files before merging. The archive and earlier cache stayed untouched. Python passed 64 tests. Two fixture runs preserved bytes, mtime and inode on the second run. `git check-ignore -v data/private/ data/private/rates.json .cache/ .cache/fixtures/demo-rates.json` matched all four paths. The index held 18 starter and Phase 1 files with just one synthetic JSON fixture. Both guards passed.

The review had found that dropping the first of seven sessions in the same year left six apparently valid rows. I’d inferred the start from what remained. Checking `coverage_start` and `as_of` against both ends now stops that loss before a fetch. Live data moved to the ignored private path. I replaced example values with synthetic ones and removed RBA credit from fixtures.

The review ZIP lacked the raw fixture, so the tests supplied its format and values. A separate Python 3.12 environment passed 58 original and 64 revised tests. The second fixture run returned `unchanged`. The calendar had 997 sessions. Four quotes for 17–18 Dec matched the [official table](https://www.rba.gov.au/statistics/frequency/exchange-rates.html). Network limits prevented a second full check of all 1,994 quotes.

## 18 Dec 2026 · Phase 1

### Private RBA rates

I started with [Frankfurter v2](https://frankfurter.dev/providers/rba/) filtered to RBA. `GET /v2/rates?base=AUD&quotes=USD,KRW&providers=RBA&from=2026-12-17&to=2026-12-18` returned HTTP 200 and four `date/base/quote/rate` records. Both quotes were per A$1. `expand=providers` let me check the source, date and value. The collector allowed three GET attempts, a ten-second socket timeout and 2 MiB per response.

`.venv/bin/python -m scripts.refresh_rates --live --from 2026-12-17 --to 2026-12-18 --dry-run` verified two sessions without writing. Comparing `frankfurter.fetch` and `normalise` against [F11.1](https://www.rba.gov.au/statistics/tables/csv/f11.1-data.csv) from 1 Jan 2023 to 18 Dec 2026 matched all 997 dates from 3 Jan, 997 `FXRUSD` and 997 `FXRSKW` values. Source: RBA 2023, 2024, 2025, 2026. I checked definitions in the [historical tables](https://www.rba.gov.au/statistics/historical-data.html) for 2018–22 and 2023 onwards. Frankfurter’s coverage ruled out an earlier overlap check. No backfill.

The [series notes](https://www.rba.gov.au/statistics/frequency/definitions-sources.html) describe the usual 4 pm Sydney WM/Reuters USD fixing. Other crosses may use it too. [RBA sections 2, 3 and 5](https://www.rba.gov.au/copyright/) and [LSEG’s WMR information](https://www.lseg.com/en/ftse-russell/benchmarks/wmr-fx-benchmarks) left redistribution unresolved. Keep those rates and derivatives private. F11.1 and the [2026](https://www.rba.gov.au/schedules-events/bank-holidays/) and [2027](https://www.rba.gov.au/schedules-events/bank-holidays-2027.html) notices cover 2023–27. Update `NSW_CLOSURES` before using the private collector in 2028.

### First offline run

The original collector checked five overlapping sessions, accepted identical duplicates and required approval for revisions. It revalidated a temporary file before atomic replacement. The original fixture output was `.cache/fixtures/rates.json`. The review changed that path.

On Python 3.12.3, `python3 -m venv .venv`, `.venv/bin/python -m pip --isolated install --no-index -r requirements.txt` and `.venv/bin/python -m pip --isolated check` confirmed five installed pins after initial installation. Both `.venv/bin/python -m pytest -q` and `.venv/bin/pytest -q` passed 58 tests with simulated HTTP, including retries, conflicts, missing legs, outages and replacement failures. The two-row fixture returned `unchanged` on repeat. `git check-ignore -v --no-index .env .env.local scratch.env credentials.json .venv/ data/raw/ dist/` matched every path. Separate `key_guard.check_name`, `SECRET`, `ASSIGN` and `read_snapshot` checks covered 12 working files and one fixture. No public file was written.

### Repeatable checks

These commands recur in the notes. The two public checks below were expected to exit 1 with publication disabled locally. Live provider checks and GitHub runs are recorded separately.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q tests/test_workflows.py
node --test
node --test --test-isolation=none
for file in js/*.js js/*/*.js tests/*.js; do node --check "$file"; done
actionlint .github/workflows/ci.yml .github/workflows/refresh.yml
.venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18
.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18
.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18 --dry-run
.venv/bin/python -m scripts.build
.venv/bin/python -m scripts.build --check
.venv/bin/python -m scripts.build --demo
.venv/bin/python -m scripts.build --demo --check
git status --short --branch
git log --oneline origin/main..main
git diff --check
git diff --cached --name-only
git diff --cached --check
git ls-files -ci --exclude-standard
python3 scripts/key_guard.py check
python3 scripts/key_guard.py history
.venv/bin/python -m scripts.public_rates --check-approval
.venv/bin/python -m scripts.build --require-public --check
```
