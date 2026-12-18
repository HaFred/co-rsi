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
_EXACT_NUMERIC_TYPES = frozenset({"int", "float"})
_KEY_ERROR_GUARDS = frozenset({"KeyError", "LookupError", "Exception", "BaseException"})
_MAX_FUNCTION_ARGS = 10
_UPPER_CONST_RE = re.compile(r"^(_?[A-Z][A-Z0-9_]*|__[a-zA-Z0-9_]+__|_)$")
_SNAKE_FUNC_RE = re.compile(r"^(_*[a-z][a-z0-9_]*|__[a-zA-Z0-9_]+__|_)$")
_SCOPE_BOUNDARIES = (
    ast.FunctionDef,
    ast.AsyncFunctionDef,
    ast.ClassDef,
    ast.Lambda,
    ast.ListComp,
    ast.SetComp,
    ast.DictComp,
    ast.GeneratorExp,
)
_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
_NOQA_RE = re.compile(r"#\s*noqa(?::\s*([A-Za-z0-9_.,\s-]+))?", re.IGNORECASE)
_CONCISE_RE = re.compile(r"^(.+?):(\d+):(\d+):\s*(.+)$")


def _git_executable() -> str:
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git executable not found")
    return str(Path(executable).absolute())


def _parse_diff_lines(diff_stdout: str) -> set[int]:
    lines: set[int] = set()
    for line in diff_stdout.splitlines():
        match = _HUNK_RE.match(line)
        if not match:
            continue
        start = int(match.group(1))
        count = int(match.group(2)) if match.group(2) is not None else 1
        if count > 0:
            lines.update(range(start, start + count))
    return lines


def changed_lines(root: Path, rel: Path, *, base: str = "HEAD") -> set[int] | None:
    """Return 1-based added/modified line numbers vs base ref, or None to check the full file."""
    git_bin = _git_executable()
    rel_str = rel.as_posix()
    if base == "HEAD":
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
    else:
        exists_in_base = subprocess.run(
            [git_bin, "-C", str(root), "cat-file", "-e", f"{base}:{rel_str}"],
            capture_output=True,
            text=True,
        )
        if exists_in_base.returncode != 0:
            return None
    diff = subprocess.run(
        [git_bin, "-C", str(root), "diff", "-U0", base, "--", rel_str],
        capture_output=True,
        text=True,
    )
    if diff.returncode != 0:
        return None
    return _parse_diff_lines(diff.stdout)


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


def _is_exact_numeric_type(expr: ast.AST) -> bool:
    if isinstance(expr, ast.Name) and expr.id in _EXACT_NUMERIC_TYPES:
        return True
    if isinstance(expr, (ast.Tuple, ast.List, ast.Set)) and expr.elts:
        return all(isinstance(elt, ast.Name) and elt.id in _EXACT_NUMERIC_TYPES for elt in expr.elts)
    return False


def _is_allowed_exact_type_check(node: ast.Compare) -> bool:
    if len(node.ops) != 1 or len(node.comparators) != 1:
        return False
    op = node.ops[0]
    left, right = node.left, node.comparators[0]
    if _is_single_arg_type_call(left) and _is_single_arg_type_call(right):
        return True
    if isinstance(op, (ast.Eq, ast.NotEq)):
        return False
    target = right if _is_single_arg_type_call(left) else left
    return _is_exact_numeric_type(target)


def _check_typ_08(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare) or not _line_intersects(node, lines):
            continue
        if not any(isinstance(op, _TYPE_COMPARE_OPS) for op in node.ops):
            continue
        if not any(_is_single_arg_type_call(expr) for expr in (node.left, *node.comparators)):
            continue
        if _is_allowed_exact_type_check(node):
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


def _is_literal_constant(expr: ast.AST | None) -> bool:
    if expr is None:
        return False
    if isinstance(expr, ast.Constant):
        return True
    if isinstance(expr, ast.UnaryOp):
        return _is_literal_constant(expr.operand)
    return False


def _check_nam_01_const(tree: ast.Module, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    for stmt in tree.body:
        if not _line_intersects(stmt, lines):
            continue
        targets: list[ast.AST] = []
        if isinstance(stmt, ast.Assign) and _is_literal_constant(stmt.value):
            targets = list(stmt.targets)
        elif isinstance(stmt, ast.AnnAssign) and _is_literal_constant(stmt.value):
            targets = [stmt.target]
        for target in targets:
            if not isinstance(target, ast.Name) or _UPPER_CONST_RE.match(target.id):
                continue
            if _is_suppressed(source_lines, target.lineno, "G.NAM.01"):
                continue
            issues.append(f"{rel_str}:{target.lineno}: G.NAM.01 模块级常量 '{target.id}' 应使用 UPPER_CASE 命名")
    return issues


def _is_ignored_var_name(name: str) -> bool:
    return name == "_" or (name.startswith("__") and name.endswith("__"))


def _record_binding(bindings: dict[str, int], name: str, lineno: int) -> None:
    if not _is_ignored_var_name(name) and name not in bindings:
        bindings[name] = lineno


def _collect_target_bindings(target: ast.AST, bindings: dict[str, int]) -> None:
    if isinstance(target, ast.Name):
        _record_binding(bindings, target.id, target.lineno)
        return
    if isinstance(target, ast.Starred):
        _collect_target_bindings(target.value, bindings)
        return
    if isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            _collect_target_bindings(elt, bindings)


def _collect_import_bindings(stmt: ast.Import | ast.ImportFrom, bindings: dict[str, int]) -> None:
    for alias in stmt.names:
        bound_name = alias.asname or alias.name.split(".")[0]
        if bound_name != "*":
            lineno = getattr(alias, "lineno", stmt.lineno)
            _record_binding(bindings, bound_name, lineno)


def _collect_stmt_binding(stmt: ast.AST, bindings: dict[str, int]) -> None:
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        _collect_import_bindings(stmt, bindings)
    elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        _record_binding(bindings, stmt.name, stmt.lineno)
    elif isinstance(stmt, ast.Assign):
        for target in stmt.targets:
            _collect_target_bindings(target, bindings)
    elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
        _collect_target_bindings(stmt.target, bindings)
    elif isinstance(stmt, (ast.For, ast.AsyncFor)):
        _collect_target_bindings(stmt.target, bindings)
    elif isinstance(stmt, (ast.With, ast.AsyncWith)):
        for item in stmt.items:
            if item.optional_vars is not None:
                _collect_target_bindings(item.optional_vars, bindings)
    elif isinstance(stmt, ast.ExceptHandler) and stmt.name:
        _record_binding(bindings, stmt.name, stmt.lineno)


def _collect_module_bindings(tree: ast.Module) -> dict[str, int]:
    bindings: dict[str, int] = {}
    for stmt in tree.body:
        _collect_stmt_binding(stmt, bindings)
    return bindings


def _walk_scope_nodes(body: list[ast.stmt]):
    stack: list[ast.AST] = list(reversed(body))
    while stack:
        node = stack.pop()
        yield node
        if isinstance(node, _SCOPE_BOUNDARIES):
            continue
        children = list(ast.iter_child_nodes(node))
        stack.extend(reversed(children))


def _collect_arg_bindings(args: ast.arguments, bindings: dict[str, int]) -> None:
    all_args = [*args.posonlyargs, *args.args, *args.kwonlyargs]
    if args.vararg is not None:
        all_args.append(args.vararg)
    if args.kwarg is not None:
        all_args.append(args.kwarg)
    for arg in all_args:
        _record_binding(bindings, arg.arg, arg.lineno)


def _inspect_function_scope(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    outer_bindings: dict[str, int],
    rel_str: str,
    source_lines: list[str],
    lines: set[int] | None,
    issues: list[str],
) -> None:
    exempt: set[str] = set()
    local_bindings: dict[str, int] = {}
    _collect_arg_bindings(fn.args, local_bindings)
    nested_nodes: list[ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef] = []
    for node in _walk_scope_nodes(fn.body):
        if isinstance(node, (ast.Global, ast.Nonlocal)):
            exempt.update(node.names)
        else:
            _collect_stmt_binding(node, local_bindings)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            nested_nodes.append(node)
    for name, lineno in local_bindings.items():
        if name in exempt or name not in outer_bindings:
            continue
        if lines is not None and lineno not in lines:
            continue
        if _is_suppressed(source_lines, lineno, "G.VAR.03"):
            continue
        outer_line = outer_bindings[name]
        issues.append(
            f"{rel_str}:{lineno}: G.VAR.03 禁止覆盖外部作用域中的标识符 '{name}'（外部定义在第 {outer_line} 行）"
        )
    for nested in nested_nodes:
        _inspect_nested_scope(nested, outer_bindings, rel_str, source_lines, lines, issues)


def _inspect_nested_scope(
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
    outer_bindings: dict[str, int],
    rel_str: str,
    source_lines: list[str],
    lines: set[int] | None,
    issues: list[str],
) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        _inspect_function_scope(node, outer_bindings, rel_str, source_lines, lines, issues)
        return
    for stmt in node.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            _inspect_nested_scope(stmt, outer_bindings, rel_str, source_lines, lines, issues)


def _check_var_03(tree: ast.Module, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    outer_bindings = _collect_module_bindings(tree)
    issues: list[str] = []
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            _inspect_nested_scope(stmt, outer_bindings, rel_str, source_lines, lines, issues)
    return issues


def _handler_catches_builtin_base(handler: ast.ExceptHandler) -> bool:
    if handler.type is None:
        return True
    if isinstance(handler.type, ast.Name):
        return handler.type.id in _BUILTIN_EXCEPTIONS
    if isinstance(handler.type, ast.Tuple):
        return any(isinstance(elt, ast.Name) and elt.id in _BUILTIN_EXCEPTIONS for elt in handler.type.elts)
    return False


def _is_bare_reraise_handler(handler: ast.ExceptHandler) -> bool:
    return len(handler.body) == 1 and isinstance(handler.body[0], ast.Raise) and handler.body[0].exc is None


def _check_err_13(tree: ast.AST, rel_str: str, source_lines: list[str]) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        for idx, handler in enumerate(node.handlers):
            if not _is_bare_reraise_handler(handler):
                continue
            next_idx = idx + 1
            later = node.handlers[next_idx:]
            if any(_handler_catches_builtin_base(other) for other in later):
                continue
            if _is_suppressed(source_lines, handler.lineno, "G.ERR.13"):
                continue
            issues.append(
                f"{rel_str}:{handler.lineno}: G.ERR.13 捕获异常后避免直接重新抛出（除非紧跟更宽泛父类 except 守卫）"
            )
    return issues


def _function_signature_intersects(fn: ast.FunctionDef | ast.AsyncFunctionDef, lines: set[int] | None) -> bool:
    if lines is None:
        return True
    end_line = fn.body[0].lineno - 1 if fn.body else (fn.end_lineno or fn.lineno)
    sig_end = max(fn.lineno, end_line)
    return any(ln in lines for ln in range(fn.lineno, sig_end + 1))


def _check_fnm_03(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        arg_count = len(node.args.posonlyargs) + len(node.args.args)
        if arg_count <= _MAX_FUNCTION_ARGS or not _function_signature_intersects(node, lines):
            continue
        if _is_suppressed(source_lines, node.lineno, "G.FNM.03"):
            continue
        issues.append(
            f"{rel_str}:{node.lineno}: G.FNM.03 函数 '{node.name}' 参数过多（{arg_count}/{_MAX_FUNCTION_ARGS}），"
            "建议通过 dataclass/namedtuple 封装"
        )
    return issues


def _is_plain_dict_init(expr: ast.AST | None) -> bool:
    if isinstance(expr, (ast.Dict, ast.DictComp)):
        return True
    return isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "dict"


def _catches_key_error(handlers: list[ast.ExceptHandler]) -> bool:
    for handler in handlers:
        if handler.type is None:
            return True
        if isinstance(handler.type, ast.Name) and handler.type.id in _KEY_ERROR_GUARDS:
            return True
        if isinstance(handler.type, ast.Tuple):
            if any(isinstance(elt, ast.Name) and elt.id in _KEY_ERROR_GUARDS for elt in handler.type.elts):
                return True
    return False


def _collect_local_plain_dicts(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, int]:
    dicts: dict[str, int] = {}
    for node in _walk_scope_nodes(fn.body):
        if isinstance(node, ast.Assign) and _is_plain_dict_init(node.value):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id not in dicts:
                    dicts[target.id] = node.lineno
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if _is_plain_dict_init(node.value) and node.target.id not in dicts:
                dicts[node.target.id] = node.lineno
    return dicts


def _has_dict_key_guard(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    dict_name: str,
    key_src: str,
    before_line: int,
) -> bool:
    for node in _walk_scope_nodes(fn.body):
        if getattr(node, "lineno", 0) > before_line:
            continue
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], (ast.In, ast.NotIn)):
            comp = node.comparators[0]
            if isinstance(comp, ast.Name) and comp.id == dict_name and ast.unparse(node.left) == key_src:
                return True
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            target = node.value
            if isinstance(target, ast.Name) and target.id == dict_name and ast.unparse(node.slice) == key_src:
                return True
    return False


def _visit_typ_07_body(
    stmts: list[ast.stmt],
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    local_dicts: dict[str, int],
    *,
    guarded: bool,
    rel_str: str,
    source_lines: list[str],
    lines: set[int] | None,
    issues: list[str],
) -> None:
    stack: list[tuple[ast.AST, bool]] = [(stmt, guarded) for stmt in reversed(stmts)]
    while stack:
        node, is_guarded = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, ast.Try):
            in_try = is_guarded or _catches_key_error(node.handlers)
            for stmt in reversed(node.finalbody):
                stack.append((stmt, is_guarded))
            for stmt in reversed(node.orelse):
                stack.append((stmt, is_guarded))
            for handler in reversed(node.handlers):
                stack.append((handler, is_guarded))
            for stmt in reversed(node.body):
                stack.append((stmt, in_try))
            continue
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load) and not is_guarded:
            if isinstance(node.value, ast.Name) and node.value.id in local_dicts:
                dict_name = node.value.id
                is_dynamic = not isinstance(node.slice, ast.Constant)
                is_after_init = node.lineno > local_dicts[dict_name]
                in_diff = lines is None or node.lineno in lines
                if is_dynamic and is_after_init and in_diff:
                    key_src = ast.unparse(node.slice)
                    if not _has_dict_key_guard(fn, dict_name, key_src, node.lineno):
                        if not _is_suppressed(source_lines, node.lineno, "G.TYP.07"):
                            issues.append(
                                f"{rel_str}:{node.lineno}: G.TYP.07 字典 '{dict_name}[{key_src}]' 取值"
                                "请优先使用 .get() 或捕获 KeyError"
                            )
        for child in reversed(list(ast.iter_child_nodes(node))):
            stack.append((child, is_guarded))


def _check_typ_07(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        local_dicts = _collect_local_plain_dicts(node)
        if not local_dicts:
            continue
        _visit_typ_07_body(
            node.body,
            node,
            local_dicts,
            guarded=False,
            rel_str=rel_str,
            source_lines=source_lines,
            lines=lines,
            issues=issues,
        )
    return issues


def _check_nam_01_func(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if _SNAKE_FUNC_RE.match(node.name):
            continue
        if lines is not None and node.lineno not in lines:
            continue
        if _is_suppressed(source_lines, node.lineno, "G.NAM.01"):
            continue
        issues.append(
            f"{rel_str}:{node.lineno}: G.NAM.01 函数/方法名 '{node.name}' 应使用 snake_case"
            "（# noqa: N802 无法屏蔽上游 CodeCheck，HTTP Handler 请改用类属性赋值或动态映射绑定）"
        )
    return issues


def _iter_nested_classes(tree: ast.AST):
    for outer in ast.walk(tree):
        if not isinstance(outer, ast.ClassDef):
            continue
        for inner in ast.walk(outer):
            if inner is not outer and isinstance(inner, ast.ClassDef):
                yield inner


def _check_cls_11_nested(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    seen: set[tuple[int, int]] = set()
    for inner in _iter_nested_classes(tree):
        for attr in ast.walk(inner):
            if not isinstance(attr, ast.Attribute):
                continue
            if not attr.attr.startswith("_") or attr.attr.startswith("__"):
                continue
            if not isinstance(attr.value, ast.Name) or attr.value.id in ("self", "cls"):
                continue
            if not _line_intersects(attr, lines):
                continue
            pos = (attr.lineno, attr.col_offset)
            if pos in seen:
                continue
            seen.add(pos)
            if _is_suppressed(source_lines, attr.lineno, "G.CLS.11") or _is_suppressed(
                source_lines, attr.lineno, "SLF001"
            ):
                continue
            issues.append(
                f"{rel_str}:{attr.lineno}: G.CLS.11 嵌套类内避免通过外部变量 '{attr.value.id}.{attr.attr}' "
                "访问受保护成员（请改为公开方法或提前绑定）"
            )
    return issues


def _has_path_sep_concat(node: ast.BinOp) -> bool:
    if isinstance(node.right, ast.Constant) and isinstance(node.right.value, str):
        if len(node.right.value) > 1 and node.right.value.startswith(("/", "\\")):
            return True
    if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
        if len(node.left.value) > 1 and node.left.value.endswith(("/", "\\")):
            return True
    return False


def _check_fio_05(tree: ast.AST, rel_str: str, source_lines: list[str], lines: set[int] | None) -> list[str]:
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.BinOp) or not isinstance(node.op, ast.Add) or not _line_intersects(node, lines):
            continue
        if not _has_path_sep_concat(node) or _is_suppressed(source_lines, node.lineno, "G.FIO.05"):
            continue
        issues.append(
            f"{rel_str}:{node.lineno}: G.FIO.05 避免用 '+' 直接拼接含路径分隔符的字符串"
            "（文件路径用 Path/os.path.join，URL 用 f-string 或 urljoin）"
        )
    return issues


def check_file(root: Path, rel: Path, *, diff_only: bool = False, base: str = "HEAD") -> list[str]:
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
    lines = changed_lines(root, rel, base=base) if diff_only else None
    issues = _check_err_09(tree, rel_str, source_lines)
    issues.extend(_check_err_13(tree, rel_str, source_lines))
    issues.extend(_check_opr_04(tree, rel_str, source_lines))
    issues.extend(_check_fmt_04(tree, rel_str, source_text, source_lines))
    issues.extend(_check_fnm_03(tree, rel_str, source_lines, lines))
    issues.extend(_check_typ_07(tree, rel_str, source_lines, lines))
    issues.extend(_check_typ_08(tree, rel_str, source_lines, lines))
    issues.extend(_check_exp_04(tree, rel_str, source_lines, lines))
    issues.extend(_check_nam_01_const(tree, rel_str, source_lines, lines))
    issues.extend(_check_nam_01_func(tree, rel_str, source_lines, lines))
    issues.extend(_check_cls_11_nested(tree, rel_str, source_lines, lines))
    issues.extend(_check_fio_05(tree, rel_str, source_lines, lines))
    issues.extend(_check_var_03(tree, rel_str, source_lines, lines))
    return issues


def check_files(root: Path, files: list[Path], *, diff_only: bool = False, base: str = "HEAD") -> list[str]:
    """Run custom AST CodeCheck rules across relative Python paths."""
    issues: list[str] = []
    for rel in files:
        issues.extend(check_file(root, rel, diff_only=diff_only, base=base))
    return issues


def _find_ruff() -> str | None:
    sibling = Path(sys.executable).with_name("ruff")
    if sibling.is_file():
        return str(sibling)
    return shutil.which("ruff")


def plr6301_diagnostics(
    root: Path,
    ruff: str,
    files: list[Path],
    *,
    diff_only: bool = True,
    base: str = "HEAD",
) -> list[str]:
    """Report Ruff PLR6301 hits on non-test method lines (diff-scoped by default)."""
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
        if not diff_only:
            issues.append(raw_line)
            continue
        file_str, line_str = match.group(1), match.group(2)
        if file_str not in cached_diff:
            cached_diff[file_str] = changed_lines(root, Path(file_str), base=base)
        diff = cached_diff[file_str]
        if diff is None or int(line_str) in diff:
            issues.append(raw_line)
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check Python files with custom CodeCheck AST rules.")
    parser.add_argument("--changed-lines", action="store_true", help="Restrict diff-scoped rules to changed lines.")
    parser.add_argument("--base", default="HEAD", help="Base git ref used with --changed-lines (default: HEAD).")
    parser.add_argument("files", nargs="+", help="Python files relative to repository root.")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    rels = [Path(item) for item in args.files]
    issues = check_files(root, rels, diff_only=args.changed_lines, base=args.base)
    ruff = _find_ruff()
    if ruff:
        issues.extend(plr6301_diagnostics(root, ruff, rels, diff_only=args.changed_lines, base=args.base))
    if issues:
        logging.basicConfig(stream=sys.stdout, format="%(message)s")
        for issue in issues:
            logging.error("%s", issue)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
