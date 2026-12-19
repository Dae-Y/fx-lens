# 첫 배포 체크리스트

대상은 [Dae-Y/fx-lens](https://github.com/Dae-Y/fx-lens)의 기본 브랜치 `main`과 [프로젝트 사이트](https://dae-y.github.io/fx-lens/)입니다. 아래는 **소유자가 승인한 단계만 순서대로 실행**하는 절차입니다. 화면 검토, 코드 푸시, 실측 자료 공개, Pages 배포는 각각 별도 결정입니다.

## 1. 코드만 올리고 드라이런 확인

- [ ] **Settings → Secrets and variables → Actions → Variables**에서 [저장소 변수](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables) `FX_PUBLIC_RATES_ENABLED`와 `FX_PAGES_ENABLED`를 모두 미설정 또는 `false`로 두세요. 환경 변수나 Secret에 넣지 않습니다.
- [ ] **Settings → Actions → General**에서 저장소의 재사용 워크플로와 **Allow actions created by GitHub**를 허용하고 **Require actions to be pinned to a full-length commit SHA**를 선택합니다. **Workflow permissions** 기본값은 **Read repository contents and packages permissions**입니다. 포크 PR에 쓰기 권한이나 비밀값을 허용하지 않습니다. [Actions 설정](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository)
- [ ] 4C 변경까지 검토해 별도 커밋한 뒤 아래를 실행합니다. 로컬 `main`이 깨끗하고 첫 숫자(원격에만 있는 커밋)가 0인지 확인하세요. 기존 보호 규칙이 직접 푸시를 막으면 `git push origin main:refs/heads/review-first-deployment` 후 `main` 대상 PR로 진행합니다.

```bash
git switch main &&
git fetch origin &&
git status --short --branch &&
git rev-list --left-right --count origin/main...main &&
git log --oneline origin/main..main
```

검토한 코드의 푸시가 승인되면 실행합니다.

```bash
test "$(git branch --show-current)" = main &&
test -z "$(git status --porcelain)" &&
git merge-base --is-ancestor origin/main main &&
python3 scripts/key_guard.py check &&
python3 scripts/key_guard.py history &&
git push origin main:refs/heads/main
```

- [ ] `main` 푸시의 `verify / test`를 확인한 뒤 **Actions → Refresh and Pages → Run workflow → Branch main → mode dry-run**을 실행합니다. `verify / test`만 통과하고 `refresh`·`build`·`deploy`는 생략돼야 합니다. 공급자 요청, 데이터 브랜치 쓰기, 아티팩트 업로드가 없어야 합니다. [수동 실행](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
- [ ] **Settings → Rules → Rulesets → New branch ruleset**에서 `main` 대상 **Active**, **Restrict deletions**, **Block force pushes**, **Require a pull request before merging**을 적용합니다. PR의 **Offline CI**에서 실제 `test` 검사가 보고되면 **Require status checks to pass**에 그 검사를 지정하세요. 검토자를 지정했다면 작성자 외 승인자가 필요합니다. [브랜치 규칙](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)

## 2. 실측 공개 승인과 브랜치 준비

- [ ] **여기서 공개 승인을 기다립니다.** [BNM 1200](https://data.gov.my/data-catalogue/exchangerates_daily_1200)의 `middle`만 2015-01-01부터 조회합니다. 첫 관측일은 2015-01-02입니다. 날짜별 `aud_usd`·`aud_krw` 파생값, 실제 양 끝 날짜, BNM·data.gov.my 출처, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)과 계산 설명을 담은 `data/public/rates.json` 한 파일만 공개합니다. 원본 CSV, RBA, 개인 파일, 미리보기·데모는 제외합니다.
- [ ] 소유자가 Git 공개를 명시적으로 승인한 뒤에만 [공개 기록](rates-publication.json)의 `approved`를 `true`로, `approved_on`을 실제 승인일(퍼스 `YYYY-MM-DD`)로 바꿔 검토 PR로 반영합니다. 출처·라이선스·검증 구간과 날짜 해시를 유지합니다. 두 변수는 계속 꺼 둡니다.
- [ ] **Settings → Environments → New environment**에서 `fx-rates`와 `github-pages`를 만듭니다. 둘 다 **Deployment branches and tags → Selected branches and tags → Add deployment branch or tag rule → Branch → main**만 허용합니다. 첫 실행에는 **Required reviewers**를 권장합니다. 본인이 유일한 검토자라면 **Prevent self-review**를 켜면 직접 시작한 작업을 승인할 수 없습니다. 검토자를 계속 두면 예약 실행도 대기합니다. [환경 보호](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [ ] 검토한 원격 `main`에서 `fx-data`를 **한 번만** 만듭니다. 아래 명령은 이미 브랜치가 있으면 생성을 건너뜁니다. 이 경우 기존 이력을 확인하고 유지하세요.

```bash
git fetch origin &&
git log -1 --oneline origin/main &&
existing=$(git ls-remote --heads origin refs/heads/fx-data) &&
test -z "$existing" &&
git push origin refs/remotes/origin/main:refs/heads/fx-data
```

- [ ] `fx-data`에도 **Active**, **Restrict deletions**, **Block force pushes**를 설정하세요. 쓰기 권한은 신뢰하는 관리자와 갱신 절차로 제한합니다. 자동 갱신에는 `GITHUB_TOKEN`의 일반 푸시가 필요합니다. 보호 규칙이 거절하면 중단하고 승인된 복구 PR 절차를 사용하세요. 강제 푸시, 규칙 완화, 개인 토큰 대체는 하지 않습니다. 브랜치가 없으면 체크아웃이 실패하고 첫 파일이 없으면 `deploy`가 중단됩니다.

## 3. 첫 갱신 후 Pages 배포

1. **Variables → New repository variable**에서 `FX_PUBLIC_RATES_ENABLED=true`만 설정합니다. **이때부터 예약 갱신도 Git에 실측 자료를 공개할 수 있습니다.** 월~금 퍼스 17:15(`15 9 * * 1-5` UTC)와 겹치는지 확인합니다.
2. 같은 **Run workflow**에서 `main`·`refresh`를 실행합니다. `fx-rates` 검토 후 `verify`와 `refresh` 성공, `build`와 `deploy` 생략을 확인합니다. 첫 데이터 커밋의 변경이 `data/public/rates.json` 하나인지, 기준일이 실제 마지막 발표일인지 대조합니다. 변동이 없으면 새 커밋이 없습니다.

   ```bash
   git fetch origin &&
   git show -1 --name-only --format=oneline origin/fx-data &&
   git show origin/fx-data:data/public/rates.json | python3 -c '
   import json, sys
   d = json.load(sys.stdin)
   assert d["as_of"] == d["rows"][-1]["date"]
   print(d["provider"], d["coverage_start"], d["as_of"], d["source_url"], d["attribution"])'
   ```

3. 소유자가 사이트 공개를 승인하면 **Settings → Pages → Build and deployment → Source → GitHub Actions**로 지정하고 `github-pages`의 `main` 제한을 재확인합니다. `FX_PAGES_ENABLED=true`를 추가하고 `FX_PUBLIC_RATES_ENABLED=true`를 유지합니다. [Pages 소스 설정](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
4. `main`·`deploy`를 새로 실행합니다. `refresh`는 생략되고 읽기 전용 `build`가 `dist/`만 업로드합니다. `github-pages` 승인 직전 코드·데이터 커밋이 여전히 최신인지 확인하고 `deploy` 결과와 URL을 확인합니다. 이후에는 변경된 갱신, `main` 푸시, 수동 `deploy`가 배포 경로입니다.
5. 아래에서 배포 JSON과 브랜치 파일이 일치해야 합니다. 출력일을 Actions의 `Verified as_of`, BNM 최종 관측일 및 [화면](https://dae-y.github.io/fx-lens/) 기준일과 대조합니다. 소유자가 한·영 출처와 라이선스, 1M·6M, 차트·글꼴 로딩과 미리보기·예시 표시가 없는지 확인합니다.

```bash
git fetch origin &&
python3 - <<'PY'
import json, subprocess
from urllib.request import urlopen
base = "https://dae-y.github.io/fx-lens/"
path = "data/public/rates.json"
with urlopen(base, timeout=15) as page:
    assert page.geturl() == base and b'data-snapshot="public"' in page.read()
with urlopen(base + path, timeout=15) as response:
    assert response.geturl() == base + path
    raw = response.read()
assert raw == subprocess.check_output(["git", "show", "origin/fx-data:" + path])
data = json.loads(raw)
assert (data["provider"], data["origin"]) == ("BNM", "bnm")
assert data["coverage_start"] == data["rows"][0]["date"] == "2015-01-02"
assert data["as_of"] == data["rows"][-1]["date"]
assert "https://creativecommons.org/licenses/by/4.0/" in data["attribution"]
print(data["as_of"], len(data["rows"]))
PY
```

## 중단과 롤백

- **첫 갱신 실패 또는 발표 지연** 시 날짜를 바꾸거나 채우지 않습니다. 원표와 휴장을 확인한 뒤 새 `refresh`를 실행하세요. 데이터 기록 후 빌드·배포만 실패했으면 원인을 고친 뒤 새 `deploy`를 실행합니다. 이전 실행의 아티팩트는 재사용하지 않습니다.
- **잘못된 공개** 시 `FX_PAGES_ENABLED=false`, `FX_PUBLIC_RATES_ENABLED=false`로 바꾸고 대기·실행 중인 작업을 취소합니다. 즉시 내려야 하면 **Settings → Pages → 사이트 메뉴 → Unpublish site**를 선택합니다. [게시 중단](https://docs.github.com/en/pages/getting-started-with-github-pages/unpublishing-a-github-pages-site)은 Git 기록을 지우지 않습니다.
- **복구**는 코드라면 `main`에 되돌림 PR, 데이터라면 `origin/fx-data`에서 분기해 `git restore --source=검증한커밋SHA -- data/public/rates.json`으로 그 파일만 복원하는 `fx-data` 대상 PR로 진행합니다. 출처·날짜·승인을 다시 확인하세요. 마지막 관측이 7일을 넘겼으면 최신 검증본으로 먼저 갱신합니다. 환경 검토를 거쳐 3단계의 두 변수를 순서대로 복원하고 새 `deploy`와 첫 배포 대조를 반복합니다.
