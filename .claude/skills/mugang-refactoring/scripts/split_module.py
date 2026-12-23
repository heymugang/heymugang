"""mugang-refactoring 3단계: 한 모듈의 최상위 정의 일부를 새 모듈로 분리합니다(승인된 분할 계획만).

사용법:
    python split_module.py <기능 폴더> <원본.py> <새파일.py> <이름1,이름2,...> [--dry-run]
    예) python split_module.py backend/spokes/workspace/seoul use_cases/dtos/metric_model.py domain/vos/demand_weights.py DemandWeights

하는 일
1. 지정한 최상위 정의(class·def·상수 대입)를 바로 위 주석·데코레이터와 함께 새 파일로 옮깁니다. 코드는 한 글자도 바꾸지 않습니다.
2. 새 파일에는 옮긴 코드가 쓰는 import 만 새 위치 기준으로 다시 계산해 넣고, 원본에서 더 이상 쓰지 않게 된 import 는 지웁니다.
3. 원본에 남은 코드가 옮긴 이름을 쓰면 원본에 새 파일 import 를 추가합니다. 서로를 import 하게 되면(순환) 중단합니다.
4. 기능 폴더 안의 모든 .py 와 backend/ 안의 절대 import 를 찾아 `from 원본 import ...` 을 원본/새 파일로 나눠 고칩니다.

하지 않는 일: 이름 변경, 로직 수정, 기존 파일 덮어쓰기(새 파일이 이미 있으면 중단 — 골격이 만든 그대로인 빈 파일만 대체).
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

from apply_plan import BOM, find_search_root
from structure import is_pristine_stub, is_skipped
from verify_structure import report as verify_report

STMT_RE = re.compile(r"^\s*(from|import)\s")


def read(path: Path) -> tuple[str, bool, str]:
    with path.open(encoding="utf-8", newline="") as file:
        raw = file.read()
    has_bom = raw.startswith(BOM)
    text = raw[1:] if has_bom else raw
    eol = "\r\n" if "\r\n" in text else "\n"
    return text, has_bom, eol


def write(path: Path, text: str, has_bom: bool, dry_run: bool) -> None:
    if not dry_run:
        with path.open("w", encoding="utf-8", newline="") as file:
            file.write((BOM if has_bom else "") + text)


def defined_names(node: ast.stmt) -> list[str]:
    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
        return [node.name]
    if isinstance(node, ast.Assign):
        return [t.id for t in node.targets if isinstance(t, ast.Name)]
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return [node.target.id]
    return []


def used_names(nodes: list[ast.stmt]) -> set[str]:
    names: set[str] = set()
    for node in nodes:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name):
                names.add(sub.id)
            elif isinstance(sub, ast.Constant) and isinstance(sub.value, str) and sub.value.isidentifier():
                names.add(sub.value)  # 문자열 전방 참조 타입 힌트 ("DemandWeights")
    return names


def relative(from_pkg: tuple[str, ...], target: tuple[str, ...]) -> str:
    common = 0
    while common < min(len(from_pkg), len(target)) and from_pkg[common] == target[common]:
        common += 1
    return "." * (len(from_pkg) - common + 1) + ".".join(target[common:])


def top_module(stmt: str) -> str:
    """'from a.b import c' / 'import a.b' → 'a'"""
    return stmt.split()[1].split(".")[0]


def alias_text(alias: ast.alias) -> str:
    return alias.name + (f" as {alias.asname}" if alias.asname else "")


class ModuleSplitter:
    def __init__(self, target: Path, src: str, dst: str, names: list[str], dry_run: bool):
        self.target, self.dry_run = target, dry_run
        self.src_rel, self.dst_rel = Path(src), Path(dst)
        self.src_mod = tuple(self.src_rel.with_suffix("").parts)
        self.dst_mod = tuple(self.dst_rel.with_suffix("").parts)
        self.names = names
        self.search_root = find_search_root(target)
        rel = target.relative_to(self.search_root).parts
        self.prefixes = [tuple(rel)] + ([("backend", *rel)] if self.search_root.name == "backend" else [])
        self.log: list[str] = []

    def fail(self, message: str) -> None:
        raise SystemExit(f"[중단] {message} — 아무것도 바꾸지 않았습니다.")

    # ── 1·2·3. 원본 → 새 파일 ──
    def split(self) -> dict[Path, str]:
        src_path, dst_path = self.target / self.src_rel, self.target / self.dst_rel
        if not src_path.is_file():
            self.fail(f"원본 없음: {self.src_rel}")
        if dst_path.exists():
            if not is_pristine_stub(dst_path):
                self.fail(f"새 파일이 이미 있음(덮어쓰기 금지): {self.dst_rel}")
            self.log.append(f"  (빈 골격 파일 대체: {self.dst_rel.as_posix()})")  # 골격이 만든 그대로인 파일만 대체
        text, has_bom, eol = read(src_path)
        tree = ast.parse(text)
        lines = text.splitlines(keepends=True)

        moved_nodes, kept_nodes, imports = [], [], []
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                imports.append(node)
            elif set(defined_names(node)) & set(self.names):
                if not set(defined_names(node)) <= set(self.names):
                    self.fail(f"한 문장에 옮기지 않을 이름이 함께 정의됨: {defined_names(node)}")
                moved_nodes.append(node)
            else:
                kept_nodes.append(node)
        found = {n for node in moved_nodes for n in defined_names(node)}
        if missing := set(self.names) - found:
            self.fail(f"원본에 최상위 정의가 없음: {sorted(missing)}")

        # 옮길 줄 범위(바로 위 주석·데코레이터 포함)
        spans = []
        for node in moved_nodes:
            start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
            while start > 1 and lines[start - 2].lstrip().startswith("#"):
                start -= 1
            spans.append((start, node.end_lineno))
            first_stmt = next((n for n in tree.body if not isinstance(n, (ast.Import, ast.ImportFrom))), None)
            if node is first_stmt and start < node.lineno:
                self.log.append(f"  ! 확인 필요: 파일 머리 주석({self.src_rel.as_posix()}:{start}~{node.lineno - 1})이 함께 옮겨졌습니다. "
                                "원본 파일 전체에 대한 설명이면 원본에 되돌려 두세요.")
        chunks = []
        for i, (s, e) in enumerate(spans):
            if i:  # 원본에서 정의 사이에 있던 빈 줄 수를 유지(빈 줄이 아니면 2줄)
                between = lines[spans[i - 1][1]:s - 1]
                gap = len(between) if all(not b.strip() for b in between) else 2
                chunks.append(eol * min(gap, 2))
            chunks.append("".join(lines[s - 1:e]).rstrip("\r\n") + eol)
        moved_text = "".join(chunks).rstrip("\r\n")

        moved_uses, kept_uses = used_names(moved_nodes), used_names(kept_nodes)
        kept_defs = {n for node in kept_nodes for n in defined_names(node)}
        src_pkg, dst_pkg = self.src_mod[:-1], self.dst_mod[:-1]

        # 새 파일 import: 원본 import 중 옮긴 코드가 쓰는 것만, 새 위치 기준으로
        abs_lines, rel_lines, drop = [], [], set()
        for node in imports:
            for alias in node.names:
                bound = alias.asname or alias.name.split(".")[0]
                if bound not in moved_uses:
                    continue
                if bound not in kept_uses:
                    drop.add((node.lineno, alias.name))
                if isinstance(node, ast.Import):
                    abs_lines.append(f"import {alias_text(alias)}")
                elif node.level == 0:
                    abs_lines.append(f"from {node.module} import {alias_text(alias)}")
                else:
                    resolved = src_pkg[: len(src_pkg) - (node.level - 1)] + tuple(node.module.split(".") if node.module else ())
                    rel_lines.append(f"from {relative(dst_pkg, resolved)} import {alias_text(alias)}")
        back_refs = sorted(moved_uses & kept_defs)
        forward_refs = sorted(kept_uses & found)
        if back_refs and forward_refs:
            self.fail(f"순환 import 발생: 새 파일→원본 {back_refs}, 원본→새 파일 {forward_refs}")
        if back_refs:
            rel_lines.append(f"from {relative(dst_pkg, self.src_mod)} import {', '.join(back_refs)}")
        std_lines = [x for x in abs_lines if top_module(x) in sys.stdlib_module_names]
        third_lines = [x for x in abs_lines if x not in std_lines]
        blocks = [eol.join(self._merge(group)) for group in (std_lines, third_lines, rel_lines) if group]
        header = (eol * 2).join(blocks)
        new_file = (header + eol * 3 if header else "") + moved_text + eol

        # 원본: 옮긴 줄 삭제, 쓰지 않게 된 import 정리, 필요하면 새 파일 import 추가
        remove = {i for s, e in spans for i in range(s, e + 1)}
        forward_imp = f"from {relative(src_pkg, self.dst_mod)} import {', '.join(forward_refs)}{eol}" if forward_refs else ""
        last_import = max((n.end_lineno for n in imports), default=0)
        last_node = next((n for n in imports if n.end_lineno == last_import), None)
        if forward_imp and last_node is not None and getattr(last_node, "level", 0) == 0:
            forward_imp = eol + forward_imp  # 절대 import 묶음과 상대 import 사이 빈 줄
        out = [forward_imp] if forward_imp and last_import == 0 else []
        for idx, line in enumerate(lines, start=1):
            if idx not in remove:
                node = next((n for n in imports if n.lineno == idx), None)
                if node and any((idx, a.name) in drop for a in node.names):
                    keep = [a for a in node.names if (idx, a.name) not in drop]
                    if node.end_lineno != node.lineno:
                        if keep:
                            self.fail(f"여러 줄 import 정리는 수동으로 하세요: {self.src_rel}:{idx}")
                        remove.update(range(idx + 1, node.end_lineno + 1))  # 통째로 지우는 여러 줄 import
                    head = "import " if isinstance(node, ast.Import) else f"from {'.' * node.level}{node.module or ''} import "
                    line = head + ", ".join(alias_text(a) for a in keep) + eol if keep else ""
                out.append(line)
            if idx == last_import and forward_imp:
                out.append(forward_imp)  # 마지막 import 바로 뒤
        src_text = "".join(out)
        src_text = re.sub(r"\A(\r?\n)+", "", src_text)
        src_text = re.sub(r"(\r?\n){4,}", eol * 3, src_text).rstrip("\r\n") + eol

        self.log.append(f"  + 새 파일: {self.dst_rel.as_posix()} ({', '.join(sorted(found))})")
        self.log.append(f"  ~ 원본 정리: {self.src_rel.as_posix()}")
        return {src_path: (src_text, has_bom), dst_path: (new_file, False)}

    @staticmethod
    def _merge(stmts: list[str]) -> list[str]:
        """같은 모듈에서 가져오는 import 를 한 줄로 합칩니다."""
        merged: dict[str, list[str]] = {}
        plain = []
        for s in stmts:
            m = re.fullmatch(r"from (\S+) import (.+)", s)
            if m:
                merged.setdefault(m.group(1), []).append(m.group(2))
            elif s not in plain:
                plain.append(s)
        return plain + [f"from {mod} import {', '.join(dict.fromkeys(names))}" for mod, names in merged.items()]

    # ── 4. import 하는 쪽 갱신 ──
    def update_importers(self, skip: set[Path]) -> dict[Path, tuple[str, bool]]:
        edits = {}
        for py in self.search_root.rglob("*.py"):
            if is_skipped(py.relative_to(self.search_root)) or py in skip:
                continue
            inside = self.target in py.parents
            text, has_bom, eol = read(py)
            if not inside and not any(".".join(p) in text for p in self.prefixes):
                continue
            tree = ast.parse(text)
            lines = text.splitlines(keepends=True)
            pkg = py.relative_to(self.target).parent.parts if inside else ()
            changes = []
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom):
                    continue
                prefix = None
                if node.level == 0:
                    parts = tuple((node.module or "").split("."))
                    prefix = next((p for p in self.prefixes if parts == p + self.src_mod), None)
                    if prefix is None:
                        continue
                elif inside:
                    up = node.level - 1
                    resolved = pkg[: len(pkg) - up] + tuple(node.module.split(".") if node.module else ())
                    if up > len(pkg) or resolved != self.src_mod:
                        continue
                else:
                    continue
                moved = [a for a in node.names if a.name in self.names]
                if not moved:
                    continue
                kept = [a for a in node.names if a.name not in self.names]
                if prefix is not None:
                    new_mod = ".".join(prefix + self.dst_mod)
                    old_mod = node.module
                else:
                    new_mod = relative(pkg, self.dst_mod)
                    old_mod = "." * node.level + (node.module or "")
                indent = re.match(r"\s*", lines[node.lineno - 1]).group(0)
                stmts = []
                if kept:
                    stmts.append(f"{indent}from {old_mod} import {', '.join(alias_text(a) for a in kept)}")
                stmts.append(f"{indent}from {new_mod} import {', '.join(alias_text(a) for a in moved)}")
                changes.append((node.lineno, node.end_lineno, eol.join(stmts) + eol))
            if changes:
                for start, end, repl in sorted(changes, reverse=True):
                    lines[start - 1:end] = [repl]
                edits[py] = ("".join(lines), has_bom)
                self.log.append(f"  ~ import 갱신: {py.relative_to(self.search_root).as_posix()}")
        return edits


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="mugang-refactoring 모듈 분할")
    parser.add_argument("target")
    parser.add_argument("src")
    parser.add_argument("dst")
    parser.add_argument("names", help="쉼표로 구분한 최상위 이름")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    splitter = ModuleSplitter(target, args.src, args.dst, [n.strip() for n in args.names.split(",") if n.strip()], args.dry_run)
    files = splitter.split()
    files.update(splitter.update_importers(skip=set(files)))
    for path, (text, has_bom) in files.items():
        if path == target / splitter.dst_rel and not args.dry_run:
            current = target
            for part in splitter.dst_rel.parent.parts:
                current = current / part
                current.mkdir(exist_ok=True)
                if not (current / "__init__.py").exists():
                    (current / "__init__.py").write_text("", encoding="utf-8")
        write(path, text, has_bom, args.dry_run)
    print(("[DRY-RUN] " if args.dry_run else "") + f"분할: {args.src} → {args.dst}")
    print("\n".join(splitter.log))
    if args.dry_run:
        return 0
    print()
    return verify_report(target, "final")  # 분할 후 깨진 import·__init__.py 자동 검사


if __name__ == "__main__":
    sys.exit(main())
