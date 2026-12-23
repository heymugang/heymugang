"""mugang-refactoring: 기존(MVC) 기능 폴더를 헥사고날 + 클린 아키텍처 + DDD 로 옮기기 위한 준비 도구.

하는 일
1. 골격 생성: adapter / use_cases / domain 기본 폴더·클래스 파일과 모든 폴더의 빈 __init__.py
2. 레거시 분석: 새 골격 밖의 기존 파일을 역할(폴더·접미사)별로 분류해 옮길 위치를 제안
3. 이동 대상 폴더 준비: 제안된 위치에 필요한 추가 폴더(예: domain/policies)만 만듦(파일은 만들지 않음)
4. 영향 분석: 각 레거시 모듈을 import 하는 파일 수(특히 기능 폴더 밖, 예: hub/spoke_registry.py)를 보고

하지 않는 일: 기존 파일의 이동·삭제·수정·덮어쓰기. 실제 리팩토링은 사용자 승인 후 별도로 진행합니다.

사용법:
    python refactor_scaffold.py <기능 폴더> [--dry-run] [--plan-out <plan.md>] [--emit-plan-json <plan.json>]
    → 승인 후 적용은 apply_plan.py <기능 폴더> <plan.json>
"""

from __future__ import annotations

import argparse
import json
import keyword
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from structure import (
    KEEP_DIRS, LAYER_ROOTS, STRUCTURE, file_content, is_pristine_stub, is_skipped, required_files, to_pascal,
)
from verify_structure import report as verify_report

# ── 2. 레거시 분류 규칙: (폴더, 파일명 정규식) → (이동 위치, 새 파일명 규칙, 메모) ────────
# 위에서부터 처음 맞는 규칙을 씁니다. folder=None 은 기능 폴더 바로 아래 파일.
RULES: list[tuple[str | None, str, str, str, str]] = [
    ("controller", r".+_agent_controller\.py", "adapter/inbound/agent", "", "AI 에이전트 진입점"),
    ("agent", r".+\.py", "adapter/inbound/agent", "", "AI 에이전트 진입점"),
    ("controller", r".+_controller\.py", "adapter/inbound/api/v1/router", "controller→router", "APIRouter 진입점"),
    ("model", r".+_request\.py", "adapter/inbound/api/v1/schema", "", "요청 스키마. 내부 dataclass 는 domain 으로 분리 검토"),
    ("model", r".+_result\.py", "use_cases/dtos", "", "응답 DTO"),
    ("model", r".+_model\.py", "use_cases/dtos", "model→dto", "Pydantic 요청·응답 모델 → DTO. 상수·값 목록(Literal)은 domain/constants 로 분할(2-b)"),
    ("model", r".+\.py", "domain/entities", "", "검토 필요: Pydantic 응답 모델이면 use_cases/dtos"),
    ("service", r".+_(singleton|client|gateway)\.py", "adapter/outbound/external", "", "외부 API 연동 → outbound 어댑터"),
    ("service", r".+_(store|repository|storage)_service\.py", "adapter/outbound/repository", "service→repository",
     "DB·Storage 접근 → outbound 어댑터 + use_cases/ports/output 에 포트 (클래스명 *Service → *Repository)"),
    ("service", r".+_service\.py", "use_cases/interactors", "service→interactor", "유스케이스 → Interactor (클래스명 *Service → *Interactor)"),
    ("handler", r".+_data_handler\.py", "adapter/outbound/repository", "", "파일·데이터 로딩 → outbound 어댑터 + output 포트"),
    ("handler", r".+_handler\.py", "domain/policies", "", "검증·규칙 체인 → 도메인 정책"),
    ("builder", r".+_builder\.py", "domain/builders", "", "도메인 객체 조립"),
    ("strategy", r".+_strategy\.py", "domain/strategies", "", "전략 패턴(도메인 규칙)"),
    ("strategies", r".+_strategy\.py", "domain/strategies", "", "전략 패턴(도메인 규칙)"),
    ("repository", r".+_repository\.py", "adapter/outbound/repository", "", "+ use_cases/ports/output 에 포트 정의"),
    (None, r"test_.+\.py", "", "", "유지: 이동 후 import 경로만 갱신"),
    (None, r".+_service\.py", "use_cases/interactors", "service→interactor", "루트에 남은 서비스 → Interactor (클래스명 *Service → *Interactor)"),
]


@dataclass
class PlanItem:
    source: str            # 기능 폴더 기준 상대 경로
    destination: str       # 제안 위치(빈 문자열이면 유지/수동)
    status: str            # 이동 제안 / 유지 / 수동 분류 / 충돌
    note: str
    refs_inside: int = 0
    refs_outside: list[str] | None = None


class RefactorScaffolder:
    def __init__(self, target: Path, dry_run: bool = False):
        self.target = target
        self.dry_run = dry_run
        self.created: list[Path] = []
        self.skipped: list[Path] = []
        self.plan: list[PlanItem] = []
        self.stub_paths = set(required_files(target.name))

    # ── 파일 시스템(생성만, 덮어쓰기·삭제 없음) ──
    def _mkdirs(self, rel_dir: str) -> None:
        current = self.target
        for part in Path(rel_dir).parts:
            current = current / part
            if current.is_dir() or current in self.created:
                continue
            if current.exists():
                raise SystemExit(f"[오류] 폴더 자리에 파일이 있습니다: {current}")
            self.created.append(current)
            if not self.dry_run:
                current.mkdir()

    def _write(self, path: Path, content: str) -> None:
        if path.exists():
            self.skipped.append(path)
            return
        self.created.append(path)
        if not self.dry_run:
            path.write_text(content, encoding="utf-8", newline="\n")

    # ── 1. 골격 ──
    def scaffold(self, name: str) -> None:
        for rel_dir, files in STRUCTURE.items():
            self._mkdirs(rel_dir)
            for template in files:
                filename = template.format(n=name)
                self._write(self.target / rel_dir / filename, file_content(filename))

    # ── 2. 레거시 분석 ──
    def analyze(self) -> None:
        for path in sorted(self.target.rglob("*")):
            rel = path.relative_to(self.target)
            if not path.is_file() or is_skipped(rel) or path.name == "__init__.py":
                continue
            if rel.parts[0] in LAYER_ROOTS or rel.parts[0] in KEEP_DIRS:
                continue
            if path.suffix != ".py":
                if len(rel.parts) == 1:
                    continue  # README.md 등 루트 문서는 계획에서 제외(유지)
                self.plan.append(PlanItem(rel.as_posix(), "", "수동 분류", "Python 파일이 아님"))
                continue
            self.plan.append(self._classify(rel))

    def _classify(self, rel: Path) -> PlanItem:
        folder = rel.parts[0] if len(rel.parts) > 1 else None
        for rule_folder, pattern, dest, rename, note in RULES:
            if rule_folder != folder or not re.fullmatch(pattern, rel.name):
                continue
            if not dest:
                return PlanItem(rel.as_posix(), "", "유지", note)
            old_suffix, _, new_suffix = rename.partition("→")
            new_name = rel.name.replace(f"_{old_suffix}.py", f"_{new_suffix}.py") if rename else rel.name
            dest_rel = f"{dest}/{new_name}"
            dest_path = self.target / dest_rel
            if dest_path.exists() and not is_pristine_stub(dest_path):
                return PlanItem(rel.as_posix(), dest_rel, "충돌", f"대상에 같은 이름 파일 존재 → 병합 검토. {note}")
            if dest_rel in self.stub_paths:
                note = f"{note} (빈 골격 파일을 실제 코드로 대체)"
            return PlanItem(rel.as_posix(), dest_rel, "이동 제안", note)
        return PlanItem(rel.as_posix(), "", "수동 분류", "규칙에 맞는 역할이 없음")

    # ── 3. 이동 대상 폴더 준비(폴더만) ──
    def prepare_destinations(self) -> None:
        for item in self.plan:
            if item.destination:
                self._mkdirs(str(Path(item.destination).parent.as_posix()))

    # ── 4. 영향 분석(import 참조 추정) ──
    def analyze_references(self, search_root: Path) -> None:
        import_re = re.compile(r"^\s*(?:from\s+([.\w]+)\s+import|import\s+([.\w]+))", re.M)
        modules: list[tuple[Path, list[str]]] = []
        for py in search_root.rglob("*.py"):
            rel = py.relative_to(search_root)
            if is_skipped(rel):
                continue
            try:
                text = py.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            names = [(m.group(1) or m.group(2)) for m in import_re.finditer(text)]
            modules.append((py, names))
        for item in self.plan:
            src = self.target / item.source
            if src.suffix != ".py":
                continue
            stem = src.stem
            item.refs_outside = []
            for py, names in modules:
                if py == src or not any(n.rsplit(".", 1)[-1] == stem for n in names):
                    continue
                if self.target in py.parents:
                    item.refs_inside += 1
                else:
                    item.refs_outside.append(py.relative_to(search_root).as_posix())

    # ── 5. __init__.py ──
    def ensure_inits(self) -> None:
        dirs = {self.target}
        if self.dry_run:
            dirs |= {p for p in self.created if not p.exists() and p.suffix == ""}
        dirs |= {p for p in self.target.rglob("*") if p.is_dir() and not is_skipped(p.relative_to(self.target))}
        for d in sorted(dirs):
            self._write(d / "__init__.py", "")

    def plan_markdown(self) -> str:
        lines = [f"# {self.target.name} 리팩토링 계획 (제안, 미실행)", "",
                 "| 현재 파일 | 제안 위치 | 상태 | 내부 참조 | 외부 참조 | 메모 |",
                 "| --- | --- | --- | --- | --- | --- |"]
        for i in self.plan:
            outside = "<br>".join(i.refs_outside or []) or "-"
            lines.append(f"| {i.source} | {i.destination or '-'} | {i.status} | {i.refs_inside} | {outside} | {i.note} |")
        if not self.plan:
            lines.append("| (레거시 파일 없음) | - | - | - | - | - |")
        return "\n".join(lines) + "\n"


def find_search_root(target: Path) -> Path:
    for parent in [target, *target.parents]:
        if parent.name == "backend":
            return parent
    return target


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):  # Windows 콘솔(cp949) 한글 깨짐 방지
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="mugang-refactoring 준비 도구")
    parser.add_argument("target", help="기능 폴더 경로 (예: backend/spokes/abc)")
    parser.add_argument("--dry-run", action="store_true", help="아무것도 만들지 않고 계획·생성 예정 목록만 출력")
    parser.add_argument("--plan-out", help="계획 Markdown 을 저장할 경로(기능 폴더 밖 권장)")
    parser.add_argument("--emit-plan-json", help="'이동 제안' 항목을 apply_plan.py 입력 JSON 으로 저장할 경로(검토·수정 후 적용)")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    if not target.is_dir():
        print(f"[오류] 대상 폴더가 없습니다. 먼저 폴더를 만든 뒤 실행하세요: {target}", file=sys.stderr)
        return 1
    name = target.name
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or keyword.iskeyword(name):
        print(f"[오류] 폴더 이름 '{name}' 은(는) Python 패키지 이름(영문 snake_case)으로 쓸 수 없습니다.", file=sys.stderr)
        return 1

    tool = RefactorScaffolder(target, args.dry_run)
    tool.analyze()                     # 골격 생성 전에 분석해야 새 파일이 레거시로 잡히지 않음
    tool.scaffold(name)
    tool.prepare_destinations()
    tool.analyze_references(find_search_root(target))
    tool.ensure_inits()

    mode = "[DRY-RUN] " if args.dry_run else ""
    print(f"{mode}대상: {target}  (기능 이름: {name}, 클래스 접두어: {to_pascal(name)})")
    print(f"{mode}생성 {len(tool.created)}개 / 기존 보존 {len(tool.skipped)}개 / 레거시 분석 {len(tool.plan)}개")
    for p in tool.created:
        print(f"  + {'DIR ' if p.suffix == '' else 'FILE'} {p.relative_to(target).as_posix()}")
    print()
    plan = tool.plan_markdown()
    print(plan)
    if args.plan_out and not args.dry_run:
        out = Path(args.plan_out).resolve()
        if out.exists():
            print(f"[안내] 계획 파일이 이미 있어 덮어쓰지 않았습니다: {out}")
        else:
            out.write_text(plan, encoding="utf-8", newline="\n")
            print(f"계획 저장: {out}")
    if args.emit_plan_json and not args.dry_run:
        out = Path(args.emit_plan_json).resolve()
        moves = {i.source: i.destination for i in tool.plan if i.status == "이동 제안"}
        if out.exists():
            print(f"[안내] JSON 파일이 이미 있어 덮어쓰지 않았습니다: {out}")
        else:
            out.write_text(json.dumps({"moves": moves}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"이동 계획 JSON 저장: {out} ({len(moves)}개) → 검토·승인 후 apply_plan.py 로 적용")
    if not args.dry_run:
        print()
        if verify_report(target, "scaffold"):
            print("[중단] 골격 검사에 실패했습니다. 원인을 고친 뒤 다시 실행하세요.")
            return 1
    print("※ 기존 파일은 이동·삭제·수정하지 않았습니다. 실제 이동은 계획 검토·승인 후 진행합니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
