# FX Lens

A bilingual AUD/KRW dashboard with USD-based currency analysis, an offline demo and a separate daily rates pipeline.

A$1의 원화 가치가 얼마나 바뀌었는지, 호주 달러와 원화의 움직임이 각각 얼마를 더하거나 뺐는지 한국어와 호주 영어로 확인합니다. 3단계 대시보드는 **합성 예시 데이터**로 검토할 수 있습니다. 대시보드와 오프라인 테스트에는 API 키나 개인 설정이 필요하지 않습니다.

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

현재 공개 승인된 자료가 없어 일반 빌드는 환율 없음 상태를 표시합니다. 과거 공개 파일, 비공개 수집 경로, 캐시, 데모 파일을 사용하지 않습니다. 빌드할 때 허용 목록으로 `dist/`를 새로 만들고 파일 내용과 의존성 체크섬을 검증합니다. `--check`는 기존 결과만 검사합니다. 데모로 돌아가려면 `--demo`로 다시 빌드하세요.

차트와 글꼴은 [Apache ECharts 6.1.0](https://github.com/apache/echarts/releases/tag/6.1.0)의 Common 빌드와 [IBM Plex Sans](https://github.com/IBM/plex)의 라틴 가변 글꼴(Fontsource 5.3.1)을 사용합니다. [Apache 라이선스](vendor/echarts-6.1.0/LICENSE), [NOTICE](vendor/echarts-6.1.0/NOTICE), [글꼴 라이선스](vendor/ibm-plex-sans-5.3.1/LICENSE)를 함께 제공합니다. 별도의 npm 설치나 외부 CDN 연결은 필요 없습니다.

## 오프라인 테스트와 이틀치 표본

Python 테스트 의존성은 최초 한 번 설치합니다. JS 테스트는 Node.js 24에서 확인했습니다.

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
node --test
node --test --test-isolation=none
.venv/bin/python -m scripts.refresh_rates --fixture tests/fixtures/frankfurter-rba.json --from 2026-12-17 --to 2026-12-18
```

[Python 기준 계산](scripts/analysis.py)과 [화면용 JS 계산](js/analysis/rates.js)은 [공통 합성 표본](tests/fixtures/analysis.json)을 사용합니다. Node.js 테스트에서 데모 8개 기간의 기여액과 백분위도 Python 결과와 직접 대조합니다.

마지막 명령은 Git에서 제외된 `.cache/fixtures/demo-rates.json`에 이틀치 합성 데이터를 저장합니다. 입력 파일은 RBA 응답 형식만 본뜬 테스트용 예시입니다. 결과의 `origin`은 `fixture`, `provider`는 `synthetic`입니다. 같은 입력으로 다시 실행하면 `unchanged`가 나오고 파일과 수정 시각이 유지됩니다.

## 공개 데이터 확인과 로컬 갱신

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
| `origin`, `provider` | 실측은 `frankfurter`와 `RBA`, 예시는 `fixture`와 `synthetic` |
| `source_url`, `attribution` | 실측은 [RBA 일별 환율표](https://www.rba.gov.au/statistics/frequency/exchange-rates.html) 주소와 연도별 출처, 예시는 `null`과 `Synthetic demo data` |
| `coverage_start`, `as_of` | 첫 행과 마지막 행의 날짜 `YYYY-MM-DD`. 저장된 범위와 행을 대조해 앞뒤 누락을 검사합니다. |
| `rows[]` | 오름차순으로 정렬한 고유 발표일 `date`, A$1당 미국 달러 `aud_usd`와 원화 `aud_krw` |

같은 RBA 발표일의 두 값만 짝지으며 반올림하거나 휴장일을 보간하지 않습니다. USD 1달러당 원화는 필요할 때 `aud_krw / aud_usd`로 계산합니다. 이 교차환율은 FX Lens의 계산값입니다. 참고 환율에는 환전 마진과 수수료가 포함되지 않습니다.

## 공개 범위

실측 환율은 로컬 검증에 사용합니다. [계열 정의](https://www.rba.gov.au/statistics/frequency/definitions-sources.html)에 따르면 USD 계열은 통상 WM/Reuters 기준값을 사용합니다. [RBA 이용 조건 2·3·5절](https://www.rba.gov.au/copyright/)과 [LSEG의 WMR 안내](https://www.lseg.com/en/ftse-russell/benchmarks/wmr-fx-benchmarks)를 참고해 재배포 권한을 확인하기 전에는 실측 원자료와 파생 자료를 Git이나 공개 사이트에 넣지 마세요. RBA는 이 프로젝트를 보증하지 않습니다.

리뷰 전 버전의 `.cache/fixtures/rates.json`과 `data/public/rates.json`은 새 CLI가 읽거나 덮어쓰지 않습니다. 기존 실측 파일이 있다면 커밋·배포 전에 공개 경로와 Git 추적 대상에서 제외하세요. 데모 화면에는 예시 데이터임을 명시합니다.

검증 범위와 남은 작업은 [진행 기록](docs/PROGRESS.md)에 정리했습니다.
