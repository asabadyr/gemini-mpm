#!/usr/bin/env python3
"""Shell statement splitting, redirection unwrapping, and command safety checks."""

import ast
import os
import re
import sys
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

_SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from guard_common import _INVALID_WRAPPER_FLAG, _LIT_ENV_HIJACK_EXACT, _LIT_ENV_HIJACK_PREFIXES, _WRAPPER_LONG_OPTS, _resolve_wrapper_long_opt, _step_wrapper_tmpdir, _wrapper_env_policy, resolve_allowed_dirs  # noqa: E402, F401
from mktemp_guard import (  # noqa: E402, F401
    DirCtx, WRAPPERS, MktempState, _ENV_ASSIGN_RE, _FLOW_KEYWORDS, _MKTEMP_VAR_TARGET_RE, _MktempVarSet, _UNSET_TMPDIR,
    _check_mktemp_cmd_safe, _discard_var_name, _has_dq_dollar0, _is_dir_inside_allowed, _parse_trap_action,
    _is_safe_mktemp_root, _is_safe_mktemp_var_target, _slice_token, _step_mktemp_state, _unwrap_cmd_sub,
    apply_env_flag_to_tmpdir, extract_raw_words, has_outer_expansion, is_path_inside_allowed, is_raw_assign_word,
    maybe_update_tmpdir, resolve_sub_shell_tmpdir,
)
from python_inline_guard import (  # noqa: E402, F401
    DANGEROUS_PYTHON, UNPARSEABLE_PYTHON_RE, check_python_inline, check_python_unparseable,
)
from shell_subst_guard import MAX_SUBST_DEPTH, check_substitutions  # noqa: E402
from shell_tokens import (  # noqa: E402, F401
    COMMENT_BOUNDARY_CHARS, HEREDOC_RE, ShellToken, _skip_redirs_loop, advance_quote_state, extract_arith_regions,
    extract_output_redir_targets, find_arith_close, has_real_heredoc, parse_shell_statements,
    parse_shell_statements_with_ops, scan_ansi_c_quote, scan_atomic_expansion, scan_balanced_pair,
    skip_redirection_at, split_shell_statements, strip_attached_redir, strip_attached_redir_at,
    strip_redirection_tokens, tokenize_shell_tokens, tokenize_shell_tokens_with_state,
)
_find_arith_close, _parse_shell_statements_with_ops, _scan_balanced_pair = find_arith_close, parse_shell_statements_with_ops, scan_balanced_pair

SHELL_WRAPPERS = {"sh", "bash", "zsh"}
_ALL_WRAPPERS = WRAPPERS | {"env"}
_TRAP_VAR_REF_RE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)|([A-Za-z_][A-Za-z0-9_]*))")
UNPARSEABLE_DESTRUCTIVE_GIT_RE = re.compile(r"(?:^|[\s;|&(])git(?:\s+-[^\s]+|\s+--[^\s=]+(?:=\S+)?)*\s+(?:clean(?:\s|$)|reset\s+[^\n]*(?:--hard|--merge)|checkout\s+(?:[^\n]*--\s*|\.(?:\s|$)|[^\n]*\bHEAD\b)|restore(?:\s|$)|push\b[^\n]*(?:\s-[a-zA-Z]*f|\s--force(?:-with-lease)?\b))")
UNPARSEABLE_RM_RE = re.compile(r"(?:^|[\s;|&(])(?:rm|rmdir|unlink|shred)(?:\s|$)")
UNPARSEABLE_FIND_DELETE_RE = re.compile(r"(?:^|[\s;|&(])find\b[^\n]*\s-delete(?:\s|$)")
_SHELL_VAL_FLAGS = {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}
_GIT_VAL_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
_WRAPPER_SHORT_VAL_FLAGS: Dict[str, Set[str]] = {"sudo": set("ughprtUCTDR"), "env": set("uCPaS"), "exec": set("a")}
_LIT_READONLY_CMDS = frozenset({"echo", "printf", "test", "[", "true", "false", "pwd", "ls", "cat", "head", "tail", "grep", "rg", "wc", "sort", "uniq", "diff", "stat", "readlink", "dirname", "basename", "tr", "cut", "jq"})
_LIT_READONLY_GIT_SUBCMDS = frozenset({"status", "diff", "log", "show", "rev-parse", "ls-files"})
_PY_CMD_RE, _CHMOD_OCTAL_MODE_RE, _SAFE_LIT_LEAF_RE = re.compile(r"^python(?:\d+(?:\.\d+)?)?$"), re.compile(r"^[0-7]{3,4}$"), re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_PY_IMPORTS = frozenset({"subprocess", "re", "json", "math", "collections", "itertools", "functools"})
_UNSAFE_PY_NAMES = frozenset({"open", "exec", "eval", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals", "vars", "breakpoint", "input", "type", "object"})
_BAD_GIT_FLAG_PREFIXES, _BAD_SP_KWS = ("-c", "--exec-path", "--output", "--ext-diff", "--config-env", "--git-dir", "--work-tree", "--textconv"), frozenset({"shell", "executable", "env", "preexec_fn", "cwd"})
StmtHookFn = Callable[..., Tuple[Optional[str], Optional[str]]]
def _consume_short_flag_val(tokens: List[str], clean_tok: str, after_redir: int, short_vals: Set[str]) -> Tuple[int, Optional[str], Optional[str]]:
    """Consume short option bundle and optional attached/separate value; return (nxt, matched, val)."""
    for pos in range(1, len(clean_tok)):
        ch = clean_tok[pos]
        if ch not in short_vals:
            continue
        if pos + 1 < len(clean_tok):
            return after_redir, f"-{ch}", _slice_token(clean_tok, pos + 1)
        val_idx = _skip_redirs_loop(tokens, after_redir)
        if val_idx >= len(tokens):
            return val_idx, f"-{ch}", None
        val, nxt = strip_attached_redir_at(tokens, val_idx)
        return nxt, f"-{ch}", val
    return after_redir, None, None
def _consume_long_wrapper_flag(tokens: List[str], clean_tok: str, after_redir: int, wrapper: str) -> Tuple[int, Optional[str], Optional[str], bool]:
    """Consume one --long wrapper flag using getopt_long resolution for sudo/env."""
    if wrapper not in _WRAPPER_LONG_OPTS:
        return after_redir, None, None, False
    name, has_eq = clean_tok.split("=", 1)[0], "=" in clean_tok
    spec = _resolve_wrapper_long_opt(wrapper, name)
    if spec is None or (spec[1] == "none" and has_eq):
        return after_redir, _INVALID_WRAPPER_FLAG, clean_tok, True
    canon, mode = spec
    if has_eq or mode != "req":
        return after_redir, canon, (_slice_token(clean_tok, len(name) + 1) if has_eq else None), False
    val_idx = _skip_redirs_loop(tokens, after_redir)
    if val_idx >= len(tokens):
        return val_idx, _INVALID_WRAPPER_FLAG, clean_tok, True
    val, nxt = strip_attached_redir_at(tokens, val_idx)
    return nxt, canon, val, False
def _consume_wrapper_flag(tokens: List[str], idx: int, short_vals: Set[str], wrapper: str = "") -> Tuple[int, Optional[str], Optional[str], bool]:
    """Consume one wrapper flag (+ value if required); return (nxt, matched_flag, val, stop)."""
    clean_tok, after_redir = strip_attached_redir_at(tokens, idx)
    if clean_tok == "--":
        return after_redir, None, None, True
    if clean_tok.startswith("--"):
        return _consume_long_wrapper_flag(tokens, clean_tok, after_redir, wrapper)
    if clean_tok.startswith("-") and len(clean_tok) >= 2:
        nxt, matched, val = _consume_short_flag_val(tokens, clean_tok, after_redir, short_vals)
        return nxt, matched, val, False
    return after_redir, None, None, False
def _try_expand_env_split(work: List[str], idx: int, after: int, val: str, depth: int) -> Tuple[Optional[List[str]], Optional[str]]:
    """Expand env -S/--split-string value into work tokens or return unparseable raw val."""
    if depth >= 8:
        return None, val
    try:
        expanded = tokenize_shell_tokens(val)
    except Exception:
        return None, val
    return work[:idx] + expanded + work[after:], None
def _consume_env_assign(work: List[str], idx: int, env_re: Optional[re.Pattern], on_env: Optional[Callable[[str], None]], on_assign_tok: Optional[Callable[[str], None]] = None) -> Optional[int]:
    """If work[idx] is VAR=VAL, notify callbacks and return next index; else None."""
    stripped = strip_attached_redir(work[idx]) if env_re is not None else ""
    m_env = env_re.match(stripped) if env_re is not None else None
    if not m_env:
        return None
    if on_env:
        on_env(m_env.group(1))
    if on_assign_tok:
        on_assign_tok(stripped)
    return strip_attached_redir_at(work, idx)[1]
def skip_wrapper_flags(tokens: List[str], idx: int, wrapper: str, env_re: Optional[re.Pattern] = None, on_env: Optional[Callable[[str], None]] = None, depth: int = 0, on_assign_tok: Optional[Callable[[str], None]] = None, on_flag: Optional[Callable[[str, Optional[str], Optional[str]], None]] = None) -> Tuple[int, List[str], Optional[str]]:
    """Advance past wrapper flags (including sudo/env/exec values and env -S splicing)."""
    wrapper, work = os.path.basename(wrapper), list(tokens)
    short_vals = _WRAPPER_SHORT_VAL_FLAGS.get(wrapper, set())
    allow_env, seen_assign = wrapper in ("env", "sudo"), False
    while idx < len(work):
        nxt = skip_redirection_at(work, idx)
        if nxt > idx:
            idx = nxt
            continue
        env_nxt = _consume_env_assign(work, idx, env_re, on_env, on_assign_tok) if allow_env else None
        if env_nxt is not None:
            idx, seen_assign = env_nxt, True
            continue
        raw_flag = strip_attached_redir(work[idx])
        if seen_assign or not raw_flag.startswith("-"):
            break
        after, matched, val, stop = _consume_wrapper_flag(work, idx, short_vals, wrapper)
        if on_flag:
            on_flag(raw_flag, matched, val)
        if wrapper == "env" and matched in ("-S", "--split-string") and val is not None:
            new_work, err_val = _try_expand_env_split(work, idx, after, val, depth)
            if new_work is None:
                return idx, work, err_val
            work, depth = new_work, depth + 1
            continue
        idx = after
        if stop:
            break
    return idx, work, None
def _skip_wrapper_args(tokens: List[str], idx: int, allow_env: bool = False, wrapper: str = "") -> int:
    """Advance past wrapper flags, optional env VAR=VAL assignments, and inline redirections."""
    return skip_wrapper_flags(tokens, idx, "env" if allow_env else (wrapper or "sudo"), env_re=_ENV_ASSIGN_RE)[0]
def _consume_shell_c_opt(remaining: List[str], idx: int, saw_c: bool) -> Tuple[int, bool, bool]:
    """Consume one shell option (+ value if needed); return (next_idx, saw_c, stop_opts)."""
    arg = remaining[idx]
    if arg == "--":
        return idx + 1, saw_c, True
    if not re.match(r"^[-+][^\s]+$", arg):
        return idx, saw_c, True
    clean_arg, nxt = strip_attached_redir_at(remaining, idx)
    saw_c = saw_c or (not clean_arg.startswith("--") and clean_arg.startswith("-") and "c" in clean_arg[1:])
    if clean_arg in _SHELL_VAL_FLAGS or (not clean_arg.startswith("--") and len(clean_arg) >= 2 and clean_arg[-1] in ("o", "O")):
        nxt = _skip_redirs_loop(remaining, nxt)
        nxt = strip_attached_redir_at(remaining, nxt)[1] if nxt < len(remaining) else nxt
    return nxt, saw_c, False
def _extract_shell_c(remaining: List[str]) -> Tuple[List[str], Optional[str], Optional[str]]:
    """Extract nested command string and token from sh/bash/zsh -c."""
    if not remaining or os.path.basename(remaining[0]) not in SHELL_WRAPPERS:
        return remaining, None, None
    saw_c, idx = False, 1
    while idx < len(remaining):
        nxt_r = skip_redirection_at(remaining, idx)
        if nxt_r > idx:
            idx = nxt_r
            continue
        idx, saw_c, stop = _consume_shell_c_opt(remaining, idx, saw_c)
        if stop:
            break
    idx = _skip_redirs_loop(remaining, idx)
    return ([], str(remaining[idx]), remaining[idx]) if (saw_c and idx < len(remaining)) else (remaining, None, None)
def _finish_sub_cmd(sub_cmd: str, sub_tok: Optional[str], outer_exp: bool, cur_tmp: Optional[str], outer_tmpdir: Optional[str], dir_ctx: Optional[DirCtx]) -> Tuple[List[str], Optional[str], Optional[str], bool]:
    """Finalize unwrapped subcommand with outer-expansion TMPDIR and safe-var tainting."""
    exp = outer_exp or has_outer_expansion(sub_tok)
    return [], sub_cmd, ("" if exp else resolve_sub_shell_tmpdir(cur_tmp, outer_tmpdir, sub_tok, dir_ctx)), not exp
def _align_raw_words(tokens: List[str], raw_stmt: Optional[str]) -> Tuple[List[str], Optional[List[str]], bool]:
    """Strip redirections and align raw non-redirection words when raw_stmt is provided."""
    if raw_stmt is None:
        return list(tokens), None, False
    base, raw_words = strip_redirection_tokens(tokens), extract_raw_words(raw_stmt)
    return ([], None, True) if (raw_words is None or len(raw_words) != len(base)) else (base, raw_words, False)
def _unwrap_raw_prefix(tok: str, raw_words: Optional[List[str]], idx: int, allow_env: bool = True, allow_flow: bool = True) -> str:
    """Classify leading flow/env token as 'flow', 'env', 'fail', or '' using raw_words."""
    raw_w = raw_words[idx] if (raw_words is not None and idx < len(raw_words)) else None
    if allow_flow and tok in _FLOW_KEYWORDS:
        return "fail" if (raw_w is not None and raw_w != tok) else "flow"
    if _ENV_ASSIGN_RE.match(tok):
        return "fail" if (not allow_env or (raw_w is not None and not is_raw_assign_word(raw_w, allow_ext=True))) else "env"
    return ""
def _unwrap_command_core(tokens: List[str], outer_tmpdir: Optional[str] = None, child_tmpdir: Optional[str] = None, dir_ctx: Optional[DirCtx] = None, allow_safe_vars: bool = True, raw_stmt: Optional[str] = None, tmpdir_readonly: bool = False) -> Tuple[List[str], Optional[str], Optional[str], bool, bool]:
    """Unwrap redirections, wrappers, shell -c strings, TMPDIR, and safe-var trust."""
    work, raw_words, bad_align = _align_raw_words(tokens, raw_stmt)
    if bad_align:
        return [], None, "", False, True
    idx, depth, outer_exp, eval_tmp, cur_tmp = 0, 0, not allow_safe_vars, outer_tmpdir, child_tmpdir
    can_env, can_set_tmp, can_time = True, not tmpdir_readonly, True
    while idx < len(work):
        nxt = skip_redirection_at(work, idx)
        if nxt > idx:
            idx = nxt
            continue
        tok, after_redir = strip_attached_redir_at(work, idx)
        kind = _unwrap_raw_prefix(tok, raw_words, idx, can_env, can_time)
        if kind == "fail":
            return [], None, "", False, True
        if kind:
            if kind == "env":
                eval_tmp = cur_tmp = maybe_update_tmpdir(tok, eval_tmp, cur_tmp, dir_ctx, can_set_tmp)
                can_time = False
            idx = after_redir
            continue
        base_tok = os.path.basename(tok)
        if base_tok in _ALL_WRAPPERS:
            idx, new_work, unparseable, cur_tmp, step_outer, fail_step = _step_wrapper_tmpdir(work, after_redir, base_tok, depth, eval_tmp, cur_tmp, dir_ctx)
            if fail_step:
                return [], None, "", False, True
            raw_words, work, outer_exp = (None if new_work != work else raw_words), new_work, (outer_exp or step_outer)
            if unparseable is not None:
                return (*_finish_sub_cmd(str(unparseable), unparseable, outer_exp, cur_tmp, outer_tmpdir, dir_ctx), False)
            can_env, can_set_tmp, can_time = _wrapper_env_policy(base_tok, tok, can_time, tmpdir_readonly)
            depth += 1
            continue
        rem, sub_cmd, sub_tok = _extract_shell_c([tok] + work[after_redir:])
        if sub_cmd is not None:
            return (*_finish_sub_cmd(sub_cmd, sub_tok, outer_exp, cur_tmp, outer_tmpdir, dir_ctx), False)
        return strip_redirection_tokens(rem), None, cur_tmp, not outer_exp, False
    return [], None, cur_tmp, not outer_exp, False
def unwrap_command_tokens(tokens: List[str]) -> Tuple[List[str], Optional[str]]:
    """Unwrap redirections, flow keywords, env vars, wrappers, and shell -c strings."""
    unwrapped, sub_cmd, _, _, _ = _unwrap_command_core(tokens)
    return unwrapped, sub_cmd
def unwrap_git_subcommand(tokens: List[str]) -> Tuple[Optional[str], List[str]]:
    """Extract git subcommand and its arguments after skipping git flags and redirections."""
    idx = 1
    while idx < len(tokens):
        nxt = skip_redirection_at(tokens, idx)
        if nxt > idx:
            idx = nxt
            continue
        tok, after_redir = strip_attached_redir_at(tokens, idx)
        if tok in _GIT_VAL_FLAGS:
            val_idx = _skip_redirs_loop(tokens, after_redir)
            idx = strip_attached_redir_at(tokens, val_idx)[1] if val_idx < len(tokens) else val_idx
        elif tok.startswith("-"):
            idx = after_redir
        else:
            return tok, strip_redirection_tokens(tokens[after_redir:])
    return None, []
def _has_git_flag(args: List[str], short_char: str, long_flags: Tuple[str, ...]) -> bool:
    """Return True if args contain any long flag or bundled short flag matching short_char."""
    return any(a in long_flags or (a.startswith("-") and not a.startswith("--") and short_char in a) for a in args)
def _check_git_checkout_or_restore(subcmd: str, subargs: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """Evaluate git checkout and restore arguments for working-tree mutations."""
    if subcmd == "checkout":
        return ("deny", "git_checkout") if ("--" in subargs or "." in subargs or "./" in subargs or ("HEAD" in subargs and len(subargs) > 1)) else (None, None)
    return (None, None) if (("--staged" in subargs or "-S" in subargs) and not ("--worktree" in subargs or "-W" in subargs)) else ("deny", "git_restore")
def _check_git_push(subargs: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """Evaluate git push arguments for force pushes and protected main/master targets."""
    if not _has_git_flag(subargs, "f", ("-f", "--force", "--force-with-lease")):
        return None, None
    return ("deny", "git_push_main") if any(b in subargs for b in ("main", "master", "origin/main", "origin/master")) else ("force_ask", "git_push_force")
def check_git_command(tokens: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """Analyze git command tokens. Returns (decision, reason_key) or (None, None)."""
    subcmd, subargs = unwrap_git_subcommand(tokens)
    if subcmd == "clean":
        return (None, None) if (_has_git_flag(subargs, "n", ("-n", "--dry-run")) and not _has_git_flag(subargs, "f", ("-f", "--force"))) else ("deny", "git_clean")
    if subcmd == "reset":
        return ("deny", "git_reset") if ("--hard" in subargs or "--merge" in subargs) else (None, None)
    if subcmd in ("checkout", "restore"):
        return _check_git_checkout_or_restore(subcmd, subargs)
    return _check_git_push(subargs) if subcmd == "push" else (None, None)
def _has_recursive_rm_flag(args: List[str]) -> bool:
    """Return True if rm args contain -r/-R or --recursive (incl. GNU abbrevs) before '--'."""
    head = args[: args.index("--")] if "--" in args else args
    return any((a.startswith("--r") and "--recursive".startswith(a)) or (a.startswith("-") and not a.startswith("--") and ({"r", "R"} & set(a[1:]))) for a in head)
def _restrict_rm_vars(base_cmd: str, args: List[str], safe_vars: Set[str]) -> Set[str]:
    """Strip loop_vars and leaf_only_vars on shred or recursive rm to prevent symlink traversal."""
    if not isinstance(safe_vars, _MktempVarSet) or (base_cmd != "shred" and not (base_cmd == "rm" and _has_recursive_rm_flag(args))):
        return safe_vars
    drop = safe_vars.leaf_only_vars
    return _MktempVarSet(set(safe_vars) - drop, safe_vars.subpath_vars - drop, safe_vars.file_only_vars, set(), set())
def _safe_lit_ln_var(unwrapped: List[str], lit_vars: Set[str]) -> Optional[str]:
    """Return var name only for strict `ln -s <src> \"$V/<leaf>\"` targeting a single child of V."""
    args = unwrapped[1:]
    if len(args) != 3 or args[0] not in ("-s", "--symbolic") or args[1].startswith("-"):
        return None
    m = _MKTEMP_VAR_TARGET_RE.match(args[2]) if (_has_dq_dollar0(args[2]) and not getattr(args[2], "has_locale_quote", False)) else None
    vname, subpath = (m.group(1) or m.group(2), m.group(4)) if m else ("", None)
    return vname if (vname in lit_vars and subpath and subpath not in (".", "..") and _SAFE_LIT_LEAF_RE.fullmatch(subpath)) else None
def _has_unsafe_git_c(tokens: List[str]) -> bool:
    """Return True if git global flags contain -C with anything other than exact '.'."""
    idx = 1
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "-C" and (idx + 1 >= len(tokens) or tokens[idx + 1] != "."):
            return True
        if tok.startswith("-C") and tok != "-C":
            return True
        if not tok.startswith("-"):
            return False
        idx += 2 if tok in _GIT_VAL_FLAGS else 1
    return False
def _has_env_or_prefix(tokens: List[str]) -> bool:
    """Return True if leading command prefix has an env assignment or env wrapper."""
    work, idx, saw_env = strip_redirection_tokens(tokens), 0, []
    while idx < len(work):
        tok = strip_attached_redir(work[idx])
        if tok in _FLOW_KEYWORDS:
            idx += 1
            continue
        if _ENV_ASSIGN_RE.match(tok) or os.path.basename(tok) == "env":
            return True
        base = os.path.basename(tok)
        if base not in WRAPPERS:
            return False
        idx, work, err = skip_wrapper_flags(work, idx + 1, base, env_re=_ENV_ASSIGN_RE, on_env=saw_env.append)
        if err is not None or saw_env:
            return True
    return False
def _is_hijack_assign_stmt(tokens: List[str]) -> bool:
    """Return True if any assignment token targets an env-hijack variable."""
    return any((m := _ENV_ASSIGN_RE.match(strip_attached_redir(r))) and (m.group(1) in _LIT_ENV_HIJACK_EXACT or m.group(1).startswith(_LIT_ENV_HIJACK_PREFIXES)) for r in strip_redirection_tokens(tokens))
def _is_safe_git_check_output(node: ast.Call) -> bool:
    """Return True only for subprocess.check_output(['git', ... diff/status/log/show ...])."""
    elts = node.args[0].elts if (len(node.args) == 1 and isinstance(node.args[0], (ast.List, ast.Tuple))) else []
    if not elts or not all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in elts):
        return False
    vals = [e.value for e in elts]
    if vals[0] != "git" or _has_unsafe_git_c(vals):
        return False
    sub_idx = 3 if (len(vals) >= 4 and vals[1] == "-C" and vals[2] == ".") else 1
    bad_kw = any(kw.arg is None or kw.arg in _BAD_SP_KWS for kw in node.keywords)
    return not bad_kw and len(vals) > sub_idx and vals[sub_idx] in ("diff", "status", "log", "show")
def _check_py_heredoc_node(node: ast.AST, ok_sp_funcs: Set[int], ok_sp_names: Set[int]) -> bool:
    """Validate one AST node of a read-only quoted Python heredoc."""
    if isinstance(node, ast.Import):
        return all(a.name in _SAFE_PY_IMPORTS and not a.asname for a in node.names)
    if isinstance(node, ast.ImportFrom):
        return node.module in (_SAFE_PY_IMPORTS - {"subprocess"})
    if isinstance(node, ast.Name):
        return node.id not in _UNSAFE_PY_NAMES and (node.id != "subprocess" or id(node) in ok_sp_names)
    if isinstance(node, ast.Attribute):
        return not node.attr.startswith("__") and (not (isinstance(node.value, ast.Name) and node.value.id == "subprocess") or id(node) in ok_sp_funcs)
    return not (isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith(_BAD_GIT_FLAG_PREFIXES))
def _is_readonly_python_heredoc(unwrapped: List[str], heredoc_body: str, cd_dirty: bool = False) -> bool:
    """Allow quoted stdin Python heredocs using only safe imports and read-only git check_output."""
    if unwrapped[1:] != ["-"] or not heredoc_body or getattr(heredoc_body, "expand_body", ""):
        return False
    try:
        tree = ast.parse(heredoc_body)
    except SyntaxError:
        return False
    ok_fn, ok_nm = set(), set()
    for n in (() if cd_dirty else ast.walk(tree)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "subprocess" and n.func.attr == "check_output" and _is_safe_git_check_output(n):
            ok_fn.add(id(n.func))
            ok_nm.add(id(n.func.value))
    return all(_check_py_heredoc_node(n, ok_fn, ok_nm) for n in ast.walk(tree))
def _is_safe_lit_chmod(args: List[str]) -> bool:
    """Allow only non-recursive octal chmod without flags (cannot create/swap symlinks)."""
    return len(args) >= 2 and bool(_CHMOD_OCTAL_MODE_RE.fullmatch(args[0])) and all(not a.startswith("-") for a in args[1:])
def _is_safe_lit_ro_args(base_cmd: str, args: List[str]) -> bool:
    """Reject risky flags on allowlisted read-only commands (rg, sort, printf)."""
    if base_cmd == "rg":
        return not any(a.split("=", 1)[0] in ("--pre", "--hostname-bin") for a in args)
    if base_cmd == "sort":
        return not any(a.startswith("--c") and "--compress-program".startswith(a.split("=", 1)[0]) for a in args)
    head = args[: args.index("--")] if "--" in args else args
    return base_cmd != "printf" or not any(a.startswith("-") and not a.startswith("--") and "v" in a[1:] for a in head)
def _is_readonly_lit_cmd(base_cmd: str, unwrapped: List[str], heredoc_body: str, cd_dirty: bool = False) -> bool:
    """Return True only for proven read-only commands or non-recursive octal chmod."""
    if not unwrapped or "/" in unwrapped[0]:
        return False
    if base_cmd in _LIT_READONLY_CMDS:
        return _is_safe_lit_ro_args(base_cmd, unwrapped[1:])
    if base_cmd == "chmod":
        return _is_safe_lit_chmod(unwrapped[1:])
    if base_cmd == "git":
        subcmd, _ = unwrap_git_subcommand(unwrapped)
        return not cd_dirty and subcmd in _LIT_READONLY_GIT_SUBCMDS and not _has_unsafe_git_c([strip_attached_redir(t) for t in unwrapped]) and not any(a.startswith(_BAD_GIT_FLAG_PREFIXES) for a in unwrapped[1:])
    return bool(_PY_CMD_RE.fullmatch(base_cmd) and _is_readonly_python_heredoc(unwrapped, heredoc_body, cd_dirty))
def _taint_lit_for_cmd(base_cmd: str, unwrapped: List[str], tokens: List[str], heredoc_body: str, state: Optional[MktempState]) -> None:
    """Clear or downgrade lit_subpath_vars unless command is proven read-only (or strict leaf ln -s)."""
    if state is None:
        return
    if not unwrapped:
        return state.clear_lit_subpath_vars() if _is_hijack_assign_stmt(tokens) else None
    had_env, sub = _has_env_or_prefix(tokens), next((fr for fr in reversed(state.frames) if fr["kind"] == "subshell"), None)
    if not had_env and base_cmd == "cd" and "/" not in unwrapped[0] and sub is not None:
        sub["cd_dirty"] = True
        return
    if not state.lit_subpath_vars or (not had_env and base_cmd == "trap"):
        return
    if had_env:
        state.clear_lit_subpath_vars()
    elif base_cmd == "ln":
        state.clear_lit_subpath_vars(_safe_lit_ln_var(unwrapped, state.lit_subpath_vars))
    elif not _is_readonly_lit_cmd(base_cmd, unwrapped, heredoc_body, any(fr.get("cd_dirty") for fr in state.frames)):
        state.clear_lit_subpath_vars()
def check_rm_targets(args: List[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None, safe_mktemp_vars: Optional[Set[str]] = None, raw_stmt: str = "") -> Tuple[Optional[str], Optional[str]]:
    """Audit rm arguments and paths for catastrophic deletes or non-scratch paths."""
    targets = [a for a in args if not a.startswith("-") and a != "--"]
    if not targets:
        return "force_ask", "rm_outside_scratch"
    if any(t in ("/", "~", ".", "..", "*", "/*") or t.strip() in ("", "/") for t in targets):
        return "deny", "rm_catastrophic"
    if any(not is_path_inside_allowed(t, cwd, allowed_dirs, brain_root, safe_mktemp_vars, raw_stmt) for t in targets):
        return "force_ask", "rm_outside_scratch"
    return None, None
def _eval_in_state(action: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str], extra_stmt_check: Optional[StmtHookFn], state: MktempState, depth: int, safe_vars: Set[str], subpath_vars: Set[str], file_only_vars: Optional[Set[str]] = None, defined_funcs: Optional[Set[str]] = None, lit_subpath_vars: Optional[Set[str]] = None) -> Tuple[Optional[str], Optional[str]]:
    """Evaluate a trap action inside current shell TMPDIR and supplied safe var sets."""
    return evaluate_command_line(action, cwd, allowed_dirs, brain_root, extra_stmt_check, state.chain_tmpdir, state.tmpdir_exported, state.allow_safe_vars, depth + 1, safe_vars, subpath_vars, file_only_vars, defined_funcs, lit_subpath_vars)
def _eval_trap_command(args: List[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str], safe_vars: Set[str], extra_stmt_check: Optional[StmtHookFn], state: MktempState, depth: int) -> Tuple[Optional[str], Optional[str]]:
    """Audit trap action string with current safe bindings and watch referenced vars for TOCTOU."""
    action, bad_flag = _parse_trap_action(args)
    if bad_flag or (action is not None and depth >= MAX_SUBST_DEPTH):
        return "force_ask", "parse_failure"
    if action is None:
        return None, None
    drop = state.lit_leaf_only_vars
    init_safe, init_sub, init_file = set(safe_vars) - drop, set(getattr(safe_vars, "subpath_vars", ())) - drop, set(getattr(safe_vars, "file_only_vars", ()))
    dec, rk = _eval_in_state(action, cwd, allowed_dirs, brain_root, extra_stmt_check, state, depth, init_safe, init_sub, init_file, state.defined_funcs, set(state.lit_subpath_vars) - drop)
    if not dec and (deps := {m.group(1) or m.group(2) for m in _TRAP_VAR_REF_RE.finditer(action)} & init_safe):
        state.trap_watches.append((action, deps))
    return dec, rk
def _check_tainted_traps(state: MktempState, before_safe: Set[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str], extra_stmt_check: Optional[StmtHookFn], depth: int) -> Tuple[Optional[str], Optional[str]]:
    """Re-evaluate registered traps if any referenced safe var was reassigned, unset, or cleared."""
    removed = before_safe - state.safe_vars
    if not state.trap_watches or not (removed or state.tainted_trap_vars):
        return None, None
    state.tainted_trap_vars |= removed
    for action, deps in state.trap_watches:
        if deps & state.tainted_trap_vars:
            dec, rk = _eval_in_state(action, cwd, allowed_dirs, brain_root, extra_stmt_check, state, depth, state.safe_vars - state.tainted_trap_vars, state.subpath_vars - state.tainted_trap_vars, state.file_only_vars, state.defined_funcs)
            if dec:
                return dec, rk
    return None, None
def _check_unparseable_heredoc(stmt: str, cwd: str, allowed_dirs: Optional[List[str]], brain_root: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Check unparseable heredoc commands for redirection writes outside temp/scratch."""
    m = re.search(r"(?:^|\s)(?:(?:[0-9]*>|&>)>?\s*|\btee\s+)([^\s;&|<>]+)", stmt) if has_real_heredoc(stmt) else None
    tgt = m.group(1).strip("'\"") if m else ""
    if not tgt or tgt == "/dev/null" or tgt.startswith(("&", ">&")):
        return None, None
    return (None, None) if is_path_inside_allowed(tgt, cwd or "/tmp", allowed_dirs or ["/tmp"], brain_root) else ("force_ask", "shell_heredoc_write")
def evaluate_unparseable_statement(stmt: str, heredoc_body: str = "", cwd: str = "", allowed_dirs: Optional[List[str]] = None, brain_root: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    """Fallback guard for complex bash constructs when tokenizer fails."""
    if UNPARSEABLE_DESTRUCTIVE_GIT_RE.search(stmt) or UNPARSEABLE_RM_RE.search(stmt):
        return "force_ask", "parse_failure"
    if UNPARSEABLE_FIND_DELETE_RE.search(stmt):
        return "force_ask", "rm_find_delete"
    dec, rk = check_python_unparseable(stmt, heredoc_body)
    return (dec, rk) if dec else _check_unparseable_heredoc(stmt, cwd, allowed_dirs, brain_root)
def _eval_unwrapped_command(stmt: str, heredoc_body: str, tokens: List[str], unwrapped: List[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str], safe_vars: Set[str], extra_stmt_check: Optional[StmtHookFn], in_heredoc_pipe: bool = False, state: Optional[MktempState] = None, _subst_depth: int = 0) -> Tuple[Optional[str], Optional[str]]:
    """Run extra hooks and command-specific safety checks on an unwrapped command."""
    base_cmd = os.path.basename(unwrapped[0]) if unwrapped else ""
    if not extra_stmt_check:
        dec, rk = None, None
    elif getattr(extra_stmt_check, "_accepts_heredoc_pipe", False):
        dec, rk = extra_stmt_check(stmt, tokens, base_cmd, unwrapped, cwd, allowed_dirs, brain_root, safe_vars, in_heredoc_pipe)
    else:
        dec, rk = extra_stmt_check(stmt, tokens, base_cmd, unwrapped, cwd, allowed_dirs, brain_root, safe_vars)
    if dec:
        return dec, rk
    _taint_lit_for_cmd(base_cmd, unwrapped, tokens, heredoc_body, state)
    if not unwrapped:
        return None, None
    if base_cmd == "git":
        return check_git_command(unwrapped)
    if base_cmd in ("rm", "rmdir", "unlink", "shred"):
        return check_rm_targets(unwrapped[1:], cwd, allowed_dirs, brain_root, _restrict_rm_vars(base_cmd, unwrapped[1:], safe_vars), raw_stmt=stmt)
    if base_cmd == "find" and any(strip_attached_redir(a) == "-delete" for a in unwrapped[1:]):
        return "force_ask", "rm_find_delete"
    if base_cmd == "trap" and state is not None:
        return _eval_trap_command(unwrapped[1:], cwd, allowed_dirs, brain_root, safe_vars, extra_stmt_check, state, _subst_depth)
    return check_python_inline(unwrapped, stmt, heredoc_body)
_LEX_OPS = SimpleNamespace(parse_shell_statements=parse_shell_statements, advance_quote_state=advance_quote_state, skip_redirection_at=skip_redirection_at, strip_redirection_tokens=strip_redirection_tokens, strip_attached_redir=strip_attached_redir, strip_attached_redir_at=strip_attached_redir_at, scan_balanced_pair=scan_balanced_pair, tokenize_shell_tokens=tokenize_shell_tokens, skip_wrapper_flags=skip_wrapper_flags, find_arith_close=find_arith_close, extract_arith_regions=extract_arith_regions)
def _eval_post_stmt(stmt: str, heredoc_body: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str], state: MktempState, before_safe: Set[str], extra_stmt_check: Optional[StmtHookFn], child_tmp: Optional[str], depth: int) -> Tuple[Optional[str], Optional[str]]:
    """Re-check tainted traps, taint literal vars on command substitutions, and audit substitutions."""
    dec, rk = _check_tainted_traps(state, before_safe, cwd, allowed_dirs, brain_root, extra_stmt_check, depth)
    if not dec and state.lit_subpath_vars and any(op in stmt for op in ("$(", "`", "<(", ">(")):
        state.clear_lit_subpath_vars()
    return (dec, rk) if dec else check_substitutions(stmt, cwd, allowed_dirs, brain_root, extra_stmt_check, evaluate_command_line, depth, child_tmp, None if child_tmp is None else True, heredoc_body=heredoc_body)
def _eval_single_statement(stmt: str, heredoc_body: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str], state: MktempState, extra_stmt_check: Optional[StmtHookFn], in_heredoc_pipe: bool = False, next_sep: str = "", _subst_depth: int = 0) -> Tuple[Optional[str], Optional[str], Optional[str], bool]:
    """Parse and evaluate one non-empty statement; return (dec, rk, added_var, failed)."""
    before_safe = set(state.safe_vars)
    try:
        tokens, unclosed_exp = tokenize_shell_tokens_with_state(stmt)
    except Exception:
        had_traps = bool(state.trap_watches)
        state.reset_on_parse_error()
        if had_traps:
            return "force_ask", "parse_failure", None, True
        dec, rk = evaluate_unparseable_statement(stmt, heredoc_body, cwd, allowed_dirs, brain_root)
        return (*((dec, rk) if dec else check_substitutions(stmt, cwd, allowed_dirs, brain_root, extra_stmt_check, evaluate_command_line, _subst_depth, heredoc_body=heredoc_body)), None, True)
    if not tokens or unclosed_exp:
        return ("force_ask", "parse_failure", None, True) if unclosed_exp else (None, None, None, False)
    added_var = _step_mktemp_state(stmt, tokens, cwd, allowed_dirs, brain_root, state, _LEX_OPS, next_sep)
    dec, rk = _check_tainted_traps(state, before_safe, cwd, allowed_dirs, brain_root, extra_stmt_check, _subst_depth)
    if dec:
        return dec, rk, added_var, False
    child_tmp = state.effective_child_tmpdir()
    unwrapped, sub_cmd, sub_tmpdir, allow_sub_vars, fail_closed = _unwrap_command_core(tokens, state.chain_tmpdir, child_tmp, (cwd, allowed_dirs, brain_root), state.allow_safe_vars, stmt, state.tmpdir_readonly)
    if fail_closed:
        return "force_ask", "parse_failure", None, True
    if sub_cmd is not None:
        state.clear_lit_subpath_vars()
        dec, rk = evaluate_command_line(sub_cmd, cwd, allowed_dirs, brain_root, extra_stmt_check, sub_tmpdir, None if sub_tmpdir is None else True, allow_sub_vars, _subst_depth=_subst_depth)
    else:
        eff_vars: Set[str] = _MktempVarSet(state.safe_vars, state.subpath_vars, state.file_only_vars, state.loop_vars(), state.lit_leaf_only_vars) if allow_sub_vars else set()
        dec, rk = _eval_unwrapped_command(stmt, heredoc_body, tokens, unwrapped, cwd, allowed_dirs, brain_root, eff_vars, extra_stmt_check, in_heredoc_pipe, state, _subst_depth)
    dec, rk = (dec, rk) if dec else _eval_post_stmt(stmt, heredoc_body, cwd, allowed_dirs, brain_root, state, before_safe, extra_stmt_check, child_tmp, _subst_depth)
    return dec, rk, added_var, False
def _step_heredoc_pipe(stmt: str, sep: str, pipe_hd: bool, grp_hd: List[bool], last_grp_hd: bool) -> Tuple[bool, bool]:
    """Advance active heredoc-pipeline state across separators and group boundaries."""
    stmt_hd = bool(stmt) and has_real_heredoc(stmt)
    if sep in ("(", "{"):
        grp_hd.append(False)
        return pipe_hd, False
    if sep in (")", "}"):
        return False, (stmt_hd or pipe_hd or (grp_hd.pop() if grp_hd else False))
    if sep in ("|", "|&"):
        return (stmt_hd or pipe_hd or last_grp_hd), False
    if grp_hd and stmt:
        grp_hd[-1] = (stmt_hd or pipe_hd) if sep in ("", ";", "\n") else False
    return False, False
def evaluate_command_line(cmd_str: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None, extra_stmt_check: Optional[StmtHookFn] = None, initial_tmpdir: Optional[str] = None, initial_tmpdir_exported: Optional[bool] = None, allow_mktemp_safe_vars: bool = True, _subst_depth: int = 0, initial_safe_vars: Optional[Set[str]] = None, initial_subpath_vars: Optional[Set[str]] = None, initial_file_only_vars: Optional[Set[str]] = None, initial_defined_funcs: Optional[Set[str]] = None, initial_lit_subpath_vars: Optional[Set[str]] = None) -> Tuple[Optional[str], Optional[str]]:
    """Evaluate whole command line sequentially while tracking safe mktemp/scratch/loop vars."""
    state = MktempState(initial_tmpdir, initial_tmpdir_exported, allow_mktemp_safe_vars)
    state.safe_vars.update(initial_safe_vars or ())
    state.subpath_vars.update(initial_subpath_vars or ())
    state.file_only_vars.update(initial_file_only_vars or ())
    state.defined_funcs.update(initial_defined_funcs or ())
    state.lit_subpath_vars.update(initial_lit_subpath_vars or ())
    prev_sep, pipe_hd, grp_hd, last_grp_hd = "", False, [], False
    stmts = parse_shell_statements_with_ops(cmd_str)
    for idx, (stmt, heredoc_body, sep) in enumerate(stmts):
        added_var, failed = None, False
        if stmt:
            next_sep = stmts[idx + 1][2] if (not sep and idx + 1 < len(stmts) and not stmts[idx + 1][0]) else sep
            dec, rk, added_var, failed = _eval_single_statement(stmt, heredoc_body, cwd, allowed_dirs, brain_root, state, extra_stmt_check, pipe_hd, next_sep, _subst_depth)
            if dec:
                return dec, rk
        pipe_hd, last_grp_hd = _step_heredoc_pipe(stmt, sep, pipe_hd, grp_hd, last_grp_hd)
        if not failed:
            state.finish_statement(prev_sep, sep, added_var)
        prev_sep = sep
    return None, None
