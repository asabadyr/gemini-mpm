#!/usr/bin/env python3
"""AST-based safety checker for inline Python (-c and stdin heredocs).

Pure Python >= 3.8 standard library only.
"""

import ast
import os
import re
from typing import List, Optional, Set, Tuple

from python_temp_guard import collect_safe_python_calls

DANGEROUS_PYTHON = ("os.remove", "os.unlink", "os.rmdir", "os.removedirs", "shutil.rmtree", ".unlink(", ".rmdir(")
UNPARSEABLE_PYTHON_RE = re.compile(r"(?:^|[\s;|&(/])python[0-9.]*(?:\s|$)")

_PYTHON_BIN_RE = re.compile(r"^python(?:[0-9]+(?:\.[0-9]+)*)?$")
_NO_VAL_SHORT_FLAGS = set("bBdEiIOPqRsStuvVx")
_VAL_SHORT_FLAGS = set("WX")
_EXEC_MODULES = frozenset({"code", "pdb", "doctest"})
_FS_MODULES = frozenset({"os", "posix", "nt", "shutil"})
_OS_MODULES = frozenset({"os", "posix", "nt"})
_OS_DEL_FUNCS = frozenset({"remove", "unlink", "rmdir", "removedirs"})
_ALWAYS_DEL_ATTRS = frozenset({"unlink", "rmdir", "removedirs", "rmtree"})
_ALL_DEL_NAMES = frozenset({"remove", "unlink", "rmdir", "removedirs", "rmtree"})
_DYN_DANGER_ATTRS = _ALL_DEL_NAMES | frozenset({"__import__", "eval", "exec", "import_module", "getattr", "__getattribute__", "attrgetter", "itemgetter", "methodcaller"})
_DICT_ACCESS_METHODS = frozenset({"get", "pop", "setdefault"})
_SENSITIVE_IMPORTS = frozenset({"os", "posix", "nt", "shutil", "pathlib", "builtins", "ctypes", "importlib", "tempfile", "operator", "_operator", "asyncio", "subprocess"})
_BUILTIN_MOD_NAMES = frozenset({"builtins", "__builtins__"})
_BUILTIN_EXEC_ATTRS = frozenset({"eval", "exec"})
_NS_CALLS = frozenset({"globals", "locals", "vars"})
_OP_MODULES = frozenset({"operator", "_operator"})
_OP_GET_NAMES = frozenset({"attrgetter", "itemgetter"})
_OP_CALL_NAMES = _OP_GET_NAMES | {"methodcaller"}
_OP_DANGER_ATTRS = _DYN_DANGER_ATTRS | _SENSITIVE_IMPORTS | _BUILTIN_MOD_NAMES | frozenset({"__dict__", "__setattr__", "__delattr__", "__getitem__", "__call__", "copy", "modules", "environ", "environb", "renames", "link_to", "__globals__"})


class _PyBindings:
    def __init__(self) -> None:
        self.mod_aliases: Set[str] = set(_FS_MODULES)
        self.importlib_aliases: Set[str] = {"importlib"}
        self.builtin_aliases: Set[str] = set(_BUILTIN_MOD_NAMES)
        self.sys_aliases: Set[str] = {"sys"}
        self.op_aliases: Set[str] = set(_OP_MODULES)
        self.import_mod_fns: Set[str] = {"__import__"}
        self.import_module_fns: Set[str] = set()
        self.getattr_fns: Set[str] = {"getattr"}
        self.op_ag_fns: Set[str] = set()
        self.op_mc_fns: Set[str] = set()
        self.danger_fns: Set[str] = set(_BUILTIN_EXEC_ATTRS)
        self.ns_dict_aliases: Set[str] = {"__builtins__"}


def is_python_executable(cmd0: str) -> bool:
    """Return True when cmd0 basename refers to a python interpreter binary."""
    return bool(_PYTHON_BIN_RE.match(os.path.basename(cmd0)))


def _consume_short_bundle(arg: str, args: List[str], idx: int) -> Tuple[Optional[str], Optional[str], int, bool]:
    """Parse one short Python option bundle; return (code, mode, next_idx, stop)."""
    for pos in range(1, len(arg)):
        ch = arg[pos]
        if ch in ("c", "m"):
            rest = arg[pos + 1 :]
            if rest:
                return rest, ch, idx + 1, True
            return (args[idx + 1] if idx + 1 < len(args) else ""), ch, idx + 2, True
        if ch in _VAL_SHORT_FLAGS:
            return None, None, idx + (1 if pos + 1 < len(arg) else 2), False
        if ch not in _NO_VAL_SHORT_FLAGS:
            return None, None, idx + 1, True
    return None, None, idx + 1, False


def _clean_pdb_cmd(raw: str) -> str:
    """Strip leading whitespace, pdb '!' escape, and p/pp print prefix."""
    return re.sub(r"^(?:pp|p)\s+", "", raw.lstrip().lstrip("!").lstrip(), count=1)


def _extract_pdb_commands(rest: List[str], heredoc_body: str) -> List[str]:
    """Collect cleaned -c/--command strings (joined valid Python) and heredoc_body for `-m pdb`."""
    cmds, py_cmds, i = [], [], 0
    while i < len(rest):
        tok = rest[i]
        if tok == "--":
            break
        if tok in ("-c", "--command"):
            if i + 1 < len(rest):
                cmds.append(_clean_pdb_cmd(rest[i + 1]))
            i += 2
            continue
        if tok.startswith("--command="):
            cmds.append(_clean_pdb_cmd(tok[10:]))
        elif tok.startswith("-c") and len(tok) > 2:
            cmds.append(_clean_pdb_cmd(tok[2:]))
        i += 1
    for c in cmds:
        try:
            ast.parse(c)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        py_cmds.append(c)
    return cmds + (["\n".join(py_cmds)] if len(py_cmds) > 1 else []) + ([heredoc_body] if heredoc_body else [])


def _resolve_short_bundle_result(code: Optional[str], mode: Optional[str], nxt: int, stop: bool, args: List[str], heredoc_body: str) -> Tuple[Optional[List[str]], int, bool]:
    """Translate short-bundle parse output, auditing heredoc_body and pdb -c/--command values."""
    if mode == "c":
        return ([code] if code is not None else []), nxt, True
    if mode == "m":
        mod_root = (code or "").split(".")[0]
        if mod_root == "pdb":
            return _extract_pdb_commands(args[nxt:], heredoc_body), nxt, True
        return ([heredoc_body] if (heredoc_body and mod_root in _EXEC_MODULES) else None), nxt, True
    return None, nxt, stop


def _step_python_arg(arg: str, args: List[str], idx: int, heredoc_body: str) -> Tuple[Optional[List[str]], int, bool]:
    """Step one Python CLI token; return (sources_if_found, next_idx, done)."""
    if arg == "--":
        rem = args[idx + 1] if idx + 1 < len(args) else "-"
        return ([heredoc_body] if (heredoc_body and rem == "-") else None), idx + 1, True
    if arg == "-":
        return ([heredoc_body] if heredoc_body else None), idx + 1, True
    if arg == "--check-hash-based-pycs":
        return None, idx + 2, False
    if arg.startswith("--check-hash-based-pycs="):
        return None, idx + 1, False
    if arg.startswith("-") and not arg.startswith("--") and len(arg) >= 2:
        code, mode, nxt, stop = _consume_short_bundle(arg, args, idx)
        return _resolve_short_bundle_result(code, mode, nxt, stop, args, heredoc_body)
    return None, idx + 1, True


def _extract_python_sources(args: List[str], heredoc_body: str) -> List[str]:
    """Extract inline Python source(s) from -c, -m pdb -c/--command, or stdin heredoc."""
    idx = 0
    while idx < len(args):
        sources, idx, done = _step_python_arg(args[idx], args, idx, heredoc_body)
        if done:
            return sources or []
    return [heredoc_body] if heredoc_body else []


def _const_str(node: ast.AST) -> Optional[str]:
    """Return string value if node is a literal str constant, else None."""
    return node.value if (isinstance(node, ast.Constant) and isinstance(node.value, str)) else None


def _subscript_key(node: ast.Subscript) -> Optional[str]:
    """Return literal str subscript key (supporting Python 3.8 ast.Index), else None."""
    slc = node.slice.value if hasattr(ast, "Index") and isinstance(node.slice, ast.Index) else node.slice
    return _const_str(slc)


def _unwrap_named(node: ast.expr) -> ast.expr:
    """Unwrap nested walrus (NamedExpr) expressions to their assigned value expression."""
    while isinstance(node, ast.NamedExpr):
        node = node.value
    return node


def _lookup_base_and_key(node: ast.AST) -> Tuple[Optional[ast.expr], Optional[str], bool]:
    """Extract (container_expr, const_key_or_None, is_lookup) for d[k] or d.{get,pop,setdefault}(k)."""
    if isinstance(node, ast.Subscript):
        return _unwrap_named(node.value), _subscript_key(node), True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _DICT_ACCESS_METHODS:
        if any(kw.arg is None for kw in node.keywords):
            return _unwrap_named(node.func.value), None, True
        return _unwrap_named(node.func.value), (_const_str(node.args[0]) if node.args else None), True
    return None, None, False


def _is_mod_alias_expr(node: ast.AST, st: _PyBindings) -> bool:
    if isinstance(node, ast.Name):
        return node.id in st.mod_aliases
    if isinstance(node, ast.Attribute):
        return node.attr in _OS_MODULES
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _NS_CALLS


def _is_importlib_obj(node: ast.AST, st: _PyBindings) -> bool:
    return isinstance(node, ast.Name) and node.id in st.importlib_aliases


def _is_builtin_obj(node: ast.AST, st: _PyBindings) -> bool:
    if isinstance(node, ast.Name):
        return node.id in st.builtin_aliases
    return _is_sensitive_lookup(node, st, _BUILTIN_MOD_NAMES)


def _is_sys_obj(node: ast.AST, st: _PyBindings) -> bool:
    return isinstance(node, ast.Name) and node.id in st.sys_aliases


def _is_sensitive_obj(node: ast.AST, st: _PyBindings) -> bool:
    if isinstance(node, ast.Name) and node.id in (st.builtin_aliases | st.importlib_aliases | st.sys_aliases | st.op_aliases):
        return True
    return _is_mod_alias_expr(node, st) or _is_sensitive_lookup(node, st)


def _is_attr_ns_dict(obj: ast.AST, attr_expr: ast.AST, st: _PyBindings) -> bool:
    attr = _const_str(attr_expr)
    return (attr == "__dict__" and _is_sensitive_obj(obj, st)) or (attr == "modules" and _is_sys_obj(obj, st))


def _is_ns_dict_call(node: ast.Call, st: _PyBindings) -> bool:
    """Return True if call returns a namespace dict (globals/locals/vars or getattr/__getattribute__)."""
    if isinstance(node.func, ast.Name):
        fid = node.func.id
        if fid in ("globals", "locals"):
            return True
        if fid == "vars":
            return not node.args or _is_sensitive_obj(node.args[0], st)
        return fid in st.getattr_fns and len(node.args) >= 2 and _is_attr_ns_dict(node.args[0], node.args[1], st)
    if isinstance(node.func, ast.Attribute):
        attr, obj = node.func.attr, node.func.value
        if attr == "__getattribute__" and node.args:
            return _is_attr_ns_dict(obj, node.args[0], st)
        return attr == "getattr" and _is_builtin_obj(obj, st) and len(node.args) >= 2 and _is_attr_ns_dict(node.args[0], node.args[1], st)
    return False


def _is_ns_dict_expr(node: ast.AST, st: _PyBindings) -> bool:
    """Return True if node is sys.modules, globals/locals/vars, __builtins__, sensitive .__dict__, or alias."""
    if isinstance(node, ast.Name):
        return node.id in st.ns_dict_aliases
    if isinstance(node, ast.Attribute):
        return node.attr == "modules" or (node.attr == "__dict__" and _is_sensitive_obj(node.value, st))
    if isinstance(node, ast.Call) and _is_ns_dict_call(node, st):
        return True
    base, key, ok = _lookup_base_and_key(node)
    if not ok or base is None:
        return False
    is_sys_dict = isinstance(base, ast.Attribute) and base.attr == "__dict__" and _is_sys_obj(base.value, st)
    return (key == "modules" and _is_ns_dict_expr(base, st)) or (key is None and is_sys_dict)


def _is_sensitive_lookup(node: ast.AST, st: _PyBindings, target_mods: Optional[frozenset] = None) -> bool:
    """Return True if node looks up a sensitive/dynamic module via ns[k] or ns.get(k)."""
    base, key, ok = _lookup_base_and_key(node)
    if not ok or base is None or not _is_ns_dict_expr(base, st):
        return False
    if key is None:
        return True
    allowed = target_mods if target_mods is not None else (_SENSITIVE_IMPORTS | _BUILTIN_MOD_NAMES)
    return key.split(".")[0] in allowed


def _is_dangerous_dict_lookup(node: ast.AST, st: _PyBindings) -> bool:
    """Return True if node fetches a dangerous or dynamic callable from a namespace dict."""
    base, key, ok = _lookup_base_and_key(node)
    if not ok or base is None or not _is_ns_dict_expr(base, st):
        return False
    return key is None or key in _DYN_DANGER_ATTRS


def _collect_import_alias(alias: ast.alias, st: _PyBindings) -> None:
    root, bound = alias.name.split(".")[0], (alias.asname or alias.name.split(".")[0])
    target = st.mod_aliases if root in _FS_MODULES else {"importlib": st.importlib_aliases, "builtins": st.builtin_aliases, "sys": st.sys_aliases, "operator": st.op_aliases, "_operator": st.op_aliases}.get(root)
    if target is not None:
        target.add(bound)


def _collect_from_builtins(name: str, bound: str, st: _PyBindings) -> None:
    if name == "*":
        st.danger_fns.update(_BUILTIN_EXEC_ATTRS)
        st.import_mod_fns.add("__import__")
        st.getattr_fns.add("getattr")
    elif name in _BUILTIN_EXEC_ATTRS:
        st.danger_fns.add(bound)
    elif name == "__import__":
        st.import_mod_fns.add(bound)
    elif name == "getattr":
        st.getattr_fns.add(bound)


def _collect_from_wildcard(mod: str, st: _PyBindings) -> None:
    if mod in _OS_MODULES:
        st.danger_fns.update(_OS_DEL_FUNCS)
    elif mod == "shutil":
        st.danger_fns.add("rmtree")
    elif mod in _OP_MODULES:
        st.op_ag_fns.update(_OP_GET_NAMES)
        st.op_mc_fns.add("methodcaller")


def _collect_from_alias(mod: str, alias: ast.alias, st: _PyBindings) -> None:
    name, bound = alias.name, (alias.asname or alias.name)
    if mod == "builtins":
        return _collect_from_builtins(name, bound, st)
    if name == "*":
        return _collect_from_wildcard(mod, st)
    if (mod in _OS_MODULES and name in _OS_DEL_FUNCS) or (mod == "shutil" and name == "rmtree"):
        st.danger_fns.add(bound)
    elif (mod, name) == ("importlib", "import_module"):
        st.import_module_fns.add(bound)
    elif (mod, name) == ("sys", "modules"):
        st.ns_dict_aliases.add(bound)
    elif mod in _OP_MODULES and name in _OP_CALL_NAMES:
        (st.op_mc_fns if name == "methodcaller" else st.op_ag_fns).add(bound)


def _collect_import_node(node: ast.AST, st: _PyBindings) -> None:
    """Record module/function aliases from one import statement."""
    if isinstance(node, ast.Import):
        for alias in node.names:
            _collect_import_alias(alias, st)
    elif isinstance(node, ast.ImportFrom) and node.module:
        mod = node.module.split(".")[0]
        for alias in node.names:
            _collect_from_alias(mod, alias, st)


def _is_danger_attr_ref(value: ast.AST, st: _PyBindings) -> bool:
    """Return True if value is an attribute referencing a dangerous deletion/exec callable."""
    if not isinstance(value, ast.Attribute):
        return False
    if value.attr in _ALWAYS_DEL_ATTRS:
        return True
    if value.attr == "remove":
        return _is_mod_alias_expr(value.value, st) or _is_sensitive_lookup(value.value, st)
    return value.attr in _BUILTIN_EXEC_ATTRS and _is_builtin_obj(value.value, st)


def _is_dunder_import_ref(value: ast.AST, st: _PyBindings) -> bool:
    """Return True if value references __import__ or builtins.__import__ (or alias)."""
    if isinstance(value, ast.Name):
        return value.id in st.import_mod_fns
    return isinstance(value, ast.Attribute) and value.attr == "__import__" and _is_builtin_obj(value.value, st)


def _is_import_module_ref(value: ast.AST, st: _PyBindings) -> bool:
    """Return True if value references importlib.import_module (or alias)."""
    if isinstance(value, ast.Name):
        return value.id in st.import_module_fns
    return isinstance(value, ast.Attribute) and value.attr == "import_module" and _is_importlib_obj(value.value, st)


def _is_getattr_fn_ref(value: ast.AST, st: _PyBindings) -> bool:
    """Return True if value references getattr or builtins.getattr (or alias)."""
    if isinstance(value, ast.Name):
        return value.id in st.getattr_fns
    return isinstance(value, ast.Attribute) and value.attr == "getattr" and _is_builtin_obj(value.value, st)


def _is_danger_val_ref(value: ast.AST, st: _PyBindings) -> bool:
    """Return True if value is a known dangerous callable, attr ref, or ns dict lookup."""
    return (isinstance(value, ast.Name) and value.id in st.danger_fns) or _is_danger_attr_ref(value, st) or _is_dangerous_dict_lookup(value, st)


def _is_op_fn_ref(value: ast.AST, st: _PyBindings, names: frozenset, fns: Set[str]) -> bool:
    return (isinstance(value, ast.Name) and value.id in fns) or (isinstance(value, ast.Attribute) and value.attr in names and ((isinstance(value.value, ast.Name) and value.value.id in st.op_aliases) or _is_sensitive_lookup(value.value, st, _OP_MODULES)))


def _is_op_danger_call(node: ast.Call, is_mc: bool = False) -> bool:
    if not node.args or any(kw.arg is None for kw in node.keywords):
        return True
    first = None if isinstance(node.args[0], ast.Starred) else _const_str(node.args[0])
    vals = [None if isinstance(a, ast.Starred) else _const_str(a) for a in (node.args if (not is_mc or first is None or first in (_DICT_ACCESS_METHODS | {"__getitem__"})) else node.args[:1])]
    return any(v is None or any(p in (_OP_DANGER_ATTRS if is_mc else (_OP_DANGER_ATTRS | _DICT_ACCESS_METHODS)) for p in v.split(".")) for v in vals)


def _collect_assign_alias(tid: str, value: ast.expr, st: _PyBindings) -> bool:
    value = _unwrap_named(value)
    checks = (
        (_is_mod_alias_expr(value, st) or _is_sensitive_lookup(value, st), st.mod_aliases),
        (_is_builtin_obj(value, st), st.builtin_aliases),
        (_is_importlib_obj(value, st), st.importlib_aliases),
        (_is_sys_obj(value, st), st.sys_aliases),
        ((isinstance(value, ast.Name) and value.id in st.op_aliases) or _is_sensitive_lookup(value, st, _OP_MODULES), st.op_aliases),
        (_is_ns_dict_expr(value, st), st.ns_dict_aliases),
        (_is_dunder_import_ref(value, st), st.import_mod_fns),
        (_is_import_module_ref(value, st), st.import_module_fns),
        (_is_getattr_fn_ref(value, st), st.getattr_fns),
        (_is_op_fn_ref(value, st, _OP_GET_NAMES, st.op_ag_fns), st.op_ag_fns),
        (_is_op_fn_ref(value, st, frozenset({"methodcaller"}), st.op_mc_fns), st.op_mc_fns),
        (_is_danger_val_ref(value, st), st.danger_fns),
    )
    changed = False
    for hit, target_set in checks:
        if hit and tid not in target_set:
            target_set.add(tid)
            changed = True
    return changed


def _expand_assign_pair(tgt: ast.AST, val: ast.expr, out: List[Tuple[str, ast.expr]]) -> None:
    """Flatten matching tuple/list unpacking pairs into (target_name, value_expr) entries."""
    if isinstance(tgt, (ast.Tuple, ast.List)) and isinstance(val, (ast.Tuple, ast.List)):
        if len(tgt.elts) == len(val.elts):
            for t_el, v_el in zip(tgt.elts, val.elts):
                _expand_assign_pair(t_el, v_el, out)
        return
    if isinstance(tgt, ast.Name):
        out.append((tgt.id, val))


def _collect_lambda_defaults(node: ast.Lambda, out: List[Tuple[str, ast.expr]]) -> None:
    """Collect (param_name, default_expr) pairs from lambda positional and kw-only defaults."""
    pos_args = list(getattr(node.args, "posonlyargs", ())) + list(node.args.args)
    if node.args.defaults:
        for arg, default in zip(pos_args[-len(node.args.defaults) :], node.args.defaults):
            out.append((arg.arg, default))
    for arg, default in zip(node.args.kwonlyargs, node.args.kw_defaults):
        if default is not None:
            out.append((arg.arg, default))


def _collect_comp_pairs(node: ast.comprehension, out: List[Tuple[str, ast.expr]]) -> None:
    """Collect (target_name, elem_expr) pairs from literal list/tuple/set comprehension iterables."""
    if isinstance(node.iter, (ast.List, ast.Tuple, ast.Set)):
        for el in node.iter.elts:
            _expand_assign_pair(node.target, el, out)


def _collect_assign_pairs(tree: ast.AST) -> List[Tuple[str, ast.expr]]:
    """Collect alias pairs from assignments, NamedExpr, unpacking, lambdas, and comprehensions."""
    pairs: List[Tuple[str, ast.expr]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                _expand_assign_pair(tgt, node.value, pairs)
            continue
        if isinstance(node, ast.NamedExpr) or (isinstance(node, ast.AnnAssign) and node.value is not None):
            _expand_assign_pair(node.target, node.value, pairs)
            continue
        if isinstance(node, ast.Lambda):
            _collect_lambda_defaults(node, pairs)
        elif isinstance(node, ast.comprehension):
            _collect_comp_pairs(node, pairs)
    return pairs


def _collect_bindings(tree: ast.AST) -> _PyBindings:
    """Collect module, namespace, importlib, builtins, and dangerous-callable aliases to fixpoint."""
    st = _PyBindings()
    for node in ast.walk(tree):
        _collect_import_node(node, st)
    pairs = _collect_assign_pairs(tree)
    for _ in range(max(1, len(pairs))):
        changed = False
        for tgt, val in pairs:
            changed |= _collect_assign_alias(tgt, val, st)
        if not changed:
            break
    return st


def _is_sensitive_or_dynamic_mod(expr: ast.AST) -> bool:
    """Return True if expr is non-literal or names a sensitive root module."""
    val = _const_str(expr)
    return val is None or val.lstrip(".").split(".")[0] in _SENSITIVE_IMPORTS


def _is_dangerous_import_call(node: ast.Call, check_package_pos: bool = False) -> bool:
    """Return True if __import__/import_module uses **kwargs or targets sensitive/dynamic module/package."""
    if any(kw.arg is None for kw in node.keywords):
        return True
    name_expr = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "name"), None)
    if name_expr is None:
        return False
    mod_name = _const_str(name_expr)
    if mod_name is None or mod_name.lstrip(".").split(".")[0] in _SENSITIVE_IMPORTS:
        return True
    pkg_expr = next((kw.value for kw in node.keywords if kw.arg == "package"), None)
    if pkg_expr is None and len(node.args) >= 2 and (check_package_pos or mod_name.startswith(".")):
        pkg_expr = node.args[1]
    if pkg_expr is not None:
        return _is_sensitive_or_dynamic_mod(pkg_expr)
    return mod_name.startswith("..")


def _is_dangerous_attr_lookup(obj: ast.AST, attr_expr: Optional[ast.AST], st: _PyBindings) -> bool:
    """Return True if getattr/__getattribute__ targets dangerous/accessor/dynamic sensitive attribute."""
    if attr_expr is None:
        return False
    attr = _const_str(attr_expr)
    if attr is not None:
        return attr in _DYN_DANGER_ATTRS or (attr in _DICT_ACCESS_METHODS and _is_ns_dict_expr(obj, st))
    return _is_sensitive_obj(obj, st) or _is_ns_dict_expr(obj, st)


def _is_dangerous_name_call(node: ast.Call, name: str, st: _PyBindings) -> bool:
    if name in st.danger_fns:
        return True
    if name in st.import_module_fns:
        return _is_dangerous_import_call(node, check_package_pos=True)
    if name in st.import_mod_fns:
        return _is_dangerous_import_call(node, check_package_pos=False)
    if name in st.op_ag_fns or name in st.op_mc_fns:
        return _is_op_danger_call(node, is_mc=(name not in st.op_ag_fns))
    return name in st.getattr_fns and len(node.args) >= 2 and _is_dangerous_attr_lookup(node.args[0], node.args[1], st)


def _is_dangerous_attr_call(node: ast.Call, func: ast.Attribute, st: _PyBindings) -> bool:
    attr, obj = func.attr, _unwrap_named(func.value)
    if attr in _ALWAYS_DEL_ATTRS:
        return True
    if attr == "remove":
        return _is_mod_alias_expr(obj, st) or _is_sensitive_lookup(obj, st)
    if attr == "__getattribute__":
        return _is_dangerous_attr_lookup(obj, node.args[0] if node.args else None, st)
    if attr == "import_module" and _is_importlib_obj(obj, st):
        return _is_dangerous_import_call(node, check_package_pos=True)
    if _is_op_fn_ref(ast.Attribute(value=obj, attr=attr), st, _OP_CALL_NAMES, st.op_ag_fns | st.op_mc_fns):
        return _is_op_danger_call(node, is_mc=(attr == "methodcaller"))
    if _is_builtin_obj(obj, st):
        if attr in _BUILTIN_EXEC_ATTRS:
            return True
        if attr == "__import__":
            return _is_dangerous_import_call(node, check_package_pos=False)
        return attr == "getattr" and len(node.args) >= 2 and _is_dangerous_attr_lookup(node.args[0], node.args[1], st)
    return False


def is_dangerous_python_code(code: str) -> bool:
    """Return True if Python source executes deletion or dynamic evasion calls (fail-closed on SyntaxError)."""
    if not code:
        return False
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return any(d in code for d in DANGEROUS_PYTHON)
    st, safe_calls = _collect_bindings(tree), collect_safe_python_calls(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and id(node) not in safe_calls:
            func = _unwrap_named(node.func)
            if (isinstance(func, ast.Name) and _is_dangerous_name_call(node, func.id, st)) or (isinstance(func, ast.Attribute) and _is_dangerous_attr_call(node, func, st)) or _is_dangerous_dict_lookup(func, st):
                return True
    return False


def check_python_inline(tokens: List[str], raw_stmt: str = "", heredoc_body: str = "") -> Tuple[Optional[str], Optional[str]]:
    """Audit inline Python (-c, -m pdb -c/--command, or stdin heredoc) via AST."""
    if not tokens or not is_python_executable(tokens[0]):
        return None, None
    for source in _extract_python_sources(tokens[1:], heredoc_body):
        if is_dangerous_python_code(source):
            return "force_ask", "python_deletion"
    return None, None


def check_python_unparseable(stmt: str, heredoc_body: str = "") -> Tuple[Optional[str], Optional[str]]:
    """Fail-closed substring check when shell statement could not be tokenized."""
    combined = f"{stmt}\n{heredoc_body}" if heredoc_body else stmt
    if UNPARSEABLE_PYTHON_RE.search(stmt) and any(d in combined for d in DANGEROUS_PYTHON):
        return "force_ask", "python_deletion"
    return None, None
