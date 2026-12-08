#!/usr/bin/env python3
"""Shell statement splitting, redirection unwrapping, and command safety checks."""

import os
import re
import sys
import tempfile
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

_SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from mktemp_guard import (  # noqa: E402, F401
    DirCtx, WRAPPERS, MktempState, _ENV_ASSIGN_RE, _FLOW_KEYWORDS, _MktempVarSet, _UNSET_TMPDIR,
    _check_mktemp_cmd_safe, _discard_var_name, _is_dir_inside_allowed,
    _is_safe_mktemp_root, _is_safe_mktemp_var_target, _slice_token, _step_mktemp_state, _unwrap_cmd_sub,
    apply_env_flag_to_tmpdir, has_outer_expansion, is_path_inside_allowed, maybe_update_tmpdir, resolve_sub_shell_tmpdir,
)
from shell_tokens import (  # noqa: E402, F401
    COMMENT_BOUNDARY_CHARS, HEREDOC_RE, ShellToken, advance_quote_state, extract_output_redir_targets, find_arith_close,
    parse_shell_statements, parse_shell_statements_with_ops, scan_ansi_c_quote, scan_atomic_expansion, scan_balanced_pair,
    skip_redirection_at, split_shell_statements, strip_attached_redir, strip_attached_redir_at, strip_redirection_tokens, tokenize_shell_tokens,
)
_find_arith_close, _parse_shell_statements_with_ops, _scan_balanced_pair = find_arith_close, parse_shell_statements_with_ops, scan_balanced_pair

SHELL_WRAPPERS = {"sh", "bash", "zsh"}
DANGEROUS_PYTHON = ("os.remove", "os.unlink", "shutil.rmtree", ".unlink(")
UNPARSEABLE_DESTRUCTIVE_GIT_RE = re.compile(
    r"(?:^|[\s;|&(])git(?:\s+-[^\s]+|\s+--[^\s=]+(?:=\S+)?)*\s+"
    r"(?:clean(?:\s|$)|reset\s+[^\n]*(?:--hard|--merge)|"
    r"checkout\s+(?:[^\n]*--\s*|\.(?:\s|$)|[^\n]*\bHEAD\b)|restore(?:\s|$)|"
    r"push\b[^\n]*(?:\s-[a-zA-Z]*f|\s--force(?:-with-lease)?\b))"
)
UNPARSEABLE_RM_RE = re.compile(r"(?:^|[\s;|&(])(?:rm|rmdir|unlink|shred)(?:\s|$)")
UNPARSEABLE_FIND_DELETE_RE = re.compile(r"(?:^|[\s;|&(])find\b[^\n]*\s-delete(?:\s|$)")
UNPARSEABLE_PYTHON_RE = re.compile(r"(?:^|[\s;|&(/])python[0-9.]*(?:\s|$)")
_SHELL_VAL_FLAGS = {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}
_GIT_VAL_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
_WRAPPER_VAL_FLAGS: Dict[str, Tuple[Set[str], Set[str]]] = {
    "sudo": ({"-u", "-g", "-h", "-p", "-r", "-t", "-U", "-C", "-T", "-D", "-R", "--user", "--group", "--host", "--prompt", "--role", "--type", "--other-user", "--close-from", "--command-timeout", "--cwd", "--chdir", "--chroot"}, set("ughprtUCTDR")),
    "env": ({"-u", "-C", "-P", "-a", "-S", "--unset", "--chdir", "--argv0", "--split-string"}, set("uCPaS")),
    "exec": ({"-a"}, set("a")),
}
StmtHookFn = Callable[..., Tuple[Optional[str], Optional[str]]]


def has_real_heredoc(stmt: str) -> bool:
    """Return True if stmt contains a real << / <<- heredoc (excluding <<< here-strings)."""
    return any((m.start() == 0 or stmt[m.start() - 1] != "<") and not stmt.startswith("<<<", m.start()) for m in HEREDOC_RE.finditer(stmt))


def _add_brain_scratch(cur: str, allowed: Set[str], brain_root: Optional[str]) -> Optional[str]:
    """Walk up to 3 parents from cur looking for Antigravity brain/scratch directory."""
    for _ in range(3):
        cur = os.path.dirname(cur)
        if os.path.basename(cur) == "brain":
            allowed.add(os.path.join(os.path.dirname(cur), "scratch"))
            return brain_root or os.path.realpath(cur)
    return brain_root


def resolve_allowed_dirs(payload: Dict[str, Any]) -> Tuple[List[str], Optional[str]]:
    """Compute (safe scratch/temp dirs, optional brain_root for sibling scratch)."""
    allowed, brain_root, candidates = set(), None, []
    if payload.get("artifactDirectoryPath"):
        art = os.path.abspath(payload["artifactDirectoryPath"])
        allowed.update((art, os.path.join(art, "scratch")))
        candidates.append(art)
    if payload.get("transcriptPath"):
        p1 = os.path.abspath(os.path.dirname(payload["transcriptPath"]))
        p2 = os.path.abspath(os.path.dirname(p1))
        allowed.update((os.path.join(p1, "scratch"), os.path.join(p2, "scratch")))
        candidates.append(p2)
    for cur in candidates:
        brain_root = _add_brain_scratch(cur, allowed, brain_root)
    allowed.update(os.path.realpath(d) for d in ("/tmp", "/private/tmp", "/var/tmp", tempfile.gettempdir()) if os.path.exists(d))
    return [os.path.realpath(d) for d in allowed], brain_root


def _skip_redirs_loop(tokens: List[str], idx: int) -> int:
    """Advance idx past zero or more consecutive unquoted redirections."""
    while idx < len(tokens):
        nxt = skip_redirection_at(tokens, idx)
        if nxt == idx:
            break
        idx = nxt
    return idx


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


def _consume_wrapper_flag(tokens: List[str], idx: int, long_vals: Set[str], short_vals: Set[str]) -> Tuple[int, Optional[str], Optional[str], bool]:
    """Consume one wrapper flag (+ value if required); return (nxt, matched_flag, val, stop)."""
    clean_tok, after_redir = strip_attached_redir_at(tokens, idx)
    if clean_tok == "--":
        return after_redir, None, None, True
    if clean_tok in long_vals:
        val_idx = _skip_redirs_loop(tokens, after_redir)
        if val_idx >= len(tokens):
            return val_idx, clean_tok, None, False
        val, nxt = strip_attached_redir_at(tokens, val_idx)
        return nxt, clean_tok, val, False
    if clean_tok.startswith("--") and "=" in clean_tok:
        name = clean_tok.split("=", 1)[0]
        return after_redir, (name if name in long_vals else None), (_slice_token(clean_tok, len(name) + 1) if name in long_vals else None), False
    if clean_tok.startswith("-") and not clean_tok.startswith("--") and len(clean_tok) >= 2:
        nxt, matched, val = _consume_short_flag_val(tokens, clean_tok, after_redir, short_vals)
        return nxt, matched, val, False
    return after_redir, None, None, False


def _step_open_arith(stmt: str, idx: int, in_dq: bool, regions: List[str]) -> Tuple[Optional[int], bool]:
    """Scan an opened (( or $(( at idx; return (next_idx_or_None_if_unclosed, next_active)."""
    end, closed = find_arith_close(stmt, idx + 2)
    if closed is not False:
        regions.append(stmt[idx + 2 : end])
    if closed is None:
        return None, not in_dq
    return (end + 2 if closed else idx + 1), False


def _consume_active_arith(stmt: str, regions: List[str]) -> Optional[int]:
    """Consume active unclosed arithmetic span from stmt start; return next idx or None."""
    end, closed = find_arith_close(stmt, 0)
    if closed is not False:
        regions.append(stmt[:end])
    return None if closed is None else end + (2 if closed else 1)


def _is_arith_open_at(stmt: str, idx: int, in_sq: bool, in_dq: bool) -> bool:
    """Return True when stmt[idx:] starts an active (( or $(( arithmetic span."""
    return not in_sq and stmt.startswith("((", idx) and (not in_dq or (idx > 0 and stmt[idx - 1] == "$"))


def extract_arith_regions(stmt: str, active_arith: bool) -> Tuple[List[str], bool]:
    """Extract arithmetic (( ... )) / $(( ... )) substrings and next unclosed (( state."""
    regions, length = [], len(stmt)
    idx = _consume_active_arith(stmt, regions) if active_arith else 0
    if idx is None:
        return regions, True
    in_sq = in_dq = escaped = False
    while idx < length:
        if not (escaped or in_sq or in_dq) and stmt.startswith("$'", idx):
            end = scan_ansi_c_quote(stmt, idx)
            idx = length if end is None else end
            continue
        consumed, in_sq, in_dq, escaped = advance_quote_state(stmt[idx], in_sq, in_dq, escaped)
        if not consumed and _is_arith_open_at(stmt, idx, in_sq, in_dq):
            nxt, next_active = _step_open_arith(stmt, idx, in_dq, regions)
            if nxt is None:
                return regions, next_active
            idx = nxt
            continue
        idx += 1
    return regions, False


def _try_expand_env_split(work: List[str], idx: int, after: int, val: str, depth: int) -> Tuple[Optional[List[str]], Optional[str]]:
    """Expand env -S/--split-string value into work tokens or return unparseable raw val."""
    if depth >= 8:
        return None, val
    try:
        expanded = tokenize_shell_tokens(val)
    except Exception:
        return None, val
    return work[:idx] + expanded + work[after:], None


def _consume_env_assign(
    work: List[str], idx: int, env_re: Optional[re.Pattern], on_env: Optional[Callable[[str], None]],
    on_assign_tok: Optional[Callable[[str], None]] = None,
) -> Optional[int]:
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


def skip_wrapper_flags(
    tokens: List[str], idx: int, wrapper: str, env_re: Optional[re.Pattern] = None,
    on_env: Optional[Callable[[str], None]] = None, depth: int = 0,
    on_assign_tok: Optional[Callable[[str], None]] = None,
    on_flag: Optional[Callable[[str, Optional[str], Optional[str]], None]] = None,
) -> Tuple[int, List[str], Optional[str]]:
    """Advance past wrapper flags (including sudo/env/exec values and env -S splicing)."""
    wrapper, work = os.path.basename(wrapper), list(tokens)
    long_vals, short_vals = _WRAPPER_VAL_FLAGS.get(wrapper, (set(), set()))
    allow_env = wrapper == "env"
    while idx < len(work):
        nxt = skip_redirection_at(work, idx)
        if nxt > idx:
            idx = nxt
            continue
        env_nxt = _consume_env_assign(work, idx, env_re, on_env, on_assign_tok) if allow_env else None
        if env_nxt is not None:
            idx = env_nxt
            continue
        raw_flag = strip_attached_redir(work[idx])
        if not raw_flag.startswith("-"):
            break
        after, matched, val, stop = _consume_wrapper_flag(work, idx, long_vals, short_vals)
        if allow_env and on_flag:
            on_flag(raw_flag, matched, val)
        if allow_env and matched in ("-S", "--split-string") and val is not None:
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
    needs_val = clean_arg in _SHELL_VAL_FLAGS or (
        not clean_arg.startswith("--") and len(clean_arg) >= 2 and clean_arg[-1] in ("o", "O")
    )
    if needs_val:
        nxt = _skip_redirs_loop(remaining, nxt)
        if nxt < len(remaining):
            _, nxt = strip_attached_redir_at(remaining, nxt)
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
    if saw_c and idx < len(remaining):
        return [], str(remaining[idx]), remaining[idx]
    return remaining, None, None


def _step_wrapper_tmpdir(
    work: List[str], after_redir: int, base_tok: str, depth: int,
    eval_tmp: Optional[str], cur_tmp: Optional[str], dir_ctx: Optional[DirCtx],
) -> Tuple[int, List[str], Optional[str], Optional[str], bool]:
    """Advance past one wrapper and track effective child TMPDIR plus outer expansion."""
    st: List[Any] = [cur_tmp, False]

    def _on_assign(tok: str) -> None:
        st[0] = "" if st[1] else maybe_update_tmpdir(tok, eval_tmp, st[0], dir_ctx)

    def _on_flag(rf: str, m: Optional[str], v: Optional[str]) -> None:
        st[1] = st[1] or (m in ("-S", "--split-string") and has_outer_expansion(v))
        st[0] = "" if st[1] else apply_env_flag_to_tmpdir(rf, m, v, st[0])

    nxt, new_work, bad = skip_wrapper_flags(
        work, after_redir, base_tok, env_re=_ENV_ASSIGN_RE, depth=depth,
        on_assign_tok=_on_assign if base_tok == "env" else None,
        on_flag=_on_flag if base_tok == "env" else None,
    )
    if base_tok == "sudo" and st[0] != "" and not any(strip_attached_redir(t) in ("-E", "--preserve-env") for t in new_work[after_redir:nxt]):
        st[0] = _UNSET_TMPDIR
    return nxt, new_work, bad, st[0], bool(st[1])


def _finish_sub_cmd(
    sub_cmd: str, sub_tok: Optional[str], outer_exp: bool,
    cur_tmp: Optional[str], outer_tmpdir: Optional[str], dir_ctx: Optional[DirCtx],
) -> Tuple[List[str], Optional[str], Optional[str], bool]:
    """Finalize unwrapped subcommand with outer-expansion TMPDIR and safe-var tainting."""
    exp = outer_exp or has_outer_expansion(sub_tok)
    tmp = "" if exp else resolve_sub_shell_tmpdir(cur_tmp, outer_tmpdir, sub_tok, dir_ctx)
    return [], sub_cmd, tmp, not exp


def _unwrap_command_core(
    tokens: List[str], outer_tmpdir: Optional[str] = None, child_tmpdir: Optional[str] = None,
    dir_ctx: Optional[DirCtx] = None, allow_safe_vars: bool = True,
) -> Tuple[List[str], Optional[str], Optional[str], bool]:
    """Unwrap redirections, wrappers, shell -c strings, TMPDIR, and safe-var trust."""
    work, idx, depth, outer_exp = list(tokens), 0, 0, not allow_safe_vars
    eval_tmp, cur_tmp = outer_tmpdir, child_tmpdir
    while idx < len(work):
        nxt = skip_redirection_at(work, idx)
        if nxt > idx:
            idx = nxt
            continue
        tok, after_redir = strip_attached_redir_at(work, idx)
        if tok in _FLOW_KEYWORDS:
            idx = after_redir
            continue
        if _ENV_ASSIGN_RE.match(tok):
            eval_tmp = cur_tmp = maybe_update_tmpdir(tok, eval_tmp, cur_tmp, dir_ctx)
            idx = after_redir
            continue
        base_tok = os.path.basename(tok)
        if base_tok in WRAPPERS or base_tok == "env":
            idx, work, unparseable, cur_tmp, step_outer = _step_wrapper_tmpdir(work, after_redir, base_tok, depth, eval_tmp, cur_tmp, dir_ctx)
            outer_exp = outer_exp or step_outer
            if unparseable is not None:
                return _finish_sub_cmd(str(unparseable), unparseable, outer_exp, cur_tmp, outer_tmpdir, dir_ctx)
            depth += 1
            continue
        rem, sub_cmd, sub_tok = _extract_shell_c([tok] + work[after_redir:])
        if sub_cmd is not None:
            return _finish_sub_cmd(sub_cmd, sub_tok, outer_exp, cur_tmp, outer_tmpdir, dir_ctx)
        return strip_redirection_tokens(rem), None, cur_tmp, not outer_exp
    return [], None, cur_tmp, not outer_exp


def unwrap_command_tokens(tokens: List[str]) -> Tuple[List[str], Optional[str]]:
    """Unwrap redirections, flow keywords, env vars, wrappers, and shell -c strings."""
    unwrapped, sub_cmd, _, _ = _unwrap_command_core(tokens)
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
        bad = "--" in subargs or "." in subargs or "./" in subargs or ("HEAD" in subargs and len(subargs) > 1)
        return ("deny", "git_checkout") if bad else (None, None)
    staged, worktree = ("--staged" in subargs or "-S" in subargs), ("--worktree" in subargs or "-W" in subargs)
    return (None, None) if (staged and not worktree) else ("deny", "git_restore")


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


def check_python_inline(tokens: List[str], raw_stmt: str, heredoc_body: str = "") -> Tuple[Optional[str], Optional[str]]:
    """Audit python inline scripts and heredocs for deletion methods."""
    combined = f"{raw_stmt}\n{heredoc_body}" if heredoc_body else raw_stmt
    if os.path.basename(tokens[0]).startswith("python") and any(d in combined for d in DANGEROUS_PYTHON):
        return "force_ask", "python_deletion"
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
    combined = f"{stmt}\n{heredoc_body}" if heredoc_body else stmt
    if UNPARSEABLE_PYTHON_RE.search(stmt) and any(d in combined for d in DANGEROUS_PYTHON):
        return "force_ask", "python_deletion"
    return _check_unparseable_heredoc(stmt, cwd, allowed_dirs, brain_root)


def _eval_unwrapped_command(
    stmt: str, heredoc_body: str, tokens: List[str], unwrapped: List[str], cwd: str,
    allowed_dirs: List[str], brain_root: Optional[str], safe_vars: Set[str], extra_stmt_check: Optional[StmtHookFn],
    in_heredoc_pipe: bool = False,
) -> Tuple[Optional[str], Optional[str]]:
    """Run extra hooks and command-specific safety checks on an unwrapped command."""
    base_cmd = os.path.basename(unwrapped[0]) if unwrapped else ""
    if not extra_stmt_check:
        dec, rk = None, None
    elif getattr(extra_stmt_check, "_accepts_heredoc_pipe", False):
        dec, rk = extra_stmt_check(stmt, tokens, base_cmd, unwrapped, cwd, allowed_dirs, brain_root, safe_vars, in_heredoc_pipe)
    else:
        dec, rk = extra_stmt_check(stmt, tokens, base_cmd, unwrapped, cwd, allowed_dirs, brain_root, safe_vars)
    if dec or not unwrapped:
        return dec, rk
    if base_cmd == "git":
        return check_git_command(unwrapped)
    if base_cmd in ("rm", "rmdir", "unlink", "shred"):
        return check_rm_targets(unwrapped[1:], cwd, allowed_dirs, brain_root, safe_vars, raw_stmt=stmt)
    if base_cmd == "find" and any(strip_attached_redir(a) == "-delete" for a in unwrapped[1:]):
        return "force_ask", "rm_find_delete"
    return check_python_inline(unwrapped, stmt, heredoc_body)


_LEX_OPS = SimpleNamespace(
    parse_shell_statements=parse_shell_statements, advance_quote_state=advance_quote_state, skip_redirection_at=skip_redirection_at,
    strip_redirection_tokens=strip_redirection_tokens, strip_attached_redir=strip_attached_redir, strip_attached_redir_at=strip_attached_redir_at,
    scan_balanced_pair=scan_balanced_pair, tokenize_shell_tokens=tokenize_shell_tokens, skip_wrapper_flags=skip_wrapper_flags,
    find_arith_close=find_arith_close, extract_arith_regions=extract_arith_regions,
)


def _eval_single_statement(
    stmt: str, heredoc_body: str, cwd: str, allowed_dirs: List[str],
    brain_root: Optional[str], state: MktempState, extra_stmt_check: Optional[StmtHookFn],
    in_heredoc_pipe: bool = False, next_sep: str = "",
) -> Tuple[Optional[str], Optional[str], Optional[str], bool]:
    """Parse and evaluate one non-empty statement; return (dec, rk, added_var, failed)."""
    try:
        tokens = tokenize_shell_tokens(stmt)
    except Exception:
        state.reset_on_parse_error()
        return (*evaluate_unparseable_statement(stmt, heredoc_body, cwd, allowed_dirs, brain_root), None, True)
    if not tokens:
        return None, None, None, False
    added_var = _step_mktemp_state(stmt, tokens, cwd, allowed_dirs, brain_root, state, _LEX_OPS, next_sep)
    unwrapped, sub_cmd, sub_tmpdir, allow_sub_vars = _unwrap_command_core(
        tokens, outer_tmpdir=state.chain_tmpdir, child_tmpdir=state.effective_child_tmpdir(),
        dir_ctx=(cwd, allowed_dirs, brain_root), allow_safe_vars=state.allow_safe_vars,
    )
    if sub_cmd is not None:
        exp_flag = None if sub_tmpdir is None else True
        return (*evaluate_command_line(sub_cmd, cwd, allowed_dirs, brain_root, extra_stmt_check, sub_tmpdir, exp_flag, allow_sub_vars), added_var, False)
    eff_vars: Set[str] = _MktempVarSet(state.safe_vars, state.subpath_vars) if allow_sub_vars else set()
    res = _eval_unwrapped_command(stmt, heredoc_body, tokens, unwrapped, cwd, allowed_dirs, brain_root, eff_vars, extra_stmt_check, in_heredoc_pipe)
    return (*res, added_var, False)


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


def evaluate_command_line(
    cmd_str: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None,
    extra_stmt_check: Optional[StmtHookFn] = None, initial_tmpdir: Optional[str] = None,
    initial_tmpdir_exported: Optional[bool] = None, allow_mktemp_safe_vars: bool = True,
) -> Tuple[Optional[str], Optional[str]]:
    """Evaluate whole command line sequentially while tracking safe mktemp -d vars."""
    state = MktempState(initial_tmpdir, initial_tmpdir_exported, allow_mktemp_safe_vars)
    prev_sep, pipe_hd, grp_hd, last_grp_hd = "", False, [], False
    stmts = parse_shell_statements_with_ops(cmd_str)
    for idx, (stmt, heredoc_body, sep) in enumerate(stmts):
        added_var, failed = None, False
        if stmt:
            next_sep = stmts[idx + 1][2] if (not sep and idx + 1 < len(stmts) and not stmts[idx + 1][0]) else sep
            dec, rk, added_var, failed = _eval_single_statement(stmt, heredoc_body, cwd, allowed_dirs, brain_root, state, extra_stmt_check, pipe_hd, next_sep)
            if dec:
                return dec, rk
        pipe_hd, last_grp_hd = _step_heredoc_pipe(stmt, sep, pipe_hd, grp_hd, last_grp_hd)
        if not failed:
            state.finish_statement(prev_sep, sep, added_var)
        prev_sep = sep
    return None, None
