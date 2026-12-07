# AGENTS.md — 헤이무강(naebiseo) 에이전트 하네스

이 문서는 Andrej Karpathy의 코딩 에이전트 원칙을 기반으로, 본 프로젝트의 핵심 아키텍처 불변 조건(**Frontend ↔ Backend ↔ Supabase 단방향 경계**)을 강제하기 위한 작업 규범과 검증 하네스입니다.

---

## 1. 아키텍처 불변 규칙 (Data Flow Contract)

**모든 입력과 출력은 반드시 백엔드(`backend/`)를 통과해야 합니다.**

```text
[Frontend (Vite/React)] ──(JSON + HttpOnly Cookie)──▶ [Backend (FastAPI)] ──(API Key + Token)──▶ [Supabase]
[Frontend (Vite/React)] ◀──(가공된 JSON 응답)───────── [Backend (FastAPI)] ◀──(원시 응답/세션)───── [Supabase]
```

### 필수 준수 사항
1. **입력 경로 (`Frontend → Backend → Supabase`)**
   - 프론트엔드(`frontend/`)에서 입력된 모든 데이터(이메일/비밀번호, 질문, 향후 추가되는 사용자 데이터)는 [frontend/api.ts](frontend/api.ts)의 `api()`를 통해 `backend/` 엔드포인트(`/login`, `/signup`, `/logout`, `/chat` 등)로만 전송합니다.
   - 백엔드([backend/main.py](backend/main.py))는 Pydantic 모델로 입력을 검증하고 `require_frontend` / `current_user` 의존성을 통과한 요청만 `auth_request()` 등 서버 측 `httpx` 호출로 Supabase에 전달합니다.
2. **출력 경로 (`Supabase → Backend → Frontend`)**
   - Supabase의 응답(세션 토큰, 사용자 정보, DB 조회 결과 등)은 반드시 백엔드에서 수신·검증·가공한 뒤 프론트엔드에 필요한 최소 필드(예: `{"email": ...}`)만 JSON으로 반환합니다.
   - 액세스 토큰 등 인증 상태는 백엔드가 발급하는 `HttpOnly`, `SameSite=Lax` 쿠키(`naebiseo_access`)로만 관리하며, 프론트엔드 요청은 `credentials: "include"`를 사용합니다.
3. **절대 금지 사항 (Hard Guardrails)**
   - `frontend/`에 `@supabase/supabase-js` 등 Supabase 클라이언트 패키지를 설치하거나 직접 import하지 않습니다.
   - `frontend/` 코드에서 `*.supabase.co` 또는 Supabase Auth/REST/Storage URL로 직접 `fetch`하지 않습니다.
   - `frontend/` 소스나 `VITE_*` 환경 변수에 `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` 등 Supabase 키/접속 정보를 두지 않습니다.
   - Supabase `access_token`이나 민감한 원시 에러 응답을 프론트엔드 JS(메모리, `localStorage`, `sessionStorage`, 일반 쿠키)로 내려주지 않습니다.

---

## 2. 카파시 코딩 원칙 (Karpathy Guidelines)

### 2.1 코딩 전 사고하기 (Think Before Coding)
- 가정을 몰래 깔지 않습니다. 백엔드 스키마, Supabase 설정(예: 이메일 인증 여부), UI 동작이 모호하면 구현 전에 질문하거나 해석 후보를 먼저 제시합니다.
- 요청된 기능에 대해 더 단순한 구조(예: 기존 `auth_request` / `api()` 재사용)가 있으면 먼저 제안하고, 불일치나 모순을 발견하면 멈춰서 확인합니다.

### 2.2 단순성 우선 (Simplicity First)
- 문제를 해결하는 최소한의 코드만 작성합니다. 요청하지 않은 추상화, 범용 래퍼, 불필요한 상태 관리/라우터/디자인 패턴을 미리 도입하지 않습니다.
- 동일한 흐름이 반복될 때만 작은 헬퍼(예: `set_session_cookie`)로 정리하고, 단일 용도 코드에 과도한 설정 옵션이나 폴백을 붙이지 않습니다.

### 2.3 외과적 변경 (Surgical Changes)
- 요청과 직접 관련된 파일과 영역만 수정합니다. 무관한 기존 코드, 주석, 스타일, 동작은 건드리지 않습니다.
- 기존 프로젝트 패턴을 따릅니다:
  - 프론트엔드 API 호출은 [frontend/api.ts](frontend/api.ts)의 `api()` / `ApiError` 사용
  - UI 컴포넌트는 `frontend/components/ui/`의 shadcn/ui 컴포넌트 활용
  - 백엔드 환경 변수는 [backend/.env](backend/.env)에서 `load_dotenv`로 로드
- 내 변경으로 인해 직접 사용되지 않게 된 import/파일/변수만 정리합니다. 기존에 있던 미사용 코드는 요청받지 않는 한 건드리지 않습니다.

### 2.4 목표 주도 실행 (Goal-Driven Execution)
- 작업을 시작할 때 검증 가능한 완료 기준을 먼저 세우고, 구현 후 반드시 아래 하네스 체크를 직접 실행해 통과를 확인한 뒤 보고합니다.
- 추측으로 "동작할 것"이라 보고하지 않고, 실제 실행한 명령의 결과와 한계(예: Supabase 실서버 연결 여부)를 정확히 구분해 전달합니다.

---

## 3. 자동 검증 하네스 (Verification Harness)

코드 수정 후 작업을 완료로 보고하기 전에 아래 3단계 검증을 순서대로 실행합니다.

### Step 1. 경계 위반 정적 검사 (프론트엔드 내 Supabase 직접 접근 차단)
프론트엔드에 Supabase URL, 키, SDK 참조가 유입되지 않았는지 확인합니다. (일치하는 줄이 없어야 통과)

```powershell
Get-ChildItem -Path C:\Users\hi\Documents\naebiseo\frontend -Include *.ts,*.tsx -Recurse |
  Where-Object { $_.FullName -notmatch '\\node_modules\\' -and $_.FullName -notmatch '\\dist\\' } |
  Select-String -Pattern "supabase|SUPABASE_|localStorage"
Get-Content C:\Users\hi\Documents\naebiseo\frontend\package.json | Select-String "supabase"
```

### Step 2. 프론트엔드 타입 및 빌드 검증
```powershell
cd C:\Users\hi\Documents\naebiseo\frontend
npx tsc --noEmit --noUncheckedSideEffectImports
npm run build
```

### Step 3. 백엔드 구문 및 기동 검증
```powershell
C:\Users\hi\anaconda3\envs\venv\python.exe -m py_compile C:\Users\hi\Documents\naebiseo\backend\main.py
```
- 새 엔드포인트나 입력 스키마를 수정한 경우 `uvicorn main:app --host 127.0.0.1 --port 8080` 기동 후 요청/응답(Origin 검사, 쿠키 설정, Supabase 전달 여부)까지 확인합니다.

---

## 4. 완료 조건 (Definition of Done)
- [ ] 프론트엔드의 모든 입력/조회가 [frontend/api.ts](frontend/api.ts) → [backend/main.py](backend/main.py) 경유로만 처리됨
- [ ] Supabase 응답의 토큰·비밀 정보가 프론트엔드로 노출되지 않고 백엔드 가공 결과 및 `HttpOnly` 쿠키만 전달됨
- [ ] 요청 범위를 벗어난 불필요한 리팩터링/추상화가 없음
- [ ] Step 1~3 검증 하네스 실행 결과가 모두 정상 통과함
