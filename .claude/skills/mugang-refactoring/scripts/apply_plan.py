"""mugang-refactoring 2단계: 사용자가 승인한 이동 계획(JSON)을 실제로 적용합니다.

사용법:
    python apply_plan.py <기능 폴더> <plan.json> [--dry-run]

plan.json 형식 (기능 폴더 기준 상대 경로):
    {"moves": {"controller/cctv_controller.py": "adapter/inbound/api/v1/router/cctv_router.py", ...}}

하는 일
1. 검증: 원본이 모두 있고, 대상 파일이 아직 없으며(덮어쓰기 금지 — 골격이 만든 그대로인 빈 파일만 실제 코드로 대체), 대상이 서로 겹치지 않는지 확인
2. import 갱신: 기능 폴더 안의 모든 .py 와 backend/ 안에서 이 기능을 절대 경로로 import 하는 .py(예: hub/spoke_registry.py)의
   `from X import ...` / `import X` 를 새 위치 기준으로 고칩니다. 상대 import 는 옮긴 뒤의 깊이에 맞게 다시 계산합니다.
3. 이동: 내용(갱신된 import 포함)을 새 위치에 쓰고 원본을 지웁니다. 새 폴더에는 빈 __init__.py 를 만듭니다.
4. 정리: 비게 된 옛 폴더(빈 __init__.py·__pycache__ 만 남은 폴더)만 지웁니다. 다른 파일이 남아 있으면 그대로 둡니다.
5. 경고: 옮긴 파일 중 `__file__` 기준 경로를 쓰는 곳, 자동으로 고칠 수 없는 import 를 알려 줍니다(사람이 직접 수정).
6. 구조 검사: verify_structure.py(final)로 필수 폴더·파일·__init__.py·옛 폴더·깨진 import 를 확인하고, 문제가 있으면 종료 코드 1.

7. 클래스명: 파일명이 바뀌고(abc_service.py → abc_interactor.py) 옛 파일명과 같은 클래스(AbcService)가 있으면
   그 클래스와, 그 모듈을 import 하는 파일의 사용처를 새 이름(AbcInteractor)으로 바꿉니다.

하지 않는 일: 파일 분할, 그 밖의 클래스·함수 이름 변경, 비즈니스 로직 수정. 실패하면 아무것도 바꾸지 않고 멈춥니다.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import sys
from pathlib import Path

from structure import LEGACY_DIRS, is_pristine_stub, is_skipped, to_pascal
from verify_structure import report as verify_report

BOM = "﻿"


def module_key(rel_path: str) -> tuple[str, ...]:
    return tuple(Path(rel_path).with_suffix("").parts)


def find_search_root(target: Path) -> Path:
    for parent in [target, *target.parents]:
        if parent.name == "backend":
            return parent
    return target


class PlanApplier:
    def __init__(self, target: Path, moves: dict[str, str], dry_run: bool):
        self.target = target
        self.moves = {Path(k).as_posix(): Path(v).as_posix() for k, v in moves.items()}
        self.dry_run = dry_run
        self.mod_map = {module_key(k): module_key(v) for k, v in self.moves.items()}
        self.search_root = find_search_root(target)
        # 이 기능을 가리키는 절대 import 접두어 (backend.spokes... 와 spokes... 둘 다)
        rel_from_backend = target.relative_to(self.search_root).parts
        self.prefixes = [tuple(rel_from_backend)]
        if self.search_root.name == "backend" and self.search_root != target:
            self.prefixes.insert(0, ("backend", *rel_from_backend))
        self.warnings: list[str] = []
        self.edited: dict[Path, str] = {}  # 원본 경로 → 갱신된 내용
        self.replace_stubs: set[str] = set()  # 실제 코드로 대체할 빈 골격 파일
        self.class_renames: dict[tuple[str, ...], tuple[str, str]] = {}  # 옛 모듈 → (옛 클래스명, 새 클래스명)
        self.renamed: list[str] = []

    # ── 1. 검증 ──
    def validate(self) -> None:
        errors = []
        dests = list(self.moves.values())
        for dup in {d for d in dests if dests.count(d) > 1}:
            errors.append(f"대상 중복: {dup}")
        for src, dst in self.moves.items():
            if not src.endswith(".py") or not dst.endswith(".py"):
                errors.append(f"Python 파일만 옮길 수 있습니다: {src} → {dst}")
            if not (self.target / src).is_file():
                errors.append(f"원본 없음: {src}")
            if (self.target / dst).exists():
                if is_pristine_stub(self.target / dst):
                    self.replace_stubs.add(dst)  # 내용 없는 골격 파일만 대체 허용
                else:
                    errors.append(f"대상에 파일이 이미 있음(덮어쓰기 금지): {dst}")
            if Path(dst).name == "__init__.py" or Path(src).name == "__init__.py":
                errors.append(f"__init__.py 는 옮기지 않습니다: {src}")
        if errors:
            raise SystemExit("[중단] 계획 검증 실패 — 아무것도 바꾸지 않았습니다.\n  " + "\n  ".join(errors))
        # 파일명이 바뀌면(abc_service.py → abc_interactor.py) 파일명을 옮긴 클래스(AbcService)도 AbcInteractor 로 바꿉니다.
        for src, dst in self.moves.items():
            old_cls, new_cls = to_pascal(Path(src).stem), to_pascal(Path(dst).stem)
            if old_cls == new_cls:
                continue
            tree = ast.parse((self.target / src).read_text(encoding="utf-8-sig"))
            if any(isinstance(n, ast.ClassDef) and n.name == old_cls for n in tree.body):
                self.class_renames[module_key(src)] = (old_cls, new_cls)

    # ── 2. import 갱신 ──
    def _new_rel(self, old_rel: Path) -> Path:
        return Path(self.moves.get(old_rel.as_posix(), old_rel.as_posix()))

    def _abs_key(self, dotted: str) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
        """절대 import 가 옮기는 모듈을 가리키면 (접두어, 기능 폴더 기준 옛 모듈 키)."""
        parts = tuple(dotted.split("."))
        for prefix in self.prefixes:
            n = len(prefix)
            if parts[:n] == prefix and parts[n:] in self.mod_map:
                return prefix, parts[n:]
        return None

    def _map_abs(self, dotted: str) -> str | None:
        found = self._abs_key(dotted)
        return ".".join(found[0] + self.mod_map[found[1]]) if found else None

    def _rewrite(self, path: Path, inside: bool) -> str | None:
        with path.open(encoding="utf-8", newline="") as file:  # CRLF/LF 줄바꿈을 원본 그대로 유지
            raw = file.read()
        has_bom = raw.startswith(BOM)
        text = raw[1:] if has_bom else raw
        try:
            tree = ast.parse(text)
        except SyntaxError as error:
            raise SystemExit(f"[중단] 구문 오류로 분석할 수 없습니다: {path} ({error})") from None
        lines = text.splitlines(keepends=True)
        old_rel = path.relative_to(self.target) if inside else None
        old_pkg = old_rel.parent.parts if old_rel else ()
        new_pkg = self._new_rel(old_rel).parent.parts if old_rel else ()
        changed = False
        referenced: set[tuple[str, ...]] = set()  # 이 파일이 import 하는, 옮기는 모듈(클래스명 변경 반영용)

        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                old_text = "." * node.level + (node.module or "")
                new_text = None
                if node.level == 0:
                    if found := self._abs_key(node.module or ""):
                        referenced.add(found[1])
                    for alias in node.names:  # from backend.abc.service import abc_service 형태
                        if self._abs_key(f"{node.module}.{alias.name}"):
                            self.warnings.append(f"수동 수정 필요: {path.relative_to(self.search_root)}:{node.lineno} "
                                                 f"모듈을 이름으로 import(`{alias.name}`) — import 와 사용처를 직접 고치세요")
                    new_text = self._map_abs(node.module or "")
                elif inside:
                    up = node.level - 1
                    if up > len(old_pkg):
                        continue  # 기능 폴더 밖을 가리키는 상대 import 는 건드리지 않음
                    resolved = old_pkg[: len(old_pkg) - up] + tuple((node.module or "").split(".") if node.module else ())
                    for alias in node.names:  # from ..model import allocation_request 형태
                        if resolved + (alias.name,) in self.mod_map:
                            self.warnings.append(f"수동 확인: {path.relative_to(self.search_root)}:{node.lineno} 모듈을 이름으로 import")
                    if resolved in self.mod_map:
                        referenced.add(resolved)
                    target_mod = self.mod_map.get(resolved, resolved)
                    if target_mod == resolved and new_pkg == old_pkg:
                        continue
                    common = 0
                    while common < min(len(new_pkg), len(target_mod)) and new_pkg[common] == target_mod[common]:
                        common += 1
                    level = len(new_pkg) - common + 1
                    new_text = "." * level + ".".join(target_mod[common:])
                if new_text and new_text != old_text:
                    idx = node.lineno - 1
                    pattern = re.compile(r"(\bfrom\s+)" + re.escape(old_text) + r"(\s+import\b)")
                    replaced, count = pattern.subn(lambda m: m.group(1) + new_text + m.group(2), lines[idx], count=1)
                    if count != 1:
                        self.warnings.append(f"수동 수정 필요: {path.relative_to(self.search_root)}:{node.lineno} `{old_text}`")
                        continue
                    lines[idx] = replaced
                    changed = True
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    new_name = self._map_abs(alias.name)
                    if new_name:
                        idx = node.lineno - 1
                        pattern = re.compile(r"(?<![\w.])" + re.escape(alias.name) + r"(?![\w])")
                        lines[idx], count = pattern.subn(new_name, lines[idx], count=1)
                        changed = changed or count == 1

        moved = inside and self._new_rel(old_rel) != old_rel
        if inside and moved and "__file__" in text:
            self.warnings.append(f"경로 확인 필요(__file__ 사용): {self._new_rel(old_rel).as_posix()}")
        body = "".join(lines)
        if old_rel is not None:
            referenced.add(module_key(old_rel.as_posix()))
        for key in sorted(referenced):
            if key in self.class_renames:
                old_cls, new_cls = self.class_renames[key]
                body, count = re.subn(rf"\b{re.escape(old_cls)}\b", new_cls, body)
                if count:
                    changed = True
                    self.renamed.append(f"  ~ 클래스명 변경: {old_cls} → {new_cls} ({path.relative_to(self.search_root).as_posix()}, {count}곳)")
        if not changed:
            return None
        return (BOM if has_bom else "") + body

    def collect_edits(self) -> None:
        for py in self.search_root.rglob("*.py"):
            rel_root = py.relative_to(self.search_root)
            if is_skipped(rel_root):
                continue
            inside = self.target in py.parents
            if not inside:
                content = py.read_text(encoding="utf-8", errors="ignore")
                if not any(".".join(p) in content for p in self.prefixes):
                    continue
            new = self._rewrite(py, inside)
            if new is not None:
                self.edited[py] = new

    # ── 3·4. 쓰기·이동·정리 ──
    def apply(self) -> list[str]:
        log: list[str] = []
        for path, content in self.edited.items():
            rel = path.relative_to(self.search_root).as_posix()
            log.append(f"  ~ import 갱신: {rel}")
            if not self.dry_run:
                path.write_text(content, encoding="utf-8", newline="")
        for src, dst in self.moves.items():
            log.append(f"  → 이동: {src}  ⇒  {dst}")
            if self.dry_run:
                continue
            dst_path = self.target / dst
            if dst in self.replace_stubs:
                if not is_pristine_stub(dst_path):  # 검증 이후 내용이 바뀌었으면 중단
                    raise SystemExit(f"[중단] 골격 파일 내용이 바뀌어 대체하지 않습니다: {dst}")
                dst_path.unlink()
                log.append(f"    (빈 골격 파일 대체: {dst})")
            current = self.target
            for part in Path(dst).parent.parts:
                current = current / part
                current.mkdir(exist_ok=True)
                init = current / "__init__.py"
                if not init.exists():
                    init.write_text("", encoding="utf-8")
            shutil.move(str(self.target / src), str(dst_path))
        if not self.dry_run:
            log += self._cleanup()
        return log

    def _cleanup(self) -> list[str]:
        log = []
        candidates = {(self.target / s).parent for s in self.moves}
        candidates |= {self.target / d for d in LEGACY_DIRS}  # 옮길 파일이 없던 빈 옛 폴더도 정리 대상
        old_dirs = sorted(candidates, key=lambda p: len(p.parts), reverse=True)
        for d in old_dirs:
            if d == self.target or not d.is_dir():
                continue
            leftovers = [p for p in d.iterdir() if p.name != "__pycache__"]
            init = d / "__init__.py"
            if not leftovers or (leftovers == [init] and init.stat().st_size == 0):  # __init__.py 가 없던 폴더도 정리
                shutil.rmtree(d)
                log.append(f"  - 빈 옛 폴더 삭제: {d.relative_to(self.target).as_posix()}/")
            elif leftovers:
                log.append(f"  ! 옛 폴더에 파일이 남아 유지: {d.relative_to(self.target).as_posix()}/ ({len(leftovers)}개)")
        return log


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="mugang-refactoring 승인된 이동 계획 적용")
    parser.add_argument("target", help="기능 폴더 경로")
    parser.add_argument("plan", help="승인된 이동 계획 JSON")
    parser.add_argument("--dry-run", action="store_true", help="바꾸지 않고 이동·import 갱신 목록만 출력")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    if not target.is_dir():
        print(f"[오류] 대상 폴더가 없습니다: {target}", file=sys.stderr)
        return 1
    moves = json.loads(Path(args.plan).read_text(encoding="utf-8")).get("moves", {})
    if not moves:
        print("[오류] 계획에 moves 가 없습니다.", file=sys.stderr)
        return 1

    applier = PlanApplier(target, moves, args.dry_run)
    applier.validate()
    applier.collect_edits()
    log = applier.apply()

    mode = "[DRY-RUN] " if args.dry_run else ""
    print(f"{mode}대상: {target}")
    print(f"{mode}이동 {len(applier.moves)}개 / import 갱신 파일 {len(applier.edited)}개")
    print("\n".join(log + applier.renamed))
    if applier.warnings:
        print("\n[수동 확인 필요]")
        print("\n".join(f"  - {w}" for w in dict.fromkeys(applier.warnings)))
    if args.dry_run:
        return 0
    print()
    return verify_report(target, "final")  # 필수 구조·__init__.py·옛 폴더·깨진 import 자동 검사


if __name__ == "__main__":
    sys.exit(main())
