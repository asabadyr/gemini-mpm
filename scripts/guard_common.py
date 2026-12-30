#!/usr/bin/env python3
"""Shared common helpers, regex patterns, and git utilities for MPM guards.

Pure Python 3 standard library only.
"""

import os
import re
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

_SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

_SHELL_GUARD_EXPORTS = frozenset({
    "HEREDOC_RE", "check_git_command", "check_rm_targets", "evaluate_command_line",
    "is_path_inside_allowed", "parse_shell_statements", "split_shell_statements",
})
_WATCH_EXPORTS = frozenset({"decode_str_list", "decode_tool_arg"})
_DECL_KEYWORDS = {"export", "local", "readonly", "declare", "typeset"}
_LIT_ENV_HIJACK_EXACT = frozenset({"PATH", "HOME", "XDG_CONFIG_HOME", "PAGER", "BASH_ENV", "ENV", "CDPATH"})
_LIT_ENV_HIJACK_PREFIXES = ("LD_", "DYLD_", "GIT_", "PYTHON")
_DISCARD_VAR_RE = re.compile(r"^[+-]*([A-Za-z_][A-Za-z0-9_]*)(?:$|[\[<>=+\-*/%&|^!:])")
_SCALAR_VAR_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_POS_BUILTIN_IDX = {"for": 0, "select": 0, "getopts": 1}
_UNSET_TMPDIR = "\0unset"
_INVALID_WRAPPER_FLAG = "__INVALID_WRAPPER_FLAG__"
_SUDO_LONG_OPTS: Dict[str, str] = {
    **{k: "none" for k in (
        "--askpass", "--background", "--bell", "--edit", "--help", "--list",
        "--login", "--non-interactive", "--preserve-groups", "--remove-timestamp",
        "--reset-timestamp", "--set-home", "--shell", "--stdin", "--validate", "--version",
    )},
    **{k: "req" for k in (
        "--chdir", "--chroot", "--close-from", "--command-timeout", "--group",
        "--host", "--other-user", "--prompt", "--role", "--type", "--user",
    )},
    "--preserve-env": "opt",
}
_ENV_LONG_OPTS: Dict[str, str] = {
    **{k: "none" for k in ("--debug", "--help", "--ignore-environment", "--list-signal-handling", "--null", "--version")},
    **{k: "req" for k in ("--argv0", "--chdir", "--split-string", "--unset")},
    **{k: "opt" for k in ("--block-signal", "--default-signal", "--ignore-signal")},
}
_WRAPPER_LONG_OPTS: Dict[str, Dict[str, str]] = {"sudo": _SUDO_LONG_OPTS, "env": _ENV_LONG_OPTS}

SECRET_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("OpenAI/Stripe Secret Key", re.compile(r"\bsk-[A-Za-z0-9]{10,}\b")),
    ("GitHub Personal Token", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("NPM Access Token", re.compile(r"\bnpm_[A-Za-z0-9]{20,}\b")),
    ("Slack API Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]+\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("Generic Bearer Token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{20,}\b")),
]

DANGEROUS_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("git clean", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*clean\b")),
    ("git reset --hard", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*reset\s+.*--hard\b")),
    ("git checkout worktree", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*checkout\s+(?:.*--\s+|\s*\.\s*$)")),
    ("git restore worktree", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*restore\b")),
    ("bare rm", re.compile(r"\brm\s+")),
]


def run_git_cmd(repo: str, args: List[str]) -> Tuple[int, str, str]:
    """Execute git command in repository directory returning (code, stdout, stderr)."""
    res = subprocess.run(["git", "-C", repo] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=False)
    return res.returncode, res.stdout.decode("utf-8", errors="replace"), res.stderr.decode("utf-8", errors="replace")


def parse_porcelain_status(repo: str) -> Tuple[List[str], List[str], List[str]]:
    """Parse git status --porcelain -z into (modified, deleted, untracked)."""
    code, out, _ = run_git_cmd(repo, ["status", "--porcelain", "-z"])
    if code != 0:
        return [], [], []
    modified: List[str] = []
    deleted: List[str] = []
    untracked: List[str] = []
    for item in out.split("\0"):
        if len(item) < 4:
            continue
        status, path = item[:2], item[3:].strip()
        if "->" in path:
            path = path.split("->")[-1].strip()
        (untracked if "?" in status else (deleted if "D" in status else modified)).append(path)
    return sorted(modified), sorted(deleted), sorted(untracked)


def load_baseline_files(baseline_dir: str) -> List[str]:
    """Read baseline untracked paths from baseline-untracked.txt if present."""
    txt_path = os.path.join(baseline_dir, "baseline-untracked.txt")
    if not os.path.isfile(txt_path):
        return []
    with open(txt_path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def find_missing_baseline(repo: str, baseline_files: List[str], allowed: Set[str]) -> List[str]:
    """Return list of baseline files that no longer exist on disk."""
    return [rel for rel in baseline_files if rel not in allowed and not os.path.exists(os.path.join(repo, rel))]


def __getattr__(name: str) -> Any:
    """Lazily re-export shell_guard and watch_helpers symbols without import cycles."""
    if name in _SHELL_GUARD_EXPORTS:
        import shell_guard
        return getattr(shell_guard, name)
    if name in _WATCH_EXPORTS:
        import watch_helpers
        return getattr(watch_helpers, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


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


def _has_unsafe_var_token(tok: str) -> bool:
    """Return True if tok contains outer expansions, backticks, or locale quotes."""
    return "$" in tok or "`" in tok or getattr(tok, "has_locale_quote", False) or getattr(tok, "has_backticks", False) or bool(getattr(tok, "live_dollars", ()))


def _is_valid_unset_args(rest: List[str]) -> bool:
    """Return True when unset options are valid -v flags and all operands are clean scalar names."""
    parsing_opts = True
    for arg in rest:
        if _has_unsafe_var_token(arg):
            return False
        if parsing_opts and arg == "--":
            parsing_opts = False
        elif parsing_opts and arg.startswith("-"):
            if arg == "-" or not (set(arg[1:]) <= {"v"}):
                return False
        else:
            parsing_opts = False
            if not _SCALAR_VAR_RE.fullmatch(arg):
                return False
    return True


def _env_short_prefix(raw_flag: str, matched: Optional[str]) -> str:
    """Return short env flags in raw_flag strictly before any consumed value option."""
    if raw_flag.startswith("--") or not raw_flag.startswith("-"):
        return ""
    if matched and len(matched) == 2 and matched.startswith("-"):
        pos = raw_flag.find(matched[1], 1)
        return raw_flag[1:pos] if pos > 0 else raw_flag[1:]
    return raw_flag[1:]


def _wrapper_env_policy(base_tok: str, tok: str, can_time: bool, tmpdir_readonly: bool = False) -> Tuple[bool, bool, bool]:
    """Return (can_env, can_set_tmpdir, next_can_time) after consuming a wrapper command."""
    if base_tok == "env":
        return True, True, False
    if base_tok == "sudo":
        return True, False, False
    is_time_kw = can_time and tok == "time" and not getattr(tok, "has_quotes", False)
    return is_time_kw, is_time_kw and not tmpdir_readonly, is_time_kw


def _resolve_wrapper_long_opt(wrapper: str, opt_name: str) -> Optional[Tuple[str, str]]:
    """Resolve exact or unambiguous getopt_long prefix for wrapper; None if unknown/ambiguous."""
    table = _WRAPPER_LONG_OPTS.get(wrapper)
    if table is None:
        return None
    if opt_name in table:
        return opt_name, table[opt_name]
    matches = [k for k in table if k.startswith(opt_name)]
    return (matches[0], table[matches[0]]) if len(matches) == 1 else None


def _taint_trap_watches(watches: List[Tuple[str, Set[str]]], tainted: Set[str], name: Optional[str] = None) -> None:
    """Mark watched trap variable dependencies tainted for name (or all watches if None)."""
    for _, deps in watches:
        if name is None:
            tainted.update(deps)
        elif name in deps:
            tainted.add(name)


def _clear_safe_target(safe_vars: Set[str], on_clear: Optional[Callable[[], None]]) -> None:
    """Clear safe_vars via on_clear callback when supplied so watched trap deps get tainted."""
    if on_clear is not None:
        on_clear()
    else:
        safe_vars.clear()


def _discard_var_name(
    raw_name: str, safe_vars: Set[str], chain_tmpdir: Optional[str], empty_tmpdir: bool = False,
    on_clear: Optional[Callable[[], None]] = None, on_discard: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """Discard variable name (stripping [idx]/=/redirections) or clear/taint on $/backtick/locale/IFS."""
    if _has_unsafe_var_token(raw_name):
        _clear_safe_target(safe_vars, on_clear)
        return ""
    m = _DISCARD_VAR_RE.match(raw_name)
    vname = m.group(1) if m else ""
    if vname == "IFS":
        _clear_safe_target(safe_vars, on_clear)
        return ""
    if vname:
        on_discard(vname) if on_discard is not None else safe_vars.discard(vname)
    return ("" if empty_tmpdir else _UNSET_TMPDIR) if vname == "TMPDIR" else chain_tmpdir


def _apply_printf_v(
    rest: List[str], safe_vars: Set[str], chain_tmpdir: Optional[str],
    on_clear: Optional[Callable[[], None]] = None, on_discard: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """Discard variable names targeted by printf -v."""
    for k, arg in enumerate(rest):
        if arg == "--":
            break
        tgt = rest[k + 1] if (arg == "-v" and k + 1 < len(rest)) else (arg[2:] if arg.startswith("-v") and len(arg) > 2 else None)
        if tgt is not None:
            chain_tmpdir = _discard_var_name(tgt, safe_vars, chain_tmpdir, True, on_clear, on_discard)
    return chain_tmpdir


def _is_decl_ro_flag(cmd_word: str, arg: str) -> bool:
    """Return True when arg is a -r flag on declare/typeset/local."""
    return cmd_word in ("declare", "typeset", "local") and arg.startswith("-") and not arg.startswith("--") and "r" in arg[1:]


def _is_decl_nameref_flag(cmd_word: str, arg: str) -> bool:
    """Return True when arg is a -n nameref flag on declare/typeset/local (never export -n)."""
    return cmd_word in ("declare", "typeset", "local") and arg.startswith("-") and not arg.startswith("--") and "n" in arg[1:]


def _apply_ro_and_nameref_flags(ctx: Dict[str, Any], tok: str, raw_w: Optional[str], state: Any) -> None:
    """Update readonly flags and fail closed on declare/typeset/local -n nameref flags."""
    if _is_decl_ro_flag(ctx["decl_kw"], tok):
        ctx["ro"] = True
    if _is_decl_nameref_flag(ctx["decl_kw"], tok):
        state.clear_safe_vars()
        state.chain_tmpdir = ""
    if ctx["ro"] and (raw_w != tok or not tok.startswith("-") or (tok != "--" and (len(tok) < 2 or bool(set(tok[1:]) - {"p"})))):
        ctx["ro_bad"] = True


def _is_ro_tmpdir_target(arg: str) -> bool:
    """Return True if a readonly operand targets TMPDIR or uses unsafe/dynamic syntax."""
    if _has_unsafe_var_token(arg) or arg.startswith("TMPDIR["):
        return True
    m = _DISCARD_VAR_RE.match(arg)
    return bool(m and m.group(1) == "TMPDIR")


def _sudo_preserves_tmpdir(raw_flag: str, matched: Optional[str]) -> bool:
    """Return True if a sudo flag preserves TMPDIR (-E, --preserve-env, or list incl. TMPDIR/unsafe)."""
    if matched == "--preserve-env" or raw_flag == "--preserve-env" or raw_flag.startswith("--preserve-env="):
        if "=" not in raw_flag:
            return True
        val = raw_flag.split("=", 1)[1]
        if not val or _has_unsafe_var_token(raw_flag):
            return True
        return any(item == "TMPDIR" or not _SCALAR_VAR_RE.fullmatch(item) for item in val.split(","))
    return "E" in _env_short_prefix(raw_flag, matched)


def _handle_wrapper_flag(base_tok: str, st: List[Any], rf: str, m: Optional[str], v: Optional[str]) -> None:
    """Update wrapper state [cur_tmp, outer_exp, sudo_keep, seen_assign, bad_flag] for one flag."""
    from tmpdir_guard import apply_env_flag_to_tmpdir, has_outer_expansion

    if m == _INVALID_WRAPPER_FLAG:
        st[4] = True
        return
    if base_tok == "sudo":
        st[2] = st[2] or _sudo_preserves_tmpdir(rf, m)
        return
    st[1] = st[1] or (m in ("-S", "--split-string") and has_outer_expansion(v))
    st[0] = "" if st[1] else apply_env_flag_to_tmpdir(rf, m, v, st[0])


def _is_wrapper_post_assign_flag(base_tok: str, bad: Optional[str], new_work: List[str], nxt: int, seen_assign: bool) -> bool:
    """Return True if env/sudo flag scanning stopped at a leading '-' token after an assignment."""
    from shell_tokens import strip_attached_redir

    return base_tok in ("env", "sudo") and bad is None and seen_assign and nxt < len(new_work) and strip_attached_redir(new_work[nxt]).startswith("-")


def _step_wrapper_tmpdir(
    work: List[str], after_redir: int, base_tok: str, depth: int,
    eval_tmp: Optional[str], cur_tmp: Optional[str], dir_ctx: Any,
) -> Tuple[int, List[str], Optional[str], Optional[str], bool, bool]:
    """Advance past one wrapper and track child TMPDIR, outer expansion, and fail-closed flag errors."""
    from shell_guard import skip_wrapper_flags
    from tmpdir_guard import ENV_ASSIGN_RE, maybe_update_tmpdir

    st: List[Any] = [cur_tmp, False, False, False, False]

    def _on_assign(tok: str) -> None:
        st[3] = True
        st[0] = "" if st[1] else maybe_update_tmpdir(tok, eval_tmp, st[0], dir_ctx, allow_set=(base_tok == "env"))

    def _on_flag(rf: str, m: Optional[str], v: Optional[str]) -> None:
        _handle_wrapper_flag(base_tok, st, rf, m, v)

    nxt, new_work, bad = skip_wrapper_flags(
        work, after_redir, base_tok, env_re=ENV_ASSIGN_RE, depth=depth,
        on_assign_tok=_on_assign if base_tok in ("env", "sudo") else None,
        on_flag=_on_flag if base_tok in ("env", "sudo") else None,
    )
    if base_tok == "sudo" and st[0] != "" and not st[2]:
        st[0] = _UNSET_TMPDIR
    fail_closed = bool(st[4]) or _is_wrapper_post_assign_flag(base_tok, bad, new_work, nxt, bool(st[3]))
    return nxt, new_work, bad, st[0], bool(st[1]), fail_closed


def _step_list_flag(
    cmd_word: str, arg: str, ro_mode: bool, safe_vars: Set[str], on_clear: Optional[Callable[[], None]],
) -> Tuple[bool, bool]:
    """Process one leading flag on a list/declaration builtin; return (ro_mode, cleared)."""
    if _is_decl_nameref_flag(cmd_word, arg):
        _clear_safe_target(safe_vars, on_clear)
        return ro_mode, True
    return ro_mode or _is_decl_ro_flag(cmd_word, arg), False


def _apply_list_builtin(
    cmd_word: str, rest: List[str], safe_vars: Set[str], chain_tmpdir: Optional[str], allow_unset_tmpdir: bool = True,
    on_clear: Optional[Callable[[], None]] = None, on_discard: Optional[Callable[[str], None]] = None,
) -> Tuple[Optional[str], bool]:
    """Invalidate targets of unset/read/mapfile/readarray and declaration builtins; return (tmpdir, ro_hit)."""
    empty_tmp = (cmd_word != "unset") or not (allow_unset_tmpdir and _is_valid_unset_args(rest))
    after_dd, is_decl, ro_mode, ro_hit = False, cmd_word in _DECL_KEYWORDS, (cmd_word == "readonly"), False
    for arg in rest:
        if not after_dd and arg == "--":
            after_dd = True
        elif not after_dd and (arg.startswith("-") or (is_decl and arg.startswith("+"))):
            ro_mode, cleared = _step_list_flag(cmd_word, arg, ro_mode, safe_vars, on_clear)
            if cleared:
                chain_tmpdir = ""
        else:
            ro_hit = ro_hit or (ro_mode and _is_ro_tmpdir_target(arg))
            chain_tmpdir = _discard_var_name(arg, safe_vars, chain_tmpdir, empty_tmp, on_clear, on_discard)
    return chain_tmpdir, ro_hit


def _apply_builtin_mutation(
    cmd_word: str, rest: List[str], stmt: str, safe_vars: Set[str], chain_tmpdir: Optional[str],
    allow_unset_tmpdir: bool = True, on_clear: Optional[Callable[[], None]] = None,
    on_discard: Optional[Callable[[str], None]] = None,
) -> Tuple[Optional[str], bool]:
    """Invalidate safe_vars/chain_tmpdir for mutating shell builtins; return (tmpdir, ro_hit)."""
    if cmd_word in ("eval", "source", "."):
        _clear_safe_target(safe_vars, on_clear)
        return "", True
    if cmd_word in ("unset", "read", "mapfile", "readarray") or cmd_word in _DECL_KEYWORDS:
        return _apply_list_builtin(cmd_word, rest, safe_vars, chain_tmpdir, allow_unset_tmpdir, on_clear, on_discard)
    if cmd_word == "printf":
        return _apply_printf_v(rest, safe_vars, chain_tmpdir, on_clear, on_discard), False
    if cmd_word == "let":
        for ident in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", stmt):
            chain_tmpdir = _discard_var_name(ident, safe_vars, chain_tmpdir, True, on_clear, on_discard)
        return chain_tmpdir, False
    pos_idx = (rest.index("-p") + 1) if (cmd_word == "wait" and "-p" in rest) else _POS_BUILTIN_IDX.get(cmd_word, -1)
    res = _discard_var_name(rest[pos_idx], safe_vars, chain_tmpdir, True, on_clear, on_discard) if 0 <= pos_idx < len(rest) else chain_tmpdir
    return res, False


def is_dangerous_command_text(
    cmd: str, cwd: str = "", allowed_dirs: Optional[List[str]] = None, brain_root: Optional[str] = None,
) -> Optional[str]:
    """Check if command line contains dangerous operations using full shell parsing."""
    from shell_guard import evaluate_command_line
    from watch_helpers import decode_tool_arg

    decoded = str(decode_tool_arg(cmd) or "")
    if not decoded.strip():
        return None
    eff_cwd = cwd or os.getcwd()
    eff_dirs, eff_brain = resolve_allowed_dirs({}) if allowed_dirs is None else (allowed_dirs, brain_root)
    dec, reason_key = evaluate_command_line(decoded, eff_cwd, eff_dirs, eff_brain)
    return None if (not dec or reason_key in (None, "shell_heredoc_write", "git_push_force")) else reason_key
