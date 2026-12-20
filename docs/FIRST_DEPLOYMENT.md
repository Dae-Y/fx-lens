# Deploy and recover FX Lens

Choose `deploy` to publish the existing snapshot. Choose `refresh` to check for new BNM observations. If the rates haven’t changed, `refresh` skips the build.

## Run a deployment

1. Check [main](https://github.com/Dae-Y/fx-lens/tree/main), [fx-data](https://github.com/Dae-Y/fx-lens/tree/fx-data) and the [approval record](rates-publication.json). A push to `main` can publish the site. Make sure the code and data commits are the ones you reviewed.
2. Open **Actions → Refresh and Pages → Run workflow** on `main`. Start a [new run](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) with the mode below. Check the job results before approving a deployment.
3. Compare the site with the data commit. A green deployment alone doesn’t tell you which session is on screen.

| Trigger | Expected result |
| --- | --- |
| PR or `dry-run` (default) | [Offline CI](../.github/workflows/ci.yml) tests fixtures. No provider request, data write or artifact. |
| `refresh` or weekdays at 17:15 Perth (`15 9 * * 1-5` UTC) | Check the full BNM series and commit only a changed `data/public/rates.json`. With Pages on, build that commit in the same run. |
| `deploy` or a push to `main` | Skip collection and build from the latest approved snapshot with both flags on. |
| `news-check` | With weekly collection enabled, check the official release indexes and the approved rates. No write or deployment. |
| `news-publish` or Monday at 07:15 Perth (`15 23 * * 0` UTC) | Use the same protected weekly job to publish changed links for the last completed Perth week. |

The [workflow](../.github/workflows/refresh.yml) checks the tips of both branches before writing and before uploading. Only the two writers have `contents: write`. The read-only build runs `python3 -m scripts.build --require-public` and again with `--check`. Only `dist/` goes to the [Pages artifact](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages). Only the `github-pages` job has `pages: write` and `id-token: write`.

I kept publication in one run because a [push with the built-in token](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow) may not start another workflow. Production runs share a [queue](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency). A newer request can replace a pending one. If that happens, start a fresh run on the latest `main`. [Schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) can run late. After 60 days of inactivity in a public repository, check whether you need to [enable the workflow again](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows).

## Weekly publication

Weekly collection is disabled by default. Review the [sources and coverage](WEEKLY_SOURCES.md) with the local read-only check before opting in. On `main`, setting `FX_WEEKLY_NEWS_ENABLED=true` alongside `FX_PUBLIC_RATES_ENABLED=true` enables the manual checks, manual publication and the Monday schedule. The normal Pages flag still controls deployment.

Run `news-check` first. Expect `verify` and `news` to run with read access. Compare the week, selected IDs and exclusions with the local check before choosing `news-publish`.

Both manual and scheduled publication collect fresh metadata, then `weekly` in the `fx-rates` environment checks the same data SHA and validates the proposed edition again. It can change only `data/public/brief.json`. An unchanged edition skips the commit and build. A changed edition uses its exact data commit for Pages in the same run. A daily refresh leaves the edition alone.

## Check the snapshot

Run from the project root after deployment. Confirm the fetched head matches the data SHA in the run. The comparison should pass and print the observation date and count.

```bash
git fetch origin &&
git show -1 --name-only --format=oneline origin/fx-data &&
python3 - <<'PY'
import json, subprocess
from urllib.request import urlopen
from scripts.rates import BNM_ATTRIBUTION, BNM_SOURCE_URL
base = "https://dae-y.github.io/fx-lens/"
path = "data/public/rates.json"
brief = "data/public/brief.json"
paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "origin/fx-data"], text=True).splitlines()
assert paths in ([path], [brief, path])
with urlopen(base, timeout=15) as page:
    html = page.read()
    assert page.geturl() == base and b'data-snapshot="public"' in html
    assert (b'data-weekly="available"' in html) == (brief in paths)
def check(name):
    with urlopen(base + name, timeout=15) as response:
        assert response.geturl() == base + name
        raw = response.read()
    assert raw == subprocess.check_output(["git", "show", "origin/fx-data:" + name])
    return json.loads(raw)
if brief in paths:
    edition = check(brief)
    print(edition["week_start"], edition["week_end"], edition["status"])
data = check(path)
assert data["source_url"] == BNM_SOURCE_URL and data["attribution"] == BNM_ATTRIBUTION
assert all(set(row) == {"date", "aud_usd", "aud_krw"} for row in data["rows"])
assert (data["provider"], data["origin"]) == ("BNM", "bnm")
assert data["coverage_start"] == data["rows"][0]["date"] == "2015-01-02"
assert data["as_of"] == data["rows"][-1]["date"]
assert "https://creativecommons.org/licenses/by/4.0/" in data["attribution"]
print(data["as_of"], len(data["rows"]))
PY
```

Compare `Verified as_of` with the [last BNM session](https://data.gov.my/data-catalogue/exchangerates_daily_1200), the [public JSON](https://dae-y.github.io/fx-lens/data/public/rates.json) and the [dashboard](https://dae-y.github.io/fx-lens/). Check 1M and 6M, the chart, fonts and credit in both languages. A preview or demo label means the wrong build is live.

The approval’s `coverage_start` is the query date. The snapshot starts on the first observation. Hash the ascending session dates from the query date through `reviewed_through` as `YYYY-MM-DD`, each followed by LF, with SHA-256. This catches missing sessions without fixing the future row count. Before extending history, [check the CSV](../FX-LENS-SETUP.md#preview-the-bnm-data) with an earlier start, retain all existing dates and values, update both bounds and `session_dates_sha256` together and get fresh approval.

## Access and first publication

Keep code publication, data publication and site launch separate. For a new installation, start both [repository variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables) at `false`. Only lowercase `true` enables them.

1. Allow GitHub actions and local reusable workflows. Require full commit SHAs and [read-only defaults](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository). Give fork PRs no write access or secrets. [Protect main](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) against deletion and force pushes. Require PRs and select the `test` check once Offline CI reports it. A required PR review needs another reviewer.
2. Restrict both [environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), `fx-rates` and `github-pages`, to branch `main` only. Consider required reviewers for launch. They also hold scheduled jobs. Preventing self-review can block a sole reviewer.
3. Review `git status --short --branch`, `git fetch origin`, `git rev-list --left-right --count origin/main...main` and `git log --oneline origin/main..main`. Expect a clean tree and zero remote-only commits. Run the [guards](../FX-LENS-SETUP.md#keep-local-files-private). After an authorised push or merged PR, check `dry-run`.
4. Confirm the approved scope and the isolated branch. Block deletions and force pushes on [fx-data](https://github.com/Dae-Y/fx-lens/rules/29971805). Keep ordinary writes limited to trusted maintainers and the writer. If protection rejects a write, use a reviewed recovery PR. Never weaken the rules or substitute a personal token.
5. Once approved, set `FX_PUBLIC_RATES_ENABLED=true` and verify `FX_PAGES_ENABLED=false`. Scheduled writes are now possible. Run `refresh` and check that only the rate file appeared. A second unchanged run should leave the SHA alone.
6. With site approval, select **Settings → Pages → Source → [GitHub Actions](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)** and enforce HTTPS. Keep rates enabled, set `FX_PAGES_ENABLED=true` and run `deploy`. Recheck both SHAs immediately before approval.

<details>
<summary>One-off bootstrap for a repository without fx-data</summary>

Skip this for the existing repository. I used an [orphan worktree](https://git-scm.com/docs/git-worktree) to avoid copying the app and its history onto the data branch. The first commit must have no parent and no files. Deployment should fail until the first refresh.

```bash
(
  set -eu
  git fetch --no-tags origin
  git log -1 --oneline origin/main
  test "$(git branch --show-current)" = main
  test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
  existing=$(git ls-remote --heads origin refs/heads/fx-data)
  test -z "$existing"
  test -z "$(git branch --list fx-data)"
  guard="$(git rev-parse --show-toplevel)/scripts/key_guard.py"
  bootstrap=$(mktemp -d)
  git worktree add --orphan -b fx-data "$bootstrap"
  (
    cd "$bootstrap"
    git diff --cached --name-only
    git diff --cached --check
    git diff --cached --quiet
    python3 "$guard" check
    git commit --allow-empty -m "data: initialise empty public rates branch"
    test "$(git rev-list --count HEAD)" = 1
    test -z "$(git ls-tree -r --name-only HEAD)"
    python3 "$guard" history
  )
  git worktree remove "$bootstrap"
  git push origin refs/heads/fx-data:refs/heads/fx-data
  git fetch --no-tags origin
  test "$(git rev-parse origin/fx-data)" = "$(git rev-parse fx-data)"
  git ls-tree -r --name-only origin/fx-data
)
```

</details>

## If something goes wrong

**Missing or revised rates.** A blank weekday could be a holiday or a late release. Check BNM before running `refresh` again. Never fill a gap. A missing, changed or inserted historical row, a gap over seven days or a snapshot over seven days old stops publication. Check units if a value falls outside the following bounds.

| Quote | Minimum inclusive | Maximum exclusive |
| --- | ---: | ---: |
| MYR per AUD or USD | 1 | 10 |
| MYR per won | 0.001 | 0.01 |
| AUD/USD | 0.2 | 2 |
| AUD/KRW | 100 | 5,000 |
| USD/KRW | 200 | 5,000 |

**Build or deployment failure.** If the new snapshot is sound, fix the build or access issue and start a fresh `deploy`. Discard old artifacts.

**Incorrect publication.** Set the rates, Pages and weekly flags to `false` and cancel pending and running jobs. [Unpublish the site](https://docs.github.com/en/pages/getting-started-with-github-pages/unpublishing-a-github-pages-site) if necessary. Git history remains. For code, open a revert PR against `main`. For data, branch from `origin/fx-data` and use `git restore --source=<verified-sha> -- data/public/rates.json` for a recovery PR against `fx-data`. For a weekly issue, restore only `data/public/brief.json`. Check the restored file with trusted code from `main`. Verify attribution, dates and approval. Refresh stale data before re-enabling Pages, then repeat the deployment checks.

## First launch

On 19 Dec 2026, the [first refresh](https://github.com/Dae-Y/fx-lens/actions/runs/50470828103) wrote the snapshot and the [repeat](https://github.com/Dae-Y/fx-lens/actions/runs/50471064221) left it alone. The [manual deployment](https://github.com/Dae-Y/fx-lens/actions/runs/50472280869) finished at 17:45 AWST. See the [launch record](PROGRESS.md#first-pages-deployment) for commits, dates and checks.
