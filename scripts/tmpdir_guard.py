#!/usr/bin/env python3
"""TMPDIR resolution, mktemp -d validation, and allowed path safety checks (Python >=3.8 stdlib)."""

import os
import re
import tempfile
from typing import Any, Iterable, List, Optional, Set, Tuple

from guard_common import _env_short_prefix
from shell_tokens import advance_quote_state, parse_shell_statements, scan_ansi_c_quote, scan_atomic_expansion, scan_backtick, scan_balanced_pair, tokenize_shell_tokens

DirCtx = Tuple[str, List[str], Optional[str]]
ENV_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(\[[^\]]*\])?(\+?=)(.*)$", re.DOTALL)
PARAM_ASSIGN_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*):?=")
_LOOP_VAR_REF_RE = re.compile(r"\$(?:([A-Za-z_][A-Za-z0-9_]*)|\{([A-Za-z_][A-Za-z0-9_]*)\})")
_MKTEMP_VAR_TARGET_RE = re.compile(r"^(?:\$([A-Za-z_][A-Za-z0-9_]*)|\$\{([A-Za-z_][A-Za-z0-9_]*)(:\?[^}$`\\]*)?\})(?:/(.*))?$")
_TMPDIR_EXPR_RE = re.compile(r"^(?:\$TMPDIR|\$\{TMPDIR(?:(:-|:=|-)([^}]*))?\})(?:/(.*))?$")
_LIVE_TMPDIR_REF_RE = re.compile(r"\$(?:TMPDIR\b|\{TMPDIR\b)")
_FORBIDDEN_MKTEMP_CHARS = ("$", "`", "\\")
_FORBIDDEN_MKTEMP_ROOT_CHARS = ("*", "?", "[", "]", "{", "}")
_FORBIDDEN_LITERAL_TMP_CHARS = set("$`\\~*?[]{} \t\r\n;|&<>'\"")
_STATIC_TEMP_ROOTS = ("/tmp", "/private/tmp", "/var/tmp", "/private/var/tmp")
_VAR_FOLDERS_ROOT_RE = re.compile(r"^(?:/private)?/var/folders/[A-Za-z0-9_+-]{2}/[A-Za-z0-9_+-]+/T$")
_VAR_FOLDERS_SUBDIR_RE = re.compile(r"^(?:/private)?/var/folders/[A-Za-z0-9_+-]{2}/[A-Za-z0-9_+-]+/T/(.+)$")
_WRAPPER_CMDS = {"sudo", "time", "nohup", "command", "builtin", "exec", "env"}
_RAW_REDIR_OPS = ("<<<", "<<-", "&>>", "<<", ">>", "<>", ">|", ">&", "<&", "&>", ">", "<")
_RAW_FD_RE = re.compile(r"^(?:[0-9]+|\{[A-Za-z_][A-Za-z0-9_]*\})$")
_RAW_ASSIGN_LHS_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", re.DOTALL)
_RAW_ENV_LHS_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(?:\[[^\]'\"\\]+\])?\+?=")
_UNSET_TMPDIR, _EMPTY_TMPDIR = "\0unset", "\0empty"


class _MktempVarSet(set):
    """Set of safe mktemp/scratch vars paired with subpath, file-only, loop, and leaf-only vars."""
    def __init__(self, safe_vars: Iterable[str] = (), subpath_vars: Optional[Set[str]] = None, file_only_vars: Optional[Set[str]] = None, loop_vars: Optional[Set[str]] = None, leaf_only_vars: Optional[Set[str]] = None) -> None:
        super().__init__(safe_vars)
        self.subpath_vars, self.file_only_vars, self.loop_vars, self.leaf_only_vars = (set(safe_vars) if subpath_vars is None else set(subpath_vars)), set(file_only_vars or ()), set(loop_vars or ()), set(leaf_only_vars or ())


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
    try:
        parts = os.path.relpath(norm_dir, brain_root).split(os.sep) if brain_root else [".."]
        return not parts[0].startswith("..") and len(parts) >= 2 and parts[1] == "scratch" and (len(parts) >= 3 or allow_exact_root)
    except ValueError:
        return False


def _has_dotdot_traversal(value: str) -> bool:
    """Return True if value contains '..' segments (including inside {a,b} brace expansions)."""
    return (".." in value.replace("\\", "/").split("/")) or ("{" in value and "}" in value and ".." in re.split(r"[/\\,{}]", value))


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
    prefix = "" if _has_dotdot_traversal(target) else target[:glob_idx]
    prefix_dir = ((prefix.rstrip("/") or "/") if prefix.endswith("/") else os.path.dirname(prefix)) if prefix else ""
    if not prefix_dir:
        return False
    abs_dir = prefix_dir if os.path.isabs(prefix_dir) else os.path.join(cwd, prefix_dir)
    return _is_dir_inside_allowed(os.path.realpath(os.path.abspath(abs_dir)), allowed_dirs, brain_root, bool(not prefix.endswith("/") and os.path.basename(prefix)))


def _subst_safe_loop_vars(target: str, loop_vars: Set[str]) -> Optional[str]:
    """Replace live $var/${var} refs strictly in loop_vars with a safe literal sentinel."""
    live = getattr(target, "live_dollars", None)
    if not loop_vars or live is None or _has_dotdot_traversal(target) or getattr(target, "has_backticks", False):
        return None
    bad = False
    def _repl(m: Any) -> str:
        nonlocal bad
        if m.start() not in live or (m.group(1) or m.group(2)) not in loop_vars or target[m.end() : m.end() + 1] == "/":
            bad = True
            return m.group(0)
        return "SAFE_LIT"
    sub = _LOOP_VAR_REF_RE.sub(_repl, target)
    return None if (bad or "$" in sub or any(ch in sub for ch in "*?[]{}~\\")) else sub


def is_path_inside_allowed(target: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None, safe_mktemp_vars: Optional[Set[str]] = None, raw_stmt: str = "") -> bool:
    """Check if target resolves inside allowed_dirs, brain scratch, or bound mktemp/loop vars."""
    if _has_unsafe_path_syntax(target):
        return False
    if "$" in target:
        if _is_safe_mktemp_var_target(target, raw_stmt, safe_mktemp_vars):
            return True
        target = _subst_safe_loop_vars(target, getattr(safe_mktemp_vars, "loop_vars", set())) or ""
        if not target:
            return False
    if _has_dotdot_traversal(target):
        return False
    glob_indices = [target.find(ch) for ch in ("*", "?", "[", "]") if ch in target]
    if glob_indices:
        return _is_glob_path_allowed(target, min(glob_indices), cwd, allowed_dirs, brain_root)
    return _is_dir_inside_allowed(os.path.realpath(os.path.abspath(target if os.path.isabs(target) else os.path.join(cwd, target))), allowed_dirs, brain_root, False)


def _unwrap_cmd_sub(rhs: str, lex_ops: Any = None) -> Optional[str]:
    """Extract inner command from $(...) or `...`, rejecting compound/trailing suffixes."""
    val = rhs.strip()
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        val = val[1:-1]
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
    return tok.__class__(sub, False, getattr(tok, "has_quotes", False), tuple(p - start for p in tok.live_dollars if p >= start), getattr(tok, "has_locale_quote", False), getattr(tok, "has_backticks", False), tuple(p - start for p in getattr(tok, "dq_dollars", ()) if p >= start))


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
    return tok is not None and bool(getattr(tok, "live_dollars", ()) or getattr(tok, "has_backticks", False) or getattr(tok, "has_locale_quote", False))


def apply_env_flag_to_tmpdir(raw_flag: str, matched: Optional[str], val: Optional[str], cur_tmp: Optional[str]) -> Optional[str]:
    """Update child TMPDIR tracking for one env wrapper flag (-i, -, -u, --unset, -S)."""
    if raw_flag in ("-", "--ignore-environment") or matched == "--ignore-environment" or "i" in _env_short_prefix(raw_flag, matched):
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


def maybe_update_tmpdir(tok: str, eval_tmp: Optional[str], cur_tmp: Optional[str], dir_ctx: Optional[DirCtx], allow_set: bool = True) -> Optional[str]:
    """Update TMPDIR from tok if tok targets TMPDIR and dir_ctx is active (tainting if disallowed)."""
    if dir_ctx is not None and tok.startswith(("TMPDIR=", "TMPDIR+=", "TMPDIR[")):
        return resolve_tmpdir_assign(tok, eval_tmp, dir_ctx) if allow_set else ""
    return cur_tmp


def resolve_sub_shell_tmpdir(cur_tmp: Optional[str], outer_tmpdir: Optional[str], sub_tok: Optional[str], dir_ctx: Optional[DirCtx]) -> Optional[str]:
    """Taint subshell TMPDIR if outer quotes expanded $TMPDIR under an unsafe outer env."""
    if dir_ctx is None or not cur_tmp or cur_tmp == outer_tmpdir or sub_tok is None:
        return cur_tmp
    return "" if (has_live_tmpdir_ref(sub_tok) and not is_concrete_safe_tmpdir(outer_tmpdir, dir_ctx)) else cur_tmp


def _skip_param_atom(stmt: str, i: int, in_sq: bool, in_dq: bool, escaped: bool, eof: int) -> Optional[int]:
    """Return end index to skip $'...', $(..), `..` (plus ${..}/<(..)/((..)) when eof < 0)."""
    if escaped or in_sq:
        return None
    if not in_dq:
        if stmt.startswith("$'", i):
            return scan_ansi_c_quote(stmt, i) or eof
        if eof < 0 and stmt[i] in "<>(":
            return scan_atomic_expansion(stmt, i)
    if stmt.startswith("$(", i) or (eof < 0 and stmt.startswith("${", i)):
        return scan_atomic_expansion(stmt, i) or eof
    if stmt[i] == "`":
        return scan_backtick(stmt, i + 1) or eof
    return None


def find_top_level_param_assigns(stmt: str) -> Set[str]:
    """Return VAR names mutated via ${VAR:=...}/${VAR=...} outside subshells."""
    found: Set[str] = set()
    in_sq = in_dq = escaped = False
    i, length = 0, len(stmt)
    while i < length:
        skip = _skip_param_atom(stmt, i, in_sq, in_dq, escaped, length)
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


def _parse_mktemp_cmd_tokens(mktemp_cmd_str: str, lex_ops: Any) -> Optional[Tuple[List[str], List[str]]]:
    """Tokenize single inner mktemp statement and align with raw non-redir words."""
    stmts = (lex_ops.parse_shell_statements if lex_ops is not None else parse_shell_statements)(mktemp_cmd_str)
    try:
        tokens = (lex_ops.tokenize_shell_tokens if lex_ops is not None else tokenize_shell_tokens)(stmts[0][0]) if (len(stmts) == 1 and not stmts[0][1]) else []
    except Exception:
        return None
    raw_words = extract_raw_words(stmts[0][0]) if tokens else None
    return (tokens, raw_words) if (tokens and raw_words is not None and len(raw_words) == len(tokens)) else None


def _extract_mktemp_args(mktemp_cmd_str: str, chain_tmpdir: Optional[str], dir_ctx: DirCtx, lex_ops: Any = None, tmpdir_readonly: bool = False) -> Optional[Tuple[Optional[str], List[str]]]:
    """Parse inner mktemp statement and return (local_tmpdir, mktemp_args) if valid."""
    parsed = _parse_mktemp_cmd_tokens(mktemp_cmd_str, lex_ops)
    if not parsed:
        return None
    tokens, raw_words = parsed
    local_tmpdir, idx = chain_tmpdir, 0
    while idx < len(tokens):
        m_env = ENV_ASSIGN_RE.match(tokens[idx])
        if not m_env or not is_raw_assign_word(raw_words[idx], m_env.group(1)):
            break
        if m_env.group(1) == "IFS" or (tmpdir_readonly and m_env.group(1) == "TMPDIR"):
            return None
        if m_env.group(1) == "TMPDIR":
            local_tmpdir = resolve_tmpdir_assign(tokens[idx], local_tmpdir, dir_ctx)
        idx += 1
    return (local_tmpdir, tokens[idx + 1 :]) if (idx < len(tokens) and os.path.basename(tokens[idx]) == "mktemp") else None


def _parse_mktemp_opt_dir(a: str, args: List[str], i: int) -> Tuple[bool, Optional[str], int]:
    """Parse -p/--tmpdir option, returning (valid, dir_value, next_index)."""
    if a in ("-p", "--tmpdir"):
        return (True, args[i + 1], i + 2) if (i + 1 < len(args) and (a == "-p" or not args[i + 1].startswith("-"))) else (False, None, i + 1)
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
        return ("p" not in a and not (set(a[1:]) & {"V", "h"})), has_d or ("d" in a), has_t or ("t" in a), explicit_dir, i + 1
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


def _mktemp_dir_ok(explicit_dir: Optional[str], local_tmpdir: Optional[str], dir_ctx: DirCtx, chain_tmpdir: Optional[str]) -> bool:
    """Check explicit -p/--tmpdir or fallback TMPDIR when mktemp has no positional template."""
    if explicit_dir is not None:
        return bool(_resolve_mktemp_dir(explicit_dir, chain_tmpdir, dir_ctx))
    if local_tmpdir in (None, _UNSET_TMPDIR):
        host = os.environ.get("TMPDIR") if local_tmpdir is None else None
        return not host or _is_safe_mktemp_root(host, *dir_ctx)
    return local_tmpdir != _EMPTY_TMPDIR and _is_safe_mktemp_root(local_tmpdir, *dir_ctx)


def _classify_mktemp_cmd(mktemp_cmd_str: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None, chain_tmpdir: Optional[str] = None, lex_ops: Any = None, tmpdir_readonly: bool = False) -> Optional[str]:
    """Return 'dir', 'file', or None for mktemp resolving strictly inside safe temp/scratch."""
    dir_ctx: DirCtx = (cwd, allowed_dirs, brain_root)
    extracted = _extract_mktemp_args(mktemp_cmd_str, chain_tmpdir, dir_ctx, lex_ops, tmpdir_readonly)
    parsed = _parse_mktemp_flags(extracted[1]) if extracted else None
    if not extracted or not parsed or len(parsed[3]) > 1:
        return None
    has_d, has_t, explicit_dir, positional = parsed
    ok = _validate_mktemp_positional(positional[0], has_t, explicit_dir, dir_ctx, chain_tmpdir) if positional else _mktemp_dir_ok(explicit_dir, extracted[0], dir_ctx, chain_tmpdir)
    return ("dir" if has_d else "file") if ok else None


def _check_mktemp_cmd_safe(mktemp_cmd_str: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None, chain_tmpdir: Optional[str] = None, lex_ops: Any = None, tmpdir_readonly: bool = False) -> bool:
    """Verify inner mktemp command uses -d and resolves strictly inside safe temp/scratch."""
    return _classify_mktemp_cmd(mktemp_cmd_str, cwd, allowed_dirs, brain_root, chain_tmpdir, lex_ops, tmpdir_readonly) == "dir"


def _has_nonlive_var_in_stmt(raw_stmt: str, var_name: str, lex_ops: Any = None) -> bool:
    """Return True if raw_stmt references $var_name outside double quotes (single quotes/unquoted/escapes)."""
    try:
        tokens = (lex_ops.tokenize_shell_tokens if lex_ops is not None else tokenize_shell_tokens)(raw_stmt)
    except Exception:
        return True
    pat = re.compile(rf"\$(?:\{{{re.escape(var_name)}(?::\?[^}}$`\\]*)?\}}|{re.escape(var_name)}\b)")
    return any(any(m.start() not in getattr(t, "dq_dollars", ()) for m in pat.finditer(t)) for t in tokens)


def _is_safe_mktemp_subpath(var_name: str, subpath: str, has_colon_q: bool, safe_vars: Set[str], subpath_vars: Optional[Set[str]]) -> bool:
    """Require subpath targets to stay inside an unbroken && chain or use ${VAR:?}."""
    if subpath.startswith("~") or _has_forbidden_mktemp_chars(subpath):
        return False
    allowed_sub = subpath_vars if subpath_vars is not None else getattr(safe_vars, "subpath_vars", safe_vars)
    return has_colon_q or var_name in allowed_sub


def _is_safe_mktemp_var_target(target: str, raw_stmt: str, safe_vars: Optional[Set[str]], lex_ops: Any = None, subpath_vars: Optional[Set[str]] = None) -> bool:
    """Allow double-quoted $VAR / ${VAR} / ${VAR:?} targets bound to safe mktemp/scratch vars."""
    m = _MKTEMP_VAR_TARGET_RE.match(target) if (safe_vars and not getattr(target, "has_locale_quote", False)) else None
    var_name, has_colon_q, subpath = (m.group(1) or m.group(2), bool(m.group(3)), m.group(4)) if m else ("", False, None)
    if not m or var_name not in safe_vars:
        return False
    if subpath is not None and (var_name in getattr(safe_vars, "file_only_vars", ()) or not _is_safe_mktemp_subpath(var_name, subpath, has_colon_q, safe_vars, subpath_vars)):
        return False
    if var_name in getattr(safe_vars, "leaf_only_vars", ()) and (not subpath or "/" in subpath):
        return False
    return _has_dq_dollar0(target) if hasattr(target, "dq_dollars") else not (raw_stmt and _has_nonlive_var_in_stmt(raw_stmt, var_name, lex_ops))


def _is_self_env_ref(vname: str, raw_rhs: str) -> bool:
    """Return True only when raw_rhs is strictly a live self-reference $VAR or ${VAR}."""
    if not vname or not raw_rhs or getattr(raw_rhs, "has_locale_quote", False) or getattr(raw_rhs, "has_backticks", False):
        return False
    if hasattr(raw_rhs, "live_dollars"):
        val = str(raw_rhs) if raw_rhs.live_dollars == (0,) else ""
    else:
        val = raw_rhs.strip()
        val = val[1:-1] if len(val) >= 2 and val[0] == '"' and val[-1] == '"' else val
    return val in (f"${vname}", f"${{{vname}}}")


def _is_preserved_self_env(vname: str, arr_idx: Optional[str], op: str, raw_rhs: str, persist: bool, is_export: bool, is_paren_arr: bool) -> bool:
    """Return True when a non-persistent prefix assignment is a safe self-reference VAR=$VAR."""
    return not (persist or is_export or arr_idx or is_paren_arr or op != "=" or vname in ("TMPDIR", "IFS")) and _is_self_env_ref(vname, raw_rhs)


def _has_forbidden_literal_tmp_chars(val: str) -> bool:
    """Return True if val contains shell metacharacters, globs, spaces, control chars, or '..'/'.'."""
    if not val or getattr(val, "has_locale_quote", False) or getattr(val, "has_backticks", False) or getattr(val, "live_dollars", ()):
        return True
    return any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() or ch in _FORBIDDEN_LITERAL_TMP_CHARS for ch in val) or _has_dotdot_traversal(val) or "." in val.split("/")


def _is_strict_temp_subdir(real_dir: str, norm_raw: str, allowed_dirs: List[str], brain_root: Optional[str] = None) -> bool:
    """Return True only when real_dir and norm_raw are strict non-root subdirs under allowed temp/scratch."""
    temp_roots = {os.path.realpath(r) for r in _STATIC_TEMP_ROOTS} | set(_STATIC_TEMP_ROOTS)
    sys_tmp = os.path.realpath(tempfile.gettempdir())
    if any(_is_rel_inside(sys_tmp, r, True) for r in temp_roots) or _VAR_FOLDERS_ROOT_RE.match(sys_tmp) or _VAR_FOLDERS_SUBDIR_RE.match(sys_tmp):
        temp_roots.add(sys_tmp)
    real_allowed, real_brain = [os.path.realpath(d) for d in allowed_dirs], (os.path.realpath(brain_root) if brain_root else None)
    all_allowed = list(dict.fromkeys(list(allowed_dirs) + real_allowed))
    if real_dir in (temp_roots | {sys_tmp} | set(all_allowed)) or norm_raw in (temp_roots | {sys_tmp} | set(all_allowed)) or os.path.basename(real_dir) in ("", ".", ".."):
        return False
    real_ok = any(_is_rel_inside(real_dir, r, False) for r in temp_roots) or bool(_VAR_FOLDERS_SUBDIR_RE.match(real_dir)) or _is_dir_inside_allowed(real_dir, real_allowed, real_brain, False)
    lex_ok = any(_is_rel_inside(norm_raw, r, False) for r in temp_roots) or bool(_VAR_FOLDERS_SUBDIR_RE.match(norm_raw)) or _is_dir_inside_allowed(norm_raw, all_allowed, brain_root, False) or (bool(real_brain) and _is_dir_inside_allowed(norm_raw, all_allowed, real_brain, False))
    return real_ok and lex_ok


def _is_safe_literal_temp_dir(raw_val: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None) -> bool:
    """Return True if raw_val is a strict literal non-root subdir under an allowed temp/scratch root."""
    if not raw_val or not raw_val.startswith("/") or raw_val.startswith("//") or _has_forbidden_literal_tmp_chars(raw_val):
        return False
    norm_raw = os.path.normpath(raw_val)
    return norm_raw not in ("/", ".") and not norm_raw.startswith("//") and _is_safe_mktemp_root(norm_raw, cwd, allowed_dirs, brain_root) and _is_strict_temp_subdir(os.path.realpath(norm_raw), norm_raw, allowed_dirs, brain_root)


def _classify_literal_temp_dir(raw_val: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None) -> str:
    """Return 'scratch' for strict scratch subdirs, 'lit' for other safe temp subdirs, else ''."""
    if not _is_safe_literal_temp_dir(raw_val, cwd, allowed_dirs, brain_root):
        return ""
    temp_roots = {os.path.realpath(r) for r in _STATIC_TEMP_ROOTS} | set(_STATIC_TEMP_ROOTS) | {os.path.realpath(tempfile.gettempdir())}
    scratch_dirs = [d for d in allowed_dirs if d not in temp_roots and os.path.realpath(d) not in temp_roots and not _VAR_FOLDERS_ROOT_RE.match(d) and os.path.basename(os.path.normpath(d)) == "scratch"]
    real_scratch, real_brain = [os.path.realpath(d) for d in scratch_dirs], (os.path.realpath(brain_root) if brain_root else None)
    all_scratch, norm_raw, real_dir = list(dict.fromkeys(scratch_dirs + real_scratch)), os.path.normpath(raw_val), os.path.realpath(os.path.normpath(raw_val))
    norm_alt = ("/private" + norm_raw) if (norm_raw.startswith("/var/folders/") and os.path.realpath("/var") == "/private/var") else norm_raw
    real_ok = _is_dir_inside_allowed(real_dir, real_scratch, real_brain, False)
    lex_ok = _is_dir_inside_allowed(norm_raw, all_scratch, brain_root, False) or _is_dir_inside_allowed(norm_alt, all_scratch, real_brain, False)
    return "scratch" if (real_ok and lex_ok) else "lit"


def _flush_raw_word(words: List[str], stmt: str, start: int, end: int, skip: bool, op: str = "") -> Tuple[int, bool]:
    """Append raw word (unless redir target or FD prefix) and return (next_start, next_skip)."""
    if start < 0:
        return -1, (skip or bool(op))
    word = stmt[start:end]
    if op and not op.startswith("&") and _RAW_FD_RE.match(word):
        return -1, True
    if not skip:
        words.append(word)
    return -1, bool(op)


def _step_raw_unquoted(stmt: str, i: int, start: int, skip: bool, words: List[str], in_sq: bool, in_dq: bool, escaped: bool) -> Optional[Tuple[int, int, bool]]:
    """Consume unquoted whitespace, comment, or redirection; return (next_i, next_start, next_skip) or None."""
    ch = "" if (escaped or in_sq or in_dq) else stmt[i]
    if ch == "#" and start < 0:
        return (len(stmt) if (nl := stmt.find("\n", i)) < 0 else nl), -1, skip
    if ch and ch in " \t\r\n":
        return (i + 1, *_flush_raw_word(words, stmt, start, i, skip))
    op = next((o for o in _RAW_REDIR_OPS if stmt.startswith(o, i)), None) if ch else None
    return None if op is None else (i + len(op), *_flush_raw_word(words, stmt, start, i, skip, op))


def extract_raw_words(stmt: str) -> Optional[List[str]]:
    """Extract raw non-redirection word slices from stmt; return None if unclosed."""
    words: List[str] = []
    start, skip, in_sq, in_dq, escaped, i, n = -1, False, False, False, False, 0, len(stmt)
    while i < n:
        atom = _skip_param_atom(stmt, i, in_sq, in_dq, escaped, -1)
        if atom is not None:
            if atom < 0:
                return None
            start, i = (i if start < 0 else start), atom
            continue
        step = _step_raw_unquoted(stmt, i, start, skip, words, in_sq, in_dq, escaped)
        if step is not None:
            i, start, skip = step
            continue
        _, in_sq, in_dq, escaped = advance_quote_state(stmt[i], in_sq, in_dq, escaped)
        start, i = (i if start < 0 else start), i + 1
    if in_sq or in_dq or escaped:
        return None
    _flush_raw_word(words, stmt, start, n, skip)
    return words

def is_raw_assign_word(raw_word: Optional[str], vname: Optional[str] = None, allow_ext: bool = False) -> bool:
    """Return True if raw_word has an unquoted, unescaped VAR= prefix (matching vname if given)."""
    m = (_RAW_ENV_LHS_RE if allow_ext else _RAW_ASSIGN_LHS_RE).match(raw_word) if raw_word else None
    return bool(m) and (vname is None or m.group(1) == vname)
