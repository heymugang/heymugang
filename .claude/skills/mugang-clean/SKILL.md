---
name: mugang-clean
description: "기존 기능 폴더 경로를 받아 헥사고날 + 클린 아키텍처 + DDD 골격(adapter·use_cases·domain 폴더, __init__.py, 기본 클래스 파일)을 생성"
argument-hint: "<기능 폴더 경로> (예: backend/spokes/abc)"
disable-model-invocation: true
---

# mugang-clean

사용자가 **먼저 만들어 둔** 기능 폴더에 헥사고날(Ports & Adapters) + 클린 아키텍처 + DDD 골격을 만듭니다.
기준 구조는 `backend/spokes/workspace/titanic`이며, 오타 폴더명(`persenter`, `viwe_model`, `intet`)은 바른 철자로 정리했습니다.
기능 구현과 비즈니스 로직은 만들지 않고, **빈 골격만** 만듭니다.

## 1. 실행

저장소 루트에서 `$ARGUMENTS`(대상 폴더 경로)를 넘겨 스크립트를 실행합니다.

```powershell
C:\Users\hi\anaconda3\envs\venv\python.exe .claude/skills/mugang-clean/scripts/scaffold.py $ARGUMENTS --dry-run   # 미리보기
C:\Users\hi\anaconda3\envs\venv\python.exe .claude/skills/mugang-clean/scripts/scaffold.py $ARGUMENTS             # 실제 생성
```

- 먼저 `--dry-run`으로 생성 예정 목록을 확인한 뒤 실제 생성합니다.
- 대상 폴더가 없으면 스크립트가 실패합니다. 폴더를 대신 만들지 않고 사용자에게 먼저 만들라고 알립니다.
- 폴더 이름이 그대로 기능 이름이 됩니다. 영문 소문자 snake_case(`^[a-z][a-z0-9_]*$`)이고 Python 예약어가 아니어야 합니다. 아니면 스크립트가 실패하며, 이름을 임의로 바꾸지 않고 사용자에게 묻습니다.
- 실행 후 `python -m compileall -q <대상 폴더>`로 문법을 확인합니다.

## 2. 생성 구조 (`{n}` = 폴더 이름, `{N}` = PascalCase)

```
{n}/
├── adapter/                         ← 바깥 세계와의 연결 (헥사고날 어댑터)
│   ├── inbound/
│   │   ├── api/v1/
│   │   │   ├── router/{n}_router.py            router = APIRouter()
│   │   │   ├── schema/{n}_schema.py            {N}Schema
│   │   │   ├── presenter/{n}_presenter.py      {N}Presenter
│   │   │   └── view_model/{n}_view_model.py    {N}ViewModel
│   │   └── agent/
│   │       ├── {n}_agent_controller.py         router = APIRouter()
│   │       ├── {n}_agent_presenter.py          {N}AgentPresenter
│   │       └── {n}_intent_keywords.py          {N}IntentKeywords
│   └── outbound/
│       ├── repository/supabase_{n}_repository.py   Supabase{N}Repository
│       ├── mapper/{n}_mapper.py                    {N}Mapper
│       └── orm/{n}_orm.py                          {N}Orm
├── use_cases/                       ← 애플리케이션 규칙 (클린 아키텍처)
│   ├── dtos/{n}_dto.py                         {N}Dto
│   ├── interactors/{n}_interactor.py           {N}Interactor
│   ├── services/{n}_service.py                 {N}Service
│   └── ports/
│       ├── input/{n}_input_port.py             {N}InputPort
│       └── output/{n}_output_port.py           {N}OutputPort
│           output/{n}_repository_port.py       {N}RepositoryPort
└── domain/                          ← 핵심 비즈니스 규칙 (DDD)
    ├── entities/{n}_entity.py                  {N}Entity
    ├── vos/{n}_vo.py                           {N}Vo
    ├── constants/{n}_constants.py              {N}Constants
    └── strategies/                             (폴더만)
```

의존 방향은 `adapter → use_cases → domain` 한 방향입니다. domain 은 다른 계층을 import 하지 않고, use_cases 는 adapter 를 import 하지 않으며, 바깥 저장소는 `ports/output`의 포트를 통해서만 씁니다.

## 3. 생성 규칙

- **`__init__.py`**: 대상 폴더와 그 아래 모든 하위 폴더(`__pycache__`·숨김 폴더 제외, 기존 폴더 포함)에 빈 파일로 만듭니다.
- **이름**: 파일명은 snake_case, 클래스명은 파일명을 PascalCase로 옮깁니다(`.claude/rules/naming-convention.md`). 예: `abc_dto.py` → `AbcDto`
- **클래스 파일** 기본 구조:
  ```python
  class AbcDto:
      def __init__(self):
          pass
  ```
- **클래스를 만들지 않는 파일**(프로젝트 규칙): `*_router.py`·`*_controller.py`는 `APIRouter` 라우트 함수만 두므로 `from fastapi import APIRouter` + `router = APIRouter()`만 씁니다. `__init__.py`는 빈 파일, `test_*.py`는 만들지 않습니다.
- **안전**: 이미 있는 파일은 내용과 상관없이 덮어쓰지 않고 "기존 보존"으로 셉니다. 파일·폴더를 삭제하지 않습니다. 같은 명령을 반복 실행해도 결과가 같습니다.

## 4. 하지 않는 일

- 기존 MVC 폴더(`controller/`, `model/`, `service/` 등)나 그 안의 파일을 옮기거나 수정하지 않습니다.
- `hub/spoke_registry.py` 등록, `main.py`·Facade 수정을 하지 않습니다. 라우터를 Hub 에 붙일 때는 mugang-mvc 스킬 3장 절차(사용자 승인)를 따릅니다.
- 다른 기능(titanic 등)의 비즈니스 로직을 복제하지 않습니다.

## 5. 보고

스크립트 출력의 `생성 N개 / 기존 보존 M개`와 생성 목록, `compileall` 결과를 사용자에게 알립니다.
