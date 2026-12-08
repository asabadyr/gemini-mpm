#!/usr/bin/env python3
"""TMPDIR resolution, mktemp -d validation, and allowed path safety checks.

Pure Python 3 standard library + leaf shell_tokens only (Python >=3.8 compatible).
"""

import os
import re
from typing import Any, Iterable, List, Optional, Set, Tuple

from shell_tokens import (
    advance_quote_state,
    parse_shell_statements,
    scan_ansi_c_quote,
    scan_atomic_expansion,
    scan_backtick,
    scan_balanced_pair,
    tokenize_shell_tokens,
)

DirCtx = Tuple[str, List[str], Optional[str]]
ENV_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(\[[^\]]*\])?(\+?=)(.*)$", re.DOTALL)
PARAM_ASSIGN_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*):?=")
_MKTEMP_VAR_TARGET_RE = re.compile(r"^(?:\$([A-Za-z_][A-Za-z0-9_]*)|\$\{([A-Za-z_][A-Za-z0-9_]*)(:\?[^}$`\\]*)?\})(?:/(.*))?$")
_TMPDIR_EXPR_RE = re.compile(r"^(?:\$TMPDIR|\$\{TMPDIR(?:(:-|:=|-)([^}]*))?\})(?:/(.*))?$")
_LIVE_TMPDIR_REF_RE = re.compile(r"\$(?:TMPDIR\b|\{TMPDIR\b)")
_FORBIDDEN_MKTEMP_CHARS = ("$", "`", "\\")
_FORBIDDEN_MKTEMP_ROOT_CHARS = ("*", "?", "[", "]", "{", "}")
_UNSET_TMPDIR = "\0unset"
_EMPTY_TMPDIR = "\0empty"


class _MktempVarSet(set):
    """Set of bound safe mktemp -d vars paired with unbroken-&& subpath-eligible vars."""

    def __init__(self, safe_vars: Iterable[str] = (), subpath_vars: Optional[Set[str]] = None) -> None:
        super().__init__(safe_vars)
        self.subpath_vars: Set[str] = set(safe_vars) if subpath_vars is None else set(subpath_vars)


def _is_rel_inside(norm_dir: str, base: str, allow_exact: bool) -> bool:
    """Return True if norm_dir is inside base (or equal when allow_exact is True)."""
    try:
        rel = os.path.relpath(norm_dir, base)
        return not rel.startswith("..") and (allow_exact or rel != ".")
    except ValueError:
        return False


def _is_dir_inside_allowed(norm_dir: str, allowed_dirs: List[str], brain_root: Optional[str] = None, allow_exact_root: bool = False) -> bool:
    """Return True if resolved norm_dir sits inside allowed_dirs or brain scratch."""
    if any(_is_rel_inside(norm_dir, base, allow_exact_root) for base in allowed_dirs):
        return True
    if brain_root:
        try:
            parts = os.path.relpath(norm_dir, brain_root).split(os.sep)
            return not parts[0].startswith("..") and len(parts) >= 2 and parts[1] == "scratch" and (len(parts) >= 3 or allow_exact_root)
        except ValueError:
            pass
    return False


def _has_dotdot_traversal(value: str) -> bool:
    """Return True if value contains '..' segments (including inside {a,b} brace expansions)."""
    if ".." in value.replace("\\", "/").split("/"):
        return True
    return "{" in value and "}" in value and ".." in re.split(r"[/\\,{}]", value)


def _has_forbidden_mktemp_chars(value: str) -> bool:
    """Return True if value contains shell expansions, locale quotes, backslashes, or '..'."""
    return any(ch in value for ch in _FORBIDDEN_MKTEMP_CHARS) or bool(getattr(value, "has_locale_quote", False)) or _has_dotdot_traversal(value)


def _has_root_split_or_glob_chars(value: str) -> bool:
    """Return True if value contains whitespace, glob metacharacters, or brace chars."""
    return any(ch.isspace() or ch in _FORBIDDEN_MKTEMP_ROOT_CHARS for ch in value)


def _has_forbidden_mktemp_root_chars(value: str) -> bool:
    """Return True if mktemp root/template contains forbidden, split, or glob/brace chars."""
    return _has_forbidden_mktemp_chars(value) or _has_root_split_or_glob_chars(value)


def _has_dq_dollar0(tok: str) -> bool:
    """Return True if tok starts with a live, double-quoted '$' expansion."""
    return 0 in getattr(tok, "live_dollars", ()) and 0 in getattr(tok, "dq_dollars", ())


def _is_safe_mktemp_root(dir_path: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None) -> bool:
    """Return True if dir_path resolves inside system temp (/tmp, /var/folders) or scratch."""
    if not dir_path or dir_path.startswith("~") or _has_forbidden_mktemp_root_chars(dir_path):
        return False
    norm_dir = os.path.realpath(os.path.abspath(dir_path if os.path.isabs(dir_path) else os.path.join(cwd, dir_path)))
    if _has_root_split_or_glob_chars(norm_dir):
        return False
    if _is_dir_inside_allowed(norm_dir, allowed_dirs, brain_root, allow_exact_root=True):
        return True
    return any(_is_rel_inside(norm_dir, os.path.realpath(m), False) for m in ("/var/folders", "/private/var/folders"))


def _has_unsafe_path_syntax(target: str) -> bool:
    """Return True if target uses tilde, backticks, backslashes, or locale quotes."""
    return not target or target.startswith("~") or "`" in target or "\\" in target or bool(getattr(target, "has_locale_quote", False))


def _is_glob_path_allowed(target: str, glob_idx: int, cwd: str, allowed_dirs: List[str], brain_root: Optional[str]) -> bool:
    """Check globbed path prefix inside allowed dirs while rejecting '..' traversal."""
    if _has_dotdot_traversal(target):
        return False
    prefix = target[:glob_idx]
    prefix_dir = (prefix.rstrip("/") or "/") if prefix.endswith("/") else os.path.dirname(prefix)
    if not prefix_dir:
        return False
    abs_dir = prefix_dir if os.path.isabs(prefix_dir) else os.path.join(cwd, prefix_dir)
    allow_exact = bool(not prefix.endswith("/") and os.path.basename(prefix))
    return _is_dir_inside_allowed(os.path.realpath(os.path.abspath(abs_dir)), allowed_dirs, brain_root, allow_exact)


def is_path_inside_allowed(
    target: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None,
    safe_mktemp_vars: Optional[Set[str]] = None, raw_stmt: str = "",
) -> bool:
    """Check if target resolves inside allowed_dirs, brain scratch, or bound mktemp -d."""
    if _has_unsafe_path_syntax(target):
        return False
    if "$" in target:
        return _is_safe_mktemp_var_target(target, raw_stmt, safe_mktemp_vars)
    if _has_dotdot_traversal(target):
        return False
    glob_indices = [target.find(ch) for ch in ("*", "?", "[", "]") if ch in target]
    if glob_indices:
        return _is_glob_path_allowed(target, min(glob_indices), cwd, allowed_dirs, brain_root)
    abs_path = target if os.path.isabs(target) else os.path.join(cwd, target)
    return _is_dir_inside_allowed(os.path.realpath(os.path.abspath(abs_path)), allowed_dirs, brain_root, False)


def _unwrap_cmd_sub(rhs: str, lex_ops: Any = None) -> Optional[str]:
    """Extract inner command from $(...) or `...`, rejecting compound/trailing suffixes."""
    val = rhs.strip()
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        val = val[1:-1].strip()
    if val.startswith("$(") and val.endswith(")"):
        sbp = lex_ops.scan_balanced_pair if lex_ops is not None else scan_balanced_pair
        return val[2:-1].strip() if sbp(val, 2, "(", ")") == len(val) else None
    if val.startswith("`") and val.endswith("`") and val.count("`") == 2 and len(val) > 2:
        return val[1:-1].strip()
    return None


def _slice_token(tok: str, start: int) -> str:
    """Slice tok[start:] while shifting live_dollars and quote-provenance flags on ShellToken."""
    sub = tok[start:]
    if not hasattr(tok, "live_dollars"):
        return sub
    return tok.__class__(
        sub, False, getattr(tok, "has_quotes", False),
        tuple(p - start for p in tok.live_dollars if p >= start),
        getattr(tok, "has_locale_quote", False),
        getattr(tok, "has_backticks", False),
        tuple(p - start for p in getattr(tok, "dq_dollars", ()) if p >= start),
    )


def _resolve_tmpdir_var(op: Optional[str], fb: Optional[str], prior: Optional[str], dir_ctx: DirCtx) -> str:
    """Resolve $TMPDIR / ${TMPDIR...} against prior state and host env; return '' if unsafe."""
    if prior == "":
        return ""
    if op is not None and (not fb or "'" in fb or '"' in fb or not _is_safe_mktemp_root(fb, *dir_ctx)):
        return ""
    eff = os.environ.get("TMPDIR") if prior is None else prior
    if not eff or eff in (_UNSET_TMPDIR, _EMPTY_TMPDIR):
        return fb if op in (":-", ":=") else ""
    return eff if _is_safe_mktemp_root(eff, *dir_ctx) else ""


def _resolve_tmpdir_joined(expr: str, prior: Optional[str], dir_ctx: DirCtx, strip_leaf: bool = False) -> str:
    """Resolve double-quoted leading $TMPDIR/${TMPDIR...} expr (or parent dir when strip_leaf=True)."""
    if not expr.startswith("$") or getattr(expr, "has_locale_quote", False) or not _has_dq_dollar0(expr):
        return ""
    m = _TMPDIR_EXPR_RE.match(expr)
    if not m or (m.group(3) is not None and _has_forbidden_mktemp_root_chars(m.group(3))) or (strip_leaf and not m.group(3)):
        return ""
    base = _resolve_tmpdir_var(m.group(1), m.group(2), prior, dir_ctx)
    if not base:
        return ""
    tail = m.group(3) or ""
    sub = (os.path.dirname(tail) if strip_leaf else tail).lstrip("/")
    joined = os.path.join(base, sub) if sub else base
    return joined if _is_safe_mktemp_root(joined, *dir_ctx) else ""


def _resolve_mktemp_dir(expr: str, prior: Optional[str], dir_ctx: DirCtx, is_assign: bool = False) -> str:
    """Resolve literal or leading $TMPDIR/${TMPDIR...} directory; return '' if unsafe."""
    if getattr(expr, "has_locale_quote", False):
        return ""
    if is_assign and expr == "":
        return _EMPTY_TMPDIR
    if "$" in expr:
        return _resolve_tmpdir_joined(expr, prior, dir_ctx, strip_leaf=False)
    return expr if _is_safe_mktemp_root(expr, *dir_ctx) else ""


def resolve_tmpdir_assign(tok: str, prior: Optional[str], dir_ctx: DirCtx) -> str:
    """Evaluate a TMPDIR=... / TMPDIR+=... token relative to prior TMPDIR."""
    m_env = ENV_ASSIGN_RE.match(tok)
    if not m_env or m_env.group(2) or m_env.group(3) != "=":
        return ""
    return _resolve_mktemp_dir(_slice_token(tok, m_env.start(4)), prior, dir_ctx, True)


def has_outer_expansion(tok: Optional[str]) -> bool:
    """Return True if tok carries live outer $, backtick, or locale-quote expansions."""
    return bool(
        tok is not None
        and (getattr(tok, "live_dollars", ()) or getattr(tok, "has_backticks", False) or getattr(tok, "has_locale_quote", False))
    )


def apply_env_flag_to_tmpdir(raw_flag: str, matched: Optional[str], val: Optional[str], cur_tmp: Optional[str]) -> Optional[str]:
    """Update child TMPDIR tracking for one env wrapper flag (-i, -, -u, --unset, -S)."""
    if raw_flag in ("-", "--ignore-environment") or (not raw_flag.startswith("--") and raw_flag.startswith("-") and "i" in raw_flag[1:]):
        cur_tmp = _UNSET_TMPDIR
    if matched in ("-u", "--unset"):
        if val is None or "$" in val or has_outer_expansion(val):
            return ""
        if val == "TMPDIR":
            return _UNSET_TMPDIR
    if matched in ("-S", "--split-string") and has_outer_expansion(val):
        return ""
    return cur_tmp


def has_live_tmpdir_ref(tok: str) -> bool:
    """Return True if tok contains an outer-expanded $TMPDIR or ${TMPDIR...} reference."""
    live = getattr(tok, "live_dollars", ())
    return bool(live) and any(m.start() in live for m in _LIVE_TMPDIR_REF_RE.finditer(tok))


def is_concrete_safe_tmpdir(tmpdir: Optional[str], dir_ctx: DirCtx) -> bool:
    """Return True if tmpdir resolves concretely to a safe temp/scratch directory."""
    eff = os.environ.get("TMPDIR") if tmpdir is None else tmpdir
    return bool(eff) and eff not in (_UNSET_TMPDIR, _EMPTY_TMPDIR) and _is_safe_mktemp_root(eff, *dir_ctx)


def maybe_update_tmpdir(tok: str, eval_tmp: Optional[str], cur_tmp: Optional[str], dir_ctx: Optional[DirCtx]) -> Optional[str]:
    """Update TMPDIR from tok if tok targets TMPDIR and dir_ctx is active."""
    if dir_ctx is not None and tok.startswith(("TMPDIR=", "TMPDIR+=", "TMPDIR[")):
        return resolve_tmpdir_assign(tok, eval_tmp, dir_ctx)
    return cur_tmp


def resolve_sub_shell_tmpdir(cur_tmp: Optional[str], outer_tmpdir: Optional[str], sub_tok: Optional[str], dir_ctx: Optional[DirCtx]) -> Optional[str]:
    """Taint subshell TMPDIR if outer quotes expanded $TMPDIR under an unsafe outer env."""
    if dir_ctx is None or not cur_tmp or cur_tmp == outer_tmpdir or sub_tok is None:
        return cur_tmp
    return "" if (has_live_tmpdir_ref(sub_tok) and not is_concrete_safe_tmpdir(outer_tmpdir, dir_ctx)) else cur_tmp


def _skip_param_atom(stmt: str, i: int, in_sq: bool, in_dq: bool, escaped: bool) -> Optional[int]:
    """Return end index to skip $'...' or subshell $(..)/`..` when scanning param assigns."""
    if escaped or in_sq:
        return None
    if not in_dq and stmt.startswith("$'", i):
        end = scan_ansi_c_quote(stmt, i)
        return len(stmt) if end is None else end
    if stmt.startswith("$(", i):
        end = scan_atomic_expansion(stmt, i)
        return len(stmt) if end is None else end
    if stmt[i] == "`":
        end = scan_backtick(stmt, i + 1)
        return len(stmt) if end is None else end
    return None


def find_top_level_param_assigns(stmt: str) -> Set[str]:
    """Return VAR names mutated via ${VAR:=...}/${VAR=...} outside subshells."""
    found: Set[str] = set()
    in_sq = in_dq = escaped = False
    i, length = 0, len(stmt)
    while i < length:
        skip = _skip_param_atom(stmt, i, in_sq, in_dq, escaped)
        if skip is not None:
            i = skip
            continue
        if not escaped and not in_sq and stmt.startswith("${", i):
            m = PARAM_ASSIGN_RE.match(stmt, i)
            if m:
                found.add(m.group(1))
        _, in_sq, in_dq, escaped = advance_quote_state(stmt[i], in_sq, in_dq, escaped)
        i += 1
    return found


def _extract_mktemp_args(mktemp_cmd_str: str, chain_tmpdir: Optional[str], dir_ctx: DirCtx, lex_ops: Any = None) -> Optional[Tuple[Optional[str], List[str]]]:
    """Parse inner mktemp statement and return (local_tmpdir, mktemp_args) if valid."""
    p_stmts = lex_ops.parse_shell_statements if lex_ops is not None else parse_shell_statements
    t_toks = lex_ops.tokenize_shell_tokens if lex_ops is not None else tokenize_shell_tokens
    stmts = p_stmts(mktemp_cmd_str)
    try:
        tokens = t_toks(stmts[0][0]) if (len(stmts) == 1 and not stmts[0][1]) else []
    except Exception:
        return None
    local_tmpdir, idx = chain_tmpdir, 0
    while idx < len(tokens):
        m_env = ENV_ASSIGN_RE.match(tokens[idx])
        if not m_env:
            break
        if m_env.group(1) == "IFS":
            return None
        if m_env.group(1) == "TMPDIR":
            local_tmpdir = resolve_tmpdir_assign(tokens[idx], local_tmpdir, dir_ctx)
        idx += 1
    return (local_tmpdir, tokens[idx + 1 :]) if (idx < len(tokens) and os.path.basename(tokens[idx]) == "mktemp") else None


def _parse_mktemp_opt_dir(a: str, args: List[str], i: int) -> Tuple[bool, Optional[str], int]:
    """Parse -p/--tmpdir option, returning (valid, dir_value, next_index)."""
    if a in ("-p", "--tmpdir"):
        ok = i + 1 < len(args) and (a == "-p" or not args[i + 1].startswith("-"))
        return (True, args[i + 1], i + 2) if ok else (False, None, i + 1)
    return True, _slice_token(a, 2 if a.startswith("-p") else a.find("=") + 1), i + 1


def _parse_mktemp_opt_suffix(a: str, args: List[str], i: int) -> Tuple[bool, bool, int]:
    """Parse -t/--suffix option, returning (valid, sets_has_t, next_index)."""
    if not a.startswith("--suffix=") and (i + 1 >= len(args) or (a == "-t" and not args[i + 1])):
        return False, False, i + 1
    val = _slice_token(a, a.find("=") + 1) if a.startswith("--suffix=") else args[i + 1]
    return not ("/" in val or _has_forbidden_mktemp_root_chars(val)), (a == "-t"), i + (1 if a.startswith("--suffix=") else 2)


def _consume_one_mktemp_flag(a: str, args: List[str], i: int, has_d: bool, has_t: bool, explicit_dir: Optional[str]) -> Optional[Tuple[bool, bool, bool, Optional[str], int]]:
    """Consume one flag token at args[i], or return None if a is positional."""
    if a in ("-d", "--directory"):
        return True, True, has_t, explicit_dir, i + 1
    if a in ("-p", "--tmpdir") or a.startswith(("-p", "--tmpdir=")):
        ok, new_dir, nxt = _parse_mktemp_opt_dir(a, args, i)
        return ok, has_d, has_t, new_dir, nxt
    if a in ("-t", "--suffix") or a.startswith("--suffix="):
        ok, got_t, nxt = _parse_mktemp_opt_suffix(a, args, i)
        return ok, has_d, has_t or got_t, explicit_dir, nxt
    if a.startswith("-") and not a.startswith("--"):
        return ("p" not in a), has_d or ("d" in a), has_t or ("t" in a), explicit_dir, i + 1
    return None


def _parse_mktemp_flags(args: List[str]) -> Optional[Tuple[bool, bool, Optional[str], List[str]]]:
    """Parse mktemp CLI flags, returning (has_d, has_t, explicit_dir, positional) or None."""
    has_d, has_t, explicit_dir, pos, i = False, False, None, [], 0
    while i < len(args):
        if args[i] == "--":
            return has_d, has_t, explicit_dir, pos + args[i + 1 :]
        res = _consume_one_mktemp_flag(args[i], args, i, has_d, has_t, explicit_dir)
        if res is None:
            pos.append(args[i])
            i += 1
            continue
        if not res[0]:
            return None
        _, has_d, has_t, explicit_dir, i = res
    return has_d, has_t, explicit_dir, pos


def _validate_mktemp_positional(tmpl: str, has_t: bool, explicit_dir: Optional[str], dir_ctx: DirCtx, chain_tmpdir: Optional[str]) -> bool:
    """Validate positional mktemp template and its resolved parent/target directory."""
    if has_t or not tmpl or tmpl.startswith("~") or tmpl.endswith("/") or os.path.basename(tmpl) in (".", ".."):
        return False
    if explicit_dir is not None:
        rdir = "" if ("/" in tmpl or _has_forbidden_mktemp_root_chars(tmpl)) else _resolve_mktemp_dir(explicit_dir, chain_tmpdir, dir_ctx)
        return bool(rdir) and _is_safe_mktemp_root(os.path.join(rdir, tmpl), *dir_ctx)
    if "$" in tmpl:
        return bool(_resolve_tmpdir_joined(tmpl, chain_tmpdir, dir_ctx, strip_leaf=True))
    return "/" in tmpl and not _has_forbidden_mktemp_root_chars(tmpl) and _is_safe_mktemp_root(os.path.dirname(tmpl) or "/", *dir_ctx)


def _check_mktemp_cmd_safe(
    mktemp_cmd_str: str, cwd: str, allowed_dirs: List[str],
    brain_root: Optional[str] = None, chain_tmpdir: Optional[str] = None, lex_ops: Any = None,
) -> bool:
    """Verify inner mktemp command uses -d and resolves strictly inside safe temp/scratch."""
    dir_ctx: DirCtx = (cwd, allowed_dirs, brain_root)
    extracted = _extract_mktemp_args(mktemp_cmd_str, chain_tmpdir, dir_ctx, lex_ops)
    parsed = _parse_mktemp_flags(extracted[1]) if extracted else None
    if not extracted or not parsed or not parsed[0] or len(parsed[3]) > 1:
        return False
    _, has_t, explicit_dir, positional = parsed
    local_tmpdir = extracted[0]
    if positional:
        return _validate_mktemp_positional(positional[0], has_t, explicit_dir, dir_ctx, chain_tmpdir)
    if explicit_dir is not None:
        return bool(_resolve_mktemp_dir(explicit_dir, chain_tmpdir, dir_ctx))
    if local_tmpdir in (None, _UNSET_TMPDIR):
        host = os.environ.get("TMPDIR") if local_tmpdir is None else None
        return not host or _is_safe_mktemp_root(host, *dir_ctx)
    return local_tmpdir != _EMPTY_TMPDIR and _is_safe_mktemp_root(local_tmpdir, *dir_ctx)


def _has_nonlive_var_in_stmt(raw_stmt: str, var_name: str, lex_ops: Any = None) -> bool:
    """Return True if raw_stmt references $var_name outside double quotes (single quotes/unquoted/escapes)."""
    t_toks = lex_ops.tokenize_shell_tokens if lex_ops is not None else tokenize_shell_tokens
    try:
        tokens = t_toks(raw_stmt)
    except Exception:
        return True
    pat = re.compile(rf"\$(?:\{{{re.escape(var_name)}(?::\?[^}}$`\\]*)?\}}|{re.escape(var_name)}\b)")
    return any(any(m.start() not in getattr(t, "dq_dollars", ()) for m in pat.finditer(t)) for t in tokens)


def _is_safe_mktemp_subpath(
    var_name: str, subpath: str, has_colon_q: bool,
    safe_vars: Set[str], subpath_vars: Optional[Set[str]],
) -> bool:
    """Require subpath targets to stay inside an unbroken && chain or use ${VAR:?}."""
    if subpath.startswith("~") or _has_forbidden_mktemp_chars(subpath):
        return False
    allowed_sub = subpath_vars if subpath_vars is not None else getattr(safe_vars, "subpath_vars", safe_vars)
    return has_colon_q or var_name in allowed_sub


def _is_safe_mktemp_var_target(
    target: str, raw_stmt: str, safe_vars: Optional[Set[str]],
    lex_ops: Any = None, subpath_vars: Optional[Set[str]] = None,
) -> bool:
    """Allow double-quoted $VAR / ${VAR} / ${VAR:?} targets bound to safe mktemp -d vars."""
    m = None if (not safe_vars or getattr(target, "has_locale_quote", False)) else _MKTEMP_VAR_TARGET_RE.match(target)
    if not m:
        return False
    var_name, has_colon_q, subpath = (m.group(1) or m.group(2)), bool(m.group(3)), m.group(4)
    if var_name not in safe_vars:
        return False
    if subpath is not None and not _is_safe_mktemp_subpath(var_name, subpath, has_colon_q, safe_vars, subpath_vars):
        return False
    if hasattr(target, "dq_dollars"):
        return _has_dq_dollar0(target)
    return not (raw_stmt and _has_nonlive_var_in_stmt(raw_stmt, var_name, lex_ops))
