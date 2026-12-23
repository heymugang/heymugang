"""mugang-clean 스캐폴더: 헥사고날 + 클린 아키텍처 + DDD 기능 폴더 골격을 만듭니다.

사용법:
    python scaffold.py <기능 폴더 경로> [--dry-run]
    예) python scaffold.py backend/spokes/abc

규칙
- 대상 폴더와 그 아래 모든 하위 폴더(__pycache__·숨김 폴더 제외)에 빈 __init__.py 를 만듭니다.
- 파일명은 snake_case, 클래스명은 파일명을 PascalCase 로 옮긴 이름입니다.
- 클래스 파일은 `class Xxx:` + `def __init__(self): pass` 기본 구조로 만듭니다.
- 라우터(*_router.py)·컨트롤러(*_controller.py)는 프로젝트 규칙대로 클래스 없이 `router = APIRouter()` 만 둡니다.
- 이미 있는 파일·폴더는 절대 덮어쓰거나 지우지 않습니다(반복 실행해도 안전).
"""

from __future__ import annotations

import argparse
import keyword
import re
import sys
from pathlib import Path

# 생성할 골격. "{n}" 은 기능 이름(snake_case)으로 바뀝니다.
# 폴더만 필요한 곳은 파일 목록을 비워 둡니다(__init__.py 는 자동 생성).
STRUCTURE: dict[str, list[str]] = {
    # ── adapter: 바깥 세계와의 연결(헥사고날의 어댑터) ──
    "adapter/inbound/api/v1/router": ["{n}_router.py"],
    "adapter/inbound/api/v1/schema": ["{n}_schema.py"],
    "adapter/inbound/api/v1/presenter": ["{n}_presenter.py"],
    "adapter/inbound/api/v1/view_model": ["{n}_view_model.py"],
    "adapter/inbound/agent": [
        "{n}_agent_controller.py",
        "{n}_agent_presenter.py",
        "{n}_intent_keywords.py",
    ],
    "adapter/outbound/repository": ["supabase_{n}_repository.py"],
    "adapter/outbound/mapper": ["{n}_mapper.py"],
    "adapter/outbound/orm": ["{n}_orm.py"],
    # ── use_cases: 애플리케이션 규칙(클린 아키텍처의 유스케이스 계층) ──
    "use_cases/dtos": ["{n}_dto.py"],
    "use_cases/interactors": ["{n}_interactor.py"],
    "use_cases/services": ["{n}_service.py"],
    "use_cases/ports/input": ["{n}_input_port.py"],
    "use_cases/ports/output": ["{n}_output_port.py", "{n}_repository_port.py"],
    # ── domain: 핵심 비즈니스 규칙(DDD) ──
    "domain/entities": ["{n}_entity.py"],
    "domain/vos": ["{n}_vo.py"],
    "domain/constants": ["{n}_constants.py"],
    "domain/strategies": [],
}

ROUTER_SUFFIXES = ("_router.py", "_controller.py")
SKIP_DIRS = {"__pycache__", "node_modules"}

CLASS_TEMPLATE = "class {cls}:\n    def __init__(self):\n        pass\n"
ROUTER_TEMPLATE = "from fastapi import APIRouter\n\nrouter = APIRouter()\n"


def to_pascal(snake: str) -> str:
    return "".join(part.capitalize() for part in snake.split("_") if part)


def file_content(filename: str) -> str:
    if filename.endswith(ROUTER_SUFFIXES):
        return ROUTER_TEMPLATE
    return CLASS_TEMPLATE.format(cls=to_pascal(Path(filename).stem))


class Scaffolder:
    def __init__(self, target: Path, dry_run: bool = False):
        self.target = target
        self.dry_run = dry_run
        self.created: list[Path] = []
        self.skipped: list[Path] = []

    def _mkdir(self, path: Path) -> None:
        if path.is_dir() or path in self.created:
            return
        if path.exists():
            raise SystemExit(f"[오류] 폴더 자리에 파일이 있습니다: {path}")
        self.created.append(path)
        if not self.dry_run:
            path.mkdir(parents=True)

    def _write(self, path: Path, content: str) -> None:
        if path.exists():  # 기존 파일은 내용과 상관없이 그대로 보존
            self.skipped.append(path)
            return
        self.created.append(path)
        if not self.dry_run:
            path.write_text(content, encoding="utf-8", newline="\n")

    def run(self, name: str) -> None:
        for rel_dir, files in STRUCTURE.items():
            folder = self.target / rel_dir
            # 중간 폴더도 기록되도록 위에서부터 하나씩 만듭니다.
            current = self.target
            for part in Path(rel_dir).parts:
                current = current / part
                self._mkdir(current)
            for template in files:
                filename = template.format(n=name)
                self._write(folder / filename, file_content(filename))
        self._ensure_inits()

    def _ensure_inits(self) -> None:
        dirs = [self.target]
        if self.dry_run:
            dirs += [p for p in self.created if p.suffix == "" and not p.exists()]
        dirs += [
            p for p in self.target.rglob("*")
            if p.is_dir() and not any(part in SKIP_DIRS or part.startswith(".")
                                      for part in p.relative_to(self.target).parts)
        ]
        for d in sorted(set(dirs)):
            self._write(d / "__init__.py", "")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):  # Windows 콘솔(cp949)에서 한글이 깨지지 않도록
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="mugang-clean 기능 폴더 스캐폴더")
    parser.add_argument("target", help="기능 폴더 경로 (예: backend/spokes/abc)")
    parser.add_argument("--dry-run", action="store_true", help="실제로 만들지 않고 생성 예정 목록만 출력")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    if not target.is_dir():
        print(f"[오류] 대상 폴더가 없습니다. 먼저 폴더를 만든 뒤 실행하세요: {target}", file=sys.stderr)
        return 1

    name = target.name
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or keyword.iskeyword(name):
        print(f"[오류] 폴더 이름 '{target.name}' 은(는) Python 패키지 이름(영문 snake_case)으로 쓸 수 없습니다.",
              file=sys.stderr)
        return 1

    scaffolder = Scaffolder(target, args.dry_run)
    scaffolder.run(name)

    mode = "[DRY-RUN] " if args.dry_run else ""
    print(f"{mode}대상: {target}  (기능 이름: {name}, 클래스 접두어: {to_pascal(name)})")
    print(f"{mode}생성 {len(scaffolder.created)}개 / 기존 보존 {len(scaffolder.skipped)}개")
    for p in scaffolder.created:
        kind = "DIR " if p.suffix == "" else "FILE"
        print(f"  + {kind} {p.relative_to(target).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
