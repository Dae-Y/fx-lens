# FX Lens 진행 기록

## 2026-12-19 (퍼스) · 4C 첫 GitHub Pages 운영 배포 완료

**[운영 사이트](https://dae-y.github.io/fx-lens/) · [공개 환율 JSON](https://dae-y.github.io/fx-lens/data/public/rates.json) · [배포 실행 #50472280869](https://github.com/Dae-Y/fx-lens/actions/runs/50472280869)**

- `gh api`로 배포 전후에 원격 [`main`](https://github.com/Dae-Y/fx-lens/commit/305063192e10aa0eccd0247070fac15d0a4d1e0f) `305063192e10aa0eccd0247070fac15d0a4d1e0f`와 [`fx-data`](https://github.com/Dae-Y/fx-lens/commit/43d507538bb5e5e6bae831429e571bc764fafca5) `43d507538bb5e5e6bae831429e571bc764fafca5`가 동일함을 확인했습니다. 두 저장소 변수는 모두 소문자 `true`였습니다. Pages 소스는 GitHub Actions이며 HTTPS를 강제합니다. `github-pages`와 `fx-rates`의 배포 규칙은 각각 `main` 브랜치 하나만 허용합니다. 설정은 변경하지 않았습니다.
- `gh workflow run refresh.yml --repo Dae-Y/fx-lens --ref main -f mode=deploy`로 새 실행을 시작했습니다. `gh api`로 실행 완료와 전체 작업·단계, 아티팩트 및 배포 상태를 확인했습니다. 퍼스 17:44:17~17:45:00에 `verify / test`, `build`, `deploy`가 성공했고 `refresh`는 생략됐습니다. 배포 ID는 `8685034022`입니다. 빌드 로그에서 승인된 데이터 SHA와 `Verified as_of 2026-12-18`을 확인했습니다.

### 배포 파일과 실서비스 검증

- 임시 경로에서 두 커밋의 파일만 사용해 Python `scripts.build.build(..., require_public=True)`와 `check_only=True`를 통과했습니다. 기존 로컬 `dist/`는 유지했습니다. `gh api repos/Dae-Y/fx-lens/actions/artifacts/17303154035/zip`으로 받은 아티팩트의 SHA-256이 GitHub 기록과 일치했습니다. 압축을 메모리에서 검사해 허용한 일반 파일 19개만 있고 로컬 검증본과 내용이 같은지 확인했습니다.
- Python `http.client.HTTPSConnection`으로 `/fx-lens/`와 19개 파일을 GET 요청해 전부 HTTP 200을 받았습니다. HTML의 공개 모드, CSS 2개, 자체 JS 모듈 9개, ECharts 6.1.0, IBM Plex Sans WOFF2, SVG, 라이선스·NOTICE 및 공개 JSON을 대조했습니다. `scripts.build.check_paths`에서 프로젝트 하위 경로를 확인했습니다. 실서비스 파일과 아티팩트 모두 검증본과 바이트 단위로 일치했습니다.
- `data/demo-rates.json`, `data/bnm-preview.json`, `data/private/rates.json`은 HEAD 요청에서 모두 404였습니다. 허용 목록과 `key_guard`·`scripts.build.BLOCKED` 검사에서 비공개 파일, 자격증명 패턴, 원본 CSV, RBA 관측값과 추가 데이터 파일은 발견되지 않았습니다.
- 공개 JSON은 330,753바이트로 SHA-256이 `f1dedab15145cb841dacff8a6aacfd00eca7f09c4651a3d2cf89dc2bd2894560`입니다. `read_snapshot`과 `check_history`로 v1, 최초 관측일 2015-01-02, 기준일 2026-12-18, 승인 구간 2,931건과 날짜 해시를 확인했습니다. 최신 두 환율은 승인본과 일치했고 첫 배포 당시 화면에는 A$1당 868.68원이 표시됐습니다. [BNM 출처](https://data.gov.my/data-catalogue/exchangerates_daily_1200), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 링크와 FX Lens의 교차환율 계산 설명을 보존했습니다.
- 로컬 오프라인 검사에서 `.venv/bin/python -m pytest -q` 225건, 그중 `.venv/bin/python -m pytest -q tests/test_workflows.py` 15건, `node --test --test-isolation=none` 34건을 통과했습니다. `git diff --check`, `git diff --cached --check`, `git fsck --full --no-reflogs --no-dangling`, `python3 scripts/key_guard.py check`와 `python3 scripts/key_guard.py history`도 통과했습니다. `git diff --cached --name-only` 결과는 비어 있습니다.

### 다음 확인

원격 `refresh.yml`은 활성 상태입니다. 유일한 예약 `15 9 * * 1-5`를 Python `ZoneInfo("Australia/Perth")`로 변환해 월~금 17:15를 확인했습니다. 다음 예정일은 2026-12-21 월요일입니다. 첫 예약 실행의 결과와 소유자의 한·영 화면 점검은 별도로 확인해야 합니다. 이번 배포에서는 브라우저 자동화를 사용하지 않았습니다.

## 2026-12-19 (퍼스) · 4C 첫 BNM 운영 갱신과 무변경 재실행 완료

- `gh api`로 원격 `main`의 `305063192e10aa0eccd0247070fac15d0a4d1e0f`와 로컬 코드가 같은지 확인했습니다. [워크플로](../.github/workflows/refresh.yml)의 수동 입력은 `mode` 하나이며 기본값은 `dry-run`, 데이터 갱신은 `refresh`입니다. 원격 승인 기록도 로컬 파일과 일치합니다. `fx-rates` 환경은 `main`만 허용하며 `fx-data`의 삭제·강제 푸시 차단 규칙은 활성 상태입니다.
- 실행 전 저장소 변수 목록과 개별 조회에서 `FX_PUBLIC_RATES_ENABLED=true`, `FX_PAGES_ENABLED=true`가 확인됐습니다. `has_pages=false`이고 `github-pages` 배포 이력은 없지만 첫 데이터 커밋이 생기면 빌드·배포 조건을 충족할 수 있어 실행을 보류했습니다. 원격 `fx-data`의 [초기 커밋](https://github.com/Dae-Y/fx-lens/commit/74a6b2974eb71439493f16485529656b1fa308c0)은 부모와 파일이 없습니다.
- `.venv/bin/python -m scripts.bnm --live --from 2015-01-01`로 [공식 정오 자료](https://data.gov.my/data-catalogue/exchangerates_daily_1200)를 메모리에서 확인했습니다. 2015-01-02~2026-12-18 관측일 2,931개와 날짜 해시가 [승인 기록](rates-publication.json)에 일치했습니다. Python `Fraction`으로 두 환율을 독립 계산한 결과 5,862개가 수집기와 일치했습니다. [BNM 화면](https://data.bnm.gov.my/dashboards/exchange-rates)의 최신 AUD·USD·100원 기준 고시값으로도 확인했습니다. 카탈로그는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)을 명시합니다.
- 오프라인 `.venv/bin/python -m pytest -q` 225건, `node --test --test-isolation=none` 34건 통과. 무변경 처리, 게시 승인 및 워크플로 조건을 포함합니다. `python3 scripts/key_guard.py check`와 `python3 scripts/key_guard.py history`를 통과했습니다.

### 운영 실행과 원격 검증

- 추가 승인 후 `gh api --method PATCH repos/Dae-Y/fx-lens/actions/variables/FX_PAGES_ENABLED -f name=FX_PAGES_ENABLED -f value=false`로 해당 변수만 변경했습니다. 개별 조회와 목록 조회, 실행 직전과 완료 후에 `FX_PUBLIC_RATES_ENABLED=true`, `FX_PAGES_ENABLED=false`를 확인했습니다. 그 외 저장소 설정과 워크플로는 변경하지 않았습니다.
- `gh workflow run refresh.yml --repo Dae-Y/fx-lens --ref main -f mode=refresh`로 [첫 갱신](https://github.com/Dae-Y/fx-lens/actions/runs/50470828103)과 [무변경 재실행](https://github.com/Dae-Y/fx-lens/actions/runs/50471064221)을 차례로 실행했습니다. `gh api`로 완료까지 조회했습니다. 두 실행 모두 위 `main` SHA에서 `verify / test`와 `refresh` 성공, `build`와 `deploy` 생략, 아티팩트 0개입니다. 첫 실행만 [데이터 커밋](https://github.com/Dae-Y/fx-lens/commit/43d507538bb5e5e6bae831429e571bc764fafca5) `43d507538bb5e5e6bae831429e571bc764fafca5`을 추가했습니다.
- GitHub 커밋·재귀 트리·파일 API와 `git fetch --no-tags origin refs/heads/fx-data:refs/remotes/origin/fx-data`, `git ls-remote --heads origin refs/heads/main refs/heads/fx-data`, `git rev-list --parents origin/fx-data`, `git ls-tree -rl origin/fx-data` 결과가 일치했습니다. 초기 빈 커밋과 데이터 커밋 2개, 일반 파일 `data/public/rates.json` 1개입니다. 전체 330,753바이트의 SHA-256은 `f1dedab15145cb841dacff8a6aacfd00eca7f09c4651a3d2cf89dc2bd2894560`입니다. 원본 CSV·비공개 파일·자격증명·RBA 관측값은 없습니다.
- `git show origin/fx-data:data/public/rates.json`을 Python `read_snapshot`·`check_history`와 Node.js `loadSnapshot("public")`로 검증했습니다. v1 필드, BNM·data.gov.my 출처, CC BY 4.0 링크와 교차환율 계산 설명이 일치합니다. 2015-01-01~2026-12-18 기준 구간의 실제 관측은 2015-01-02부터 2,931건입니다. 중복·누락·주말 관측 0건, 최장 간격 6일입니다. 공식 CSV에서 독립 계산한 두 환율 5,862개와 JSON 전체 바이트가 일치했고 최신값은 BNM 화면의 100원 단위까지 반영해 대조했습니다. 재실행 후 원격 파일도 `cmp`로 대조했습니다.
- 기존 로컬 복제본의 `git fsck`가 초기 빈 트리 누락을 보고했습니다. 임시 디렉터리에 `git clone --single-branch --no-tags --branch fx-data`로 받은 원격 복제본은 `git fsck --full --no-reflogs` 및 두 키 가드를 통과했습니다. 기존 복제본도 `git fetch --refetch --no-tags --no-auto-maintenance origin refs/heads/fx-data:refs/remotes/origin/fx-data` 후 `git fsck --full --no-reflogs --no-dangling`을 통과했습니다. 커밋과 브랜치 이력은 그대로입니다.
- `.venv/bin/python -m pytest -q tests/test_workflows.py tests/test_public_rates.py tests/test_bnm.py` 104건 통과. 무변경 `refresh`에서 빌드 생략, 두 변수가 켜진 수동 `deploy`에서 갱신 생략 및 빌드 허용을 확인했습니다.

**첫 갱신과 재실행에는 Pages 배포가 없었습니다.** 당시 조회에서 `has_pages=true`, `build_type=workflow`, `status=null`이며 `github-pages` 환경은 `main`만 허용하고 배포 이력은 0건입니다. 이후 별도 승인을 거쳐 같은 스냅샷을 수동 `deploy`로 배포했습니다. 위 첫 배포 기록을 참고하세요.

## 2026-12-19 (퍼스) · 4C 공개 범위 승인과 데이터 브랜치 준비

소유자 승인에 따라 [공개 기록](rates-publication.json)의 `approved`를 `true`, `approved_on`을 `2026-12-19`로 바꿨습니다. 조회 시작일 `2015-01-01`, 검증 종료일 `2026-12-18`, 관측일 해시와 이용 근거는 그대로입니다. [BNM 공식 카탈로그](https://data.gov.my/data-catalogue/exchangerates_daily_1200)의 정오 `middle` 정의와 [CC BY 4.0 표시 조건](https://creativecommons.org/licenses/by/4.0/legalcode.en#s3a)을 확인했습니다. JSON과 한·영 화면에 BNM·data.gov.my 출처, 원본과 라이선스 링크, FX Lens의 계산 설명이 있습니다.

### 원격 확인

- `gh api`로 기존 `main`의 `1bc423e` [푸시](https://github.com/Dae-Y/fx-lens/actions/runs/50453061246)와 [수동 드라이런](https://github.com/Dae-Y/fx-lens/actions/runs/50453124214)을 확인했습니다. 각각 `verify / test` 성공, `refresh`·`build`·`deploy` 생략, 아티팩트 0개입니다.
- `fx-rates`와 `github-pages`의 환경 설정 및 `deployment-branch-policies`를 대조했습니다. 각각 브랜치 `main` 한 규칙만 있고 태그와 필수 검토자는 없습니다. `FX_PUBLIC_RATES_ENABLED=false`, `FX_PAGES_ENABLED=false`, `has_pages=false`입니다. 환경·변수·Pages와 워크플로 파일을 변경하지 않았습니다.
- 기존 초기화 명령은 `main`의 앱과 이력까지 복사하므로 [체크리스트](FIRST_DEPLOYMENT.ko.md)를 수정했습니다. `git fetch --no-tags origin`과 `git ls-remote --heads origin refs/heads/fx-data`로 기존 브랜치가 없음을 확인한 뒤 `git worktree add --orphan -b fx-data`, `git commit --allow-empty`, `git push origin refs/heads/fx-data:refs/heads/fx-data`를 사용했습니다. [초기 커밋](https://github.com/Dae-Y/fx-lens/commit/74a6b2974eb71439493f16485529656b1fa308c0)은 부모와 파일이 없습니다. 원격 커밋 API도 변경 파일 0개입니다. 빈 트리 조회 API가 404를 반환해 별도 임시 저장소에서 원격을 다시 가져왔습니다. `git rev-list --count HEAD` 1개, `git ls-tree -r --name-only HEAD` 0개, `git fsck --full --no-reflogs`와 두 가드 통과입니다.
- [보호 규칙](https://github.com/Dae-Y/fx-lens/rules/29971805)은 `refs/heads/fx-data`에만 적용했습니다. 삭제와 강제 푸시를 차단하며 우회 대상은 없습니다. `main`의 기존 보호와 Actions 설정은 유지했습니다. `main`의 PR·필수 검사 강제와 저장소 전체의 액션 SHA 고정 강제는 꺼져 있습니다. 현 워크플로는 액션을 전체 SHA로 고정합니다.

### 로컬 검증

| 명령 및 검사 | 결과 |
| --- | --- |
| `.venv/bin/python -m pytest -q`, `.venv/bin/python -m pytest -q tests/test_workflows.py` | 225건 통과, 그중 워크플로 15건 별도 통과 |
| `node --test`, `node --test --test-isolation=none`, `node --check` | 2개 파일, 34건 및 프로젝트 JS 구문 통과 |
| `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml`, `python3 -m pip --isolated --no-cache-dir check` | actionlint 1.7.12 통과, 의존성 충돌 없음 |
| `.venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18`, `.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18 --dry-run` | 합성 표본 각 2건 |
| `.venv/bin/python -m scripts.build`와 `--check`, `--demo`와 `--demo --check` | 일반 18개, 데모 19개 파일 검사 통과. 로컬 `dist/`는 기존 데모로 복원 |
| `.venv/bin/python -m scripts.public_rates --check-approval`, `.venv/bin/python -m scripts.build --require-public --check` | 운영 비활성 상태에서 둘 다 예상대로 종료 코드 1 |
| 임시 Git 저장소와 합성 표본, `bash -n` | 체크리스트 5개 블록 구문 통과. 중복 초기화와 빈 브랜치 배포 차단. 실제 워크플로의 선택 체크아웃 및 커밋 단계에서 `data/public/rates.json`만 추가, 재실행 시 무변경. 임시 빌드 19개, 첫 갱신 확인 명령의 정상 1건·거부 7건 통과 |
| `git diff --check`, `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard`, `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history` | 공백 오류 및 무시 대상 추적 파일 없음. 인덱스·이력 검사 통과 |

실측 CSV 수집, 관측값 공개와 Pages 배포는 하지 않았습니다. 새 `main` 푸시와 수동 `dry-run`은 해당 SHA의 작업별 결과를 확인합니다. 다음 단계는 별도 실행 지시 후 `FX_PUBLIC_RATES_ENABLED`만 켜고 최초 `refresh`에서 실제 쓰기 권한과 기준일, 단일 파일을 확인하는 것입니다. 이때부터 평일 퍼스 17:15 예약 갱신도 가능해집니다. Pages는 별도 승인까지 꺼 둡니다.

## 2026-12-19 (퍼스) · 4C 최초 코드 푸시 전 점검

소유자가 4C 커밋, `main` 최초 코드 푸시와 수동 `dry-run`을 승인했습니다. 실측 자료 공개와 Pages 배포는 미승인입니다.

- `git remote get-url`로 양방향 대상을 확인하고 `git fetch origin`, `git rev-list --left-right --count origin/main...main`, `git merge-base --is-ancestor origin/main main`을 실행했습니다. `Dae-Y/fx-lens`의 `main`은 `8a23fe4`였고 원격 전용 0개, 4C 이전 로컬 전용 5개였습니다.
- `gh api`로 두 저장소 변수 `FX_PUBLIC_RATES_ENABLED=false`와 `FX_PAGES_ENABLED=false`를 확인했습니다. 푸시 전 브랜치는 `main` 하나, Actions 실행·아티팩트·Pages 배포 기록은 각 0건이며 `has_pages=false`입니다. [공개 기록](rates-publication.json)은 `approved=false`, `approved_on=null`입니다.
- 아래 로컬 검사를 다시 실행해 Python 225건, 워크플로 15건(포함), Node.js 34건, JS 구문, 의존성, actionlint 1.7.12, 합성 표본 두 종류, 일반·데모 빌드와 기존 미리보기의 오프라인 검증을 통과했습니다. 공개 승인과 배포용 빌드는 각각 종료 코드 1로 차단됐습니다. 실측 조회는 하지 않았습니다.
- `git ls-tree -r`와 `git cat-file`로 기존 5개 커밋 전체와 인덱스를 확인했습니다. 자격증명 패턴, 비공개 파일, 실측 스냅샷과 ZIP을 발견하지 못했습니다. 추적된 환율 표본은 합성 자료이며 두 키 가드도 통과했습니다.

다음 확인은 [푸시 실행](https://github.com/Dae-Y/fx-lens/actions/workflows/refresh.yml?query=branch%3Amain+event%3Apush)과 [수동 실행](https://github.com/Dae-Y/fx-lens/actions/workflows/refresh.yml?query=branch%3Amain+event%3Aworkflow_dispatch)의 SHA, `verify / test` 결과와 운영 작업 생략 여부입니다. 이후 소유자가 [보호 설정 및 공개 범위](FIRST_DEPLOYMENT.ko.md)를 검토합니다.

## 2026-12-19 (퍼스) · 4C 첫 배포 준비 검증

### 4B 로컬 커밋

`642ad8756e8cab1dc5c4fb8d1c5ca7d711801d5d` (`feat: integrate BNM historical exchange rates and validated real-data preview`)에 4B 파일 22개만 담았습니다. `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard`, `python3 scripts/key_guard.py check`와 `python3 scripts/key_guard.py history`를 확인했습니다. ZIP, 실측 자료, 자격증명, 캐시와 빌드 제외를 별도로 대조하고 커밋 직후 작업 트리가 깨끗한 상태에서 두 가드도 다시 통과했습니다. 실측 비교 기준은 반올림 전 값으로 검증했습니다. 승인된 화면은 비중과 백분위를 소수 한 자리로 표시합니다.

### 실제 저장소와 공개 범위

- `git status --short --branch`, `git rev-list --left-right --count origin/main...main`, `git log --oneline origin/main..main`으로 원격 전용 0개, 로컬 전용 5개를 확인했습니다. `origin`의 가져오기·푸시 대상은 모두 SSH로 `Dae-Y/fx-lens`입니다. 주소와 인증 정보는 출력하지 않았습니다.
- [저장소](https://github.com/Dae-Y/fx-lens)의 공개 GitHub API를 인증 없이 조회했습니다. 기본 브랜치 `main`의 `8a23fe4`는 로컬 추적 참조와 같았습니다. 공개 브랜치는 `main` 하나이고 보호되지 않았으며 공개 조회에서 규칙 세트·환경이 각각 0개, `has_pages=false`였습니다. Actions 관리자 설정, 저장소 변수 값, 실제 토큰 쓰기 권한은 미확인입니다.
- [공식 카탈로그](https://data.gov.my/data-catalogue/exchangerates_daily_1200)의 출처, 정오 `middle` 정의와 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.en)을 대조했습니다. [제안](rates-publication.json)은 2015-01-01부터의 BNM 파생값만 대상으로 하며 `approved=false`, `approved_on=null`을 유지했습니다. 원본 CSV·RBA·비공개·미리보기·데모 파일은 공개하지 않습니다.
- `scripts/rates.py`와 JS 로더에서 v1 `attribution`에 출처·라이선스 URL·교차환율 계산 설명을 보존합니다. `scripts/preview_bnm.py`에서 기존 미리보기만 이전 표기를 읽고 새로 검증해 갱신할 수 있게 했습니다. 원본 CSV를 오프라인으로 다시 사용해 로컬 미리보기를 갱신했습니다. 모든 관측값과 화면 표기는 유지했습니다.
- `scripts/build.py`와 `js/`에서 일반·Pages 결과물에 로컬 미리보기 문구나 로컬 전용 JSON 경로가 남지 않도록 했습니다. [워크플로](../.github/workflows/refresh.yml)는 [조건식의 대소문자 처리](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)와 별개로 두 활성화 변수 모두 소문자 `true`를 요구합니다.

### 로컬 검사와 공개 메타데이터 확인

| 검사 | 결과 |
| --- | --- |
| `.venv/bin/python -m pytest -q`, `.venv/bin/python -m pytest -q tests/test_workflows.py` | 225건 통과. 그중 워크플로 15건 별도 통과 |
| `node --test`, `node --test --test-isolation=none`, `node --check` | 2개 파일, 34건 및 자체 JS 구문 통과 |
| `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml`, `.venv/bin/python -m pip --isolated --no-cache-dir check` | actionlint 1.7.12 통과, 의존성 충돌 없음 |
| `.venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18`, `.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18 --dry-run` | 합성 표본 각 2건 |
| `.venv/bin/python -m scripts.build`와 `--check`, `--demo`와 `--demo --check`, `.venv/bin/python -m scripts.preview_bnm --check` | 일반 18개, 데모 19개, 기존 실측 미리보기 19개 통과. 마지막 `dist/`는 데모. 1M·6M 독립 대조와 2,931건의 관측일 해시 재확인 |
| `.venv/bin/python -m scripts.public_rates --check-approval`, `.venv/bin/python -m scripts.build --require-public --check` | 현재 설정에서 예상대로 종료 코드 1. 성공 경로는 임시 합성 입력만 사용 |
| 임시 Git 작업 트리에서 `/data/public/`만 선택한 최초 체크아웃과 합성 갱신 | 첫 파일 전 배포 차단, 첫 변경 경로 1개, 발표 지연·불완전 행 보존, 재개 확인. 검증된 임시 Pages 빌드 19개, JSON 일치, 실제 푸시 없음 |
| `node --experimental-vm-modules --input-type=module` 및 빌드 경로 검사 | `/fx-lens/` 아래 HTML·CSS·글꼴·벤더 파일과 JS 9개 모듈 경로 확인. 모의 다음 발표일은 당일 전 거부, 모의 시각을 맞춘 뒤 정상 수용. 공개 URL 1개, 로드 실패 시 대체 없음 |
| GitHub 공개 태그와 해당 SHA의 `action.yml` | 아래 4단계에서 기록한 공식 액션 6개와 내부 `actions/upload-artifact` 1개의 고정 SHA가 모두 해당 태그와 일치 |
| `git diff --check`, `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard`, 두 `key_guard.py` 명령 | 통과. 스테이징 파일 없음. 4C 작업 파일 14개의 이름·공백·민감 패턴·실측 기준값과 문서의 로컬 링크도 별도 검사 |
| 체크리스트 명령 5개 블록의 `bash -n`, 두 검증 명령에 합성 응답 주입 | 구문 통과. 정상 표본 수용, 날짜 불일치·브랜치 파일 불일치·데모·미리보기·라이선스 누락 차단. 실제 사이트 요청이나 푸시 없음 |

CI와 `verify`는 `contents: read`, `fx-rates` 갱신만 `contents: write`, 빌드는 `contents: read`·`pages: read`, `github-pages` 배포만 `pages: write`·`id-token: write`입니다. [UTC 예약](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)은 `15 9 * * 1-5` 한 개로 퍼스 월~금 17:15입니다. 드라이런 외의 실행은 직렬화하고 기존 작업은 취소하지 않습니다. 대기 중인 실행은 새 요청으로 교체될 수 있습니다. 새 평일의 행 전체가 없을 때 휴장과 지연은 원표로 확인해야 합니다.

이 준비 단계에서는 푸시, 원격 설정 변경, 공개 승인 기록, GitHub 실행과 배포, 개인 설정 접근, 모델 호출, 브라우저 검사는 하지 않았습니다.

## 2026-12-19 (퍼스) · 4B 최종 대조와 커밋 전 검사

소유자가 BNM 미리보기 디자인과 계산 표시를 확인했습니다. 실측 자료 공개는 별도이며 아직 승인되지 않았습니다. 기존 화면과 계산 코드는 그대로 유지했습니다.

- 저장소 밖에 보관된 동일한 정오 CSV의 SHA-256을 아래 기록과 대조했습니다. 프로젝트 계산 모듈 없이 Python 표준 라이브러리로 원본 `middle` 행을 다시 읽고 60자리 `Decimal`로 세 교차환율과 두 적용 순서의 변동액을 구했습니다. 2,931일 모두 미리보기와 일치했고 관측일 해시도 같았습니다.
- 2026-12-18 기준 1M(11월 18일 시작, 23건)과 6M(6월 18일 시작, 128건)의 요청 항목이 모두 반올림 기준값과 일치했습니다. 6M 백분위는 기준일보다 낮은 6건과 같은 1건을 반영했습니다. `node --input-type=module`로 기존 미리보기의 로더와 계산 모듈을 실행해 1M → 6M → 1M의 날짜, 차트 건수, 고저점과 계산값을 대조했습니다. 반올림 전 절대 오차는 10⁻¹² 미만입니다. 실측 환율은 저장소에 기록하지 않았습니다.
- `tests/dashboard.test.js`에 합성 자료로 `js/main.js`의 버튼 이벤트를 실행하는 검사를 추가했습니다. 차트·표, 등락률, 기여액·방향·비중, 설명, 시나리오, 표본 수·백분위, 시작일 비교와 직접 입력 비교를 확인했습니다.
- `.venv/bin/python -m pytest -q` 220건, `node --test` 2개 파일, `node --test --test-isolation=none` 34건, `node --check`, `.venv/bin/python -m pip --isolated --no-cache-dir check`, `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml`(1.7.12) 통과. 아래 두 합성 표본 명령도 각 2건 통과했습니다.
- `.venv/bin/python -m scripts.build` 및 `--check` 18개, `--demo` 및 `--demo --check` 19개, `.venv/bin/python -m scripts.preview_bnm --check` 19개 통과. 기존 CSV로 임시 디렉터리에서 다시 만든 실측 미리보기도 19개 모두 바이트 단위로 일치했습니다. 일반·데모·미리보기 허용 목록과 출력 검사를 통과했습니다. `.venv/bin/python -m scripts.public_rates --check-approval`와 `.venv/bin/python -m scripts.build --require-public --check`는 예상대로 종료 코드 1로 차단됐습니다.
- 작업 트리 22개 파일을 검토하고 `git diff --check`, 무시 규칙과 추적 파일, 인덱스·이력 검사를 확인했습니다. 신규 실시간 조회, 브라우저 검사, 원격 변경과 배포는 하지 않았습니다. 다음 작업은 4B 로컬 커밋 후 4C 최초 배포 준비 점검입니다.

## 2026-12-19 (퍼스) · 4B BNM 이력 검증과 로컬 미리보기 완료, 공개 미승인

### 실측 검증

[공식 카탈로그](https://data.gov.my/data-catalogue/exchangerates_daily_1200)의 [정오 CSV](https://storage.data.gov.my/finsector/exr/daily_1200.csv)를 인증 없이 조회했습니다. `.venv/bin/python -m scripts.bnm --live --from 2015-01-01 --to 2026-12-18`과 별도 CSV 집계 결과가 모두 요청 기준과 일치했습니다.

| 양 끝을 포함한 기준 구간 | 확인 결과 |
| --- | --- |
| 조회 기간 | 2015-01-01~2026-12-18 |
| 실제 첫 관측일과 마지막 관측일 | 2015-01-02~2026-12-18 |
| 원본과 고유 중간환율 | 8,793행 중 `middle` 2,931건. 매수·매도도 각각 2,931행 |
| 누락, 중복, 최장 간격 | 중간환율 누락 0건, 중복 0건, 최장 6일. 주말 관측 0건 |
| 마지막 관측값 | AUD/USD·USD/KRW는 소수점 6자리, AUD/KRW는 2자리에서 요청값과 모두 일치. 실측 환율값은 추적 파일에 기록하지 않음 |
| 원본과 미리보기 대조 | 전 기간 50자리 `Decimal`로 독립 계산. 두 AUD 환율은 v1 숫자로 변환 후 전부 일치하고 USD/KRW의 절대 오차는 10⁻¹²원 미만 |
| 실제 데이터의 기간별 분석 | Python과 Node.js에서 8개 기간의 분석·백분위 일치. 한·영 차트 옵션의 관측 수 일치. `ALL` 2,931건, `5Y` 1,226건 |

- [공개 결정 기록](rates-publication.json)은 조회 시작일을 `2015-01-01`로 제안합니다. 실제 첫 관측일과 구분해 휴장일에 조회를 시작할 수 있습니다. 검증한 구간의 관측일만 해시로 기록해 날짜 누락·치환을 탐지하고 이후 날짜와 이전 이력 확장을 허용합니다. 고정된 과거 행 수로 갱신을 제한하지 않습니다. `approved=false`, `approved_on=null`을 유지했습니다.
- `scripts/bnm.py`, `scripts/rates.py`, `scripts/public_rates.py`가 원본 단위, 고유한 날짜·유형, 중간환율의 세 통화, 과거 관측일과 값, 관측 간격과 최신성을 확인합니다. NSW 달력은 BNM 수집에 쓰지 않습니다. 2023년 이후 NSW 휴장일과 겹친 BNM 관측 31건을 유지했습니다.
- `scripts/preview_bnm.py`는 허용된 웹 파일과 검증된 실측 JSON만 별도 경로에 만듭니다. `scripts/build.py`의 파일 검사와 교체 절차를 재사용합니다. 기존 한·영 대시보드에 BNM·기준일·미리보기 표시를 연결했습니다. [BNM 표](https://data.bnm.gov.my/dashboards/exchange-rates)의 100원과 CSV의 1원 단위를 대조하고, 출처·원본 링크, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 링크와 FX Lens 계산 설명을 확인했습니다.

### 로컬 미리보기와 최종 검사

```bash
.venv/bin/python -m scripts.preview_bnm --live &&
.venv/bin/python -m http.server 8002 --bind 127.0.0.1 --directory .cache/bnm-preview/dist
```

[로컬 8002](http://127.0.0.1:8002/)에서 Python HTTP 클라이언트로 루트와 파일 19개의 200 응답 및 내용을 대조했습니다. 저장소·상위 경로·비공개·데모·공개 환율 등 7개 요청은 404였습니다. 확인 후 서버를 종료했습니다. 미리보기 파일은 무시 경로에 남겼습니다. 기존 파일로 다시 열 때는 첫 줄에서 `--live`를 `--check`로 바꾸세요.

| 명령 또는 검사 | 결과 |
| --- | --- |
| `.venv/bin/python -m pytest -q`, `.venv/bin/python -m pytest -q tests/test_workflows.py` | 오프라인 220건 통과. 이 중 워크플로 14건 별도 통과 |
| `node --test`, `node --test --test-isolation=none`, `node --check` | 2개 파일, 33건 통과. JS 소스 및 테스트 구문 이상 없음 |
| `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml` | 임시 경로의 1.7.12 통과. 기존 배포 아카이브 해시와 실행 파일 일치 확인 |
| `.venv/bin/python -m pip --isolated --no-cache-dir check`, `importlib.metadata` | 의존성 충돌 없음, 고정 6개 버전 일치 |
| `.venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18`, `.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18 --dry-run` | 합성 표본 각 2개 관측일, 실측 연결 없음 |
| `.venv/bin/python -m scripts.build`, `.venv/bin/python -m scripts.build --check`, `.venv/bin/python -m scripts.build --demo`, `.venv/bin/python -m scripts.build --demo --check` | 일반 18개, 데모 19개 통과. 일반 빌드에는 환율 없음. 루트의 마지막 `dist/`는 데모 |
| `.venv/bin/python -m scripts.preview_bnm --live`, `.venv/bin/python -m scripts.preview_bnm --check` | 별도 19개 파일 통과. 유일한 환율 파일은 `data/bnm-preview.json`이며 같은 실측 자료로 재실행 후 inode와 수정 시각 유지 |
| `.venv/bin/python -m scripts.public_rates --check-approval`, `.venv/bin/python -m scripts.build --require-public --check` | 모두 의도대로 종료 코드 1로 차단. 승인 성공 경로는 임시 합성 표본으로만 검사 |
| `git diff --check`, `git diff --cached --check`, `git diff --cached --name-only`, `git ls-files -ci --exclude-standard`, `git check-ignore -v --no-index` | 공백 오류, 스테이징 파일, 무시 대상 추적 파일 없음. 미리보기와 비공개 경로 제외 확인 |
| `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history`, 작업 파일과 출력 별도 검사 | 인덱스·이력 통과. 작업 파일 22개의 이름·자격증명 패턴·공백·기준 환율값 점검 통과. 배포 전용 검사에서 문서의 경로 예시와 합성 차단 테스트를 구분하고 실제 빌드 3종을 각각 검사 |

### 남은 확인

- 새 평일의 행이 처음부터 전부 없으면 CSV만으로 현지 휴장과 누락을 구분할 수 없습니다. 이때는 경고하고 보간하지 않습니다. 이미 검증한 날짜 누락·정정과 7일 초과 공백·지연은 차단하고 직전 검증본을 유지합니다.
- 다음 작업은 소유자의 로컬 화면 검토와 BNM 파생 자료 공개 범위 승인입니다. 이후 [운영 절차](../README.md#github-actions와-pages)에 따라 보호된 브랜치·환경, 수동 드라이런, 최초 갱신과 Pages 배포를 확인합니다. RBA 재배포 권한은 별도 미확인 상태입니다.
- 4B 스테이징·커밋, 원격 변경, GitHub 실행·설정 변경, 운영 활성화, 배포, 개인 설정 접근, 모델 호출 및 브라우저 검사는 하지 않았습니다.

## 2026-12-19 (퍼스) · 4B 초기 조사 기록

### 4단계 로컬 커밋

아래 재검토를 마친 14개 파일만 `b6aa9dba8049e215ada22ff4cb62839f206bad3c` (`feat: add gated exchange rate refresh and GitHub Pages workflows`)로 커밋했습니다. 스테이징 후 `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard`, `python3 scripts/key_guard.py check`와 `python3 scripts/key_guard.py history`를 다시 확인했고 커밋 후 검사도 통과했습니다. 기존 ZIP은 미추적 상태로 유지했습니다. 푸시하지 않았습니다.

### 4B 구현과 검증 범위

초기에는 [공식 카탈로그](https://data.gov.my/data-catalogue/exchangerates_daily_1200)가 안내하는 2003년 이후 구간과 [원본 CSV](https://storage.data.gov.my/finsector/exr/daily_1200.csv)에서 세 통화가 모두 있는 구간을 따로 검사했습니다. 이후 소유자가 지정한 기준 구간의 검증 결과는 위에 기록했습니다.

- `scripts/bnm.py`는 말레이시아 현지 12시 `middle`의 동일 행에서 외화 1단위당 링깃 값을 읽습니다. AUD 열을 USD 및 KRW 열로 나누고, USD/KRW를 USD 열과 KRW 열의 비율에 대조합니다. [BNM 화면](https://data.bnm.gov.my/dashboards/exchange-rates)의 100원 단위와 CSV의 1원 단위를 확인했습니다.
- `scripts/rates.py`, `scripts/public_rates.py`, `scripts/build.py` 및 클라이언트의 공개 경로는 BNM 출처만 허용합니다. 기존 비공개 RBA 수집, 합성 데모, 계산과 화면 배치는 유지했습니다. 공개 자료에만 출처와 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 링크, 한·영 계산 설명을 표시합니다.
- 초기 구현에서는 기존 이력과 비교해 과거 발표일 누락·정정이나 검증 실패 시 기존 파일을 보존하고, 관측 간격·최신값 지연과 USD/KRW 단위를 검사했습니다. 이후 검증 범위와 단위 검사 기준을 위와 같이 보완했습니다. 읽기 전용 CI에는 합성 CSV 검증만 추가했습니다.

### BNM 실측 자료 대조

공식 CSV의 익명 HTTPS 요청은 HTTP 200으로 응답했습니다. 저장소 밖 임시 파일로 받은 3,904,967바이트의 SHA-256은 `5b0bc3481753a03e2267e121e3b90dbc25a66bb4f7394af7c68c648280a9aab5`입니다. 실측 스냅샷, 원본 및 실측 환율값을 저장소나 `dist/`에 넣지 않았습니다.

| 검사 | 결과 |
| --- | --- |
| 전체 원본 | 1997-01-02~2026-12-18, 29열, 18,984행. 중간 7,384행, 매수·매도 각 5,800행. 날짜와 유형 조합 중복 0건 |
| 결측 | 1997년 중간환율 244행에 AUD와 KRW가 없습니다. 해당 날짜에 값을 생성하지 않았습니다. |
| `.venv/bin/python -m scripts.bnm --live --from 2003-01-01 --to 2026-12-18` | 실제 2003-01-02~2026-12-18, 5,895일. 주말 0일 |
| 같은 CSV를 `bnm.normalise`로 1998-01-01부터 2026-12-18까지 검사 | 실제 1998-01-02~2026-12-18, 7,140일. 2002년의 토요일 관측 4일 포함 |
| 두 구간의 전체 행 검증 | 날짜 오름차순, 결측·중복·비양수·비유한 값 0건, 최장 관측 간격 7일. 메모리에서 `check_history` 통과 |
| 50자리 Decimal 대조와 인접 관측일 기여액 합 검증 | AUD/USD·AUD/KRW는 부동소수점 변환 후 일치. USD/KRW와 기여액 합의 최대 절대 오차는 각각 2.3×10⁻¹³원 미만 |
| 실측 7,140행을 메모리에서 Node.js로 전달 | 공개 스냅샷 형식 검사 통과, 8개 기간 모두 Python과 JS의 분석값 일치 |

### 4B 오프라인 검사와 다음 작업

- `.venv/bin/python -m pytest -q` 204건, `node --test` 2개 파일, `node --test --test-isolation=none` 31건, `node --check` 통과. 고정 의존성 검사와 `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml`(1.7.12)도 통과했습니다.
- `.venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18` 및 아래 RBA 합성 표본 드라이런 각 2행 통과. `.venv/bin/python -m scripts.build`와 `--check` 일반 18개, `--demo`와 `--demo --check` 데모 19개 파일 통과. 마지막 로컬 빌드는 데모입니다.
- `.venv/bin/python -m scripts.public_rates --check-approval`와 `.venv/bin/python -m scripts.build --require-public --check`는 의도대로 차단됐습니다. 승인 후 저장·배포용 빌드 성공 경로는 임시 디렉터리의 합성 자료로만 확인했습니다.
- `git diff --check` 및 위 인덱스·이력 검사를 통과했습니다. 스테이징된 파일은 없으며 미커밋 변경 20개 파일도 별도로 파일명·자격증명 패턴·공백 검사를 통과했습니다.
- 당시 RBA 및 WM/Reuters의 재배포 권한은 미확인 상태였습니다.
- 4B 변경은 스테이징·커밋하지 않았습니다. GitHub 실행, 설정 변경, 푸시, 배포, 개인 설정 접근, 모델 호출, 브라우저 검사는 하지 않았습니다.

## 2026-12-19 (퍼스) · 4단계 커밋 전 재검토

4단계 변경 14개 파일을 검토했습니다. JSON의 따옴표로 감싼 자격증명 필드도 빌드 검사에서 차단하도록 수정하고 합성 문자열 회귀 테스트 2건을 추가했습니다. 저장·업로드 직전에는 원격 브랜치와 로컬 커밋 조회의 성공 여부를 각각 확인합니다. 두 조회가 함께 실패해 빈 문자열끼리 일치하는 경우도 차단했습니다.

아래 4단계 검증 명령을 재실행했습니다. `.venv/bin/python -m pytest -q` 156건, `node --test` 2개 파일, `node --test --test-isolation=none` 30건, `node --check`, 일반·데모 빌드와 각 `--check`(18개·19개), 의존성 검사, 표본 드라이런, actionlint 1.7.12, 공백·인덱스·이력 검사 통과. 임시 경로에서 추적 파일 정책 7개 조건과 모의 브랜치 조회 5개 조건을 재검증했습니다. 공개 승인과 배포용 빌드는 설정대로 차단됐습니다. 실측 RBA 조회와 GitHub 실행·배포는 하지 않았습니다. 다음 작업은 4B 공개 공급자 검토입니다.

## 2026-12-19 (퍼스) · 4단계 로컬 검증 완료, 미커밋

### 3단계 로컬 커밋

화면 승인 후 아래 날짜 조정까지 포함한 19개 파일만 `393e05988098be9a142972ace9ded712ca927e52` (`feat: add currency attribution, exchange scenarios and historical analysis`)로 커밋했습니다. 커밋 직전 `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard`, `python3 scripts/key_guard.py check`와 `python3 scripts/key_guard.py history`를 확인했습니다. 커밋 후 이력 검사도 통과했습니다. 기존 ZIP은 미추적 상태로 보존했습니다.

### 4단계 구현

- `.github/workflows/ci.yml`은 PR과 재사용 호출에서만 읽기 전용으로 동작합니다. `.github/workflows/refresh.yml`은 원본 저장소 `main`의 푸시, 평일 09:15 UTC 예약과 수동 실행을 처리합니다. 기본 수동 모드는 합성 표본만 검증하는 `dry-run`입니다.
- `main` 보호 규칙을 유지하기 위해 별도 `fx-data` 브랜치를 선택했습니다. 소유자가 승인한 뒤 준비할 브랜치이며 이번 작업에서 만들지 않았습니다. `.gitignore`에 별도 체크아웃인 `/published/`를 추가했습니다. 쓰기 작업만 `contents: write`를 받아 `data/public/rates.json`의 변경분만 일반 푸시하도록 구성했습니다. 최신 코드와 데이터 커밋을 재확인하고 갱신·빌드·배포를 직렬화합니다.
- `scripts/refresh_rates.py`의 메모리 내 검증과 병합을 `scripts/public_rates.py`에서 재사용합니다. 공개 수집과 배포에는 [승인 기록](rates-publication.json) 및 소유자 설정이 필요합니다. 현재 승인은 꺼져 있습니다. 비공개 자료나 기존 로컬 공개 파일을 입력으로 쓰지 않습니다.
- `scripts/build.py`의 `--require-public`은 검증된 최초 발표일부터 마지막 기한이 지난 발표일까지 확인합니다. 승인 누락, 오래된 자료, 링크, 예상 밖 파일, 자격증명 패턴, 깨진 상대 경로가 있으면 배포를 중단합니다. 읽기 권한으로 만든 `dist/`만 업로드하고 같은 실행·시도에 해당하는 아티팩트를 별도 `github-pages` 환경에서 배포하도록 구성했습니다.
- [GitHub Pages 공식 문서](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)와 [일정 규칙](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)을 확인했습니다. 인증 없이 공식 GitHub API의 릴리스·태그를 조회하고 해당 커밋의 `action.yml`을 대조했습니다. [checkout v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1), [setup-python v7.1.0](https://github.com/actions/setup-python/releases/tag/v7.1.0), [setup-node v7.2.0](https://github.com/actions/setup-node/releases/tag/v7.2.0), [configure-pages v6.0.0](https://github.com/actions/configure-pages/releases/tag/v6.0.0), [upload-pages-artifact v5.0.1](https://github.com/actions/upload-pages-artifact/releases/tag/v5.0.1), [deploy-pages v5.0.1](https://github.com/actions/deploy-pages/releases/tag/v5.0.1)을 전체 SHA로 고정했습니다. 업로드 작업 내부의 [upload-artifact](https://github.com/actions/upload-artifact/commit/043fb46d1a93c77aae656e7c1c64a875d1fc6a0a)도 고정돼 있습니다.
- `requirements.txt`에 테스트용 PyYAML을 고정하고 `tests/conftest.py`, `tests/test_build.py`, `tests/test_public_rates.py`, `tests/test_workflows.py`에 합성 표본과 오프라인 검사를 추가했습니다. [README](../README.md#github-actions와-pages)에 저장소 설정, 드라이런, 최초 배포 대조 및 복구 방법을 기록했습니다.

### 4단계 로컬 검증

| 명령 또는 검사 | 결과 |
| --- | --- |
| `.venv/bin/python -m pip --isolated install --disable-pip-version-check --no-index --no-cache-dir --no-deps --only-binary=:all: -r requirements.txt`, `.venv/bin/python -m pip --isolated --no-cache-dir check` | PyYAML 6.0.5 설치 후 고정된 6개 버전 일치, 의존성 충돌 없음 |
| `.venv/bin/python -m pytest -q` | 154건 통과. YAML, 두 시각의 퍼스 변환, 작업별 권한, 실행 조건, 실패·무변경 분기, 휴장일과 정정, 공개 파일 검사 포함 |
| `node --test`, `node --test --test-isolation=none` | 2개 파일, 30건 통과 |
| `.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18 --dry-run` | 합성 표본 2행, 기준일 2026-12-18, 저장 없음 |
| `.venv/bin/python -m scripts.build`, `.venv/bin/python -m scripts.build --check` | 일반 18개 파일 통과, 환율 파일 없음 |
| `.venv/bin/python -m scripts.build --demo`, `.venv/bin/python -m scripts.build --demo --check` | 데모 19개 파일 통과. 마지막 로컬 빌드는 데모 |
| `.venv/bin/python -m scripts.public_rates --check-approval`, `.venv/bin/python -m scripts.build --require-public --check` | 현 설정에서 두 명령 모두 의도대로 종료 코드 1로 차단. 승인 경로 성공 사례는 임시 디렉터리 안의 합성 자료 19개 파일로만 확인 |
| `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml` | 공식 배포 파일의 SHA-256을 대조한 임시 actionlint 1.7.12에서 통과. Bash 구문도 테스트에서 검사 |
| `git check-ignore -v --no-index published/data/public/rates.json data/private/rates.json .cache/ .env .venv/ dist/` | 6개 경로 제외 확인. 별도 임시 Git 저장소에서 공개 폴더만 선택한 첫 파일 추가 검사 통과, 커밋·원격 없음 |
| `git diff --check`, `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard`, `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history` | 공백·인덱스·이력 검사 통과. 스테이징 파일과 무시 대상 추적 파일 없음. 4단계 작업 파일은 별도 패턴 검사 |

초기 `actionlint`에서 `queue: max`가 지원되지 않아 기본 대기열과 `cancel-in-progress: false`를 사용했습니다. 대기 요청이 새 요청으로 교체되면 수동 재실행할 수 있습니다. 이전 승인 상수에 의존한 테스트를 새 승인 기록 검증으로 바꿨고, 하드 링크 테스트에서는 입력과 출력의 차단을 구분하도록 외부 복사본을 연결했습니다.

최종 검토에서 일괄 데이터 차단 규칙이 복구 PR까지 막는 문제를 수정했습니다. 임시 Git 저장소에서 CI의 추적 파일 검사를 7가지 조건으로 실행했습니다. `fx-data` 대상 PR의 `data/public/rates.json`만 예외로 허용하고, `main`에 들어가는 데이터와 ZIP·비공개·빌드·중첩 체크아웃 파일을 차단하는지 확인했습니다.

### 남은 작업

**GitHub 실행과 실제 배포는 미검증입니다.** 실측 조회, 개인 설정 접근, 모델 호출, 브라우저·스크린샷, 원격 변경, 푸시, 4단계 스테이징·커밋은 하지 않았습니다. RBA 및 WM/Reuters 재배포 허용 근거가 확보되기 전에는 두 저장소 변수를 비활성 상태로 유지하세요. 소유자의 다음 확인은 4단계 검토 후 GitHub의 `dry-run`입니다. 실제 공개는 권한 확인 및 별도 활성화 후 첫 기준일 대조가 필요합니다. 2028년부터는 RBA 달력 보강이 필요합니다. 다음 개발 단계는 5단계 주간 출처 목록이며 아직 시작하지 않았습니다.

## 2026-12-19 (퍼스) · 3단계 화면 승인 및 커밋 전 최종 확인

소유자가 계산 결과와 화면을 승인했습니다. 환율 변동 분석 패널에서만 기간을 `2026.11.18 → 2026.12.18` 또는 `18/11/2026 → 18/12/2026`으로 표시합니다. 화면 읽기 도구에는 시작일과 종료일을 문장으로 제공하며 백분위와 다른 영역의 날짜 형식은 유지했습니다.

- `.venv/bin/python -m pytest -q` 104건, `node --test` 2개 파일, `node --test --test-isolation=none` 30건 통과. 두 언어의 날짜와 단일 관측일 표시를 확인했습니다.
- `.venv/bin/python -m scripts.build`, `.venv/bin/python -m scripts.build --check` 일반 18개, `.venv/bin/python -m scripts.build --demo`, `.venv/bin/python -m scripts.build --demo --check` 데모 19개 파일 검증을 통과했습니다.
- `git diff --check` 통과. `git ls-files -ci --exclude-standard` 결과는 비어 있습니다. 기존 ZIP은 제외합니다. 브라우저, 실측 조회, 푸시와 배포는 실행하지 않았습니다. 재배포 권한은 미확인입니다. 다음 작업은 4단계 갱신 및 배포 경로 구축입니다.

## 2026-12-19 (퍼스) · 3단계 구현과 오프라인 검증 완료, 미커밋

### 2단계 로컬 커밋

소유자가 승인한 2단계 파일 23개만 `edd3cf68c029b284213aba7e4ef382bb0ed5aa63` (`feat: add bilingual AUD/KRW dashboard and interactive charts`)로 커밋했습니다. 아래 2단계 재검증에 이어 `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard`, `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history`를 통과했습니다. 커밋 후 이력 검사도 통과했습니다. 기존 ZIP은 미추적 상태로 보존했습니다. 3단계는 스테이징하거나 커밋하지 않았습니다.

### 3단계 구현

- `scripts/analysis.py`와 `js/analysis/rates.js`에서 미 달러 대비 등락률, 두 가지 적용 순서를 평균한 기여액, 한쪽만 변한 경우의 환율, 금액 비교, 목표 환율과 백분위를 계산합니다. `js/analysis/ranges.js`에서 선택 기간의 실제 시작일과 기준일을 사용합니다.
- `index.html`, `css/`, `js/main.js`, `js/i18n/index.js`, `js/renderers/`에 공통 영점 막대와 한·영 설명을 연결했습니다. 기존 차트와 두 환율을 유지하고 날짜 축의 반복 표기와 작은 글씨를 조정했습니다. 주간 소식은 자료 연동 전까지 숨겼습니다.
- 기간 시작일 비교가 기본이며 직접 입력 환율은 930원에서 시작합니다. A$1,000·10,000·50,000 단축 버튼을 추가했습니다. A$50에 환율 차이가 0.01원일 때 부동소수점 오차로 차이가 0원으로 표시되는 사례를 재현했습니다. 이제 반올림 전 환산액끼리 빼고 표시 시 반올림하며 양쪽 부호를 테스트합니다.
- 목표 환율 계산기, 기간 내 백분위와 계산 설명은 기본적으로 접혀 있습니다. 계산기 초기화는 원래 정밀도의 기준일 환율을 사용합니다. 표본이 5일 미만이면 백분위를 숨깁니다. 기여 비중은 같은 방향의 두 기여액이 각각 절댓값 0.005원 이상이고 순변동 폭이 0.01원 이상일 때만 표시합니다.
- `scripts/build.py`의 허용 목록에 분석과 계산기 JS 모듈만 추가했습니다. `tests/fixtures/analysis.json`, `tests/test_analysis.py`, `tests/analysis.test.js`, `tests/dashboard.test.js`, `tests/test_build.py`로 계산과 빌드를 검증했습니다. 사용법과 가정은 [README](../README.md)에 반영했습니다.

### 3단계 검증

| 명령 또는 검사 | 결과 |
| --- | --- |
| `.venv/bin/python -m pytest -q` | 104건 통과. 합성 표본, 계산 순서, 기여액 합계, 상쇄·보합·동률·입력 오류, 기존 수집·빌드 검사 포함 |
| `node --test`, `node --test --test-isolation=none` | 2개 테스트 파일, 29건 통과. 데모 8개 기간의 반올림 전 계산값과 백분위가 Python과 일치. 한·영 키, 설명, 기간별 표시, 두 비교 모드, 목표 환율과 초기화, 윤일, 차트 좌표와 날짜 축 확인 |
| `.venv/bin/python -m scripts.build`, `.venv/bin/python -m scripts.build --check` | 일반 빌드 18개 파일 검증. 공개 승인 자료 없음, 데이터 파일 없음 |
| `.venv/bin/python -m scripts.build --demo`, `.venv/bin/python -m scripts.build --demo --check` | 데모 19개 파일 검증. 합성 1,566행과 예시 표시 유지. 마지막 빌드는 [로컬 미리보기](../README.md#데모-미리보기)용 데모 |
| `node --input-type=module`로 두 빌드의 `dist/js/main.js` 실행 | 입력 요소와 데이터 요청을 모의 처리. 일반 모드는 요청 0회, 데모는 합성 파일 1회. 언어, 8개 기간, 금액 단축 버튼, 직접 입력, 계산기와 초기화, 언어·기간만 저장하는 동작 확인 |
| `node --check`, `git diff --check`, `git diff --cached --name-only`, `git diff --cached --check`, `git ls-files -ci --exclude-standard` | 자체 JS 문법 및 공백 검사 통과. 스테이징 파일과 무시 규칙에 걸린 추적 파일 없음 |
| `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history` | 인덱스와 로컬 이력 통과. 3단계 작업 파일은 별도 패턴 검사, 실제 빌드 결과는 두 모드의 `--check`로 검사 |

Node.js에서 Python을 동기 호출한 첫 대조 테스트는 샌드박스에서 `EPERM`이 발생했습니다. 같은 테스트가 샌드박스 밖에서 통과한 뒤 기존 테스트의 비동기 호출 방식으로 바꿨습니다. 최종 검사 두 가지 모두 기본 환경에서 통과했습니다.

실측 조회, 비공개 설정 접근, OpenAI 호출, 브라우저·스크린샷 검사, 푸시와 배포는 하지 않았습니다. 소유자의 다음 확인 사항은 데스크톱과 모바일에서의 3단계 화면 검토입니다. 실측 환율 재배포 권한은 미확인입니다. 다음 개발 단계는 4단계 자동 갱신과 Pages이며 이번 작업에는 포함하지 않았습니다.

## 2026-12-19 (퍼스) · 2단계 구현 및 CLI 검증 완료, 데스크톱 디자인 승인

1단계를 로컬 커밋 `f89719822037a7d8e4eaa05beb75f7d76e05dad4` (`feat: implement validated daily exchange rate pipeline`)로 마쳤습니다. 소유자가 2단계 데스크톱 화면을 직접 확인하고 전체 디자인을 승인했습니다. 커밋 전 Python 75건, Node.js 11건, 일반·데모 빌드와 각 `--check`를 다시 통과했습니다. 기존 1단계 ZIP은 제외했습니다.

### 구현

- `index.html`, `mark.svg`, `css/`, `js/`에 한·영 화면과 날짜별 차트, 키보드 탐색, 일별 표, 통화쌍별 환율, 두 날짜의 원화 환산액을 구현했습니다. 언어와 선택 기간만 브라우저에 저장합니다. 주간 소식은 기간 선택과 무관하게 데모의 직전 완료 주간을 표시하며 기사 목록은 비어 있습니다.
- `scripts/demo_rates.py`는 2020-12-18~2026-12-18 평일 1,566일을 고정 시드로 생성합니다. 기존 이틀치 테스트 표본과 1단계 RBA 달력 검증은 유지했습니다. 데모와 공개 스냅샷은 같은 JS 로더에서 출처와 형식을 구분합니다. 실측 자료는 마지막 발표 후 7일을 넘기면 안내합니다.
- `scripts/build.py`는 명시한 웹 파일과 검증된 자료만 `dist/`에 넣습니다. 일반 빌드에는 현재 승인된 자료가 없어 환율 없음 상태를 표시합니다. `--demo`로 만든 화면에는 예시 표시가 유지되며 출처 링크가 없습니다.
- [Apache ECharts 6.1.0](https://github.com/apache/echarts/releases/tag/6.1.0) Common과 IBM Plex Sans 라틴 가변 글꼴(Fontsource 5.3.1)의 npm 패키지 SHA-512를 배포 정보와 대조했습니다. `vendor/`에 제품 파일과 라이선스, ECharts NOTICE를 보관하고 빌드마다 SHA-256을 검사합니다.

### 검증

| 명령 또는 검사 | 결과 |
| --- | --- |
| `.venv/bin/python -m pytest -q` | 75건 통과. 기존 64건과 `tests/test_build.py` 11건. 합성 자료 재현성, 모드 전환, 경로, 허용 목록, 심볼릭 링크, 변조, 가짜 키 패턴 차단 확인 |
| `node --test`, `node --test --test-isolation=none` | `tests/dashboard.test.js` 11건 통과. 두 언어, 같은 로더를 통한 표본 처리, 말일·윤일·휴장일, 기간별 비교, 독립된 주간 날짜, 잘못된 입력과 오래된 자료를 확인. ECharts 좌표는 브라우저 없이 288px와 710px에서 검사 |
| `node --check`로 자체 JS 모듈 검사 | 전부 통과 |
| `.venv/bin/python -m scripts.build`, `.venv/bin/python -m scripts.build --check` | 일반 빌드 16개 파일 검증. 직전 데모의 데이터가 남지 않음 |
| `.venv/bin/python -m scripts.build --demo`, `.venv/bin/python -m scripts.build --demo --check` | 데모 17개 파일 검증. 마지막 빌드는 미리보기용 데모 |
| Python 표준 라이브러리의 임시 루프백 HTTP 검사 | `dist/`에서만 제공한 17개 파일의 HTTP 200 응답과 파일 내용, JS·JSON·CSS·SVG 형식 확인 후 종료. `/fx-lens/` 하위 상대 경로는 별도 단위 테스트에서 확인 |
| `git diff --check`, `git diff --cached --check`, `git diff --cached --name-only`, `git ls-files -ci --exclude-standard` | 공백 오류, 스테이징 파일, 무시 규칙에 걸린 추적 파일 없음 |
| `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history` | 인덱스와 커밋 이력 검사 통과. 미커밋 2단계 파일과 빌드 결과는 별도 검사 |

이번 작업에서 실측 연결, 개인 설정 접근, OpenAI 호출, 브라우저 검사, 푸시와 배포는 하지 않았습니다. 실측 환율 재배포 권한은 미확인입니다. 다음 개발 단계는 3단계 통화별 기여도와 시나리오 계산입니다.

## 2026-12-19 (퍼스) · 1단계 병합 및 커밋 전 검증

저장소 루트의 `fx-lens-phase1-fixes.zip`을 임시 디렉터리에서 풀어 8개 파일을 대조하고 병합했습니다. 새 지침의 합성 예시와 스냅샷 경계 검사를 반영했습니다. 원본 ZIP과 기존 캐시는 보존했습니다.

- `.venv/bin/python -m pytest -q`에서 오프라인 테스트 64건이 통과했습니다.
- `.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18`을 두 번 실행했습니다. 합성 2행을 저장하고 다시 읽어 검증했습니다. 두 번째 결과는 `unchanged`였으며 파일 내용, 수정 시각, inode가 같았습니다.
- `git check-ignore -v data/private/ data/private/rates.json .cache/ .cache/fixtures/demo-rates.json`에서 네 경로가 모두 제외됐고 `git ls-files -ci --exclude-standard` 결과는 비었습니다.
- `git diff --cached --name-only`와 인덱스 내용 검사로 1단계와 스타터 18개 파일만 확인했습니다. 유일한 JSON은 합성 표본이며 기존 실측 수치와 생성 파일은 없습니다. `git diff --cached --check`, `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history`를 통과했습니다.

이번 검증은 실시간 조회와 배포를 포함하지 않습니다. 재배포 권한 확인은 계속 보류합니다. 다음은 2단계 오프라인 데모와 한·영 대시보드입니다.

## 2026-12-19 (퍼스) · 1단계 리뷰 수정본

기존 스냅샷에서 같은 해의 첫 발표일 하나를 지웠을 때 7행 중 나머지 6행이 검증을 통과했습니다. 시작일을 남은 행에서 추정하던 코드가 원인이었습니다. 이제 `coverage_start`와 `as_of`를 행의 양 끝과 대조합니다. 앞 행이 사라지면 데이터를 다시 받기 전에 중단하고 기존 파일을 보존합니다.

- 실측 자료는 `data/private/rates.json`에만 저장합니다. 저장소의 기존 무시 규칙이 적용되는 경로입니다. 실측 환율의 재배포 권한은 아직 확인되지 않았습니다.
- 고정 표본과 문서 예시를 합성 수치로 교체했습니다. `--fixture` 출력은 `.cache/fixtures/demo-rates.json`에 저장하며, 합성 자료에 RBA 출처를 붙이지 않습니다. 이전 캐시는 그대로 둡니다.
- 리뷰 ZIP에는 원본 JSON 표본이 없어 테스트에 적힌 값과 형식으로 재구성했습니다. 별도의 Python 3.12 환경에서 원본 58건과 수정본 64건이 각각 통과했습니다. 수정본은 표본 재실행 시 `unchanged`를 반환했습니다.
- 2023-01-01부터 2026-12-18까지 달력상 발표일 997개를 확인하고, 12월 17~18일 환율 4개를 [RBA 공식 표](https://www.rba.gov.au/statistics/frequency/exchange-rates.html)와 대조했습니다. 리뷰 환경의 네트워크 제한으로 전체 환율 1,994개 대조는 다시 실행하지 못했습니다. 아래 전체 대조 결과는 초기 구현 당시의 로컬 기록입니다.

다음 작업은 로컬 변경과 수정본을 병합해 검증한 뒤 1단계를 커밋하는 것입니다. 2단계에서는 합성 시계열에 예시 표시를 붙여 한·영 화면을 개발합니다. 승인된 공개 자료가 없을 때 일반 빌드는 데이터 없음 상태를 표시합니다.

## 2026-12-18 (퍼스) · 1단계 초기 구현 기록

이하 저장 경로와 테스트 수는 리뷰 전 버전 기준입니다. 현재 사용법은 [README](../README.md)를 따릅니다.

**일별 환율 파이프라인**을 구현하고 오프라인 테스트와 공개 데이터 대조를 마쳤습니다. 공개용 실데이터 파일을 저장하거나 배포하지 않았습니다.

### 구현

- 기존 보호 파일과 소유자의 미추적 파일을 유지했습니다. `requirements.txt`는 WSL/Linux용 테스트 의존성을 고정하며 `pytest.ini`는 두 pytest 실행 방식에서 같은 모듈을 찾도록 합니다.
- `scripts/frankfurter.py`는 Frankfurter v2에서 AUD 기준 USD·KRW를 RBA 하나로 제한합니다. `expand=providers`로 각 관측값의 출처·날짜·값을 재검사합니다. GET은 소켓 제한 시간 10초, 최대 3회, 응답 크기 2 MiB 이내로 제한합니다.
- `scripts/rates.py`는 발표일과 양수인 두 원천 환율을 확인하고 스냅샷 v1을 검증합니다. 주말과 NSW 휴일은 건너뜁니다. 날짜별 중복은 같은 값만 허용합니다. 스키마와 출처 표기는 [README](../README.md)에 정리했습니다.
- `scripts/refresh_rates.py`는 최근 5개 발표일을 겹쳐 확인합니다. 기존 관측값이 바뀌면 검토할 날짜를 알리고 중단합니다. 변경한 값은 날짜별 승인 후에만 반영합니다. 임시 파일을 같은 디렉터리에서 재검증한 뒤 원자적으로 교체합니다.
- `tests/fixtures/frankfurter-rba.json`은 지침의 이틀치 표본입니다. 표본 결과는 `.cache/fixtures/rates.json`에만 쓰며 `origin: fixture`로 구분합니다. 공개 경로는 `--live`로 받은 자료 전용입니다.

### 오프라인 검증

Python 3.12.3 환경에서 `python3 -m venv .venv`로 가상환경을 만들었습니다. 최초 의존성 설치에만 패키지 저장소를 사용했습니다.

| 실행 명령 | 결과 |
| --- | --- |
| `.venv/bin/python -m pip --isolated install --no-index -r requirements.txt`, `.venv/bin/python -m pip --isolated check` | 설치된 고정 버전 5개 일치, 의존성 충돌 없음 |
| `.venv/bin/python -m pytest -q`, `.venv/bin/pytest -q` | 각 58건 통과. 네트워크 연결을 차단하고 HTTP 응답과 장애를 모의 처리 |
| `.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18` | 2행 저장, 기준일 2026-12-18. 재실행 시 `unchanged` |
| `git check-ignore -v --no-index .env .env.local scratch.env credentials.json .venv/ data/raw/ dist/` | 모두 제외됨 |
| `git diff --check`, `git diff --cached --name-only`, `git ls-files -ci --exclude-standard` | 공백 오류, 스테이징한 파일, 무시 규칙에 걸린 추적 파일 모두 없음 |
| `python3 scripts/key_guard.py check`, `python3 scripts/key_guard.py history` | 인덱스와 로컬 참조에서 도달 가능한 이력의 알려진 패턴 검사 통과. 미추적 파일은 이 검사 범위 밖 |
| 별도 Python 검사 (`key_guard.check_name`, `SECRET`, `ASSIGN`, `read_snapshot`) | 이번에 작성·수정한 파일 12개와 생성한 표본 1개에서 알려진 패턴 및 공백 오류 없음. 표본 2행 재검증, 공개 경로 미생성 확인 |

테스트에는 정렬, 중복 충돌, 한쪽 환율 누락, 혼합 출처, 공휴일, 미래 날짜, 비정상 값, 중간 및 양끝 날짜 누락, 재시도 제한, 장애 후 복구, 무변경 재실행, 정정 승인, 임시 파일 오류와 교체 실패가 포함됩니다.

### 실제 공개 자료 대조

- 인증 없이 `GET /v2/rates?base=AUD&quotes=USD,KRW&providers=RBA&from=2026-12-17&to=2026-12-18`을 호출해 HTTP 200과 `date/base/quote/rate` 형식의 배열 4개 항목을 확인했습니다. [RBA 공식 일별 표](https://www.rba.gov.au/statistics/frequency/exchange-rates.html)와 비교해 두 통화 모두 A$1당 금액임을 확인했습니다.
- `.venv/bin/python -m scripts.refresh_rates --live --from 2026-12-17 --to 2026-12-18 --dry-run`으로 확장 응답 2개 발표일을 검증했습니다. 파일은 쓰지 않았습니다.
- [RBA 통계표](https://www.rba.gov.au/statistics/tables/)의 [F11.1 CSV](https://www.rba.gov.au/statistics/tables/csv/f11.1-data.csv)를 저장소 밖 임시 경로에 받아 `FXRUSD`(A$1당 USD)와 `FXRSKW`(A$1당 KRW)를 확인했습니다. 별도 Python 대조에서 2023-01-01~2026-12-18을 `frankfurter.fetch`와 `normalise`로 읽고 CSV의 날짜별 값과 비교했습니다. 첫 발표일은 2023-01-03이며 **997개 발표일, USD 997개, KRW 997개 전부 일치**했습니다. Source: RBA 2023, 2024, 2025, 2026.
- [RBA 과거 자료](https://www.rba.gov.au/statistics/historical-data.html)의 2018~2022년 및 2023년 이후 일별 XLS에서 단위와 주석을 확인했습니다. [Frankfurter RBA](https://frankfurter.dev/providers/rba/)는 2023년부터 제공하므로 2023년 이전 구간의 직접 대조와 소급 적재는 하지 않았습니다.

### 남은 확인과 다음 단계

- **소유자 확인 사항**은 실제 수치가 들어간 표본 및 환율 자료를 공개할 때의 재배포 권한입니다. [RBA 계열 설명](https://www.rba.gov.au/statistics/frequency/definitions-sources.html)에서 USD는 통상 시드니 16시 WM/Reuters 고시값이며 다른 통화도 교차 계산에 이를 사용할 수 있습니다. [RBA 이용 조건 2·3·5절](https://www.rba.gov.au/copyright/)과 [LSEG 안내](https://www.lseg.com/en/ftse-russell/benchmarks/wmr-fx-benchmarks)를 확인했으나 이 프로젝트의 재배포 허용 여부는 미확인입니다.
- 2023~2027년 휴장일은 F11.1과 [2026년](https://www.rba.gov.au/schedules-events/bank-holidays/), [2027년](https://www.rba.gov.au/schedules-events/bank-holidays-2027.html) RBA 공지를 사용했습니다. 2028년부터는 새 달력을 확인하고 `NSW_CLOSURES`를 갱신해야 합니다.
- 개인 설정 접근, OpenAI 호출, 브라우저 검사, 커밋, 푸시, 운영 워크플로 실행 및 배포는 하지 않았습니다.
- **다음은 2단계**입니다. 같은 스냅샷 계약으로 한국어·영어 대시보드와 기간별 차트를 만들고, 이력이 부족한 기간은 비활성화합니다.
