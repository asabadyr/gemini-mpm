#!/usr/bin/env python3
"""mktemp -d validation, safe root checks, and intra-command variable tracking."""

import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from tmpdir_guard import (  # noqa: F401
    DirCtx, ENV_ASSIGN_RE as _ENV_ASSIGN_RE, PARAM_ASSIGN_RE as _PARAM_ASSIGN_RE,
    _EMPTY_TMPDIR, _FORBIDDEN_MKTEMP_CHARS, _FORBIDDEN_MKTEMP_ROOT_CHARS, _MKTEMP_VAR_TARGET_RE, _MktempVarSet,
    _TMPDIR_EXPR_RE, _UNSET_TMPDIR, _check_mktemp_cmd_safe, _consume_one_mktemp_flag, _extract_mktemp_args,
    _has_dq_dollar0, _has_forbidden_mktemp_chars, _has_forbidden_mktemp_root_chars, _has_nonlive_var_in_stmt,
    _has_root_split_or_glob_chars, _is_dir_inside_allowed, _is_rel_inside, _is_safe_mktemp_root,
    _is_safe_mktemp_var_target, _parse_mktemp_flags, _parse_mktemp_opt_dir, _parse_mktemp_opt_suffix,
    _resolve_mktemp_dir, _resolve_tmpdir_joined, _resolve_tmpdir_var, _slice_token, _unwrap_cmd_sub,
    _validate_mktemp_positional, apply_env_flag_to_tmpdir, find_top_level_param_assigns, has_live_tmpdir_ref,
    has_outer_expansion, is_concrete_safe_tmpdir, is_path_inside_allowed, maybe_update_tmpdir,
    resolve_sub_shell_tmpdir, resolve_tmpdir_assign,
)

WRAPPERS = {"sudo", "time", "nohup", "command", "builtin", "exec"}
_DECL_KEYWORDS = {"export", "local", "readonly", "declare", "typeset"}
_FLOW_KEYWORDS = {"if", "elif", "then", "else", "do", "while", "until", "!", "{", "}", "(", ")"}
_OPEN_KIND_MAP = {"if": "if", "case": "case", "while": "loop", "until": "loop", "for": "loop", "select": "loop"}
_BRANCH_RESET_KWS = {"elif", "else"}
_CLOSE_KIND_MAP = {"fi": ("if",), "done": ("loop",), "esac": ("case",)}
_HEAD_KW_RE = re.compile(r"^(?:(?:if|elif|then|else|do|while|until|\{)|(?:export|local|readonly|declare|typeset)(?:\s+-[A-Za-z]+)*)\s+")
_TMPDIR_PREFIX_RE = re.compile(r"^TMPDIR=(?:'[^']*'|\"[^\"]*\"|[^\s]+)\s+(.+)$", re.DOTALL)
_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.+)$", re.DOTALL)
_DISCARD_VAR_RE = re.compile(r"^[+-]*([A-Za-z_][A-Za-z0-9_]*)(?:$|[\[<>=+\-*/%&|^!:])")
_POS_BUILTIN_IDX = {"for": 0, "select": 0, "getopts": 1}
_PIPE_OPS = ("|", "|&")
_BG_OR_PIPE_OPS = ("|", "|&", "&")
_SEQ_COMMIT_OPS = (";", "\n", "")


class MktempState:
    """Mutable intra-command tracker for safe mktemp -d bindings and TMPDIR."""

    def __init__(self, initial_tmpdir: Optional[str] = None, tmpdir_exported: Optional[bool] = None, allow_safe_vars: bool = True) -> None:
        self.safe_vars: Set[str] = set()
        self.subpath_vars: Set[str] = set()
        self.allow_safe_vars: bool = allow_safe_vars
        self.chain_tmpdir: Optional[str] = initial_tmpdir
        self.chain_base_tmpdir: Optional[str] = initial_tmpdir
        self.tmpdir_exported: bool = ("TMPDIR" in os.environ) if tmpdir_exported is None else tmpdir_exported
        self.base_exported: bool = self.tmpdir_exported
        self.arith_active = self.in_and_guard = self.in_or_guard = self.negated_next = self._added_subpath_ok = False
        self.chain_added: Set[str] = set()
        self.cond_added: Set[str] = set()
        self.last_brace_added: Set[str] = set()
        self.last_brace_subpath: Set[str] = set()
        self.last_brace_tmpdir: Optional[Tuple[Optional[str], bool]] = None
        self.frames: List[Dict[str, Any]] = []

    def clear_safe_vars(self) -> None:
        """Clear both safe_vars and subpath_vars atomically."""
        self.safe_vars.clear()
        self.subpath_vars.clear()

    def discard_safe_var(self, name: str) -> None:
        """Discard name from both safe_vars and subpath_vars."""
        self.safe_vars.discard(name)
        self.subpath_vars.discard(name)

    def effective_child_tmpdir(self) -> Optional[str]:
        """Return TMPDIR visible to child commands spawned from the current shell."""
        if self.chain_tmpdir == "":
            return ""
        if self.chain_tmpdir in (None, _UNSET_TMPDIR, _EMPTY_TMPDIR):
            return self.chain_tmpdir
        return self.chain_tmpdir if self.tmpdir_exported else _UNSET_TMPDIR

    def _restore_tmpdir_if_not_tainted(self, tmp: Optional[str], exp: bool) -> None:
        """Restore TMPDIR and export flag unless current state is tainted ('')."""
        if self.chain_tmpdir != "":
            self.chain_tmpdir, self.tmpdir_exported = tmp, exp

    def reset_on_parse_error(self) -> None:
        """Fail closed when tokenizer cannot parse a statement safely."""
        for s in (self.safe_vars, self.subpath_vars, self.chain_added, self.cond_added, self.last_brace_added, self.last_brace_subpath, self.frames):
            s.clear()
        self.arith_active = self.in_and_guard = self.in_or_guard = self.negated_next = self._added_subpath_ok = False
        self.chain_tmpdir = self.chain_base_tmpdir = ""
        self.last_brace_tmpdir = None

    def _clear_cond_guard(self) -> None:
        """Roll back &&/|| conditional vars and reset active branch guard flags."""
        self.safe_vars -= self.cond_added
        self.subpath_vars -= self.cond_added
        self.cond_added.clear()
        if self.in_and_guard or self.in_or_guard:
            self._restore_tmpdir_if_not_tainted(self.chain_base_tmpdir, self.base_exported)
        self.in_and_guard = self.in_or_guard = False

    def push_frame(self, kind: str, prev_sep: str = "") -> None:
        """Enter a subshell, brace group, or conditional/loop compound block."""
        negated = self.negated_next
        self.negated_next = False
        self.frames.append({
            "kind": kind, "added": set(), "negated": negated,
            "g_and": (kind == "brace" and prev_sep == "&&"), "g_or": (kind == "brace" and prev_sep == "||"),
            "g_pipe": (kind == "brace" and prev_sep in _PIPE_OPS), "s_and": self.in_and_guard, "s_or": self.in_or_guard,
            "s_cond": set(self.cond_added), "s_chain": set(self.chain_added), "s_subpath": set(self.subpath_vars),
            "exit_subpath": set(), "s_tmp": self.chain_tmpdir, "s_base": self.chain_base_tmpdir,
            "s_exp": self.tmpdir_exported, "s_bexp": self.base_exported,
        })
        self.in_and_guard = self.in_or_guard = False
        self.cond_added.clear()
        self.chain_added.clear()
        self.chain_base_tmpdir, self.base_exported = self.chain_tmpdir, self.tmpdir_exported

    def reset_top_branch(self, kind: Optional[str] = None) -> None:
        """Roll back vars added in the current branch of the innermost matching frame."""
        self._clear_cond_guard()
        for fr in reversed(self.frames):
            if kind is None or fr["kind"] == kind:
                self.safe_vars -= fr["added"]
                fr["added"].clear()
                fr["exit_subpath"].clear()
                self.subpath_vars = set(fr["s_subpath"]) & self.safe_vars
                self._restore_tmpdir_if_not_tainted(fr["s_tmp"], fr["s_exp"])
                self.chain_base_tmpdir = "" if self.chain_tmpdir == "" else fr["s_tmp"]
                self.base_exported = fr["s_exp"]
                return

    def _restore_pipe_brace(self, fr: Dict[str, Any]) -> None:
        """Isolate piped brace group from leaking vars or permissive TMPDIR outward."""
        self.safe_vars -= fr["added"]
        self.subpath_vars = set(fr["s_subpath"]) & self.safe_vars
        if self.chain_tmpdir != fr["s_tmp"] or self.tmpdir_exported != fr["s_exp"]:
            self.chain_tmpdir = ""
        self.chain_base_tmpdir = "" if self.chain_tmpdir == "" else fr["s_base"]
        self.base_exported = fr["s_bexp"]

    def _discard_branch_frame(self, fr: Dict[str, Any]) -> None:
        """Roll back subshell/non-taken/conditional branch vars and permissive TMPDIR changes."""
        self.safe_vars -= fr["added"]
        self.subpath_vars = set(fr["s_subpath"]) & self.safe_vars
        self._restore_tmpdir_if_not_tainted(fr["s_tmp"], fr["s_exp"])
        self.chain_base_tmpdir = "" if self.chain_tmpdir == "" else fr["s_base"]
        self.base_exported = fr["s_bexp"]

    def _finish_brace_pop(self, fr: Dict[str, Any]) -> None:
        """Propagate non-piped, non-or brace bindings, subpath eligibility, and TMPDIR."""
        live_subpath = (set(self.subpath_vars) | fr["exit_subpath"]) & self.safe_vars
        if fr["g_and"]:
            self.cond_added.update(fr["added"])
            self.subpath_vars = (set(fr["s_subpath"]) & self.safe_vars) | live_subpath
            self.last_brace_added.clear()
            self.last_brace_subpath = live_subpath
            self.last_brace_tmpdir = None
            self.chain_base_tmpdir = "" if self.chain_tmpdir == "" else fr["s_base"]
            self.base_exported = fr["s_bexp"]
            return
        if self.frames:
            self.frames[-1]["added"].update(fr["added"])
            if self.frames[-1]["kind"] == "brace":
                self.frames[-1]["exit_subpath"] = set(live_subpath)
        self.last_brace_added = set(fr["added"])
        self.last_brace_subpath = live_subpath
        self.last_brace_tmpdir = (fr["s_tmp"], fr["s_exp"])
        self.subpath_vars = set(fr["s_subpath"]) & self.safe_vars
        self.chain_base_tmpdir = "" if self.chain_tmpdir == "" else fr["s_tmp"]
        self.base_exported = fr["s_exp"]

    def pop_frame(self, expected_kinds: Tuple[str, ...]) -> None:
        """Exit top matching compound/group frame and enforce binding scope."""
        if not self.frames or self.frames[-1]["kind"] not in expected_kinds:
            return
        fr = self.frames.pop()
        self.safe_vars -= self.cond_added
        self.subpath_vars -= self.cond_added
        self.cond_added, self.in_and_guard, self.in_or_guard = fr["s_cond"], fr["s_and"], fr["s_or"]
        self.chain_added = set(fr["s_chain"])
        if fr["g_pipe"]:
            self._restore_pipe_brace(fr)
        elif fr["kind"] != "brace" or fr["g_or"] or fr["negated"]:
            self._discard_branch_frame(fr)
        else:
            self._finish_brace_pop(fr)

    def _handle_group_sep(self, prev_sep: str, sep: str) -> bool:
        """Handle group boundary separators (, ), {, }; return True if handled."""
        if sep in ("(", "{"):
            self.last_brace_added.clear()
            self.last_brace_subpath.clear()
            self.last_brace_tmpdir = None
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

    def _record_added_var(self, prev_sep: str, sep: str, added_var: Optional[str]) -> None:
        """Record newly bound safe mktemp var unless disabled, piped, '&', or '||'."""
        if not self.allow_safe_vars or not added_var or prev_sep in _PIPE_OPS or sep in _BG_OR_PIPE_OPS or self.in_or_guard or sep == "||":
            return
        self.safe_vars.add(added_var)
        self.chain_added.add(added_var)
        if sep == "&&" and self._added_subpath_ok:
            self.subpath_vars.add(added_var)
        target_set = self.cond_added if self.in_and_guard else (self.frames[-1]["added"] if self.frames else None)
        if target_set is not None:
            target_set.add(added_var)

    def _merge_last_brace_and(self) -> None:
        """Merge preceding brace bindings, subpath vars, and TMPDIR into && chain."""
        if not self.last_brace_added and not self.last_brace_subpath and self.last_brace_tmpdir is None:
            return
        (self.cond_added if self.in_and_guard else self.chain_added).update(self.last_brace_added)
        if self.frames:
            self.frames[-1]["added"].update(self.last_brace_added)
        self.subpath_vars.update(self.last_brace_subpath & self.safe_vars)
        if self.last_brace_tmpdir is not None and not self.in_and_guard and not self.in_or_guard:
            self.chain_base_tmpdir = "" if self.chain_tmpdir == "" else self.last_brace_tmpdir[0]
            self.base_exported = self.last_brace_tmpdir[1]
            self.in_and_guard = True

    def _update_brace_exit_subpath(self, prev_sep: str, sep: str, added_var: Optional[str]) -> None:
        """Track variables eligible for subpath use if an enclosing brace group exits next."""
        if not self.frames or self.frames[-1]["kind"] != "brace":
            return
        fr = self.frames[-1]
        if added_var and self._added_subpath_ok and not self.in_or_guard and prev_sep not in _PIPE_OPS and sep not in _BG_OR_PIPE_OPS and sep != "||":
            fr["exit_subpath"] = set(self.subpath_vars) | {added_var}
        elif sep in (";", "\n") and not added_var:
            fr["exit_subpath"] = set(self.subpath_vars) | (set(self.last_brace_subpath) if prev_sep == "}" else set())
        else:
            fr["exit_subpath"].clear()

    def finish_statement(self, prev_sep: str, sep: str, added_var: Optional[str]) -> None:
        """Commit or roll back mktemp bindings across groups, branches, pipes, and '&'."""
        if self._handle_group_sep(prev_sep, sep):
            self._added_subpath_ok = False
            return
        self._update_brace_exit_subpath(prev_sep, sep, added_var)
        if sep in _BG_OR_PIPE_OPS or sep == "||":
            self.safe_vars -= self.last_brace_added
            self.subpath_vars -= self.last_brace_added
            if self.last_brace_tmpdir is not None:
                self._restore_tmpdir_if_not_tainted(*self.last_brace_tmpdir)
        elif sep == "&&":
            self._merge_last_brace_and()
        self.last_brace_added.clear()
        self.last_brace_subpath.clear()
        self.last_brace_tmpdir = None
        self._record_added_var(prev_sep, sep, added_var)
        self._added_subpath_ok = False
        if sep in _PIPE_OPS:
            self._restore_tmpdir_if_not_tainted(self.chain_base_tmpdir, self.base_exported)
        elif prev_sep in _PIPE_OPS and (self.chain_tmpdir != self.chain_base_tmpdir or self.tmpdir_exported != self.base_exported):
            self.chain_tmpdir = ""
        self._advance_operator_guards(sep)

    def _advance_operator_guards(self, sep: str) -> None:
        """Update &&/|| guard state and commit or roll back active chains."""
        if sep == "&&":
            if not self.in_and_guard and not self.in_or_guard:
                self.chain_base_tmpdir, self.base_exported = self.chain_tmpdir, self.tmpdir_exported
            self.in_and_guard, self.in_or_guard = True, False
            return
        if sep not in _PIPE_OPS:
            self.subpath_vars.clear()
        if sep == "||":
            self._clear_cond_guard()
            self.safe_vars -= self.chain_added
            self.chain_added.clear()
            self.chain_base_tmpdir, self.base_exported = self.chain_tmpdir, self.tmpdir_exported
            self.in_or_guard = True
            return
        if sep == "&":
            self.safe_vars -= self.chain_added
            self.chain_added.clear()
            self._clear_cond_guard()
            self._restore_tmpdir_if_not_tainted(self.chain_base_tmpdir, self.base_exported)
            return
        if sep in _SEQ_COMMIT_OPS:
            self._clear_cond_guard()
            if not self.frames:
                self.chain_added.clear()
            self.chain_base_tmpdir, self.base_exported = self.chain_tmpdir, self.tmpdir_exported


def _resolve_lex_ops(lex_ops: Any) -> Any:
    """Return injected shell lexing/redirection helpers or import shell_guard lazily."""
    if lex_ops is not None:
        return lex_ops
    import shell_guard
    return shell_guard


def _discard_var_name(raw_name: str, safe_vars: Set[str], chain_tmpdir: Optional[str], empty_tmpdir: bool = False) -> Optional[str]:
    """Discard variable name (stripping [idx]/=/redirections) or clear all on $/locale/IFS."""
    if "$" in raw_name or getattr(raw_name, "has_locale_quote", False):
        safe_vars.clear()
        return ""
    m = _DISCARD_VAR_RE.match(raw_name)
    vname = m.group(1) if m else ""
    if vname == "IFS":
        safe_vars.clear()
    elif vname:
        safe_vars.discard(vname)
    return ("" if empty_tmpdir else _UNSET_TMPDIR) if vname == "TMPDIR" else chain_tmpdir


def _is_tmpdir_paren_assign(tok: str, idx: int, scan: List[str], next_sep: str) -> bool:
    """Return True if tok is an unquoted TMPDIR= immediately preceding '(' array syntax."""
    return next_sep == "(" and idx == len(scan) - 1 and tok == "TMPDIR=" and not getattr(tok, "has_quotes", False)


def _apply_env_token(
    tok: str, persist: bool, is_export: bool, state: MktempState,
    inline_tmpdir: Optional[str], dir_ctx: DirCtx, is_paren_arr: bool = False,
) -> Optional[str]:
    """Discard assigned variable (clearing on IFS=) and eagerly evaluate inline/chain TMPDIR."""
    m_env = _ENV_ASSIGN_RE.match(tok)
    vname, arr_idx = m_env.group(1), m_env.group(2)  # type: ignore[union-attr]
    state.discard_safe_var(vname)
    if vname == "IFS":
        state.clear_safe_vars()
        return inline_tmpdir
    if vname != "TMPDIR":
        return inline_tmpdir
    taint = state.in_or_guard or bool(arr_idx) or is_paren_arr
    res = "" if taint else resolve_tmpdir_assign(tok, inline_tmpdir, dir_ctx)
    if persist or arr_idx or is_paren_arr:
        state.chain_tmpdir = res
        if is_export:
            state.tmpdir_exported = True
    return res


def _handle_wrapper_prefix(scan: List[str], idx: int, tok: str, state: MktempState, ops: Any) -> Tuple[List[str], int, bool]:
    """Unwrap one wrapper prefix token in mktemp state; return (scan, next_idx, done)."""
    w = os.path.basename(tok)
    on_env = (lambda v: state.clear_safe_vars() if v == "IFS" else state.discard_safe_var(v)) if w == "env" else None
    nxt, new_scan, bad = ops.skip_wrapper_flags(scan, idx + 1, w, env_re=_ENV_ASSIGN_RE, on_env=on_env)
    if bad is None:
        return new_scan, nxt, False
    state.clear_safe_vars()
    state.chain_tmpdir = ""
    return new_scan, len(new_scan), True


def _apply_decl_keyword(tok: str, scan: List[str], ctx: Dict[str, bool]) -> None:
    """Update declaration keyword flags for export/local/declare/typeset scanning."""
    ctx["decl"] = True
    ctx["bare"] = tok in ("local", "declare", "typeset") and "-p" not in scan and "-f" not in scan
    if tok == "export":
        ctx["exp"] = "-n" not in scan
        ctx["unexp"] = "-n" in scan
    elif tok in ("declare", "typeset"):
        ctx["exp"] = "-x" in scan


def _apply_decl_target(tok: str, ctx: Dict[str, bool], state: MktempState) -> None:
    """Update safe_vars/TMPDIR/export status for a bare declaration target token."""
    if ctx["bare"]:
        state.chain_tmpdir = _discard_var_name(tok, state.safe_vars, state.chain_tmpdir, empty_tmpdir=True)
    elif tok == "TMPDIR" and (ctx["exp"] or ctx["unexp"]):
        if state.in_or_guard:
            state.chain_tmpdir = ""
        else:
            state.tmpdir_exported = ctx["exp"]


def _step_prefix_token(scan: List[str], idx: int, ctx: Dict[str, bool], state: MktempState, inline_tmpdir: Optional[str], dir_ctx: DirCtx, ops: Any, next_sep: str = "") -> Tuple[List[str], int, Optional[str], bool]:
    """Process one stripped prefix token; return (scan, next_idx, inline_tmpdir, done)."""
    tok = scan[idx]
    if tok in _FLOW_KEYWORDS or (ctx["decl"] and tok.startswith("-")):
        return scan, idx + 1, inline_tmpdir, False
    base_tok = os.path.basename(tok)
    if base_tok in WRAPPERS or base_tok == "env":
        new_scan, nxt, stop = _handle_wrapper_prefix(scan, idx, base_tok, state, ops)
        return new_scan, nxt, inline_tmpdir, stop
    if tok in _DECL_KEYWORDS:
        _apply_decl_keyword(tok, scan, ctx)
        return scan, idx + 1, inline_tmpdir, False
    if _ENV_ASSIGN_RE.match(tok):
        persist = ctx["decl"] or all(_ENV_ASSIGN_RE.match(t) for t in scan[idx:])
        inline_tmpdir = _apply_env_token(tok, persist, ctx["exp"], state, inline_tmpdir, dir_ctx, _is_tmpdir_paren_assign(tok, idx, scan, next_sep))
        return scan, idx + 1, inline_tmpdir, False
    if tok.startswith("TMPDIR[") and "=" in tok:
        state.discard_safe_var("TMPDIR")
        state.chain_tmpdir = ""
        return scan, idx + 1, "", False
    if not ctx["decl"]:
        return scan, idx, inline_tmpdir, True
    _apply_decl_target(tok, ctx, state)
    return scan, idx + 1, inline_tmpdir, False


def _consume_prefix_tokens(scan: List[str], state: MktempState, dir_ctx: DirCtx, ops: Any, next_sep: str = "") -> Tuple[List[str], int, Optional[str], bool]:
    """Consume flow keywords, declarations, wrappers, and env assignments."""
    idx, inline_tmpdir, done = 0, state.chain_tmpdir, False
    ctx = {"decl": False, "bare": False, "exp": False, "unexp": False}
    while idx < len(scan) and not done:
        scan, idx, inline_tmpdir, done = _step_prefix_token(scan, idx, ctx, state, inline_tmpdir, dir_ctx, ops, next_sep)
    return scan, idx, inline_tmpdir, ctx["decl"]


def _apply_printf_v(rest: List[str], safe_vars: Set[str], chain_tmpdir: Optional[str]) -> Optional[str]:
    """Discard variable names targeted by printf -v."""
    for k, arg in enumerate(rest):
        if arg == "--":
            break
        tgt = rest[k + 1] if (arg == "-v" and k + 1 < len(rest)) else (arg[2:] if arg.startswith("-v") and len(arg) > 2 else None)
        if tgt is not None:
            chain_tmpdir = _discard_var_name(tgt, safe_vars, chain_tmpdir, empty_tmpdir=True)
    return chain_tmpdir


def _apply_list_builtin(cmd_word: str, rest: List[str], safe_vars: Set[str], chain_tmpdir: Optional[str]) -> Optional[str]:
    """Invalidate targets of unset/read/mapfile/readarray builtins."""
    is_fn_unset = cmd_word == "unset" and any(a == "-f" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:]) for a in rest)
    for arg in rest:
        if not arg.startswith("-"):
            chain_tmpdir = _discard_var_name(arg, safe_vars, chain_tmpdir, empty_tmpdir=(cmd_word != "unset" or is_fn_unset))
    return chain_tmpdir


def _apply_builtin_mutation(cmd_word: str, rest: List[str], stmt: str, safe_vars: Set[str], chain_tmpdir: Optional[str]) -> Optional[str]:
    """Invalidate safe_vars/chain_tmpdir for mutating shell builtins (eval, read, for, let...)."""
    if cmd_word in ("eval", "source", "."):
        safe_vars.clear()
        return ""
    if cmd_word in ("unset", "read", "mapfile", "readarray"):
        return _apply_list_builtin(cmd_word, rest, safe_vars, chain_tmpdir)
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
    for pat in (_HEAD_KW_RE, _TMPDIR_PREFIX_RE):
        while True:
            m_pre = pat.match(raw_head)
            if not m_pre:
                break
            raw_head = (m_pre.group(1) if pat is _TMPDIR_PREFIX_RE else raw_head[m_pre.end() :]).strip()
    m_assign = _ASSIGN_RE.match(raw_head)
    inner = _unwrap_cmd_sub(m_assign.group(2), lex_ops) if m_assign else None
    if inner and _check_mktemp_cmd_safe(inner, cwd, allowed_dirs, brain_root, chain_tmpdir=inline_tmpdir, lex_ops=lex_ops):
        return m_assign.group(1)  # type: ignore[union-attr]
    return None


def _apply_flow_blocks(scan: List[str], state: MktempState) -> None:
    """Open, rotate, or close conditional/loop frames based on leading statement keyword."""
    idx = next((i for i, t in enumerate(scan) if t != "!"), len(scan))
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
    ls = raw.lstrip("({")
    t = ls if any(op in ls for op in ("$(", "${", "<(", ">(")) else ls.rstrip(")}")
    if t == raw or not hasattr(raw, "is_redir"):
        return t
    delta = len(raw) - len(ls)
    return raw.__class__(
        t, False, False, tuple(p - delta for p in getattr(raw, "live_dollars", ()) if 0 <= p - delta < len(t)),
        getattr(raw, "has_locale_quote", False), getattr(raw, "has_backticks", False),
        tuple(p - delta for p in getattr(raw, "dq_dollars", ()) if 0 <= p - delta < len(t)),
    )


def _invalidate_param_and_arith(stmt: str, state: MktempState, ops: Any) -> None:
    """Invalidate safe_vars/subpath_vars/TMPDIR mutated via ${VAR:=...} or (( ... ))."""
    for m in _PARAM_ASSIGN_RE.finditer(stmt):
        if m.group(1) == "IFS":
            state.clear_safe_vars()
        else:
            state.discard_safe_var(m.group(1))
    if "TMPDIR" in find_top_level_param_assigns(stmt):
        state.chain_tmpdir = ""
    regions, state.arith_active = ops.extract_arith_regions(stmt, state.arith_active)
    for ident in (id_ for r in regions for id_ in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", r)):
        state.chain_tmpdir = _discard_var_name(ident, state.safe_vars, state.chain_tmpdir, empty_tmpdir=True)


def _step_mktemp_state(stmt: str, tokens: List[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str], state: MktempState, lex_ops: Any = None, next_sep: str = "") -> Optional[str]:
    """Update state for one statement and return any newly safe mktemp -d var name."""
    ops = _resolve_lex_ops(lex_ops)
    state._added_subpath_ok = False
    _invalidate_param_and_arith(stmt, state, ops)
    scan = ops.strip_redirection_tokens([t for raw in tokens for t in (_trim_group_token(raw),) if t or getattr(t, "has_quotes", False)])
    if not scan:
        state.subpath_vars &= state.safe_vars
        return None
    if scan == ["!"] and next_sep == "{":
        state.negated_next = True
    _apply_flow_blocks(scan, state)
    scan, idx, inline_tmpdir, is_decl = _consume_prefix_tokens(scan, state, (cwd, allowed_dirs, brain_root), ops, next_sep)
    if idx < len(scan):
        new_tmp = _apply_builtin_mutation(os.path.basename(scan[idx]), scan[idx + 1 :], stmt, state.safe_vars, state.chain_tmpdir)
        if state.in_or_guard and new_tmp != state.chain_tmpdir:
            new_tmp = ""
        state.chain_tmpdir = new_tmp
        if new_tmp == _UNSET_TMPDIR:
            state.tmpdir_exported = False
    state.subpath_vars &= state.safe_vars
    added_var = _extract_mktemp_assignment(stmt, cwd, allowed_dirs, brain_root, inline_tmpdir, ops)
    state._added_subpath_ok = bool(added_var and not is_decl)
    return added_var
