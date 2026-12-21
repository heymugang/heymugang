---
name: mugang-mvc
description: "새 백엔드 기능 이름을 받아 FastAPI MVC(controller·model·service·repository) 기본 코드를 생성"
argument-hint: "<기능 이름(영문)> [위치: backend | backend/launcher]"
disable-model-invocation: true
---

# mugang-mvc

입력한 기능 이름으로 `backend/` 아래에 헤이무강 표준 MVC 기본 코드를 만듭니다.
템플릿은 `backend/titanic`, `backend/saju`, `backend/launcher/feature`의 공통 구조만 뽑은 것입니다. 특정 도메인의 데이터와 비즈니스 로직은 들어 있지 않습니다.

## 1. 이름 정하기

입력(`$ARGUMENTS`)에서 아래 세 값을 만듭니다.

| 자리표시자 | 규칙 | 예: `weather report` |
| --- | --- | --- |
| `{{name}}` | 영문 소문자 snake_case. 폴더·파일·모듈·Swagger 태그에 씁니다 | `weather_report` |
| `{{Name}}` | PascalCase. 클래스 이름 접두어 | `WeatherReport` |
| `{{path}}` | 영문 소문자 kebab-case. URL 경로와 프론트 컴포넌트 파일 이름 | `weather-report` |

- 한글 이름만 받았으면 영문 이름을 사용자에게 묻습니다. 임의로 번역하지 않습니다.
- `{{name}}`은 `^[a-z][a-z0-9_]*$`를 만족해야 하고 Python 예약어가 아니어야 합니다.
- 위치 인자가 없으면 `backend/`에 만듭니다. 로그인 런처 기능이면 `backend/launcher/`에 만듭니다.

## 2. 생성할 파일

`<위치>/{{name}}/` 아래에 기존 도메인과 같은 구조로 만듭니다.

```
{{name}}/
├── controller/{{name}}_controller.py   ← templates/controller.py.tmpl
├── model/__init__.py                   ← 빈 파일
├── model/{{name}}_model.py             ← templates/model.py.tmpl
├── service/__init__.py                 ← 빈 파일
├── service/{{name}}_service.py         ← templates/service.py.tmpl
├── repository/__init__.py              ← 빈 파일
└── repository/{{name}}_repository.py   ← templates/repository.py.tmpl
```

- 템플릿은 이 스킬 폴더의 `templates/`에서 읽고, 자리표시자 세 개만 바꿉니다. 그 밖의 내용은 바꾸지 않습니다.
- 바꾼 뒤 파일에 `{{`가 남아 있지 않은지 확인합니다.

### 2.1 Repository 계층

- 파일명은 `{{name}}_repository.py`, 클래스명은 `{{Name}}Repository`입니다(`.claude/rules/naming-convention.md` 1장처럼 폴더 역할 접미사 `_repository`를 파일명과 클래스명에 함께 씁니다).
- Repository는 데이터 소스(Supabase, 파일, 외부 API 등) 접근만 맡고 원본 행을 그대로 돌려줍니다. 응답 키 매핑, 가공, 비즈니스 판단은 Service에서 합니다.
- 호출 방향은 `Controller → Service → Repository`입니다. Controller는 Repository를 직접 import하지 않고, Repository는 Service·Controller를 import하지 않습니다.
- Service에서 Repository를 쓸 때는 상대 경로로 import합니다: `from ..repository.{{name}}_repository import {{Name}}Repository`
- 이미 만들어진 도메인에 Repository를 추가할 때는 `repository/` 폴더와 두 파일만 새로 만듭니다. 같은 이름의 파일이 있으면 덮어쓰지 않고 사용자에게 알리며, 기존 Controller·Model·Service 파일도 사용자가 요청하지 않으면 수정하지 않습니다.

## 3. 라우터 등록 (`backend/main.py`)

`main.py`는 공용 파일이므로 아래 변경을 사용자에게 먼저 보여 주고 승인을 받은 뒤 반영합니다.

```python
from {{name}}.controller.{{name}}_controller import router as {{name}}_router
# 위치가 backend/launcher 이면: from launcher.{{name}}.controller.{{name}}_controller import ...

app.include_router({{name}}_router, dependencies=[Depends(require_frontend)])
# 로그인 사용자 전용이면: dependencies=[Depends(require_frontend), Depends(current_user)]
```

- 로그인이 필요한 기능인지 모호하면 사용자에게 묻습니다.
- Swagger에서 직접 호출해야 하는 읽기 전용 GET이면 `SWAGGER_GET_PATHS`에 `"/{{path}}"`를 추가합니다.

## 4. 생성 후 구현 안내

생성된 코드는 뼈대입니다. 데이터 소스가 연결되기 전에는 엔드포인트가 **501**을 반환합니다. 사용자에게 다음을 알려 줍니다.

1. **모델:** `model`의 자리표시자 필드(`item_count`, `name`)를 실제 필드로 바꿉니다. 필드 이름은 영어 snake_case를 씁니다.
2. **서비스:** `service._load()`에서 실제 데이터 소스를 읽고, 원본 키를 응답 키로 바꾸는 매핑을 Service 안에 둡니다. 쓰지 않는 메서드(`create` 등)는 Controller·Model과 함께 지웁니다.
3. **리포지토리:** 데이터 소스 접근 코드는 `repository/{{name}}_repository.py`의 `find_all()` 등에 구현하고, `service._load()`는 Repository를 호출하도록 바꿉니다. 저장이 필요하면 Repository에 메서드(예: `insert`)를 추가합니다.
4. **프론트엔드:** 화면이 필요하면 `frontend/components/{{path}}-content.tsx`에 Pydantic 모델과 키가 같은 TS 타입을 두고 `api()`로 호출합니다.
5. **ML 기능:** 머신러닝 기능이면 `.claude/rules/ml-common.md`의 frontmatter `paths`에 경로를 추가하고 도메인 규칙 파일을 만듭니다(ml-common 0장).

## 5. 검증

아래 순서로 실행하고 결과를 보고합니다.

```powershell
C:\Users\hi\anaconda3\envs\venv\python.exe -m py_compile <생성한 .py 파일들(repository 포함)> backend\main.py
```

1. 백엔드를 기동합니다(`mugang-back` 스킬).
2. 허용된 Origin(`http://127.0.0.1:5173`)으로 `GET /{{path}}`를 호출합니다. 구현 전이면 501이어야 합니다.
3. `POST /{{path}}`에 빈 본문을 보내면 422여야 합니다.
4. 허용되지 않은 Origin으로 호출하면 403이어야 합니다.
5. 기존 `/titanic`, `/saju/lunar-calendar`, `/me` 응답이 그대로인지 확인합니다.

## 필수 규칙 (MUST)

- 같은 이름의 폴더나 파일이 이미 있으면 덮어쓰지 않고 사용자에게 알립니다.
- 기존 도메인(`titanic`, `saju`, `launcher/*`)의 코드는 수정하지 않습니다.
- 도메인 패키지 내부 import는 상대 경로(`from ..model...`)만 씁니다. Vercel 백엔드는 `backend/`를 루트로 배포하므로 `backend.` 접두어 절대 import는 운영에서 앱 전체를 멈춥니다.
- 도메인끼리 서로 import하지 않습니다.
- Router에는 비즈니스 로직과 데이터 매핑을 두지 않습니다. 매핑과 가공은 Service에서만 합니다.
- 데이터 소스 접근은 Repository에서만 하고, Repository는 원본 행만 돌려줍니다. Controller가 Repository를 직접 호출하지 않습니다.
- API 요청·응답 키는 영어 snake_case만 씁니다. 한글은 오류 메시지 같은 표현 문구에만 씁니다.
- 하드코딩된 값이나 Mock 데이터로 응답하지 않습니다. 구현 전에는 501로 실패합니다.
- Supabase 접근은 백엔드에서만 하고, 토큰이나 원시 오류 응답을 프론트엔드로 내려주지 않습니다(CLAUDE.md 1장).
- 새 라이브러리가 필요하면 설치 전에 사용자 승인을 받습니다.
- 사용자의 승인 없이 Git 커밋이나 푸시를 하지 않습니다.
