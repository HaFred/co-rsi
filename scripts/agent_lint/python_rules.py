"""Custom AST and diff-scoped Python checks complementing pyproject.toml Ruff rules."""

import argparse
import ast
import builtins
import io
import logging
import re
import shutil
import subprocess
import sys
import tokenize
from pathlib import Path

_BUILTIN_EXCEPTIONS = {
    name: obj
    for name, obj in vars(builtins).items()
    if isinstance(obj, type) and issubclass(obj, BaseException)
}
_TYPE_COMPARE_OPS = (ast.Is, ast.IsNot, ast.Eq, ast.NotEq, ast.In, ast.NotIn)
_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
_NOQA_RE = re.compile(r"#\s*noqa(?::\s*([A-Za-z0-9_.,\s-]+))?", re.IGNORECASE)
_CONCISE_RE = re.compile(r"^(.+?):(\d+):(\d+):\s*(.+)$")


def _git_executable() -> str:
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git executable not found")
    return str(Path(executable).absolute())


def changed_lines(root: Path, rel: Path) -> set[int] | None:
    """Return 1-based added/modified line numbers vs HEAD, or None to check the full file."""
    git_bin = _git_executable()
    rel_str = rel.as_posix()
    status = subprocess.run(
        [git_bin, "-C", str(root), "status", "--porcelain=v1", "--", rel_str],
        capture_output=True,
        text=True,
    )
    if status.returncode != 0:
        return None
    status_line = status.stdout.splitlines()[0] if status.stdout.splitlines() else ""
    if not status_line or status_line[:2] in ("??", "A ", " A", "AM", "AD"):
        return None
    diff = subprocess.run(
        [git_bin, "-C", str(root), "diff", "-U0", "HEAD", "--", rel_str],
        capture_output=True,
        text=True,
    )
    if diff.returncode != 0:
        return None
    lines: set[int] = set()
    for line in diff.stdout.splitlines():
        match = _HUNK_RE.match(line)
        if not match:
            continue
        start = int(match.group(1))
        count = int(match.group(2)) if match.group(2) is not None else 1
        if count > 0:
            lines.update(range(start, start + count))
    return lines


def _is_suppressed(source_lines: list[str], lineno: int, rule_id: str) -> bool:
    if not (1 <= lineno <= len(source_lines)):
        return False
    match = _NOQA_RE.search(source_lines[lineno - 1])
    if not match:
        return False
    codes = match.group(1)
    if not codes:
        return True
    tokens = {tok.lower() for tok in re.split(r"[\s,]+", codes.strip()) if tok}
    return rule_id.lower() in tokens


def _line_intersects(node: ast.AST, lines: set[int] | None) -> bool:
    if lines is None:
        return True
    start = getattr(node, "lineno", 0)
    end = getattr(node, "end_lineno", start) or start
    return any(ln in lines for ln in range(start, end + 1))


def _is_single_arg_type_call(expr: ast.AST) -> bool:
    return (
        isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Name)
        and expr.func.id == "type"
        and len(expr.args) == 1
        and not expr.keywords
    )


def _check_err_09(tree: ast.AST, rel_str: str, source_lines: list[str]) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ExceptHandler) or not isinstance(node.type, ast.Tuple):
            continue
        classes = [
            (elt.id, _BUILTIN_EXCEPTIONS[elt.id])
            for elt in node.type.elts
            if isinstance(elt, ast.Name) and elt.id in _BUILTIN_EXCEPTIONS
        ]
        found_pair: tuple[str, str] | None = None
        for idx, (name_a, cls_a) in enumerate(classes):
            next_idx = idx + 1
            for name_b, cls_b in classes[next_idx:]:
                if issubclass(cls_a, cls_b):
                    found_pair = (name_a, name_b)
                    break
                if issubclass(cls_b, cls_a):
                    found_pair = (name_b, name_a)
                    break
            if found_pair is not None:
                break
        if found_pair is None or _is_suppressed(source_lines, node.lineno, "G.ERR.09"):
            continue
        child, parent = found_pair
        issues.append(
            f"{rel_str}:{node.lineno}: G.ERR.09 单个 except 禁止同时捕获父子异常（{child} 与 {parent} 重叠）"
        )
    return issues


def _check_typ_08(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare) or not _line_intersects(node, lines):
            continue
        if not any(isinstance(op, _TYPE_COMPARE_OPS) for op in node.ops):
            continue
        if not any(_is_single_arg_type_call(expr) for expr in (node.left, *node.comparators)):
            continue
        if _is_suppressed(source_lines, node.lineno, "G.TYP.08"):
            continue
        issues.append(f"{rel_str}:{node.lineno}: G.TYP.08 请使用 isinstance() 替代 type() 进行类型判断")
    return issues


def _comprehension_violation_line(node: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp) -> int | None:
    clause_count = sum(1 + len(gen.ifs) for gen in node.generators)
    if clause_count > 2:
        return node.lineno
    for gen in node.generators:
        iter_end = getattr(gen.iter, "end_lineno", None)
        if iter_end is not None and iter_end > gen.target.lineno:
            return gen.target.lineno
        for cond in gen.ifs:
            cond_end = getattr(cond, "end_lineno", None)
            if cond_end is not None and cond_end > cond.lineno:
                return cond.lineno
    return None


def _check_exp_04(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    comp_types = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    for node in ast.walk(tree):
        if not isinstance(node, comp_types) or not _line_intersects(node, lines):
            continue
        flag_line = _comprehension_violation_line(node)
        if flag_line is None or _is_suppressed(source_lines, flag_line, "G.EXP.04"):
            continue
        issues.append(f"{rel_str}:{flag_line}: G.EXP.04 推导式或生成器表达式不应超过 2 个子句或包含跨行子句")
    return issues


def _check_opr_04(tree: ast.AST, rel_str: str, source_lines: list[str]) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.NamedExpr) or _is_suppressed(source_lines, node.lineno, "G.OPR.04"):
            continue
        issues.append(f"{rel_str}:{node.lineno}: G.OPR.04 禁止使用海象运算符 :=，请改用常规赋值语句")
    return issues


def _check_fmt_04(tree: ast.AST, rel_str: str, source_text: str, source_lines: list[str]) -> list[str]:
    spans: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Slice) and node.end_lineno is not None and node.end_col_offset is not None:
            spans.append(((node.lineno, node.col_offset), (node.end_lineno, node.end_col_offset)))
    if not spans:
        return []
    tokens = list(tokenize.generate_tokens(io.StringIO(source_text).readline))
    issues: list[str] = []
    seen_lines: set[int] = set()
    for idx, tok in enumerate(tokens):
        if idx == 0 or tok.type != tokenize.OP or tok.string != ":":
            continue
        if not any(start <= tok.start < end for start, end in spans):
            continue
        prev = tokens[idx - 1]
        lineno = tok.start[0]
        if prev.end[0] != lineno or prev.end[1] >= tok.start[1] or lineno in seen_lines:
            continue
        seen_lines.add(lineno)
        if not _is_suppressed(source_lines, lineno, "G.FMT.04"):
            issues.append(f"{rel_str}:{lineno}: G.FMT.04 切片冒号前不应有空格（可先提取局部变量再切片）")
    return issues


def check_file(root: Path, rel: Path, *, diff_only: bool = False) -> list[str]:
    """Run custom AST CodeCheck rules on one Python file relative to root."""
    if rel.parts and rel.parts[0] == "tests":
        return []
    full_path = root / rel
    if not full_path.is_file() or full_path.is_symlink():
        return []
    try:
        source_text = full_path.read_text(encoding="utf-8")
        tree = ast.parse(source_text, filename=rel.as_posix())
    except (OSError, UnicodeDecodeError, SyntaxError):
        return []
    source_lines = source_text.splitlines()
    rel_str = rel.as_posix()
    lines = changed_lines(root, rel) if diff_only else None
    issues = _check_err_09(tree, rel_str, source_lines)
    issues.extend(_check_opr_04(tree, rel_str, source_lines))
    issues.extend(_check_fmt_04(tree, rel_str, source_text, source_lines))
    issues.extend(_check_typ_08(tree, rel_str, source_lines, lines))
    issues.extend(_check_exp_04(tree, rel_str, source_lines, lines))
    return issues


def check_files(root: Path, files: list[Path], *, diff_only: bool = False) -> list[str]:
    """Run custom AST CodeCheck rules across relative Python paths."""
    issues: list[str] = []
    for rel in files:
        issues.extend(check_file(root, rel, diff_only=diff_only))
    return issues


def plr6301_diagnostics(root: Path, ruff: str, files: list[Path]) -> list[str]:
    """Report Ruff PLR6301 hits only on newly added/modified non-test method lines."""
    prod_files = [rel for rel in files if rel.parts and rel.parts[0] != "tests"]
    if not prod_files:
        return []
    result = subprocess.run(
        [ruff, "check", "--no-fix", "--preview", "--select", "PLR6301", "--output-format=concise", "--", *prod_files],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return []
    cached_diff: dict[str, set[int] | None] = {}
    issues: list[str] = []
    for raw_line in result.stdout.splitlines():
        match = _CONCISE_RE.match(raw_line)
        if not match:
            continue
        file_str, line_str = match.group(1), match.group(2)
        if file_str not in cached_diff:
            cached_diff[file_str] = changed_lines(root, Path(file_str))
        diff = cached_diff[file_str]
        if diff is None or int(line_str) in diff:
            issues.append(raw_line)
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check Python files with custom CodeCheck AST rules.")
    parser.add_argument("--changed-lines", action="store_true", help="Restrict diff-scoped rules to changed lines.")
    parser.add_argument("files", nargs="+", help="Python files relative to repository root.")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    rels = [Path(item) for item in args.files]
    issues = check_files(root, rels, diff_only=args.changed_lines)
    if issues:
        logging.basicConfig(stream=sys.stdout, format="%(message)s")
        for issue in issues:
            logging.error("%s", issue)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
