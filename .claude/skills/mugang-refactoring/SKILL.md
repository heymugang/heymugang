---
name: mugang-refactoring
description: "기존(MVC) 기능 폴더를 헥사고날 + 클린 아키텍처 + DDD 로 리팩토링: 골격 생성·레거시 분석·계획 제안 → 사용자 승인 → 파일 이동·import 갱신·모듈 분할·단계별 검증"
argument-hint: "<기능 폴더 경로> (예: backend/spokes/abc)"
disable-model-invocation: true
---

# mugang-refactoring

`controller/ model/ service/ handler/ builder/ strategy/`처럼 MVC로 만든 **기존 기능 폴더**를
헥사고날(Ports & Adapters) + 클린 아키텍처 + DDD 구조로 옮깁니다. 새 기능 골격만 필요하면 `mugang-clean`을 씁니다.

두 단계로 진행하며, **2단계는 사용자가 계획을 명시적으로 승인한 뒤에만** 실행합니다.

| 단계 | 스크립트 | 하는 일 | 기존 파일 변경 |
| --- | --- | --- | --- |
| 1. 계획 | `refactor_scaffold.py` | 골격 생성, 레거시 분석, 이동 계획·영향 분석 제안 | 없음 (새 폴더·빈 파일만) |
| 2-a. 이동 | `apply_plan.py` | 승인된 JSON 대로 파일 이동 + import·Hub 경로 갱신 + 파일명을 딴 클래스명 변경 + 비게 된 옛 폴더 정리 | 이동·import 줄·클래스명만 |
| 2-b. 분할 | `split_module.py` | 한 파일에 섞인 정의를 새 파일로 분리 + import 갱신 (빈 골격 파일은 대체) | 정의 이동·import 줄만 |
| 검사 | `verify_structure.py` | 필수 폴더·파일·`__init__.py`, 옛 폴더·금지 폴더(`use_cases/services`) 잔존, 깨진 import, **의존 방향 위반** 검사 (위 세 스크립트가 끝날 때 자동 실행) | 없음 (읽기 전용) |

필수 골격(폴더·파일)과 템플릿은 `scripts/structure.py` 한 곳에만 정의되어 있고 모든 스크립트가 함께 씁니다. 기준은 `backend/spokes/workspace/titanic`입니다.

```
<기능>/                                   필수 골격 (모든 폴더에 빈 __init__.py)
├── adapter/inbound/api/v1/{router, schema, presenter, view_model}/
├── adapter/inbound/agent/                {n}_agent_controller.py · {n}_agent_presenter.py · {n}_intent_keywords.py
├── adapter/outbound/{repository, mapper, orm}/
├── use_cases/{dtos, interactors}/ · use_cases/ports/{input, output}/
└── domain/{entities, vos, constants, strategies}/
```

**`use_cases/services` 폴더는 두지 않습니다.** 클린 아키텍처에서 유스케이스(애플리케이션 규칙)는 Interactor 가 구현하며, "Service"라는 별도 계층은 없습니다.
- `*_service.py`(옛 `service/` 폴더, 루트, 이미 옮겨진 `use_cases/services/` 모두) → `use_cases/interactors/*_interactor.py`
- 클래스명도 파일명에 맞춰 `XxxService` → `XxxInteractor`로 바꿉니다(naming-convention 규칙: 클래스명 = 파일명 PascalCase). `apply_plan.py`가 파일명이 바뀐 모듈에서 옛 파일명과 같은 클래스(`ContactService`)를 찾아 그 정의와, 그 모듈을 import 하는 파일의 사용처를 새 이름으로 바꿉니다(`~ 클래스명 변경` 로그). 이것은 6장 "이름 변경 금지"의 승인된 예외이며, 메서드·로직은 바꾸지 않습니다.
- DB·Storage 를 부르는 `*_store_service.py`·`*_repository_service.py`·`*_storage_service.py`는 Interactor 가 아니라 `adapter/outbound/repository/`입니다(골격 이름 `supabase_{n}_repository.py`로 보정 권장).
- 외부 API 호출(메일 발송 SDK 등)이 Interactor 메서드 안에 섞여 있으면 `adapter/outbound/external/`의 어댑터 클래스로 옮기고, Interactor 는 `use_cases/ports/output/{n}_output_port.py`의 포트로 받습니다. 메서드 단위 이동은 `split_module.py`가 못 하므로 직접 옮기고, 본문은 한 글자도 바꾸지 않습니다.
- 바깥 어댑터가 필요한 Interactor 는 `use_cases/ports/output/`의 포트(Protocol)에만 의존하고, 구현체는 inbound 어댑터(라우터)가 만들어 넘깁니다(`use_cases → adapter` import 금지). 포트가 던지는 예외(예: `DuplicateContactError`)는 포트 파일에 둡니다. 테스트가 저장소를 가짜로 바꿀 때는 라우터 모듈의 구현체 이름을 바꿔 끼웁니다.
- `use_cases/services/`가 남아 있으면 구조 검사(final)가 `클린 아키텍처에 없는 폴더`로 실패합니다(`structure.py`의 `FORBIDDEN_DIRS`). `domain → use_cases/adapter`, `use_cases → adapter` import 는 `의존 방향 위반`으로 실패합니다.

스크립트 경로: `.claude/skills/mugang-refactoring/scripts/`, Python: `C:\Users\hi\anaconda3\envs\venv\python.exe` (아래 `PY`).
대상 폴더가 없거나 폴더 이름이 영문 snake_case가 아니거나 예약어이면 실패합니다. 폴더를 대신 만들거나 이름을 바꾸지 않고 사용자에게 묻습니다.

---

## 1단계. 계획 (승인 전)

```powershell
PY scripts/refactor_scaffold.py $ARGUMENTS --dry-run                       # 미리보기
PY scripts/refactor_scaffold.py $ARGUMENTS --plan-out <scratchpad>/plan.md --emit-plan-json <scratchpad>/plan.json
```

1. 레거시 분석(3장 규칙) → 2. 기본 골격 생성(mugang-clean과 같은 구조) → 3. 계획에 필요한 추가 폴더(`domain/policies`·`domain/builders`·`adapter/outbound/external`)만 생성 → 4. import 영향 분석(내부 참조 수, 기능 폴더 밖 참조 파일) → 5. 모든 폴더에 빈 `__init__.py` → 6. **골격 자동 검사**(`[구조 검사 통과] … (scaffold)`가 나와야 다음으로 진행)
- 옛 파일 이름이 골격 파일과 같아지는 경우(예: `abc_controller.py` → `abc_router.py`, `abc_service.py` → `abc_interactor.py`)는 `빈 골격 파일을 실제 코드로 대체`로 표시됩니다. 골격이 만든 그대로인(내용을 채우지 않은) 파일만 대체하며, 내용이 있으면 `충돌`입니다.
- `--emit-plan-json`은 `이동 제안` 항목만 `{"moves": {원본: 대상}}`으로 저장합니다. 계획 파일은 기능 폴더 밖(scratchpad)에 두고, 같은 파일이 있으면 덮어쓰지 않습니다.
- **이름 규칙은 제안일 뿐입니다.** 파일 내용을 읽고 계획을 보정합니다(4장 점검표). 보정 결과(이동 표, 분할 목록, 남는 위험)를 사용자에게 보여 주고 승인을 받습니다.

## 2단계. 적용 (승인 후)

### 2-0. 기준선 (적용 전에 반드시)
- 기능 폴더 테스트 실행 결과(예: `PY -m pytest <폴더> -q`)를 기록합니다. 이미 실패하면 멈추고 사용자에게 알립니다.
- 기능 폴더와 외부 참조 파일(예: `hub/spoke_registry.py`)을 scratchpad 에 백업합니다. Windows 의 `tar`는 `C:` 경로를 원격 호스트로 해석하므로 상대 경로로 실행하거나 `cp -r`을 씁니다.
- 가능하면 API 응답 기준선도 남깁니다(FastAPI `TestClient`로 라우터만 붙여 주요 요청의 상태 코드·본문 저장).
  테스트가 없는 기능(예: Supabase 를 부르는 관리자 기능)은 scratchpad 에 회귀 프로브를 만들어 outbound 호출(HTTP 요청 메서드)만 가짜 응답으로 바꾸고, 응답·검증 오류·오류 경로·바깥으로 나가는 호출 인자를 저장해 전후를 비교합니다. 프로젝트에 테스트 파일을 새로 만들지는 않습니다(요청 시 제외).
- **임시 복사본에서 2-a~2-c를 먼저 끝까지 실행해 테스트를 통과시킨 뒤** 실제 폴더에 같은 순서로 적용합니다.

### 2-a. 이동 + import 갱신
```powershell
PY scripts/apply_plan.py $ARGUMENTS <plan.json> --dry-run
PY scripts/apply_plan.py $ARGUMENTS <plan.json>
```
- 검증: 원본이 모두 있고, 대상 파일이 없으며(**덮어쓰기 금지** — 내용 없는 골격 파일만 대체), 대상끼리 겹치지 않아야 합니다. 하나라도 어긋나면 아무것도 바꾸지 않고 중단합니다.
- 기능 폴더 안의 상대·절대 import 와, `backend/` 안에서 이 기능을 절대 경로로 import 하는 파일(Hub 등록 포함)을 새 위치 기준으로 고칩니다. 함수 안 import 도 고칩니다.
- 줄바꿈(CRLF/LF)과 BOM 은 원본 그대로 유지합니다. 비었거나 빈 `__init__.py`·`__pycache__`만 남은 옛 폴더(옮길 파일이 없던 옛 MVC 폴더 포함)는 지우고, 다른 파일이 남은 폴더는 유지합니다.
- 끝나면 구조 검사(final)가 자동으로 돌고, 실패하면 종료 코드 1 입니다. 1단계를 건너뛰어 골격이 없으면 여기서 `필수 폴더 없음`으로 드러납니다.
- `[수동 확인 필요]`로 나온 `__file__` 기준 경로(데이터 폴더, `.env`)는 새 깊이에 맞게 직접 고칩니다. 배포 환경(Vercel 은 `backend/`가 루트)에서도 맞도록 폴더 이름 탐색 대신 `parents[N]`처럼 구조 기준으로 씁니다.
- 파일명이 바뀐 모듈의 클래스명(`AbcService` → `AbcInteractor`, `AbcModel` → `AbcDto`)을 정의와 사용처(같은 모듈을 import 하는 파일, 문자열 포함)에서 함께 바꿉니다. 그 밖의 이름은 바꾸지 않습니다.
- `from backend.abc.service import abc_service`처럼 **모듈을 이름으로 import** 하는 곳(주로 테스트)은 자동으로 고치지 못하고 `수동 수정 필요`로 알립니다. import 와 `abc_service.X` 사용처, `monkeypatch.setattr(모듈, "이름", …)` 대상을 직접 고칩니다.
- 직후 테스트를 실행합니다.

### 2-b. 모듈 분할 (승인된 항목만, 하나씩)
```powershell
PY scripts/split_module.py $ARGUMENTS <원본.py> <새파일.py> <이름1,이름2> [--dry-run]
```
- 지정한 최상위 정의를 바로 위 주석·데코레이터와 함께 옮깁니다. 코드는 바꾸지 않습니다.
- 새 파일에는 필요한 import 만 넣고(표준 라이브러리 / 외부 / 상대 순), 원본에서 쓰지 않게 된 import 는 지웁니다. 원본이 옮긴 이름을 쓰면 원본에 import 를 추가합니다. 순환 import 가 생기면 중단합니다.
- `from 원본 import A, B` 를 쓰는 모든 파일을 원본/새 파일 import 로 나눕니다. 새 파일이 이미 있으면 중단합니다(골격이 만든 그대로인 빈 파일 — 예: `domain/constants/{n}_constants.py`, `use_cases/ports/output/{n}_repository_port.py` — 은 대체).
- 같은 새 파일로 두 번 분할할 수 없으므로(두 번째는 이미 내용이 있어 중단), 다른 원본의 상수 하나를 이미 만든 파일에 더할 때는 직접 옮깁니다.
- 의존 순서대로 나눕니다(예: 상수 → 값 객체 → 나머지). **분할 하나마다 테스트를 실행합니다.**
- `! 확인 필요: 파일 머리 주석 …`이 나오면 옮겨진 주석을 읽고, 원본 파일 전체를 설명하는 줄(예: API 계약 설명)은 원본에 되돌려 둡니다.
- 끝나면 구조 검사(final)가 자동으로 돌아 분할로 깨진 import(없는 모듈·없는 이름)를 잡습니다.

### 2-c. 마무리 검증
1. 테스트 결과가 기준선과 같은지(개수·통과)
2. 옮긴 파일의 코드가 import 줄을 빼고 원본과 같은지(백업과 비교), 미사용 import 가 없는지
3. `PY scripts/verify_structure.py $ARGUMENTS` → `[구조 검사 통과] … (final)` (필수 폴더·파일·`adapter/inbound/agent`·`__init__.py`·옛 폴더·`use_cases/services` 없음·import 정상·의존 방향 정상)
4. API 응답이 기준선과 같은지
5. 기능 폴더의 README·주석에 남은 옛 경로 갱신(프론트엔드 화면 문구는 사용자 확인 후)
6. CLAUDE.md 4장 하네스(백엔드 Step 3, 프론트를 건드렸으면 Step 1·2·4·5)

**테스트가 실패하면 원인을 찾아 고치기 전까지 다음 단계로 넘어가지 않습니다.** 고칠 수 없으면 백업으로 되돌리고 사용자에게 알립니다.

---

## 3. 레거시 분류 규칙 (이름 기반, 위에서부터 처음 맞는 규칙)

| 현재 위치 | 제안 위치 | 비고 |
| --- | --- | --- |
| `controller/*_agent_controller.py`, `agent/*.py` | `adapter/inbound/agent/` | AI 에이전트 진입점 |
| `controller/*_controller.py` | `adapter/inbound/api/v1/router/*_router.py` | 파일명 `_controller` → `_router` |
| `model/*_request.py` | `adapter/inbound/api/v1/schema/` | Interactor 가 쓰면 `use_cases/dtos` (4장) |
| `model/*_result.py` | `use_cases/dtos/` | 응답 DTO |
| `model/*_model.py` | `use_cases/dtos/*_dto.py` | 파일명 `_model` → `_dto`. 상수·`Literal` 값 목록은 `domain/constants`로 분할(2-b) |
| `model/*.py` (그 밖) | `domain/entities/` | **검토 필요** |
| `service/*_singleton·_client·_gateway.py` | `adapter/outbound/external/` | 외부 API 연동 |
| `service/*_store·_repository·_storage_service.py` | `adapter/outbound/repository/` | DB·Storage 접근 + 출력 포트. 클래스명 `*Service` → `*Repository` |
| `service/*_service.py`, `use_cases/services/*_service.py` | `use_cases/interactors/*_interactor.py` | 파일명 `_service` → `_interactor`, 클래스명 `*Service` → `*Interactor` |
| `handler/*_data_handler.py` | `adapter/outbound/repository/` | 파일·데이터 로딩 |
| `handler/*_handler.py` | `domain/policies/` | 검증·규칙 체인 |
| `builder/*_builder.py` | `domain/builders/` | 도메인 객체 조립 |
| `strategy(ies)/*_strategy.py` | `domain/strategies/` | 전략 패턴 |
| `repository/*_repository.py` | `adapter/outbound/repository/` | + 출력 포트 |
| 루트 `test_*.py` | 유지 | import 경로만 갱신 |
| 루트 `*_service.py` | `use_cases/interactors/*_interactor.py` | 위와 같음 |
| 그 밖 | 수동 분류 | 사용자와 상의 |

상태 값: `이동 제안` / `유지` / `수동 분류` / `충돌`(대상에 같은 이름 파일 존재 → 병합 검토).

## 4. 계획 보정 점검표 (파일 내용 확인)

- **의존 방향**: `adapter → use_cases → domain`. 안쪽 계층이 바깥을 import 하게 되는 위치는 피합니다.
  - Interactor 가 import 하는 요청 모델은 `schema`가 아니라 `use_cases/dtos`에 둡니다.
  - Interactor 가 호출하는 화면 생성 코드(예: 지도 HTML)를 presenter 로 옮기려면 흐름 변경(출력 포트)이 필요하므로, 단순 이동 단계에서는 `use_cases/interactors`에 둡니다.
  - Interactor 가 Repository 등 outbound 어댑터를 직접 import 하면 `use_cases/ports/output`에 포트를 만들고, 구현체 생성은 라우터로 옮깁니다.
- **상수만 있는 파일** → `domain/constants/*_constants.py`
- **값 목록 타입(`Literal`, DB check 제약과 같은 값)과 응답 모델이 섞인 `*_model.py`** → 파일은 `use_cases/dtos`, 값 목록은 `domain/constants`로 분할
- **응답용 Pydantic 모델** → `use_cases/dtos`, **불변 dataclass·검증 있는 값** → `domain/vos`
- **한 파일에 역할이 섞임**(요청 스키마 + 값 객체 + 상수) → 2-b 분할 대상
- **`__file__` 기준 경로**, `HTTPException` 등 프레임워크 의존, 라우터가 외부 어댑터를 직접 쓰는 곳 → 위험·후속 과제로 보고

## 5. 생성 규칙 (mugang-clean과 동일)

- 파일명은 snake_case, 클래스명은 파일명을 PascalCase로: `abc_dto.py` → `class AbcDto:` + `def __init__(self): pass`
- `*_router.py`·`*_controller.py`는 `from fastapi import APIRouter` + `router = APIRouter()`만, `__init__.py`는 빈 파일
- 이미 있는 파일은 덮어쓰지 않습니다. 반복 실행해도 결과가 같습니다.

## 6. 하지 않는 일

- 비즈니스 로직·클래스·함수 이름 변경, API 경로·응답 변경
- 승인되지 않은 이동·분할, 다른 기능(titanic 등) 수정이나 로직 복제
- `main.py`·Facade 수정. Hub(`spoke_registry.py`)는 import 경로만 갱신하며 등록 내용(이름·접근 등급)은 바꾸지 않습니다.
- 커밋·푸시

## 7. 보고

- 1단계: `생성 N개 / 기존 보존 M개 / 레거시 분석 K개`, 보정한 계획 표(외부 참조·충돌·수동 분류 강조), 남는 위험
- 2단계: 변경된 구조(이동·분할 목록), 단계별 테스트 결과, 코드 보존·API 회귀·하네스 결과, 계획과 달라진 점과 이유, 후속 과제
