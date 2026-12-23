"""mugang-refactoring 공통 정의: 헥사고날 + 클린 아키텍처 + DDD 골격(필수 폴더·파일)과 템플릿.

refactor_scaffold.py(생성), apply_plan.py·split_module.py(적용), verify_structure.py(검사)가 모두 이 정의를 씁니다.
기준: backend/spokes/workspace/titanic (오타 폴더명 persenter·viwe_model·intet 은 바른 철자로 씁니다).
"""

from __future__ import annotations

from pathlib import Path

# 필수 골격 ("{n}" = 기능 이름). 폴더만 필요한 곳은 빈 목록. 모든 폴더에는 빈 __init__.py 가 필수입니다.
STRUCTURE: dict[str, list[str]] = {
    # adapter/inbound: 바깥 → 안쪽 진입점 (REST API, AI 에이전트)
    "adapter/inbound/api/v1/router": ["{n}_router.py"],
    "adapter/inbound/api/v1/schema": ["{n}_schema.py"],
    "adapter/inbound/api/v1/presenter": ["{n}_presenter.py"],
    "adapter/inbound/api/v1/view_model": ["{n}_view_model.py"],
    "adapter/inbound/agent": ["{n}_agent_controller.py", "{n}_agent_presenter.py", "{n}_intent_keywords.py"],
    # adapter/outbound: 안쪽 → 바깥 (DB, 파일, 외부 API)
    "adapter/outbound/repository": ["supabase_{n}_repository.py"],
    "adapter/outbound/mapper": ["{n}_mapper.py"],
    "adapter/outbound/orm": ["{n}_orm.py"],
    # use_cases: 애플리케이션 규칙. 유스케이스 구현은 interactors 가 맡고 services 폴더는 두지 않습니다(FORBIDDEN_DIRS).
    "use_cases/dtos": ["{n}_dto.py"],
    "use_cases/interactors": ["{n}_interactor.py"],
    "use_cases/ports/input": ["{n}_input_port.py"],
    "use_cases/ports/output": ["{n}_output_port.py", "{n}_repository_port.py"],
    # domain: 핵심 비즈니스 규칙
    "domain/entities": ["{n}_entity.py"],
    "domain/vos": ["{n}_vo.py"],
    "domain/constants": ["{n}_constants.py"],
    "domain/strategies": [],
}
LAYER_ROOTS = {"adapter", "use_cases", "domain"}
KEEP_DIRS = {"data", "tests"}  # 데이터 자산·테스트 폴더는 분석·이동 대상이 아님
# 클린 아키텍처에 없는 폴더: 남아 있으면 final 검사 실패. *_service.py 는 use_cases/interactors/*_interactor.py 로 옮깁니다.
FORBIDDEN_DIRS = {"use_cases/services"}
LEGACY_DIRS = {"controller", "model", "service", "repository", "handler", "builder", "strategy", "strategies", "agent"}
SKIP_DIRS = {"__pycache__", "node_modules"}
ROUTER_SUFFIXES = ("_router.py", "_controller.py")

CLASS_TEMPLATE = "class {cls}:\n    def __init__(self):\n        pass\n"
ROUTER_TEMPLATE = "from fastapi import APIRouter\n\nrouter = APIRouter()\n"


def to_pascal(snake: str) -> str:
    return "".join(part.capitalize() for part in snake.split("_") if part)


def file_content(filename: str) -> str:
    """골격 파일 내용: 라우터·컨트롤러는 APIRouter 만, 나머지는 클래스 + 기본 생성자."""
    if filename.endswith(ROUTER_SUFFIXES):
        return ROUTER_TEMPLATE
    return CLASS_TEMPLATE.format(cls=to_pascal(Path(filename).stem))


def is_skipped(rel: Path) -> bool:
    return any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts)


def required_dirs() -> list[str]:
    """STRUCTURE 의 모든 폴더와 중간 폴더(adapter, adapter/inbound, ...)."""
    dirs: set[str] = set()
    for rel in STRUCTURE:
        parts = Path(rel).parts
        dirs.update(Path(*parts[: i + 1]).as_posix() for i in range(len(parts)))
    return sorted(dirs)


def required_files(name: str) -> list[str]:
    return [f"{rel}/{t.format(n=name)}" for rel, files in STRUCTURE.items() for t in files]


def is_pristine_stub(path: Path) -> bool:
    """골격이 만든 그대로(내용을 채우지 않은) 파일인지. 이런 파일만 실제 코드로 대체할 수 있습니다."""
    if not path.is_file():
        return False
    text = path.read_bytes().decode("utf-8", errors="replace").lstrip("﻿").replace("\r\n", "\n")
    return text == file_content(path.name)
