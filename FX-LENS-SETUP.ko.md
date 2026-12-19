# FX Lens 시작 가이드

**오늘은 1~2절만 따라 하면 됩니다.** 환율 수집, 차트, 기여도 계산, 뉴스 링크까지는 OpenAI 키 없이 개발할 수 있습니다. 주간 뉴스 요약을 붙이는 6단계에서 3~4절을 사용하세요.

이 패키지는 Codex 개발 지침과 로컬 보호 도구입니다. 대시보드 코드와 GitHub Actions 워크플로는 Codex가 단계별로 구현합니다. 실제 키, 모델 호출 결과, 개인 설정은 포함하지 않았습니다.

## 1. GitHub에서 만들기

[새 저장소 만들기](https://github.com/new)에서 아래처럼 선택합니다.

| 항목 | 값 |
| --- | --- |
| Owner | `Dae-Y` |
| Repository name | `fx-lens` |
| Description | A bilingual AUD/KRW dashboard with daily rates, USD-based analysis and weekly market briefs. |
| Visibility | Public |
| Start with a template | No template |
| Add README | On |
| Add .gitignore | None. ZIP에 프로젝트용 파일이 있습니다. |
| Add license | MIT License. 코드를 공개하고 재사용을 허용할 계획일 때 권장합니다. |
| Choose hash algorithm | SHA-1. 기존 도구와의 호환성을 고려한 GitHub 기본값입니다. |

저장소를 만든 뒤 **Settings → Advanced Security → Secret Protection**에서 **Push protection**과 비밀정보 탐지가 활성화돼 있는지 확인합니다. 메뉴 이름은 계정에 따라 조금 다를 수 있습니다. [GitHub 설정 안내](https://docs.github.com/en/code-security/how-tos/secure-your-secrets/prevent-future-leaks/enable-push-protection)

## 2. WSL에서 시작하기

다운로드한 `fx-lens-starter.zip`을 WSL 홈에 둡니다. WSL에서 `cd ~` 후 `explorer.exe .`을 실행하면 해당 폴더가 열립니다. ZIP은 리포 바깥에 보관합니다.

새 저장소를 처음 복제할 때만 실행합니다.

```bash
mkdir -p ~/projects
cd ~/projects
git clone https://github.com/Dae-Y/fx-lens.git
cd fx-lens
```

이미 복제했다면 `cd ~/projects/fx-lens`부터 시작합니다. 압축은 저장소 최상위에 풉니다. `-n`은 기존 파일을 보존합니다.

```bash
unzip -n ~/fx-lens-starter.zip
python3 scripts/key_guard.py install
git check-ignore -v --no-index .env .env.local
git status --short
```

- `.env`와 `.env.local` 각각에 적용되는 무시 규칙이 출력돼야 합니다. 실제 키를 넣어서 시험할 필요는 없습니다.
- 설치 명령은 현재 복제본의 `.git/hooks`에만 사본을 설치합니다. 기존 훅이나 사용자 지정 경로가 있으면 덮어쓰지 않습니다. 충돌 메시지가 뜨면 기존 훅과 먼저 통합하세요. 새로 복제한 환경마다 다시 설치합니다.
- ZIP만 사용하면 됩니다. ZIP 안의 `AGENTS.md`가 Codex 지침입니다. 저장소 최상위에서 새 Codex 세션을 시작합니다.

```bash
codex
```

**첫 프롬프트**

```text
Read AGENTS.md and inspect the repository. Implement Phase 1 only.
Use offline fixtures and lightweight CLI tests. If available, verify the
public RBA feed without credentials. Do not access my private config,
call OpenAI, commit, push or deploy. Update docs/PROGRESS.md.
Summarise the results and next step in Korean.
```

다음부터는 `Read AGENTS.md and docs/PROGRESS.md. Implement the next incomplete phase only. Run the CLI checks and update progress.`를 사용합니다.

| 단계 | 확인할 결과 |
| --- | --- |
| 1 | 같은 날짜의 AUD/USD와 AUD/KRW 일별 데이터, 검증, 결측·장애 테스트 |
| 2 | 한국어·영어 화면, 추세 그래프, 모바일 대응 |
| 3 | 두 통화의 기여액, 환전 비교, 과거 백분위, 목표 환율 시나리오 |
| 4 | 평일 퍼스 17시 15분 환율 갱신, 검증된 `dist/`만 Pages에 배포 |
| 5 | 출처와 날짜가 있는 경제 뉴스 최대 3건, AI 없이도 동작 |
| 6 | 월요일 퍼스 07시 15분에 지난주 한국어·영어 요약 생성 |
| 7 | 선택 기능인 경제 일정과 환율 알림 |

4단계에서 **Settings → Pages → Build and deployment → Source → GitHub Actions**를 선택합니다. 공개 경로는 [Dae-Y.github.io/fx-lens](https://dae-y.github.io/fx-lens/)입니다. 실제 첫 배포 후에 열립니다.

## 3. 로컬 GPT 연결

### Pro 크레딧 확인

1. ChatGPT의 **Settings → Billing → API credits**에서 혜택을 확인합니다.
2. 본인이 소유한 API 조직을 선택합니다. 이메일과 조직 이름을 확인한 뒤 연결합니다. 이미 받은 크레딧은 다른 조직으로 이전할 수 없습니다.
3. [API 결제 설정](https://platform.openai.com/settings/organization/billing/overview)에서 실제 지급액과 만료일을 확인합니다. ChatGPT 로그인만으로 API 프로그램이 인증되지는 않습니다.

2026년 12월 18일 기준 유료 Pro 100은 자격을 충족할 경우 한 달 전체 주기에 US$100이 안내됩니다. 유료 구독 7일, 국가와 계정별 제공 여부, 활성화가 조건입니다. 첫 지급액은 남은 결제 기간에 비례할 수 있습니다. 미사용분은 이월되지 않습니다. 모델 접근 권한과 요청 제한도 별도로 적용됩니다. [공식 혜택 안내](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions)

### 키를 한 번만 저장하기

1. [OpenAI Platform](https://platform.openai.com/)에서 연결한 조직을 선택하고 `fx-lens` 전용 프로젝트를 만듭니다.
2. [API Keys](https://platform.openai.com/api-keys)에서 해당 프로젝트를 확인합니다. **Create new secret key → Restricted**로 Responses 생성에 필요한 요청 권한만 부여합니다. 결제·관리·파일 권한은 필요 없습니다.
3. 가능하면 프로젝트의 모델 접근 범위를 좁히고 **Limits**에 작은 월 한도를 설정합니다. 예산 알림만으로는 호출이 멈추지 않습니다. **Enforce a hard limit** 옵션이 보이면 켜고, 집계 지연 가능성도 고려합니다. [프로젝트 권한과 한도](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)
4. 아래 명령을 본인의 WSL 터미널에서 실행합니다. 입력 프롬프트가 표시된 뒤에만 키를 붙여 넣고 Enter를 누릅니다. 화면에 키가 보이지 않는 것이 정상입니다. 채팅이나 셸 명령줄, `.env.example`에 붙여 넣지 마세요.

```bash
cd ~/projects/fx-lens
python3 scripts/fx_local.py key
python3 scripts/fx_local.py check
```

`key`는 `~/.config/fx-lens/.env`를 만들며 기존 파일을 덮어쓰지 않습니다. 폴더 권한은 `700`, 파일은 `600`입니다. 키는 로컬 평문 파일에 저장되므로 개인 계정에서만 사용하세요. `check`는 형식과 권한만 확인하며 네트워크를 사용하지 않습니다. 모델은 `gpt-6-luna`로 설정됩니다.

**선택 사항**으로 다음 한 줄을 직접 실행하면 실제 API 요청을 한 번 보내 인증과 모델 접근을 확인합니다. 사용량이 발생합니다. 자동 재시도는 없습니다.

```bash
python3 scripts/fx_local.py smoke
```

| 결과 | 확인할 곳 |
| --- | --- |
| `completed` | 이 프로젝트 키로 모델 응답을 받았습니다. |
| 401 | 키 유효성, 폐기 여부, 올바른 프로젝트 |
| 403 / 404 | Responses 권한과 해당 모델 접근 권한 |
| 429 | 크레딧 잔액, 프로젝트 한도, 요청 속도 |

주 1회, 한 번에 입력 12,000토큰과 출력 1,600토큰을 사용한다고 가정하면 4회 표준 텍스트 요금은 약 **US$0.008**입니다. 입력 100만 토큰당 US$0.10, 출력 US$0.50 기준이며 별도 검색 도구 비용과 재시도는 제외했습니다. [모델 사양](https://developers.openai.com/api/docs/models/gpt-6-luna) · [요금표](https://developers.openai.com/api/docs/pricing)

## 4. 매주 자동 요약하기

로컬 `.env`는 GitHub Actions에 전달되지 않습니다. GitHub에도 장기 API 키를 저장하지 않도록 **OIDC 기반 Workload Identity Federation**을 사용합니다. 신뢰한 작업이 실행되는 동안에만 임시 인증을 받습니다. 6단계 코드와 저장소 보호 설정이 준비된 후에 켭니다.

1. OpenAI 프로젝트에 뉴스 요약 전용 서비스 계정을 준비합니다. 불필요한 고정 키가 만들어졌다면 사용하지 않고 폐기합니다. 관리 권한이 필요합니다.
2. OpenAI Platform의 **Organization Settings → Security → Workload Identity Provider**에서 GitHub 공급자를 추가합니다. 발급자는 `https://token.actions.githubusercontent.com`, 대상은 `https://api.openai.com/v1`입니다. GitHub의 OIDC 자동 검색을 사용합니다.
3. 서비스 계정 매핑에 아래 조건을 **모두** 적용합니다. 대소문자와 실제 기본 브랜치를 확인합니다. GitHub 환경 `fx-brief`는 `main`에서만 사용할 수 있도록 제한합니다. 배포용 `github-pages`와 구분합니다.

| Claim | 정확히 일치할 값 |
| --- | --- |
| `iss` | `https://token.actions.githubusercontent.com` |
| `aud` | `https://api.openai.com/v1` |
| `repository` | `Dae-Y/fx-lens` |
| `ref` | `refs/heads/main` |
| `workflow_ref` | `Dae-Y/fx-lens/.github/workflows/refresh.yml@refs/heads/main` |
| `environment` | `fx-brief` |
| `event_name` | `schedule` |

4. GitHub **Settings → Secrets and variables → Actions → Variables**에 아래의 일반 설정값만 추가합니다. OpenAI 키를 Secrets나 Variables에 입력하지 않습니다.

| 변수 | 값 |
| --- | --- |
| `OPENAI_IDENTITY_PROVIDER_ID` | 생성한 공급자 ID |
| `OPENAI_SERVICE_ACCOUNT_ID` | 전용 서비스 계정 ID |
| `OPENAI_WIF_AUDIENCE` | `https://api.openai.com/v1` |
| `OPENAI_MODEL` | `gpt-6-luna` |
| `FX_WEEKLY_AI_ENABLED` | 처음에는 `false`. 검토 후 자동 요약을 켤 때만 `true` |

5. 워크플로의 요약 작업만 `contents: read`와 `id-token: write`로 위 매핑을 사용합니다. PR과 수동 테스트는 모의 응답으로 검증합니다. 실제 첫 월요일 실행 후 출처, 날짜, 비용을 확인합니다.

조직에 이 기능이나 관리 권한이 없다면 `FX_WEEKLY_AI_ENABLED`를 `false`로 유지합니다. 환율과 기사 링크는 자동 갱신하고, 필요할 때 로컬에서 요약한 공개용 JSON만 검토해 반영할 수 있습니다. [OpenAI의 GitHub Actions 인증 가이드](https://developers.openai.com/api/docs/guides/workload-identity-federation/github-actions)

## 5. 처음 커밋하기 전

아래 예시는 ZIP 구성 파일만 스테이징합니다. 이후에는 실제로 확인한 소스 경로만 추가하세요.

```bash
git add -- AGENTS.md FX-LENS-SETUP.ko.md .gitignore .env.example scripts/fx_local.py scripts/key_guard.py
git diff --cached --name-only
python3 scripts/key_guard.py check
python3 scripts/key_guard.py history
```

- 커밋 전에는 스테이징된 내용, 푸시 전에는 전송 대상에서 도달 가능한 이력을 검사합니다. 원문과 키 값은 출력하지 않습니다.
- 이 검사는 알려진 이름과 패턴에 한정됩니다. 변형된 값, 이미지, 압축 파일, 다른 PC에서의 업로드까지 완벽히 차단할 수 없습니다. 로컬 키 파일을 리포 밖에 유지하고 `git add .`, `git add -f` 및 훅 우회를 피하세요.
- 키 노출이 의심되면 즉시 OpenAI에서 해당 키를 폐기하고 사용량을 확인합니다. 새 키를 발급한 뒤 기존 로컬 파일은 본인만 볼 수 있는 편집기에서 교체합니다. 파일 삭제만으로 이전 커밋이나 로그에 남은 값이 무효화되지는 않습니다. [API 키 보안 안내](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety)
