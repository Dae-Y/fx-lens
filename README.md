# FX Lens

A bilingual AUD/KRW dashboard with USD-based currency analysis, an offline demo and a separate daily rates pipeline.

A$1의 원화 가치가 얼마나 바뀌었는지, 호주 달러와 원화의 움직임이 각각 얼마를 더하거나 뺐는지 한국어와 호주 영어로 확인합니다. 로컬에서 **BNM 실측 환율**과 **합성 예시 데이터**를 따로 검토할 수 있습니다. 두 모드 모두 API 키나 개인 설정이 필요 없습니다.

**실측 환율 공개와 Pages 배포는 꺼져 있습니다.** 공개 공급자 후보는 말레이시아 중앙은행(BNM)입니다. 소유자가 공개 범위와 이용 조건을 검토한 뒤 [운영 절차](#github-actions와-pages)를 따르세요.

## BNM 실측 환율 로컬 미리보기

WSL/Linux와 Python 3.11 이상에서 저장소 루트를 기준으로 실행하세요. 가상환경이 없으면 먼저 `python3 -m venv .venv`를 실행하세요.

```bash
.venv/bin/python -m scripts.preview_bnm --live &&
.venv/bin/python -m http.server 8002 --bind 127.0.0.1 --directory .cache/bnm-preview/dist
```

[BNM 미리보기 열기](http://127.0.0.1:8002/) · 종료는 `Ctrl+C`입니다. 상단의 **BNM 로컬 미리보기**와 실제 기준일을 확인하세요. `ALL`은 첫 관측일부터 마지막 관측일까지 전체를 표시합니다. 기간을 바꾸면 같은 BNM 관측값으로 차트와 기여도, 비교 금액, 환율 위치를 다시 계산합니다.

- `--live`는 공식 CSV를 메모리에서 검증한 뒤 Git에서 제외된 `.cache/bnm-preview/dist/`에만 사이트를 만듭니다. 이 폴더의 유일한 환율 파일은 `data/bnm-preview.json`입니다. 루트의 `dist/`, 공개 브랜치, 비공개 RBA 자료, 합성 데모를 사용하거나 변경하지 않습니다.
- 검증에 실패하면 기존 미리보기를 유지하고 위 명령의 서버는 시작하지 않습니다. 이미 만든 미리보기를 다시 확인할 때는 첫 줄의 `--live`를 `--check`로 바꾸면 네트워크 요청 없이 검사합니다. 오래됐거나 소스와 다른 빌드는 검사를 통과하지 못합니다.
- 로컬 주소에만 바인딩하고 위 미리보기 폴더만 제공하세요. 프로젝트 루트와 캐시 전체를 제공하거나 미리보기 파일을 Git, Pages 또는 아티팩트에 넣지 마세요. 이 명령은 공개 권한을 변경하지 않습니다.

## 데모 미리보기

WSL/Linux와 Python 3.11 이상에서 저장소 루트를 기준으로 실행하세요. 가상환경이 이미 있다면 첫 줄을 생략하세요.

```bash
python3 -m venv .venv
.venv/bin/python -m scripts.build --demo
.venv/bin/python -m scripts.build --demo --check
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

[로컬 데모 열기](http://127.0.0.1:8000/) · 종료는 `Ctrl+C`입니다. 서버는 `dist/`만 제공합니다. 프로젝트 루트를 웹 서버 경로로 지정하지 마세요.

- `--demo`는 2020-12-18부터 2026-12-18까지 평일 1,566일의 합성 환율을 같은 값으로 재생성합니다. 실제 RBA 휴장일을 따르지 않습니다. 상단의 **예시 데이터** 또는 **Demo data** 표시가 유지됩니다.
- 기본 기간은 1개월입니다. `1D`는 직전 관측일, `ALL`은 전체 기간입니다. 달력상 시작일에 값이 없으면 그 이전의 가장 가까운 값을 사용합니다. 자료가 부족한 기간은 선택할 수 없습니다.
- 차트에 초점을 두고 방향키로 날짜를 옮기거나 `Home`·`End`로 양 끝을 확인합니다. 표 보기로도 일별 환율을 읽을 수 있습니다.
- **비교 기준**은 기간 시작일이 기본입니다. 직접 입력을 선택하거나 비교 환율을 수정하면 입력한 환율(초깃값 930원)과 비교합니다. 금액은 A$1,000부터 시작하며 A$1,000·10,000·50,000을 바로 선택할 수 있습니다. 차이는 기준일 환산액에서 비교 환산액을 뺀 값이며, 수수료와 환전 마진은 제외합니다.
- 금액은 A$10억까지 소수 둘째 자리, 직접 입력하는 환율은 1,000,000까지 소수 여덟째 자리를 허용합니다. 모두 양수여야 합니다. 입력값은 저장하거나 전송하지 않습니다. 브라우저에는 언어와 기간만 기억합니다. 주간 소식은 자료 연동 전까지 숨깁니다.

## 환율 변동 읽기

오른쪽 패널의 **미 달러 대비**는 각 통화 자체의 등락률입니다. **A$1당 기여도**는 AUD/KRW 변동 중 각 통화가 차지한 원화 금액입니다. 가운데 0을 기준으로 오른쪽은 상승, 왼쪽은 하락 기여입니다. 원화가 강해지면 다른 조건이 같을 때 A$1로 받는 원화가 줄어듭니다.

예를 들어 이틀치 합성 표본에서는 두 통화 모두 미 달러 대비 강세였습니다. 호주 달러가 더한 29.50원보다 원화가 뺀 30.50원이 커서 A$1의 가치는 900원에서 899원으로 1원 내렸습니다. 이 구분만으로 경제적 원인을 알 수는 없습니다.

- 시작일과 기준일을 각각 `0`, `1`로 두고 `a = AUD/USD`, `r = AUD/KRW`, `b = USD/KRW = r / a`로 계산합니다. 호주 달러 등락률은 `a1/a0 − 1`, 원화 등락률은 `b0/b1 − 1`입니다.
- 두 환율을 바꾸는 순서 두 가지를 평균하는 샤플리 방식입니다. 호주 달러 기여액은 `(a1 − a0) × (b0 + b1) / 2`, 원화 기여액은 `(b1 − b0) × (a0 + a1) / 2`입니다. 합은 `r1 − r0`입니다. 숫자는 표시할 때만 반올림하므로 표시액의 합과 차이가 날 수 있습니다.
- **데이터와 계산 방법**을 열면 한쪽만 변할 때의 환율 `a1 × b0`, `a0 × b1`도 확인할 수 있습니다. 두 기여액이 같은 방향이고 각각 절댓값이 0.005원 이상이며 순변동 폭이 0.01원 이상일 때만 비중을 표시합니다.
- **목표 환율 계산기**에서 AUD/USD와 USD/KRW를 조정하면 두 값의 곱과 목표 `T`(900·950·1,000원)에 필요한 조건을 보여 줍니다. USD/KRW를 고정하면 필요한 AUD/USD는 `T / b`, AUD/USD를 고정하면 필요한 USD/KRW는 `T / a`입니다. 초기화하면 반올림 전 기준일 환율을 다시 사용합니다. 모두 조건부 계산이며 환율을 예측하지 않습니다.
- **선택 기간 내 환율 위치**는 기준일을 포함한 관측일이 5일 이상일 때만 표시합니다. 표본 수를 `N`으로 두고 `100 × (더 낮은 날 수 + 같은 날 수 × 0.5) / N`으로 백분위를 계산합니다.

## 일반 빌드와 검사

```bash
.venv/bin/python -m scripts.build
.venv/bin/python -m scripts.build --check
```

일반 빌드는 환율 없음 상태를 표시합니다. 과거 공개 파일, 비공개 수집 경로, 캐시, 데모 파일을 사용하지 않습니다. 빌드할 때 허용 목록으로 `dist/`를 새로 만들고 파일 내용, 의존성 체크섬, `/fx-lens/` 아래의 HTML·JS·CSS 경로를 검증합니다. `--check`는 기존 결과만 검사합니다. 데모로 돌아가려면 `--demo`로 다시 빌드하세요. Pages 전용 `--require-public`은 승인과 최신 데이터가 모두 있어야 통과합니다.

차트와 글꼴은 [Apache ECharts 6.1.0](https://github.com/apache/echarts/releases/tag/6.1.0)의 Common 빌드와 [IBM Plex Sans](https://github.com/IBM/plex)의 라틴 가변 글꼴(Fontsource 5.3.1)을 사용합니다. [Apache 라이선스](vendor/echarts-6.1.0/LICENSE), [NOTICE](vendor/echarts-6.1.0/NOTICE), [글꼴 라이선스](vendor/ibm-plex-sans-5.3.1/LICENSE)를 함께 제공합니다. 별도의 npm 설치나 외부 CDN 연결은 필요 없습니다.

## 오프라인 테스트와 이틀치 표본

가상환경을 만들었거나 의존성이 바뀌면 첫 줄부터 실행하세요. 워크플로 테스트에는 고정 버전 PyYAML과 Bash가 필요합니다. JS 테스트는 Node.js 24에서 확인했습니다.

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
node --test
node --test --test-isolation=none
.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18
```

[Python 기준 계산](scripts/analysis.py)과 [화면용 JS 계산](js/analysis/rates.js)은 [공통 합성 표본](tests/fixtures/analysis.json)을 사용합니다. Node.js 테스트에서 데모 8개 기간의 기여액과 백분위도 Python 결과와 직접 대조합니다.

마지막 명령은 Git에서 제외된 `.cache/fixtures/demo-rates.json`에 이틀치 합성 데이터를 저장합니다. 입력 파일은 RBA 응답 형식만 본뜬 테스트용 예시입니다. 결과의 `origin`은 `fixture`, `provider`는 `synthetic`입니다. 같은 입력으로 다시 실행하면 `unchanged`가 나오고 파일과 수정 시각이 유지됩니다.

## BNM 정오 중간환율 검증

말레이시아 정부의 [Daily Exchange Rates (1200)](https://data.gov.my/data-catalogue/exchangerates_daily_1200)에서 제공하는 [전체 CSV](https://storage.data.gov.my/finsector/exr/daily_1200.csv)를 사용합니다. [BNM의 12시 중간환율](https://data.bnm.gov.my/dashboards/exchange-rates)은 말레이시아 현지 시각 기준입니다. 파일은 각 외화 **1단위당 링깃**으로 표시합니다. BNM 화면의 원화 단위는 100원일 수 있지만 CSV의 `KRW`에는 이미 1원 기준 값이 들어 있습니다.

```bash
.venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18
.venv/bin/python -m scripts.bnm --live --from 2015-01-01 --to 2026-12-18
```

첫 명령은 [합성 표본](tests/fixtures/bnm-1200.csv), 두 번째 명령은 공식 CSV를 메모리에서만 검사합니다. 날짜는 양 끝을 포함합니다. 실측 확인에서 `--to`를 생략하면 말레이시아 현지 시각으로 정오가 지난 날짜까지 조회합니다.

**2015-01-01부터 2026-12-18까지** 원본 8,793행, 고유 중간환율 2,931건을 확인했습니다. 첫 관측일은 2015-01-02, 마지막은 2026-12-18이며 중간환율 누락·중복은 각각 0건, 최장 간격은 6일입니다. 이 수치는 해당 기간의 검증 결과입니다. 이후 갱신에는 고정된 행 수를 요구하지 않습니다.

같은 날짜의 `rate_type=middle` 한 행에서 `AUD/USD = AUD ÷ USD`, `USD/KRW = USD ÷ KRW`, `AUD/KRW = AUD ÷ KRW`를 50자리 정밀도의 `Decimal`로 계산합니다. 완성된 두 AUD 환율만 스냅샷의 숫자 형식으로 변환하고, 대시보드의 `AUD/KRW ÷ AUD/USD`를 원본의 `USD ÷ KRW`와 대조합니다. 매수·매도 행은 날짜 누락 검사에 활용하며 환율을 채우는 데 쓰지 않습니다.

[공개 결정 기록](docs/rates-publication.json)의 `coverage_start`는 조회 시작일 제안값인 `2015-01-01`입니다. 스냅샷의 같은 이름 필드에는 실제 첫 관측일을 기록합니다. `session_dates_sha256`은 조회 시작일부터 `reviewed_through`까지의 관측일만 오름차순으로 정렬해 각 `YYYY-MM-DD` 뒤에 LF를 붙인 뒤 계산한 SHA-256입니다. 이 구간은 하루치 행이 통째로 사라져도 감지합니다. 이후 날짜는 계속 추가할 수 있습니다.

더 오래된 이력을 검토할 때는 위 실측 명령의 `--from`을 앞당기세요. 원본과 대조한 뒤 조회 시작일, 검증한 마지막 관측일과 명령에 출력된 날짜 해시를 함께 갱신하고 공개 범위를 다시 승인합니다. 기존 관측일과 값은 모두 보존해야 합니다. `ALL`에는 확장한 기간도 자동으로 포함됩니다.

카탈로그는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)을 명시합니다. FX Lens는 Bank Negara Malaysia와 data.gov.my를 출처로 표시하고 원본과 라이선스를 연결하며 교차환율을 직접 계산했음을 두 언어로 안내합니다. BNM이 FX Lens를 보증한다는 의미는 없습니다.

## 비공개 RBA 수집과 로컬 갱신

저장된 실측 이력이 없을 때는 아래 명령으로 [Frankfurter v2의 RBA 전용 자료](https://frankfurter.dev/providers/rba/)를 이틀만 조회할 수 있습니다. `--dry-run`은 파일을 쓰지 않습니다.

```bash
.venv/bin/python -m scripts.refresh_rates --live --from 2026-12-17 --to 2026-12-18 --dry-run
```

- `--live`만 지정하면 최초에는 2023-01-01부터 시드니의 오늘까지 조회해 Git에서 제외된 `data/private/rates.json`에 저장합니다. `--from`과 `--to`는 양 끝 날짜를 포함합니다. 미발표 시에는 마지막 발표일을 `--to`로 지정할 수 있습니다.
- 실측 이력이 쌓인 뒤에는 `.venv/bin/python -m scripts.refresh_rates --live --dry-run`으로 검사하세요. 짧은 날짜 범위를 강제하면 아래의 중복 검증 규칙에 따라 중단될 수 있습니다.
- 이후 갱신은 최근 발표일 5개를 다시 조회합니다. 이력이 더 짧으면 전체를 비교합니다. 기존 기간을 줄이거나 중복 검증을 건너뛰는 요청은 거절합니다. 변경된 값은 [RBA 원표](https://www.rba.gov.au/statistics/tables/)와 대조한 뒤 해당 날짜마다 `--accept-revision YYYY-MM-DD`를 명시해야 반영됩니다.
- 응답이 비었거나 발표일·통화가 빠지면 갱신을 중단합니다. 네트워크 오류나 검증 실패 시 기존 파일과 기준일을 유지합니다. 입력이나 연결이 복구되면 같은 명령을 다시 실행합니다. 기존 파일 자체가 손상됐다면 마지막 검증본을 복구하고 갱신하세요.

## 스냅샷 계약 v1

| 필드 | 의미 |
| --- | --- |
| `schema_version` | 정수 `1` |
| `origin`, `provider` | 공개 후보는 `bnm`과 `BNM`, 비공개는 `frankfurter`와 `RBA`, 예시는 `fixture`와 `synthetic` |
| `source_url`, `attribution` | BNM은 말레이시아 정부 카탈로그와 BNM 출처, RBA는 [일별 환율표](https://www.rba.gov.au/statistics/frequency/exchange-rates.html) 주소와 연도별 출처, 예시는 `null`과 `Synthetic demo data` |
| `coverage_start`, `as_of` | 첫 행과 마지막 행의 날짜 `YYYY-MM-DD`. 저장된 범위와 행을 대조해 앞뒤 누락을 검사합니다. |
| `rows[]` | 오름차순으로 정렬한 고유 발표일 `date`, A$1당 미국 달러 `aud_usd`와 원화 `aud_krw` |

같은 공급자와 발표일의 값만 짝지으며 휴장일을 보간하지 않습니다. USD 1달러당 원화는 필요할 때 `aud_krw / aud_usd`로 계산합니다. 이 교차환율은 FX Lens의 계산값입니다. 참고 환율에는 환전 마진과 수수료가 포함되지 않습니다.

## 공개 범위

RBA 실측 환율은 로컬 검증에만 사용합니다. [계열 정의](https://www.rba.gov.au/statistics/frequency/definitions-sources.html)에 따르면 USD 계열은 통상 WM/Reuters 기준값을 사용합니다. [RBA 이용 조건 2·3·5절](https://www.rba.gov.au/copyright/)과 [LSEG의 WMR 안내](https://www.lseg.com/en/ftse-russell/benchmarks/wmr-fx-benchmarks)를 참고해 재배포 권한을 확인하기 전에는 해당 원자료와 파생 자료를 Git이나 공개 사이트에 넣지 마세요. RBA는 이 프로젝트를 보증하지 않습니다.

리뷰 전 버전의 `.cache/fixtures/rates.json`과 `main` 작업 트리의 `data/public/rates.json`은 수집과 배포에 사용하지 않습니다. 기존 실측 파일이 있다면 커밋·배포 전에 공개 경로와 Git 추적 대상에서 제외하세요. 데모 화면에는 예시 데이터임을 명시합니다.

## GitHub Actions와 Pages

[읽기 전용 CI](.github/workflows/ci.yml)는 PR과 신뢰된 `main`의 [갱신 워크플로](.github/workflows/refresh.yml)에서 사용합니다. Python·Node.js 테스트, 합성 표본의 드라이런, 데모·일반 빌드와 각 `--check`를 실행합니다. PR에는 저장소 쓰기, 배포, OIDC 권한이나 운영 환경이 없습니다. 별도 로컬 검사에는 `actionlint .github/workflows/ci.yml .github/workflows/refresh.yml`을 사용합니다.

| 실행 경로 | 환율 갱신 | Pages |
| --- | --- | --- |
| PR 또는 수동 `dry-run` (기본값) | 합성 표본만 검증 | 업로드 없음 |
| 평일 17:15 퍼스 또는 수동 `refresh` | 승인 후 변경된 환율만 `fx-data`에 기록 | 배포 활성화 시 같은 실행에서 변경된 커밋을 사용 |
| `main` 푸시 또는 수동 `deploy` | 기존 승인본 검증, 공급자 요청 없음 | 배포 활성화 시 최신 승인본으로 빌드 |

예약은 [GitHub의 UTC 기준](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)으로 `15 9 * * 1-5` 한 개입니다. 공개 경로는 말레이시아 정오가 지난 날짜까지 BNM이 실제 제공한 관측일을 사용합니다. NSW 달력은 비공개 RBA에만 적용합니다. 퍼스 월요일 07:15에 해당하는 `15 23 * * 0`은 향후 주간 작업의 시각 변환만 테스트하며 예약하지 않았습니다.

### 소유자의 활성화 순서

1. 소유자가 검토한 워크플로가 `Dae-Y/fx-lens`의 기본 브랜치 `main`에 있어야 합니다. **Settings → Rules → Rulesets**에서 `main`을 보호하고 PR 검토와 읽기 전용 CI 통과를 요구하세요. 강제 푸시와 브랜치 삭제는 차단하세요. **Settings → Actions → General**에서 GitHub 공식 Actions와 이 저장소의 재사용 워크플로를 허용하고 기본 토큰 권한은 읽기 전용으로 두세요. 포크 PR에 쓰기 권한이나 비밀값을 전달하지 마세요. 외부 키와 개인 토큰은 필요 없습니다.
2. 두 저장소 변수를 설정하지 않은 상태에서 **Actions → Refresh and Pages → Run workflow**에서 `main`, `dry-run`을 선택하세요. [수동 실행 안내](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)에 따라 `verify` 통과와 `refresh`·`build`·`deploy` 생략을 확인하세요. 로컬에서는 아래 명령으로 합성 표본 부분을 재현할 수 있습니다.

   ```bash
   .venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18 --dry-run
   .venv/bin/python -m scripts.bnm --fixture --from 2026-12-17 --to 2026-12-18
   ```

3. **소유자 승인 전에는 여기에서 중단합니다.** 로컬 미리보기에서 실측 환율과 출처를 확인하고 Git·Pages 공개 범위 및 CC BY 4.0 표기를 검토하세요. [공개 결정 기록](docs/rates-publication.json)의 출처, 세션, 라이선스, `reuse_basis`, 조회 시작일과 검증한 날짜 범위를 확인하세요. 현재 `approved=false`, `approved_on=null`입니다. 소유자가 공개를 승인한 뒤에만 `approved_on`에 승인일(`YYYY-MM-DD`), `approved`에 `true`를 기록해 검토를 거치세요.
4. 검토한 `main`에서 별도 `fx-data` 브랜치를 한 번 만드세요. 이 브랜치도 삭제와 강제 푸시를 차단하고 승인된 갱신 작업만 일반 푸시할 수 있도록 관리하세요. **Settings → Environments**에 `fx-rates`와 `github-pages`를 만들고 두 환경 모두 **Deployment branches and tags → Selected branches and tags → Branch → main**만 허용하세요. 첫 배포에는 검토자를 둘 수 있습니다. 검토자를 계속 두면 예약 실행도 승인을 기다립니다. [환경 보호 설정](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
5. **Settings → Secrets and variables → Actions → Variables → New repository variable**에서 `FX_PUBLIC_RATES_ENABLED`만 소문자 `true`로 설정하세요. 이 시점부터 **Git에 실측 자료가 공개될 수 있습니다**. 수동 `refresh`를 실행해 `fx-data`의 변경 경로가 `data/public/rates.json` 하나인지, 출처와 `as_of`가 마지막 발표일인지 확인하세요. 변동이 없으면 커밋과 자동 배포를 생략합니다.
6. **Settings → Pages → Build and deployment → Source → GitHub Actions**를 선택하세요. 같은 저장소 변수 화면에서 `FX_PAGES_ENABLED`를 `true`로 설정한 뒤 수동 `deploy`를 실행하세요. [공식 Pages 절차](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)에 따라 읽기 전용 빌드가 검증한 `dist/`만 업로드합니다. `github-pages` 환경의 별도 작업만 `pages: write`, `id-token: write`를 받습니다.

### 첫 배포 확인과 복구

- **첫 확인**은 Actions의 빌드 로그 `Verified as_of`, `fx-data`의 스냅샷, [배포된 JSON](https://dae-y.github.io/fx-lens/data/public/rates.json)의 `as_of`와 마지막 행 날짜, [화면](https://dae-y.github.io/fx-lens/)의 기준일을 대조하는 것입니다. `origin=bnm`, `provider=BNM`과 출처, 라이선스, 교차환율 설명을 확인하세요. 데모 표시가 있거나 날짜가 다르면 배포 성공으로 간주하지 마세요.
- **데이터 경로**는 `published/`에 따로 체크아웃한 `fx-data`의 공개 폴더입니다. [공개 수집기](scripts/public_rates.py)는 승인 후 CSV를 다시 받아 기존 전체 이력과 대조하고 달라진 환율 파일만 교체합니다. 이미 확인한 구간에서 발표일이 빠지거나 새로 삽입된 경우, 값 정정·중복·단위 이상, 7일을 초과하는 관측 간격 또는 최신값 지연은 검토할 때까지 차단합니다. 처음 확인하는 평일에 행이 전혀 없으면 휴장 또는 발표 지연 여부를 확인하도록 경고합니다.
- **단위 검사**는 원본에서 1 AUD·1 USD당 MYR이 각각 1 이상 10 미만, 1원당 MYR이 0.001 이상 0.01 미만인지 확인합니다. 교차환율은 AUD/USD 0.2 이상 2 미만, AUD/KRW 100 이상 5,000 미만, USD/KRW 200 이상 5,000 미만에서 허용합니다. 범위를 벗어나면 원본 단위부터 재검토하세요. 값을 자동 보정하지 않습니다.
- **동시 실행**은 갱신부터 배포까지 직렬화합니다. 기록 직전과 업로드 직전에 코드와 데이터의 최신 커밋을 대조합니다. [기본 동시 실행 규칙](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)에 따라 대기 중이던 실행이 더 새 요청으로 교체될 수 있습니다. 갱신이 누락되면 최신 `main`에서 수동 `refresh`를 실행하세요. [기본 토큰으로 만든 푸시](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)에 의존하지 않고 같은 실행에서 검증한 커밋을 배포합니다.
- **공급자 지연·장애·누락**이면 기존 스냅샷과 배포를 유지합니다. 원표와 휴장일을 확인한 뒤 새 `refresh`를 실행하세요. 정정은 자동 수용하지 않습니다. 기존 스냅샷 자체가 손상됐거나 값이 정정됐다면 공식 발표와 대조한 복구본을 `fx-data` 대상 검토 PR로 반영한 뒤 재검증하세요. 쓰기가 거절되면 보호 규칙을 유지하고 승인된 데이터 브랜치 절차나 검토 PR을 이용하세요.
- **빌드·배포만 실패**했다면 `fx-data`에 최신 검증본이 있는지 확인하고 원인을 해결한 뒤 새 `deploy`를 실행하세요. 이전 실행의 산출물은 재사용하지 않습니다. 승인을 철회할 때는 두 변수를 `false`로 바꾸고 대기·실행 중인 작업도 취소하세요. 기존 사이트와 Git 이력은 별도로 처리해야 합니다.
- 공개 저장소는 **60일간 활동이 없으면** 예약이 비활성화될 수 있습니다. [워크플로 다시 켜기](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)에 따라 **Actions → Refresh and Pages → Enable workflow**를 선택하고 승인 상태와 마지막 발표일을 다시 확인하세요.

검증 범위와 남은 작업은 [진행 기록](docs/PROGRESS.md)에 정리했습니다.
