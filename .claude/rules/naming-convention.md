---
paths:
  - "backend/**/*.py"
---

# 공통 네이밍 규칙 (naming-convention)

백엔드 Python 기능 모듈을 새로 만들 때 적용합니다. API 필드·DB 컬럼 네이밍은 CLAUDE.md 6장을 따르고 여기서 반복하지 않습니다.

## 1. 파일명과 클래스명
- 기능 모듈 파일명은 **snake_case**입니다. 예: `allocation_builder.py`, `greedy_strategy.py`
- 클래스명은 **PascalCase**이며 파일명을 그대로 옮깁니다. 예: `allocation_builder.py` → `AllocationBuilder`, `integer_programming_strategy.py` → `IntegerProgrammingStrategy`
- 폴더 역할 접미사(`_builder`, `_strategy`, `_handler`, `_service`, `_controller`)는 파일명과 클래스명에 함께 씁니다.

## 2. 새 클래스 기본 구조
새 기능 모듈 파일을 만들면 아래 기본 구조로 시작한 뒤 구현을 채웁니다.

```python
class AllocationBuilder:

    def __init__(self):
        pass
```

- 구현 후에도 상태가 없는 클래스는 `__init__(self)` + `pass`를 유지합니다.
- Pydantic `BaseModel`, `dataclass`처럼 생성자를 프레임워크가 만드는 클래스는 구현할 때 `__init__`을 직접 두지 않습니다.

## 3. 자동 클래스 생성 제외 대상
- `*_controller.py`: `APIRouter` 라우트 함수만 둡니다.
- `__init__.py`: 패키지 표시용 빈 파일입니다.
- `test_*.py`: pytest 테스트 클래스·함수 규칙을 따릅니다.

## 4. 작업 승인
- 기본 구조를 넘어서는 추가 코딩은 사용자 승인 후 진행합니다. 사용자가 프롬프트에서 직접 요청한 구현은 승인된 작업으로 봅니다.
- 파일 생성 자동화를 위한 VS Code 확장 설치, `.vscode/` 설정·스니펫 추가, Claude Code 훅 등 환경 변경은 적용 전에 사용자 승인을 받습니다.
