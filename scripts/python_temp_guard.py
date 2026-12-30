#!/usr/bin/env python3
"""Fail-closed AST exemptions for safe tempfile cleanups and read-only __import__('os').

Pure Python >= 3.8 standard library only.
"""

import ast
import os
import re
import sys
from typing import Dict, List, Optional, Set, Tuple

_SAFE_OS_PATH_ATTRS = frozenset({
    "getmtime", "getctime", "getatime", "getsize", "exists", "isfile", "isdir", "islink", "isabs", "join",
    "basename", "dirname", "abspath", "realpath", "relpath", "splitext", "split", "normpath", "commonpath", "expanduser",
})
_SAFE_TEMP_ROOT_RE = re.compile(r"^(?:/private)?(?:/var)?/tmp(?:/|\Z)")
_OS_MODULES = frozenset({"os", "posix", "nt"})
_DANGER_CALL_NAMES = frozenset({"unlink", "remove", "rmdir", "removedirs", "rmtree", "eval", "exec", "system", "popen"})
_BANNED_IMPORT_ROOTS = frozenset({"operator", "importlib", "gc", "types", "inspect", "ctypes", "builtins", "__builtins__", "mock", "_thread", "threading", "multiprocessing", "signal", "atexit", "codecs", "pickle", "marshal", "subprocess", "asyncio"})
_ALLOWED_IMPORT_ROOTS = frozenset({
    "abc", "argparse", "array", "base64", "binascii", "bisect", "bz2", "collections", "contextlib", "copy", "csv",
    "dataclasses", "datetime", "decimal", "difflib", "enum", "errno", "fnmatch", "fractions", "functools", "genericpath", "glob", "gzip",
    "hashlib", "heapq", "hmac", "io", "itertools", "json", "lzma", "math", "nt", "ntpath", "numbers", "os", "pathlib", "platform",
    "posix", "posixpath", "pprint", "queue", "re", "shlex", "shutil", "stat", "string", "struct", "sys", "tempfile",
    "textwrap", "time", "typing", "unittest", "urllib", "uuid", "warnings", "zlib",
}) - _BANNED_IMPORT_ROOTS
_FORBIDDEN_NAMES = frozenset({
    "eval", "exec", "globals", "locals", "vars", "setattr", "delattr", "putenv", "setenv", "modules", "_getframe", "currentframe",
    "f_globals", "f_locals", "f_builtins", "symlink", "link", "__builtins__", "builtins", "mock", "patch", "rename", "renames", "replace", "move",
    "symlink_to", "hardlink_to", "link_to", "environb", "__globals__", "__closure__", "cell_contents", "gi_frame", "cr_frame", "ag_frame", "tb_frame", "f_back", "attrgetter", "methodcaller",
    "itemgetter", "setitem", "delitem", "reload", "get_referents", "get_objects", "__subclasses__", "__class__", "__bases__", "__mro__",
    "system", "popen", "subprocess", "posix_spawn", "posix_spawnp", "fork", "forkpty", "execv", "execve", "execl", "execle", "execlp", "execlpe", "execvp", "execvpe",
    "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe", "kill", "killpg", "create_subprocess_exec", "create_subprocess_shell",
})
_FORBIDDEN_ATTRS = _FORBIDDEN_NAMES | frozenset({"__setattr__", "__delattr__", "__dict__", "__getattribute__"})
_FORBIDDEN_ALIAS_NAMES = _FORBIDDEN_NAMES | frozenset({"environ", "getattr", "__getattribute__", "__import__"})
_ENV_SAFE_METHODS = frozenset({"get", "copy", "items", "keys", "values"})
_PROTECTED_MOD_KEYS = _ALLOWED_IMPORT_ROOTS | _BANNED_IMPORT_ROOTS | frozenset(getattr(sys, "stdlib_module_names", ())) | frozenset(sys.builtin_module_names) | frozenset({"__main__", "sitecustomize", "usercustomize"})
_SENSITIVE_IMPORT_ROOTS = _OS_MODULES | frozenset({"shutil", "tempfile", "sys", "subprocess", "builtins", "__builtins__"})
_BAD_GETATTR_ATTRS = _FORBIDDEN_ATTRS | _PROTECTED_MOD_KEYS | _DANGER_CALL_NAMES | frozenset({"tempdir", "mkdtemp", "mkstemp", "NamedTemporaryFile", "TemporaryDirectory", "environ", "__import__", "getattr"})
_GETATTR_BAD_TARGETS = frozenset({"object", "type"})
_FACTORY_IDX = {"mkdtemp": (0, 1, 2), "mkstemp": (0, 1, 2), "NamedTemporaryFile": (4, 5, 6)}
_SAFE_TF_METHODS = frozenset({"write", "writelines", "flush", "close", "read", "readline", "readlines", "seek", "tell", "truncate", "fileno"})
_SKIP_SCOPE_TYPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
_MATCH_BIND_TYPES = frozenset({"MatchAs", "MatchStar", "MatchMapping"})
_MOD_ROOT_KEYS = {"tempfile": "tf", "shutil": "shutil", "json": "json", "sys": "sys"}
_cstr = lambda n: n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None  # noqa: E731
_cbool = lambda n: isinstance(n, ast.Constant) and isinstance(n.value, bool)  # noqa: E731
_no_star = lambda c: not any(isinstance(a, ast.Starred) for a in c.args) and not any(k.arg is None for k in c.keywords)  # noqa: E731
_is_env_node = lambda n: (isinstance(n, ast.Name) and n.id == "environ") or (isinstance(n, ast.Attribute) and n.attr == "environ")  # noqa: E731


def _ok_tgt(expr: ast.AST, paths: Set[str], tfs: Set[str]) -> bool:
    return (isinstance(expr, ast.Name) and expr.id in paths) or (isinstance(expr, ast.Attribute) and expr.attr == "name" and isinstance(expr.value, ast.Name) and expr.value.id in tfs)


def _add_count(counts: Dict[str, int], name: Optional[str]) -> None:
    if isinstance(name, str) and name:
        counts[name] = counts.get(name, 0) + 1


def _record_names(tgt: ast.AST, out: Dict[str, int]) -> None:
    if isinstance(tgt, ast.Name):
        out[tgt.id] = out.get(tgt.id, 0) + 1
    elif isinstance(tgt, (ast.Tuple, ast.List)):
        for el in tgt.elts:
            _record_names(el, out)
    elif isinstance(tgt, ast.Starred):
        _record_names(tgt.value, out)


def _record_binds(n: ast.AST, counts: Dict[str, int]) -> None:
    if isinstance(n, (ast.Assign, ast.Delete)):
        for t in n.targets:
            _record_names(t, counts)
        return
    if isinstance(n, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr, ast.For, ast.AsyncFor, ast.comprehension)):
        _record_names(n.target, counts)
        return
    if isinstance(n, ast.withitem) and n.optional_vars is not None:
        _record_names(n.optional_vars, counts)
        return
    if isinstance(n, (ast.ExceptHandler, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        _add_count(counts, n.name)
        return
    if isinstance(n, (ast.Import, ast.ImportFrom)):
        for a in n.names:
            _add_count(counts, (a.asname or a.name.split(".")[0]) if a.name != "*" else None)
    elif type(n).__name__ in _MATCH_BIND_TYPES:
        _add_count(counts, getattr(n, "name", None))
        _add_count(counts, getattr(n, "rest", None))


def _is_bare_os_imp(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "__import__" and len(node.args) == 1 and not node.keywords and _cstr(node.args[0]) == "os"


def _safe_opt(expr: Optional[ast.AST], is_dir: bool) -> bool:
    if expr is None or (isinstance(expr, ast.Constant) and expr.value is None):
        return True
    v = _cstr(expr)
    if v is None or any(c in v for c in ("\x00", "\n", "\r")):
        return False
    return (".." not in v.split("/") and bool(_SAFE_TEMP_ROOT_RE.match(v)) and bool(_SAFE_TEMP_ROOT_RE.match(os.path.realpath(v)))) if is_dir else not any(b in v for b in ("/", "\\", ".."))


def _safe_args(call: ast.Call, kind: str) -> bool:
    if not _no_star(call):
        return False
    if kind == "os":
        return len(call.args) == 1 and not call.keywords
    kw_nm, max_p = ("ignore_errors", 2) if kind == "rmtree" else ("missing_ok", 1)
    pos_ok = len(call.args) <= max_p and (len(call.args) < max_p or _cbool(call.args[max_p - 1])) and (kind != "rmtree" or len(call.args) >= 1)
    return pos_ok and all(k.arg == kw_nm and _cbool(k.value) for k in call.keywords)


def _is_bad_import_from(n: ast.ImportFrom) -> bool:
    if n.level > 0 or not n.module or any(a.name == "*" for a in n.names):
        return True
    parts = n.module.split(".")
    if parts[0] not in _ALLOWED_IMPORT_ROOTS or parts[0] in _BANNED_IMPORT_ROOTS:
        return True
    return parts[0] == "unittest" and ("mock" in parts[1:] or any(a.name == "mock" for a in n.names))


def _is_bad_import_stmt(n: ast.Import) -> bool:
    return any(a.name.split(".")[0] not in _ALLOWED_IMPORT_ROOTS or a.name == "unittest.mock" or a.name.startswith("unittest.mock.") for a in n.names)


class _TempSafeAudit:
    """Fail-closed per-scope prover for tempfile cleanups and read-only __import__('os')."""

    def __init__(self, tree: ast.AST) -> None:
        self.tree = tree
        self.parents = {id(ch): n for n in ast.walk(tree) for ch in ast.iter_child_nodes(n)}
        self.mods: Dict[str, Set[str]] = {"tf": set(), "os": set(), "shutil": set(), "json": set(), "sys": set()}
        self.tf_fns: Dict[str, str] = {}
        self.path_cls: Set[str] = set()
        self.json_dumps: Set[str] = set()
        self.bad_binds: Set[str] = set()
        self.all_binds: Set[str] = set()
        self.has_import_conflict = False
        self.has_attr_mutation = False
        self._init_imports()

    def _alias_bad(self, n: ast.AST) -> bool:
        if isinstance(n, ast.ImportFrom):
            return _is_bad_import_from(n)
        if isinstance(n, ast.Import):
            return _is_bad_import_stmt(n)
        if not isinstance(n, ast.alias):
            return False
        return bool(set(n.name.split(".")) & _FORBIDDEN_ALIAS_NAMES) or (n.asname in _FORBIDDEN_ALIAS_NAMES)

    def _env_bad(self, n: ast.AST) -> bool:
        if isinstance(n, ast.Attribute) and (isinstance(n.ctx, (ast.Store, ast.Del)) or not (isinstance(n.value, ast.Name) and n.value.id in self.mods["os"])):
            return True
        p = self.parents.get(id(n))
        if isinstance(p, ast.Subscript):
            return not isinstance(p.ctx, ast.Load) or p.value is not n
        if isinstance(p, ast.Attribute):
            grand = self.parents.get(id(p))
            return p.attr not in _ENV_SAFE_METHODS or not (isinstance(grand, ast.Call) and grand.func is p)
        return True

    def _getattr_bad(self, n: ast.Name) -> bool:
        p = self.parents.get(id(n))
        if not (isinstance(n.ctx, ast.Load) and isinstance(p, ast.Call) and p.func is n):
            return True
        if not _no_star(p) or len(p.args) < 2:
            return True
        tgt, attr = p.args[0], _cstr(p.args[1])
        if attr is None or attr in _BAD_GETATTR_ATTRS or not isinstance(tgt, ast.Name):
            return True
        protected = set(_PROTECTED_MOD_KEYS) | _GETATTR_BAD_TARGETS | set(self.tf_fns) | self.path_cls | self.json_dumps
        for vals in self.mods.values():
            protected.update(vals)
        return tgt.id in protected

    def _name_disqualifies(self, n: ast.Name) -> bool:
        if n.id in _FORBIDDEN_NAMES or (n.id == "getattr" and self._getattr_bad(n)):
            return True
        p = self.parents.get(id(n))
        return n.id == "__import__" and not (isinstance(n.ctx, ast.Load) and isinstance(p, ast.Call) and p.func is n and _is_bare_os_imp(p))

    def _node_disqualifies(self, n: ast.AST) -> bool:
        if self._alias_bad(n) or (isinstance(n, ast.Name) and self._name_disqualifies(n)):
            return True
        if isinstance(n, ast.Attribute) and n.attr in _FORBIDDEN_ATTRS:
            return True
        return (_is_env_node(n) and self._env_bad(n)) or (isinstance(n, (ast.Global, ast.Nonlocal)) and "__import__" in n.names)

    def _has_disqualifier(self) -> bool:
        bad_names = _FORBIDDEN_NAMES | {"__import__", "getattr", "__getattribute__", "environ"}
        return self.has_attr_mutation or self.has_import_conflict or bool(self.all_binds & bad_names) or any(self._node_disqualifies(n) for n in ast.walk(self.tree))

    def _has_os_imp_disqualifier(self) -> bool:
        if self._has_disqualifier():
            return True
        for n in ast.walk(self.tree):
            if (isinstance(n, ast.Name) and n.id in _DANGER_CALL_NAMES) or (isinstance(n, ast.alias) and (n.name in _DANGER_CALL_NAMES or n.asname in _DANGER_CALL_NAMES)):
                return True
            if isinstance(n, ast.Attribute) and n.attr in _DANGER_CALL_NAMES:
                p = self.parents.get(id(n))
                if not (isinstance(n.ctx, ast.Load) and isinstance(p, ast.Call) and p.func is n):
                    return True
        return False

    def collect_os_imp_calls(self) -> Set[int]:
        if self._has_os_imp_disqualifier():
            return set()
        safe: Set[int] = set()
        for n in ast.walk(self.tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
                continue
            own, attr = n.func.value, n.func.attr
            if attr == "listdir" and _is_bare_os_imp(own):
                safe.add(id(own))
            elif attr in _SAFE_OS_PATH_ATTRS and isinstance(own, ast.Attribute) and own.attr == "path" and _is_bare_os_imp(own.value):
                safe.add(id(own.value))
        return safe

    def _safe_factory(self, node: ast.AST, expected: Tuple[str, ...]) -> bool:
        if not isinstance(node, ast.Call) or not _no_star(node):
            return False
        fn = node.func
        kind = fn.attr if (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in self.mods["tf"]) else (self.tf_fns.get(fn.id) if isinstance(fn, ast.Name) else None)
        if kind not in expected:
            return False
        s_i, p_i, d_i = _FACTORY_IDX[kind]
        kw = {k.arg: k.value for k in node.keywords}
        arg = lambda i: node.args[i] if len(node.args) > i else None  # noqa: E731
        return _safe_opt(kw.get("dir", arg(d_i)), True) and _safe_opt(kw.get("suffix", arg(s_i)), False) and _safe_opt(kw.get("prefix", arg(p_i)), False)

    def _record_from_alias(self, mod: str, name: str, bound: str) -> None:
        if mod == "tempfile" and name in _FACTORY_IDX:
            self.tf_fns[bound] = name
        elif (mod, name) in {("pathlib", "Path"), ("json", "dump")}:
            (self.path_cls if mod == "pathlib" else self.json_dumps).add(bound)

    def _track_from(self, node: ast.ImportFrom, seen: Dict[str, str], sens_bound: Set[str]) -> None:
        if node.level > 0 or not node.module:
            return
        mod = node.module.split(".")[0]
        for a in node.names:
            if a.name == "*":
                continue
            bound, tag = (a.asname or a.name), f"from:{mod}:{a.name}"
            self.all_binds.update((bound, a.name) if a.asname else (bound,))
            self.bad_binds.add(bound) if seen.setdefault(bound, tag) != tag else None
            sens_bound.add(bound) if mod in _SENSITIVE_IMPORT_ROOTS else None
            self._record_from_alias(mod, a.name, bound)

    def _track_import(self, node: ast.AST, seen: Dict[str, str], sens_bound: Set[str]) -> None:
        if isinstance(node, ast.ImportFrom):
            self._track_from(node, seen, sens_bound)
            return
        if not isinstance(node, ast.Import):
            return
        for a in node.names:
            root, bound = a.name.split(".")[0], (a.asname or a.name.split(".")[0])
            self.all_binds.update((bound, a.name, root) if a.asname else (bound, root))
            self.bad_binds.add(bound) if seen.setdefault(bound, f"imp:{root}") != f"imp:{root}" else None
            key = "os" if root in _OS_MODULES else _MOD_ROOT_KEYS.get(root)
            if key:
                sens_bound.add(bound)
                self.mods[key].add(bound) if a.name == root else None

    def _init_imports(self) -> None:
        seen: Dict[str, str] = {}
        sens_bound: Set[str] = set()
        for n in ast.walk(self.tree):
            self._track_import(n, seen, sens_bound)
            if isinstance(n, ast.arg):
                self.bad_binds.add(n.arg)
                self.all_binds.add(n.arg)
            elif isinstance(n, ast.Attribute) and isinstance(n.ctx, (ast.Store, ast.Del)):
                self.has_attr_mutation = True
            elif not isinstance(n, (ast.Import, ast.ImportFrom)):
                tmp: Dict[str, int] = {}
                _record_binds(n, tmp)
                self.bad_binds.update(tmp)
                self.all_binds.update(tmp)
        self.has_import_conflict = bool(sens_bound & self.bad_binds)
        for s in list(self.mods.values()) + [self.path_cls, self.json_dumps]:
            s.difference_update(self.bad_binds)
        self.tf_fns = {k: v for k, v in self.tf_fns.items() if k not in self.bad_binds}

    def _is_json_dump(self, node: ast.Name, p: Optional[ast.AST]) -> bool:
        if not (isinstance(p, ast.Call) and len(p.args) >= 2 and p.args[1] is node):
            return False
        fn = p.func
        return (isinstance(fn, ast.Name) and fn.id in self.json_dumps) or (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in self.mods["json"] and fn.attr == "dump")

    def _tf_uses_safe(self, nodes: List[ast.AST], tf_name: str) -> bool:
        for n in nodes:
            if not (isinstance(n, ast.Name) and n.id == tf_name and isinstance(n.ctx, ast.Load)):
                continue
            p = self.parents.get(id(n))
            if isinstance(p, ast.Attribute) and p.value is n:
                grand = self.parents.get(id(p))
                if p.attr != "name" and not (p.attr in _SAFE_TF_METHODS and isinstance(grand, ast.Call) and grand.func is p):
                    return False
            elif not self._is_json_dump(n, p):
                return False
        return True

    def _bind_name(self, tgt: ast.AST, val: ast.expr, cands: Dict[str, str], tf_links: Dict[str, str]) -> None:
        if not isinstance(tgt, ast.Name):
            return
        if self._safe_factory(val, ("mkdtemp",)):
            cands[tgt.id] = "path"
        elif self._safe_factory(val, ("NamedTemporaryFile",)):
            cands[tgt.id] = "tf"
        elif isinstance(val, ast.Attribute) and val.attr == "name" and isinstance(val.value, ast.Name):
            tf_links[tgt.id] = val.value.id

    def _extract_bind(self, n: ast.AST, cands: Dict[str, str], tf_links: Dict[str, str]) -> None:
        if isinstance(n, ast.With):
            for it in n.items:
                if isinstance(it.optional_vars, ast.Name) and self._safe_factory(it.context_expr, ("NamedTemporaryFile",)):
                    cands[it.optional_vars.id] = "tf"
            return
        if isinstance(n, ast.Assign) and len(n.targets) == 1:
            tgt, val = n.targets[0], n.value
            if isinstance(tgt, (ast.Tuple, ast.List)) and len(tgt.elts) == 2 and isinstance(tgt.elts[1], ast.Name) and self._safe_factory(val, ("mkstemp",)):
                cands[tgt.elts[1].id] = "path"
                return
            self._bind_name(tgt, val, cands, tf_links)
        elif isinstance(n, ast.AnnAssign) and n.value is not None:
            self._bind_name(n.target, n.value, cands, tf_links)

    def _unwrap_path(self, obj: ast.expr) -> ast.expr:
        return obj.args[0] if (isinstance(obj, ast.Call) and isinstance(obj.func, ast.Name) and obj.func.id in self.path_cls and len(obj.args) == 1 and not obj.keywords) else obj

    def _is_safe_del(self, call: ast.Call, paths: Set[str], tfs: Set[str]) -> bool:
        if not isinstance(call.func, ast.Attribute):
            return False
        obj, attr = call.func.value, call.func.attr
        if isinstance(obj, ast.Name) and ((obj.id in self.mods["os"] and attr in ("unlink", "remove")) or (obj.id in self.mods["shutil"] and attr == "rmtree")):
            return _safe_args(call, "rmtree" if attr == "rmtree" else "os") and _ok_tgt(call.args[0], paths, tfs)
        return attr == "unlink" and _safe_args(call, "path") and _ok_tgt(self._unwrap_path(obj), paths, tfs)

    def _scope_meta(self, scope: ast.AST, nodes: List[ast.AST]) -> Tuple[Dict[str, int], Set[str], Dict[str, str], Dict[str, str]]:
        counts: Dict[str, int] = {}
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for a in list(getattr(scope.args, "posonlyargs", ())) + list(scope.args.args) + list(scope.args.kwonlyargs) + [x for x in (scope.args.vararg, scope.args.kwarg) if x]:
                _add_count(counts, a.arg)
        nested, cands, tf_links = set(), {}, {}
        for n in nodes:
            _record_binds(n, counts)
            self._extract_bind(n, cands, tf_links)
            if isinstance(n, _SKIP_SCOPE_TYPES):
                for s in ast.walk(n):
                    nested.update([s.id] if isinstance(s, ast.Name) else (s.names if isinstance(s, (ast.Global, ast.Nonlocal)) else ()))
        return counts, nested, cands, tf_links

    def _audit_scope(self, scope: ast.AST, out: Set[int]) -> None:
        nodes, stack = [], list(scope.body)
        while stack:
            cur = stack.pop()
            nodes.append(cur)
            if not isinstance(cur, _SKIP_SCOPE_TYPES):
                stack.extend(ast.iter_child_nodes(cur))
        if any(isinstance(n, (ast.Global, ast.Nonlocal)) for n in nodes):
            return
        counts, nested, cands, tf_links = self._scope_meta(scope, nodes)
        ok_var = lambda v: counts.get(v) == 1 and v not in nested  # noqa: E731
        paths = {v for v, k in cands.items() if k == "path" and ok_var(v)}
        tfs = {v for v, k in cands.items() if k == "tf" and ok_var(v) and self._tf_uses_safe(nodes, v)}
        paths.update(v for v, tf in tf_links.items() if tf in tfs and ok_var(v))
        out.update(id(n) for n in nodes if isinstance(n, ast.Call) and self._is_safe_del(n, paths, tfs))

    def collect_temp_calls(self) -> Set[int]:
        if self._has_disqualifier() or not (self.mods["tf"] or self.tf_fns):
            return set()
        out: Set[int] = set()
        for scope in ast.walk(self.tree):
            if isinstance(scope, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef)):
                self._audit_scope(scope, out)
        return out


def collect_safe_python_calls(tree: ast.AST) -> Set[int]:
    """Return AST Call node ids exempted as read-only __import__('os') or safe tempfile cleanups."""
    audit = _TempSafeAudit(tree)
    return audit.collect_os_imp_calls() | audit.collect_temp_calls()
