"""mugang-refactoring 구조 검사: 필수 폴더·파일·__init__.py 누락과 깨진 import 를 자동으로 찾습니다.

사용법:
    python verify_structure.py <기능 폴더> [--stage scaffold|final]

검사 항목
- [scaffold] 필수 폴더(adapter/inbound/agent 포함)·필수 골격 파일 존재, 모든 폴더의 __init__.py
- [final]    위 항목 + 옛 MVC 폴더(controller/ model/ service/ ...)가 남지 않았는지
             + 모든 .py 구문 + 기능 폴더를 가리키는 import(내부 상대·절대, backend/ 안 외부 파일)의 모듈·이름이 실제로 있는지
문제가 하나라도 있으면 종료 코드 1 을 돌려줍니다. 파일을 고치지 않습니다(읽기 전용).
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

from structure import FORBIDDEN_DIRS, LEGACY_DIRS, is_skipped, required_dirs, required_files

# 계층 안쪽일수록 작은 값. 작은 값의 계층이 큰 값의 계층을 import 하면 의존 방향 위반입니다.
LAYER_RANK = {"domain": 0, "use_cases": 1, "adapter": 2}


def find_search_root(target: Path) -> Path:
    for parent in [target, *target.parents]:
        if parent.name == "backend":
            return parent
    return target


def read_source(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace").lstrip("﻿")


def top_level_names(path: Path) -> set[str] | None:
    """모듈이 최상위에서 정의·import 하는 이름. 분석할 수 없으면 None."""
    try:
        tree = ast.parse(read_source(path))
    except SyntaxError:
        return None
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((a.asname or a.name).split(".")[0] for a in node.names)
    return names


class StructureVerifier:
    def __init__(self, target: Path):
        self.target = target
        self.name = target.name
        self.search_root = find_search_root(target)
        rel = target.relative_to(self.search_root).parts
        self.prefixes = [tuple(rel)] + ([("backend", *rel)] if self.search_root.name == "backend" else [])
        self.problems: list[str] = []

    def _dirs(self) -> list[Path]:
        return [self.target] + [p for p in self.target.rglob("*")
                                if p.is_dir() and not is_skipped(p.relative_to(self.target))]

    def check_scaffold(self) -> None:
        for rel in required_dirs():
            if not (self.target / rel).is_dir():
                tag = "[agent] " if rel.startswith("adapter/inbound/agent") else ""
                self.problems.append(f"{tag}필수 폴더 없음: {rel}/")
        for rel in required_files(self.name):
            if not (self.target / rel).is_file():
                tag = "[agent] " if rel.startswith("adapter/inbound/agent") else ""
                self.problems.append(f"{tag}필수 파일 없음: {rel}")
        for d in self._dirs():
            if not (d / "__init__.py").is_file():
                rel = d.relative_to(self.target).as_posix() or "."
                self.problems.append(f"__init__.py 없음: {rel}/")

    def check_final(self) -> None:
        for d in sorted(self.target.iterdir()):
            if d.is_dir() and d.name in LEGACY_DIRS:
                left = [p.name for p in d.iterdir() if p.name not in {"__pycache__"}]
                self.problems.append(f"옛 MVC 폴더가 남음: {d.name}/ ({', '.join(left) or '빈 폴더'})")
        for rel in sorted(FORBIDDEN_DIRS):
            d = self.target / rel
            if d.is_dir():
                left = sorted(p.name for p in d.iterdir() if p.name not in {"__pycache__", "__init__.py"})
                self.problems.append(f"클린 아키텍처에 없는 폴더: {rel}/ ({', '.join(left) or '빈 폴더'}) → use_cases/interactors 로 옮기세요")
        for py in self.search_root.rglob("*.py"):
            rel_root = py.relative_to(self.search_root)
            if is_skipped(rel_root):
                continue
            inside = self.target in py.parents
            text = read_source(py)
            if not inside and not any(".".join(p) in text for p in self.prefixes):
                continue
            try:
                tree = ast.parse(text)
                compile(text, str(py), "exec")
            except SyntaxError as error:
                self.problems.append(f"구문 오류: {rel_root.as_posix()}:{error.lineno}")
                continue
            self._check_imports(py, tree, inside)

    def _module_path(self, parts: tuple[str, ...]) -> Path | None:
        base = self.target.joinpath(*parts) if parts else self.target
        if base.with_suffix(".py").is_file():
            return base.with_suffix(".py")
        if (base / "__init__.py").is_file():
            return base / "__init__.py"
        return None

    def _check_imports(self, py: Path, tree: ast.AST, inside: bool) -> None:
        pkg = py.relative_to(self.target).parent.parts if inside else ()
        where = py.relative_to(self.search_root).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            mod_parts = tuple(node.module.split(".")) if node.module else ()
            if node.level == 0:
                prefix = next((p for p in self.prefixes if mod_parts[: len(p)] == p), None)
                if prefix is None:
                    continue
                parts = mod_parts[len(prefix):]
            elif inside:
                up = node.level - 1
                if up > len(pkg):
                    continue  # 기능 폴더 밖을 가리키는 상대 import
                parts = pkg[: len(pkg) - up] + mod_parts
            else:
                continue
            if inside and pkg and parts and LAYER_RANK.get(parts[0], 0) > LAYER_RANK.get(pkg[0], 99):
                # 의존 방향 adapter → use_cases → domain: 안쪽 계층이 바깥 계층을 import 하면 안 됩니다.
                self.problems.append(f"의존 방향 위반: {where}:{node.lineno} {pkg[0]} → {parts[0]} (`{'.' * node.level}{node.module or ''}`)"
                                     " → 바깥 구현은 use_cases/ports 의 포트로 받으세요")
            module = self._module_path(parts)
            if module is None:
                self.problems.append(f"깨진 import: {where}:{node.lineno} 모듈 없음 `{'.' * node.level}{node.module or ''}`")
                continue
            names = top_level_names(module)
            if names is None:
                continue
            for alias in node.names:
                if alias.name == "*" or alias.name in names or self._module_path(parts + (alias.name,)):
                    continue
                self.problems.append(f"깨진 import: {where}:{node.lineno} `{alias.name}` 이(가) {module.relative_to(self.target).as_posix()} 에 없음")


def verify(target: Path, stage: str = "final") -> list[str]:
    verifier = StructureVerifier(target.resolve())
    verifier.check_scaffold()
    if stage == "final":
        verifier.check_final()
    return verifier.problems


def report(target: Path, stage: str) -> int:
    problems = verify(target, stage)
    if problems:
        print(f"[구조 검사 실패] {target.name} ({stage}) — {len(problems)}건")
        print("\n".join(f"  - {p}" for p in problems))
        return 1
    print(f"[구조 검사 통과] {target.name} ({stage}): 필수 폴더 {len(required_dirs())}개·필수 파일 {len(required_files(target.name))}개"
          f"·__init__.py" + (" · 옛 폴더 없음 · import 정상" if stage == "final" else ""))
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="mugang-refactoring 구조 검사")
    parser.add_argument("target")
    parser.add_argument("--stage", choices=["scaffold", "final"], default="final")
    args = parser.parse_args()
    target = Path(args.target).resolve()
    if not target.is_dir():
        print(f"[오류] 대상 폴더가 없습니다: {target}", file=sys.stderr)
        return 1
    return report(target, args.stage)


if __name__ == "__main__":
    sys.exit(main())
