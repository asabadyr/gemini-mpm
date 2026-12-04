#!/usr/bin/env python3
"""mktemp -d validation, safe root checks, and intra-command variable tracking."""

import os
import re
import shlex
from typing import Any, Dict, List, Optional, Set, Tuple

WRAPPERS = {"sudo", "time", "nohup", "command", "builtin", "exec"}
_DECL_KEYWORDS = {"export", "local", "readonly", "declare", "typeset"}
_FLOW_KEYWORDS = {"if", "elif", "then", "else", "do", "while", "until", "!", "{", "}", "(", ")"}
_OPEN_KIND_MAP = {"if": "if", "case": "case", "while": "loop", "until": "loop", "for": "loop", "select": "loop"}
_BRANCH_RESET_KWS = {"elif", "else"}
_CLOSE_KIND_MAP = {"fi": ("if",), "done": ("loop",), "esac": ("case",)}
_ENV_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(\[[^\]]*\])?(\+?=)(.*)$", re.DOTALL)
_PARAM_ASSIGN_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*):?=")
_HEAD_KW_RE = re.compile(r"^(?:(?:if|elif|then|else|do|while|until|!|\{)|(?:export|local|readonly|declare|typeset)(?:\s+-[A-Za-z]+)*)\s+")
_TMPDIR_PREFIX_RE = re.compile(r"^TMPDIR=(?:'[^']*'|\"[^\"]*\"|[^\s]+)\s+(.+)$", re.DOTALL)
_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.+)$", re.DOTALL)
_MKTEMP_VAR_TARGET_RE = re.compile(r"^(?:\$([A-Za-z_][A-Za-z0-9_]*)|\$\{([A-Za-z_][A-Za-z0-9_]*)\})(?:/(.*))?$")
_DISCARD_VAR_RE = re.compile(r"^[+-]*([A-Za-z_][A-Za-z0-9_]*)(?:$|[\[<>=+\-*/%&|^!:])")
_FORBIDDEN_MKTEMP_CHARS = ("$", "`", "\\")
_PIPE_OPS = ("|", "|&")
_BG_OR_PIPE_OPS = ("|", "|&", "&")
_SEQ_COMMIT_OPS = (";", "\n", "")


class MktempState:
    """Mutable intra-command tracker for safe mktemp -d bindings and TMPDIR."""

    def __init__(self) -> None:
        self.safe_vars: Set[str] = set()
        self.chain_tmpdir: Optional[str] = None
        self.chain_base_tmpdir: Optional[str] = None
        self.arith_active = self.in_and_guard = self.in_or_guard = False
        self.chain_added: Set[str] = set()
        self.cond_added: Set[str] = set()
        self.last_brace_added: Set[str] = set()
        self.frames: List[Dict[str, Any]] = []

    def reset_on_parse_error(self) -> None:
        """Fail closed when shlex cannot parse a statement safely."""
        for s in (self.safe_vars, self.chain_added, self.cond_added, self.last_brace_added, self.frames):
            s.clear()
        self.arith_active = self.in_and_guard = self.in_or_guard = False
        self.chain_tmpdir = "" if self.chain_tmpdir is not None else None
        self.chain_base_tmpdir = self.chain_tmpdir

    def _clear_cond_guard(self) -> None:
        """Roll back &&/|| conditional vars and reset active branch guard flags."""
        self.safe_vars -= self.cond_added
        self.cond_added.clear()
        self.in_and_guard = self.in_or_guard = False

    def push_frame(self, kind: str, prev_sep: str = "") -> None:
        """Enter a subshell, brace group, or conditional/loop compound block."""
        self.frames.append({
            "kind": kind, "added": set(),
            "g_and": (kind == "brace" and prev_sep == "&&"), "g_or": (kind == "brace" and prev_sep == "||"),
            "g_pipe": (kind == "brace" and prev_sep in _PIPE_OPS),
            "s_and": self.in_and_guard, "s_or": self.in_or_guard, "s_cond": set(self.cond_added),
            "s_tmp": self.chain_tmpdir, "s_base": self.chain_base_tmpdir,
        })
        self.in_and_guard = self.in_or_guard = False
        self.cond_added.clear()

    def reset_top_branch(self, kind: Optional[str] = None) -> None:
        """Roll back vars added in the current branch of the innermost matching frame."""
        self._clear_cond_guard()
        for fr in reversed(self.frames):
            if kind is None or fr["kind"] == kind:
                self.safe_vars -= fr["added"]
                fr["added"].clear()
                return

    def _restore_subshell(self, fr: Dict[str, Any]) -> None:
        """Discard subshell-added vars and prevent subshell TMPDIR leaks outward."""
        self.safe_vars -= fr["added"]
        st = fr["s_tmp"]
        if st == "" or (st is not None and self.chain_tmpdir) or (st is None and self.chain_tmpdir == "/tmp"):
            self.chain_tmpdir = st
        self.chain_base_tmpdir = fr["s_base"]

    def pop_frame(self, expected_kinds: Tuple[str, ...]) -> None:
        """Exit top matching compound/group frame and enforce binding scope."""
        if not self.frames or self.frames[-1]["kind"] not in expected_kinds:
            return
        fr = self.frames.pop()
        self.safe_vars -= self.cond_added
        self.cond_added, self.in_and_guard, self.in_or_guard = fr["s_cond"], fr["s_and"], fr["s_or"]
        if fr["kind"] == "subshell" or fr["g_pipe"]:
            self._restore_subshell(fr)
            return
        if fr["kind"] != "brace" or fr["g_or"]:
            self.safe_vars -= fr["added"]
        elif fr["g_and"]:
            self.cond_added.update(fr["added"])
        elif self.frames:
            self.frames[-1]["added"].update(fr["added"])
        else:
            self.last_brace_added = set(fr["added"])

    def _handle_group_sep(self, prev_sep: str, sep: str) -> bool:
        """Handle group boundary separators (, ), {, }; return True if handled."""
        if sep in ("(", "{"):
            self.last_brace_added.clear()
            self.push_frame("subshell" if sep == "(" else "brace", prev_sep)
            return True
        if sep == "}":
            self.pop_frame(("brace",))
            return True
        if sep != ")":
            return False
        top = self.frames[-1]["kind"] if self.frames else None
        if top == "subshell":
            self.pop_frame(("subshell",))
        elif top == "case":
            self.reset_top_branch("case")
        return True

    def finish_statement(self, prev_sep: str, sep: str, added_var: Optional[str]) -> None:
        """Commit or roll back mktemp bindings across groups, branches, pipes, and '&'."""
        if self._handle_group_sep(prev_sep, sep):
            return
        if sep in _BG_OR_PIPE_OPS and self.last_brace_added:
            self.safe_vars -= self.last_brace_added
        self.last_brace_added.clear()
        if added_var and prev_sep not in _PIPE_OPS and sep not in _BG_OR_PIPE_OPS and not self.in_or_guard and sep != "||":
            self.safe_vars.add(added_var)
            self.chain_added.add(added_var)
            target_set = self.cond_added if self.in_and_guard else (self.frames[-1]["added"] if self.frames else None)
            if target_set is not None:
                target_set.add(added_var)
        self._advance_operator_guards(sep)

    def _advance_operator_guards(self, sep: str) -> None:
        """Update &&/|| guard state and commit or roll back active chains."""
        if sep == "&&":
            self.in_and_guard, self.in_or_guard = True, False
            return
        if sep == "||":
            self._clear_cond_guard()
            self.in_or_guard = True
            return
        if sep == "&":
            self.safe_vars -= self.chain_added
            self.chain_added.clear()
            self._clear_cond_guard()
            self.chain_tmpdir = self.chain_base_tmpdir if self.chain_tmpdir else self.chain_tmpdir
            return
        if sep in _SEQ_COMMIT_OPS:
            self._clear_cond_guard()
            if not self.frames:
                self.chain_added.clear()
                self.chain_base_tmpdir = self.chain_tmpdir


def _resolve_lex_ops(lex_ops: Any) -> Any:
    """Return injected shell lexing/redirection helpers or import shell_guard lazily."""
    if lex_ops is not None:
        return lex_ops
    import shell_guard
    return shell_guard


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


def _has_forbidden_mktemp_chars(value: str) -> bool:
    """Return True if value contains shell expansion chars, backslashes, or '..' segments."""
    return any(ch in value for ch in _FORBIDDEN_MKTEMP_CHARS) or (".." in value.split("/"))


def _is_safe_mktemp_root(dir_path: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str] = None) -> bool:
    """Return True if dir_path resolves inside system temp (/tmp, /var/folders) or scratch."""
    if not dir_path or dir_path.startswith("~") or _has_forbidden_mktemp_chars(dir_path):
        return False
    norm_dir = os.path.realpath(os.path.abspath(dir_path if os.path.isabs(dir_path) else os.path.join(cwd, dir_path)))
    if _is_dir_inside_allowed(norm_dir, allowed_dirs, brain_root, allow_exact_root=True):
        return True
    return any(_is_rel_inside(norm_dir, os.path.realpath(m), False) for m in ("/var/folders", "/private/var/folders"))


def _unwrap_cmd_sub(rhs: str, lex_ops: Any = None) -> Optional[str]:
    """Extract inner command from $(...) or `...`, rejecting compound/trailing suffixes."""
    val = rhs.strip()
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        val = val[1:-1].strip()
    if val.startswith("$(") and val.endswith(")"):
        end = _resolve_lex_ops(lex_ops).scan_balanced_pair(val, 2, "(", ")")
        return val[2:-1].strip() if end == len(val) else None
    if val.startswith("`") and val.endswith("`") and val.count("`") == 2 and len(val) > 2:
        return val[1:-1].strip()
    return None


def _extract_mktemp_args(mktemp_cmd_str: str, chain_tmpdir: Optional[str], lex_ops: Any) -> Optional[Tuple[Optional[str], List[str]]]:
    """Parse inner mktemp statement and return (local_tmpdir, mktemp_args) if valid."""
    stmts = _resolve_lex_ops(lex_ops).parse_shell_statements(mktemp_cmd_str)
    if len(stmts) != 1 or stmts[0][1]:
        return None
    try:
        tokens = shlex.split(stmts[0][0], posix=True)
    except Exception:
        return None
    local_tmpdir, idx = chain_tmpdir, 0
    while idx < len(tokens) and _ENV_ASSIGN_RE.match(tokens[idx]):
        m_env = _ENV_ASSIGN_RE.match(tokens[idx])
        if m_env and not m_env.group(2) and m_env.group(1) == "TMPDIR":
            local_tmpdir = m_env.group(4)
        idx += 1
    if idx >= len(tokens) or os.path.basename(tokens[idx]) != "mktemp":
        return None
    return local_tmpdir, tokens[idx + 1 :]


def _parse_mktemp_opt_dir(a: str, args: List[str], i: int) -> Tuple[bool, Optional[str], int]:
    """Parse -p/--tmpdir option, returning (valid, dir_value, next_index)."""
    if a in ("-p", "--tmpdir"):
        ok = i + 1 < len(args) and (a == "-p" or not args[i + 1].startswith("-"))
        return (True, args[i + 1], i + 2) if ok else (False, None, i + 1)
    return True, (a[2:] if a.startswith("-p") else a.split("=", 1)[1]), i + 1


def _parse_mktemp_opt_suffix(a: str, args: List[str], i: int) -> Tuple[bool, bool, int]:
    """Parse -t/--suffix option, returning (valid, sets_has_t, next_index)."""
    if a.startswith("--suffix="):
        val = a.split("=", 1)[1]
        return not ("/" in val or _has_forbidden_mktemp_chars(val)), False, i + 1
    if i + 1 >= len(args) or (a == "-t" and not args[i + 1]):
        return False, False, i + 1
    val = args[i + 1]
    return (not ("/" in val or _has_forbidden_mktemp_chars(val)), a == "-t", i + 2)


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
    has_d, has_t, explicit_dir, positional, i = False, False, None, [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            positional.extend(args[i + 1 :])
            break
        res = _consume_one_mktemp_flag(a, args, i, has_d, has_t, explicit_dir)
        if res is None:
            positional.append(a)
            i += 1
        elif not res[0]:
            return None
        else:
            _, has_d, has_t, explicit_dir, i = res
    return has_d, has_t, explicit_dir, positional


def _validate_mktemp_positional(tmpl: str, has_t: bool, explicit_dir: Optional[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str]) -> bool:
    """Validate positional mktemp template and its resolved parent/target directory."""
    if has_t or not tmpl or tmpl in (".", "..") or tmpl.startswith("~") or tmpl.endswith("/") or _has_forbidden_mktemp_chars(tmpl):
        return False
    if explicit_dir is not None:
        return "/" not in tmpl and _is_safe_mktemp_root(explicit_dir, cwd, allowed_dirs, brain_root) and _is_safe_mktemp_root(os.path.join(explicit_dir, tmpl), cwd, allowed_dirs, brain_root)
    return "/" in tmpl and _is_safe_mktemp_root(os.path.dirname(tmpl) or "/", cwd, allowed_dirs, brain_root)


def _check_mktemp_cmd_safe(
    mktemp_cmd_str: str, cwd: str, allowed_dirs: List[str],
    brain_root: Optional[str] = None, chain_tmpdir: Optional[str] = None, lex_ops: Any = None,
) -> bool:
    """Verify inner mktemp command uses -d and resolves strictly inside safe temp/scratch."""
    extracted = _extract_mktemp_args(mktemp_cmd_str, chain_tmpdir, lex_ops)
    parsed = _parse_mktemp_flags(extracted[1]) if extracted else None
    if not extracted or not parsed:
        return False
    has_d, has_t, explicit_dir, positional = parsed
    if not has_d or len(positional) > 1:
        return False
    if positional:
        return _validate_mktemp_positional(positional[0], has_t, explicit_dir, cwd, allowed_dirs, brain_root)
    target_dir = explicit_dir if explicit_dir is not None else extracted[0]
    return _is_safe_mktemp_root(target_dir, cwd, allowed_dirs, brain_root) if target_dir is not None else True


def _discard_var_name(raw_name: str, safe_vars: Set[str], chain_tmpdir: Optional[str], empty_tmpdir: bool = False) -> Optional[str]:
    """Discard variable name (stripping [idx]/=/redirections) or clear all on $ indirection."""
    if "$" in raw_name:
        safe_vars.clear()
        return "" if (empty_tmpdir or chain_tmpdir is not None) else None
    m = _DISCARD_VAR_RE.match(raw_name)
    if not m:
        return chain_tmpdir
    vname = m.group(1)
    safe_vars.discard(vname)
    return ("" if empty_tmpdir else None) if vname == "TMPDIR" else chain_tmpdir


def _apply_env_token(tok: str, is_tail: bool, saw_decl: bool, safe_vars: Set[str], chain_tmpdir: Optional[str], inline_tmpdir: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Discard assigned variable from safe_vars and update inline/chain TMPDIR."""
    vname, arr_idx, op, vval = _ENV_ASSIGN_RE.match(tok).groups()  # type: ignore[union-attr]
    safe_vars.discard(vname)
    if vname == "TMPDIR" and not arr_idx:
        inline_tmpdir = vval if op == "=" else ""
        if is_tail or saw_decl:
            chain_tmpdir = inline_tmpdir
    return chain_tmpdir, inline_tmpdir


def _handle_wrapper_prefix(scan: List[str], idx: int, tok: str, safe_vars: Set[str], chain_tmpdir: Optional[str], ops: Any) -> Tuple[List[str], int, Optional[str], bool]:
    """Unwrap one wrapper prefix token in mktemp state; return (scan, next_idx, chain_tmpdir, done)."""
    wrapper = os.path.basename(tok)
    nxt, new_scan, unparseable = _resolve_lex_ops(ops).skip_wrapper_flags(
        scan, idx + 1, wrapper, env_re=_ENV_ASSIGN_RE, on_env=(safe_vars.discard if wrapper == "env" else None)
    )
    if unparseable is None:
        return new_scan, nxt, chain_tmpdir, False
    safe_vars.clear()
    return new_scan, len(new_scan), ("" if chain_tmpdir is not None else None), True


def _step_prefix_token(scan: List[str], idx: int, saw_decl: bool, check_bare: bool, safe_vars: Set[str], chain_tmpdir: Optional[str], inline_tmpdir: Optional[str], ops: Any) -> Tuple[List[str], int, bool, bool, Optional[str], Optional[str], bool]:
    """Process one stripped prefix token; return (scan, next_idx, saw_decl, check_bare, chain_tmpdir, inline_tmpdir, done)."""
    tok = scan[idx]
    if tok in _FLOW_KEYWORDS or (saw_decl and tok.startswith("-")):
        return scan, idx + 1, saw_decl, check_bare, chain_tmpdir, inline_tmpdir, False
    base_tok = os.path.basename(tok)
    if base_tok in WRAPPERS or base_tok == "env":
        new_scan, nxt, chain_tmpdir, stop = _handle_wrapper_prefix(scan, idx, base_tok, safe_vars, chain_tmpdir, ops)
        return new_scan, nxt, saw_decl, check_bare, chain_tmpdir, inline_tmpdir, stop
    if tok in _DECL_KEYWORDS:
        bare = tok in ("local", "declare", "typeset") and "-p" not in scan and "-f" not in scan
        return scan, idx + 1, True, bare, chain_tmpdir, inline_tmpdir, False
    if _ENV_ASSIGN_RE.match(tok):
        chain_tmpdir, inline_tmpdir = _apply_env_token(tok, idx + 1 == len(scan), saw_decl, safe_vars, chain_tmpdir, inline_tmpdir)
        return scan, idx + 1, saw_decl, check_bare, chain_tmpdir, inline_tmpdir, False
    if not saw_decl:
        return scan, idx, saw_decl, check_bare, chain_tmpdir, inline_tmpdir, True
    if check_bare:
        chain_tmpdir = _discard_var_name(tok, safe_vars, chain_tmpdir, empty_tmpdir=True)
    return scan, idx + 1, saw_decl, check_bare, chain_tmpdir, inline_tmpdir, False


def _consume_prefix_tokens(scan: List[str], safe_vars: Set[str], chain_tmpdir: Optional[str], ops: Any = None) -> Tuple[List[str], int, Optional[str], Optional[str]]:
    """Consume flow keywords, declarations, wrappers, and env assignments."""
    idx, saw_decl, check_bare, inline_tmpdir = 0, False, False, chain_tmpdir
    while idx < len(scan):
        scan, idx, saw_decl, check_bare, chain_tmpdir, inline_tmpdir, done = _step_prefix_token(
            scan, idx, saw_decl, check_bare, safe_vars, chain_tmpdir, inline_tmpdir, ops
        )
        if done:
            break
    return scan, idx, chain_tmpdir, inline_tmpdir


def _apply_printf_v(rest: List[str], safe_vars: Set[str], chain_tmpdir: Optional[str]) -> Optional[str]:
    """Discard variable names targeted by printf -v."""
    for k, arg in enumerate(rest):
        if arg == "--":
            break
        tgt = rest[k + 1] if (arg == "-v" and k + 1 < len(rest)) else (arg[2:] if arg.startswith("-v") and len(arg) > 2 else None)
        if tgt is not None:
            chain_tmpdir = _discard_var_name(tgt, safe_vars, chain_tmpdir, empty_tmpdir=True)
    return chain_tmpdir


_POS_BUILTIN_IDX = {"for": 0, "select": 0, "getopts": 1}


def _apply_builtin_mutation(cmd_word: str, rest: List[str], stmt: str, safe_vars: Set[str], chain_tmpdir: Optional[str]) -> Optional[str]:
    """Invalidate safe_vars/chain_tmpdir for mutating shell builtins (eval, read, for, let...)."""
    if cmd_word in ("eval", "source", "."):
        safe_vars.clear()
        return "" if chain_tmpdir is not None else None
    if cmd_word in ("unset", "read", "mapfile", "readarray"):
        for arg in rest:
            if not arg.startswith("-"):
                chain_tmpdir = _discard_var_name(arg, safe_vars, chain_tmpdir, empty_tmpdir=(cmd_word != "unset"))
        return chain_tmpdir
    if cmd_word == "printf":
        return _apply_printf_v(rest, safe_vars, chain_tmpdir)
    if cmd_word == "let":
        for ident in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", stmt):
            chain_tmpdir = _discard_var_name(ident, safe_vars, chain_tmpdir, empty_tmpdir=True)
        return chain_tmpdir
    pos_idx = (rest.index("-p") + 1) if (cmd_word == "wait" and "-p" in rest) else _POS_BUILTIN_IDX.get(cmd_word, -1)
    return _discard_var_name(rest[pos_idx], safe_vars, chain_tmpdir, empty_tmpdir=True) if 0 <= pos_idx < len(rest) else chain_tmpdir


def _extract_mktemp_assignment(stmt: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str], inline_tmpdir: Optional[str], lex_ops: Any) -> Optional[str]:
    """Return assigned var name if stmt cleanly binds it to a safe mktemp -d."""
    raw_head = stmt.strip()
    while True:
        m_pre = _HEAD_KW_RE.match(raw_head)
        if not m_pre:
            break
        raw_head = raw_head[m_pre.end() :]
    m_tmp = _TMPDIR_PREFIX_RE.match(raw_head)
    if m_tmp:
        raw_head = m_tmp.group(1).strip()
    m_assign = _ASSIGN_RE.match(raw_head)
    if not m_assign:
        return None
    inner = _unwrap_cmd_sub(m_assign.group(2), lex_ops)
    if inner and _check_mktemp_cmd_safe(inner, cwd, allowed_dirs, brain_root, chain_tmpdir=inline_tmpdir, lex_ops=lex_ops):
        return m_assign.group(1)
    return None


def _apply_flow_blocks(scan: List[str], state: MktempState) -> None:
    """Open, rotate, or close conditional/loop frames based on leading statement keyword."""
    idx = 0
    while idx < len(scan) and scan[idx] == "!":
        idx += 1
    if idx >= len(scan):
        return
    tok = scan[idx]
    if tok in _OPEN_KIND_MAP:
        state.push_frame(_OPEN_KIND_MAP[tok])
    elif tok in _BRANCH_RESET_KWS:
        state.reset_top_branch("if")
    elif tok in _CLOSE_KIND_MAP:
        state.pop_frame(_CLOSE_KIND_MAP[tok])


def _trim_group_token(raw: str) -> str:
    """Trim unquoted grouping chars ({/}) while preserving ShellToken quote/redir flags."""
    if getattr(raw, "is_redir", False) or getattr(raw, "has_quotes", False):
        return raw
    t = raw.lstrip("({")
    if not any(op in t for op in ("$(", "${", "<(", ">(")):
        t = t.rstrip(")}")
    if t == raw:
        return raw
    return raw.__class__(t, False, False) if hasattr(raw, "is_redir") else t


def _step_mktemp_state(stmt: str, tokens: List[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str], state: MktempState, lex_ops: Any = None) -> Optional[str]:
    """Update state for one statement and return any newly safe mktemp -d var name."""
    ops = _resolve_lex_ops(lex_ops)
    for m in _PARAM_ASSIGN_RE.finditer(stmt):
        state.safe_vars.discard(m.group(1))
    regions, state.arith_active = ops.extract_arith_regions(stmt, state.arith_active)
    for region in regions:
        for ident in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", region):
            state.chain_tmpdir = _discard_var_name(ident, state.safe_vars, state.chain_tmpdir, empty_tmpdir=True)
    raw_scan = [t for raw in tokens for t in (_trim_group_token(raw),) if t or getattr(t, "has_quotes", False)]
    scan = ops.strip_redirection_tokens(raw_scan)
    if not scan:
        return None
    _apply_flow_blocks(scan, state)
    scan, idx, state.chain_tmpdir, inline_tmpdir = _consume_prefix_tokens(scan, state.safe_vars, state.chain_tmpdir, ops)
    if idx < len(scan):
        cmd_word = os.path.basename(scan[idx])
        state.chain_tmpdir = _apply_builtin_mutation(cmd_word, scan[idx + 1 :], stmt, state.safe_vars, state.chain_tmpdir)
    return _extract_mktemp_assignment(stmt, cwd, allowed_dirs, brain_root, inline_tmpdir, ops)


def _is_safe_mktemp_var_target(target: str, raw_stmt: str, safe_vars: Optional[Set[str]]) -> bool:
    """Allow $VAR / ${VAR} / $VAR/... targets strictly bound to safe mktemp -d vars."""
    if not safe_vars:
        return False
    m = _MKTEMP_VAR_TARGET_RE.match(target)
    if not m:
        return False
    var_name, subpath = (m.group(1) or m.group(2)), m.group(3)
    if var_name not in safe_vars:
        return False
    if subpath is not None and (subpath.startswith("~") or _has_forbidden_mktemp_chars(subpath)):
        return False
    return not (raw_stmt and re.search(rf"'[^']*\$\{{?{re.escape(var_name)}\b", raw_stmt))
