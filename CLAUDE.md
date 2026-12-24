# AGENTS.md — 헤이무강(naebiseo) 에이전트 하네스

이 문서는 Andrej Karpathy의 코딩 에이전트 원칙을 기반으로, 본 프로젝트의 핵심 아키텍처 불변 조건(**Frontend ↔ Backend ↔ Supabase 단방향 경계**)을 강제하기 위한 작업 규범과 검증 하네스입니다.

---

## 1. 아키텍처 불변 규칙 (Data Flow Contract)

**모든 입력과 출력은 반드시 백엔드(`backend/`)를 통과해야 합니다.**

```text
[Frontend (Next.js/React)] ──(JSON + HttpOnly Cookie)──▶ [Backend (FastAPI)] ──(API Key + Token)──▶ [Supabase]
[Frontend (Next.js/React)] ◀──(가공된 JSON 응답)───────── [Backend (FastAPI)] ◀──(원시 응답/세션)───── [Supabase]
```

### 1.1 백엔드 계층 구조 (Main → Facade → Hub → Spoke)
백엔드 내부는 아래 한 방향으로만 연결합니다. 아래 계층이 위 계층을 import 하지 않습니다.

```text
[main.py] ──▶ [Facade: backend/facade] ──▶ [Hub: backend/hub] ──▶ [Spoke: backend/spokes/*, contact, persona]
```

| 계층 | 위치 | 역할 |
| --- | --- | --- |
| Main | [backend/main.py](backend/main.py) | 앱 생성, CORS, `FacadeGateway().mount(app)` 호출만. API·인증·업무 로직을 두지 않습니다. |
| Facade | `backend/facade/` | 모든 요청의 입구. `config`(환경 변수·허용 Origin·쿠키 이름), `security`(`require_frontend`·`current_user`·`require_admin`·`current_member_or_guest`), `auth`(로그인·회원가입·로그아웃·`/me`·게스트, Supabase Auth 호출), `activity`(`/visit`, 접속·활동 기록 미들웨어), `gateway`(전체 연결) |
| Hub | `backend/hub/` | `spoke_registry.py`에 Spoke 목록과 접근 등급(`public`·`member`·`member_or_guest`·`admin`)을 등록하고, `hub_router.py`가 Facade 에게 받은 보안 의존성을 붙여 하나의 라우터로 묶습니다. 업무 로직·DB 접근 없음(단, 아래 `hub/orchestrator` 예외). |
| Spoke | `backend/spokes/*`(titanic, seoul, launcher/feature, admin, chat), `backend/contact`, `backend/persona` | 기능별 Controller → Service → Repository. Facade·Hub·다른 Spoke 를 import 하지 않습니다. |

- 새 기능(Spoke)은 `hub/spoke_registry.py`에만 등록합니다(mugang-mvc 스킬). `main.py`와 Facade 는 수정하지 않습니다.
- **Hub 오케스트레이터 예외**: `backend/hub/orchestrator/`(Manager 에이전트)는 Hub 안에서 유일하게 업무 흐름(유스케이스)을 둘 수 있습니다. 구조는 `adapter/inbound`(라우터·스키마) → `app/ports/input`(유스케이스 계약) → `app/use_cases`(interactor)입니다. Spoke 를 호출할 수는 있지만(Hub → Spoke), Spoke·Facade 가 오케스트레이터를 import 하지 않습니다. DB 접근은 직접 하지 않고 Spoke 를 통합니다. 라우터는 다른 Spoke 와 같이 `spoke_registry.py`에 접근 등급과 함께 등록해야 열립니다.
- 서버는 `backend/` 안에서 `uvicorn main:app`으로 실행하고 Vercel 도 `backend/`를 루트로 배포하므로, 운영 코드의 import 는 `facade.`·`hub.`·`spokes.`처럼 시작하고 `backend.` 접두어를 쓰지 않습니다(저장소 루트에서 실행하는 pytest 테스트 파일만 예외).

### 필수 준수 사항
1. **입력 경로 (`Frontend → Backend → Supabase`)**
   - 프론트엔드(`frontend/`)에서 입력된 모든 데이터(이메일/비밀번호, 질문, 향후 추가되는 사용자 데이터)는 [frontend/lib/api.ts](frontend/lib/api.ts)의 `api()`를 통해 `backend/` 엔드포인트(`/login`, `/signup`, `/logout`, `/chat` 등)로만 전송합니다.
   - 백엔드는 Pydantic 모델로 입력을 검증하고 Facade 의 `require_frontend` / `current_user` 등 의존성([backend/facade/security/security_guard.py](backend/facade/security/security_guard.py))을 통과한 요청만 Repository 의 서버 측 `httpx` 호출(예: Facade `AuthRepository.auth_api()`)로 Supabase에 전달합니다.
2. **출력 경로 (`Supabase → Backend → Frontend`)**
   - Supabase의 응답(세션 토큰, 사용자 정보, DB 조회 결과 등)은 반드시 백엔드에서 수신·검증·가공한 뒤 프론트엔드에 필요한 최소 필드(예: `{"email": ...}`)만 JSON으로 반환합니다.
   - 액세스 토큰 등 인증 상태는 백엔드가 발급하는 `HttpOnly`, `SameSite=Lax` 쿠키(`naebiseo_access`)로만 관리하며, 프론트엔드 요청은 `credentials: "include"`를 사용합니다.
3. **절대 금지 사항 (Hard Guardrails)**
   - `frontend/`에 `@supabase/supabase-js` 등 Supabase 클라이언트 패키지를 설치하거나 직접 import하지 않습니다.
   - `frontend/` 코드에서 `*.supabase.co` 또는 Supabase Auth/REST/Storage URL로 직접 `fetch`하지 않습니다.
   - `frontend/` 소스나 `NEXT_PUBLIC_*` 환경 변수에 `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` 등 Supabase 키/접속 정보를 두지 않습니다.
   - Supabase `access_token`이나 민감한 원시 에러 응답을 프론트엔드 JS(메모리, `localStorage`, `sessionStorage`, 일반 쿠키)로 내려주지 않습니다.

---

## 2. 표준 기술 스택 및 개발 규칙 (Standard Stack)

### 2.1 표준 기술 스택
| 영역 | 표준 |
| --- | --- |
| Framework | Next.js App Router |
| Language | TypeScript |
| UI | shadcn/ui |
| CSS | Tailwind CSS |
| Global State | Zustand |
| Icon | Lucide React |
| Backend | FastAPI |
| Database / Auth | Supabase |
| Package Manager | npm |
| Linter | ESLint |

### 2.2 기존 코드 리팩터링
- 기존 React/Vite 기반 프론트엔드를 Next.js App Router 기반으로 전환합니다.
- 표준 기술 스택과 일치하지 않는 기존 코드는 리팩터링합니다.
- 기존 UI 컴포넌트는 shadcn/ui와 Tailwind CSS 기반으로 전환합니다.
- 클라이언트 전역 상태는 Zustand로 통합합니다.
- 역할이 중복되는 기존 라이브러리는 대체 후 제거합니다.
- 기존 서비스의 기능과 비즈니스 로직은 유지합니다.
- FastAPI를 통한 Supabase 단일 게이트웨이 구조(1장)는 반드시 유지합니다.
- 본 리팩터링은 외과적 수정 원칙(3.3)의 승인된 예외로 적용하되, 전환에 필요한 범위만 변경합니다.

### 2.3 의존성 통제
- 표준 기술 스택을 임의로 변경하지 않습니다.
- 기존 표준 라이브러리와 컴포넌트를 우선 재사용합니다.
- 표준 기술 스택으로 전환하는 데 필요한 의존성 설치 및 제거는 허용합니다.
- 그 외 신규 라이브러리 설치 및 버전 변경은 사용자 승인을 받습니다.
- shadcn/ui 공식 필수 의존성은 허용합니다.
- MUI, Ant Design, Chakra UI, Bootstrap, Redux, Jotai, Recoil, MobX, styled-components 등 표준 기술과 역할이 중복되는 라이브러리의 설치 및 사용을 금지합니다.

### 2.4 코드 품질 통제
- TypeScript strict 모드를 강제합니다.
- 명시적 `any` 및 타입 검사 우회를 금지합니다.
- ESLint Error 0, Warning 0을 강제합니다.
- `eslint-disable`, `@ts-ignore`, `@ts-nocheck` 사용을 금지합니다.
- 미사용 변수 및 import를 제거합니다.
- React Hooks 규칙을 엄격하게 준수합니다.
- ESLint 검사 대상에서 소스 파일을 임의로 제외하지 않습니다.
- 오류 해결을 목적으로 검사 규칙을 완화하거나 비활성화하지 않습니다.
- 하네스 및 품질 검증 설정을 사용자 승인 없이 변경하지 않습니다.

### 2.5 Next.js 개발 규칙
- Server Component를 우선 사용하고, 필요한 경우에만 Client Component를 사용합니다.
- 지역 상태는 React 기본 기능으로 관리합니다.
- 클라이언트 전역 상태는 Zustand로 관리합니다.
- 모든 업무 데이터 및 인증 요청은 FastAPI를 경유합니다.
- Next.js 내부에 FastAPI의 비즈니스 로직을 중복 구현하지 않습니다.

데이터 매핑 및 네이밍 규칙

영문 키 사용 강제: 프론트엔드, 백엔드, 데이터베이스 간에 전달되는 모든 API 요청 및 응답 데이터의 키는 반드시 의미가 명확한 영어로 작성한다. 한글 키를 사용하지 않는다.

네이밍 컨벤션 통일: API 요청·응답 필드와 데이터베이스 컬럼은 snake_case를 사용한다. 동일한 의미의 데이터는 모든 계층에서 동일한 필드명을 사용하는 것을 원칙으로 한다.

Service 계층 매핑 원칙: 데이터의 필드명 변환, 필드 선별, 자료형 변환, 데이터 조합 및 비즈니스 목적의 가공은 반드시 백엔드 Service 계층에서 수행한다.

Router 역할 제한: Router는 요청 수신, Pydantic을 통한 입력 검증, Service 호출 및 HTTP 응답 반환만 담당한다. 비즈니스 로직과 데이터 매핑 로직을 직접 구현하지 않는다.

Frontend 역할 제한: 프론트엔드는 백엔드가 정의한 API 응답 구조를 그대로 사용한다. 백엔드 데이터 구조의 불일치를 해결하기 위한 임의의 필드명 변경이나 비즈니스 데이터 가공을 금지한다. 단, 화면 표시를 위한 포맷팅은 허용한다.

API 계약 명시: API의 요청 및 응답 구조는 Pydantic 모델과 TypeScript 타입 또는 인터페이스를 통해 명시적으로 정의한다.

한글 사용 범위: 한글은 화면의 레이블, 안내 문구, 사용자 입력값 등 표현 영역에서 사용하며, API 키와 데이터베이스 컬럼명으로 사용하지 않는다.

임의 매핑 금지: 기존 API 필드명을 임의로 변경하거나 중복 필드를 생성하지 않는다. 매핑 구조 변경이 필요한 경우 관련 Service, Pydantic 모델, TypeScript 타입을 일관되게 수정한다.

---

## 3. 카파시 코딩 원칙 (Karpathy Guidelines)

### 3.1 코딩 전 사고하기 (Think Before Coding)
- 가정을 몰래 깔지 않습니다. 백엔드 스키마, Supabase 설정(예: 이메일 인증 여부), UI 동작이 모호하면 구현 전에 질문하거나 해석 후보를 먼저 제시합니다.
- 요청된 기능에 대해 더 단순한 구조(예: 기존 `AuthRepository.auth_api()` / `api()` 재사용)가 있으면 먼저 제안하고, 불일치나 모순을 발견하면 멈춰서 확인합니다.

### 3.2 단순성 우선 (Simplicity First)
- 문제를 해결하는 최소한의 코드만 작성합니다. 요청하지 않은 추상화, 범용 래퍼, 불필요한 상태 관리/라우터/디자인 패턴을 미리 도입하지 않습니다.
- 동일한 흐름이 반복될 때만 작은 헬퍼(예: `set_session_cookie`)로 정리하고, 단일 용도 코드에 과도한 설정 옵션이나 폴백을 붙이지 않습니다.

### 3.3 외과적 변경 (Surgical Changes)
- 요청과 직접 관련된 파일과 영역만 수정합니다. 무관한 기존 코드, 주석, 스타일, 동작은 건드리지 않습니다.
- 기존 프로젝트 패턴을 따릅니다:
  - 프론트엔드 API 호출은 [frontend/lib/api.ts](frontend/lib/api.ts)의 `api()` / `ApiError` 사용
  - UI 컴포넌트는 `frontend/components/ui/`의 shadcn/ui 컴포넌트 활용
  - 백엔드 환경 변수는 [backend/.env](backend/.env)에서 `load_dotenv`로 로드([backend/facade/config/facade_config.py](backend/facade/config/facade_config.py)의 `refresh_env`)
  - 새 백엔드 기능은 Spoke 로 만들고 Hub 에 등록(1.1, mugang-mvc 스킬)
- 내 변경으로 인해 직접 사용되지 않게 된 import/파일/변수만 정리합니다. 기존에 있던 미사용 코드는 요청받지 않는 한 건드리지 않습니다.

### 3.4 목표 주도 실행 (Goal-Driven Execution)
- 작업을 시작할 때 검증 가능한 완료 기준을 먼저 세우고, 구현 후 반드시 아래 하네스 체크를 직접 실행해 통과를 확인한 뒤 보고합니다.
- 추측으로 "동작할 것"이라 보고하지 않고, 실제 실행한 명령의 결과와 한계(예: Supabase 실서버 연결 여부)를 정확히 구분해 전달합니다.

### 3.5 승인 경계 (Approval Gates)
- 사용자 승인 없이 commit, push, merge, 배포, 파일 삭제를 하지 않습니다. 승인은 그 요청 한 번에만 적용됩니다.
- 운영 DB(Supabase 운영 프로젝트)와 운영 환경 변수(`backend/.env`, Vercel 환경 변수)는 읽기 외에 변경하지 않습니다. 테스트는 가짜 Supabase fixture 로 실행합니다.
- 작업과 무관한 변경(예: contact, infra)을 발견하면 수정하지 않고 보고만 합니다.
- 작업 시작 전 `git ls-files --deleted`로 추적 중인 파일이 사라졌는지 확인하고, 사라졌으면 작업을 시작하지 않고 먼저 알립니다.

---

## 4. 자동 검증 하네스 (Verification Harness)

코드 수정 후 작업을 완료로 보고하기 전에 아래 검증을 순서대로 실행합니다.
모든 검증을 통과해야 작업 완료로 판단하며, 검증하지 못한 항목은 사유와 함께 보고합니다.
설정을 수정하여 코드를 통과시키지 않고, 코드를 수정하여 설정을 통과시킵니다.

### Step 1. 경계 위반 정적 검사 (프론트엔드 내 Supabase 직접 접근 차단)
프론트엔드에 Supabase URL, 키, SDK 참조가 유입되지 않았는지 확인합니다. (일치하는 줄이 없어야 통과)

```powershell
Get-ChildItem -Path C:\Users\hi\Documents\heymugang\frontend -Include *.ts,*.tsx -Recurse |
  Where-Object { $_.FullName -notmatch '\\node_modules\\' -and $_.FullName -notmatch '\\dist\\' } |
  Select-String -Pattern "supabase|SUPABASE_|localStorage"
Get-Content C:\Users\hi\Documents\heymugang\frontend\package.json | Select-String "supabase"
```

### Step 2. 프론트엔드 타입 및 빌드 검증
```powershell
cd C:\Users\hi\Documents\heymugang\frontend
npx tsc --noEmit --noUncheckedSideEffectImports
npm run build
```

### Step 3. 백엔드 구문 및 기동 검증
```powershell
C:\Users\hi\anaconda3\envs\venv\python.exe -m py_compile C:\Users\hi\Documents\heymugang\backend\main.py
C:\Users\hi\anaconda3\envs\venv\python.exe -m compileall -q C:\Users\hi\Documents\heymugang\backend\facade C:\Users\hi\Documents\heymugang\backend\hub C:\Users\hi\Documents\heymugang\backend\spokes
```
- 새 엔드포인트나 입력 스키마를 수정한 경우 `uvicorn main:app --host 127.0.0.1 --port 8080` 기동 후 요청/응답(Origin 검사, 쿠키 설정, Supabase 전달 여부)까지 확인합니다.

### Step 4. 미승인 의존성 및 금지 라이브러리 검사
`package.json`에 2.3의 금지 라이브러리가 없고, 표준 스택·shadcn/ui 필수 의존성 외 신규 의존성은 사용자 승인을 받은 것인지 확인합니다. (일치하는 줄이 없어야 통과)
```powershell
Get-Content C:\Users\hi\Documents\heymugang\frontend\package.json |
  Select-String -Pattern "@mui/|antd|@chakra-ui/|bootstrap|redux|jotai|recoil|mobx|styled-components"
```

### Step 5. ESLint 검사 (Error 0, Warning 0)
```powershell
cd C:\Users\hi\Documents\heymugang\frontend
npx eslint . --max-warnings 0
```
- 소스 파일에 `eslint-disable`, `@ts-ignore`, `@ts-nocheck`, 명시적 `any`가 없는지도 함께 확인합니다.

### Step 6. 기존 기능 및 API 연동 회귀 검사
- 프론트엔드(`npm run dev`)와 백엔드를 기동한 뒤 주요 페이지(`/`, `/login`, `/chat`, `/admin`, `/titanic`, `/saju`)가 정상 렌더링되고, FastAPI 연동(`/me`, `/visit`, `/titanic` 등)이 기존과 동일하게 동작하는지 확인합니다.

---

## 5. 완료 조건 (Definition of Done)
- [ ] 프론트엔드의 모든 입력/조회가 [frontend/lib/api.ts](frontend/lib/api.ts) → 백엔드(Main → Facade → Hub → Spoke) 경유로만 처리됨
- [ ] Supabase 응답의 토큰·비밀 정보가 프론트엔드로 노출되지 않고 백엔드 가공 결과 및 `HttpOnly` 쿠키만 전달됨
- [ ] 요청 범위를 벗어난 불필요한 리팩터링/추상화가 없음
- [ ] 2장 표준 기술 스택·의존성 통제·코드 품질 통제·Next.js 개발 규칙을 준수함
- [ ] Step 1~6 검증 하네스 실행 결과가 모두 정상 통과함 (검증하지 못한 항목은 사유와 함께 보고)

---

## 6. 데이터 매핑 및 네이밍 규칙

- **영문 키 사용 강제**: 프론트엔드, 백엔드, 데이터베이스 간에 전달되는 모든 API 요청 및 응답 데이터의 키는 반드시 의미가 명확한 영어로 작성한다. 한글 키를 사용하지 않는다.
- **네이밍 컨벤션 통일**: API 요청·응답 필드와 데이터베이스 컬럼은 snake_case를 사용한다. 동일한 의미의 데이터는 모든 계층에서 동일한 필드명을 사용하는 것을 원칙으로 한다.
- **Service 계층 매핑 원칙**: 데이터의 필드명 변환, 필드 선별, 자료형 변환, 데이터 조합 및 비즈니스 목적의 가공은 반드시 백엔드 Service 계층에서 수행한다.
- **Router 역할 제한**: Router는 요청 수신, Pydantic을 통한 입력 검증, Service 호출 및 HTTP 응답 반환만 담당한다. 비즈니스 로직과 데이터 매핑 로직을 직접 구현하지 않는다.
- **Frontend 역할 제한**: 프론트엔드는 백엔드가 정의한 API 응답 구조를 그대로 사용한다. 백엔드 데이터 구조의 불일치를 해결하기 위한 임의의 필드명 변경이나 비즈니스 데이터 가공을 금지한다. 단, 화면 표시를 위한 포맷팅은 허용한다.
- **API 계약 명시**: API의 요청 및 응답 구조는 Pydantic 모델과 TypeScript 타입 또는 인터페이스를 통해 명시적으로 정의한다.
- **한글 사용 범위**: 한글은 화면의 레이블, 안내 문구, 사용자 입력값 등 표현 영역에서 사용하며, API 키와 데이터베이스 컬럼명으로 사용하지 않는다.
- **임의 매핑 금지**: 기존 API 필드명을 임의로 변경하거나 중복 필드를 생성하지 않는다. 매핑 구조 변경이 필요한 경우 관련 Service, Pydantic 모델, TypeScript 타입을 일관되게 수정한다.
