#!/usr/bin/env python3
"""mktemp -d validation, safe root checks, and intra-command variable tracking."""

import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from guard_common import _DECL_KEYWORDS, _apply_builtin_mutation, _apply_ro_and_nameref_flags, _discard_var_name, _is_ro_tmpdir_target, _taint_trap_watches
from tmpdir_guard import (  # noqa: F401
    DirCtx, ENV_ASSIGN_RE as _ENV_ASSIGN_RE, PARAM_ASSIGN_RE as _PARAM_ASSIGN_RE, _EMPTY_TMPDIR, _FORBIDDEN_MKTEMP_CHARS,
    _FORBIDDEN_MKTEMP_ROOT_CHARS, _MKTEMP_VAR_TARGET_RE, _MktempVarSet, _RAW_ASSIGN_LHS_RE, _TMPDIR_EXPR_RE, _UNSET_TMPDIR,
    _check_mktemp_cmd_safe, _consume_one_mktemp_flag, _extract_mktemp_args, _has_dq_dollar0, _has_forbidden_mktemp_chars,
    _has_forbidden_mktemp_root_chars, _has_nonlive_var_in_stmt, _has_root_split_or_glob_chars, _is_dir_inside_allowed,
    _is_preserved_self_env, _is_rel_inside, _is_safe_literal_temp_dir, _is_safe_mktemp_root, _is_safe_mktemp_var_target,
    _parse_mktemp_flags, _parse_mktemp_opt_dir, _parse_mktemp_opt_suffix, _resolve_mktemp_dir, _resolve_tmpdir_joined,
    _resolve_tmpdir_var, _slice_token, _unwrap_cmd_sub, _validate_mktemp_positional, apply_env_flag_to_tmpdir,
    extract_raw_words, find_top_level_param_assigns, has_live_tmpdir_ref, has_outer_expansion, is_concrete_safe_tmpdir,
    is_path_inside_allowed, is_raw_assign_word, maybe_update_tmpdir, resolve_sub_shell_tmpdir, resolve_tmpdir_assign,
)

WRAPPERS = {"sudo", "time", "nohup", "command", "builtin", "exec"}
_FLOW_KEYWORDS = {"if", "elif", "then", "else", "do", "while", "until", "!", "{", "}", "(", ")"}
_LITERAL_DECL_KWS = {"export", "declare", "typeset"}
_OPEN_KIND_MAP = {"if": "if", "case": "case", "while": "loop", "until": "loop", "for": "loop", "select": "loop"}
_BRANCH_RESET_KWS, _CLOSE_KIND_MAP = {"elif", "else"}, {"fi": ("if",), "done": ("loop",), "esac": ("case",)}
_PIPE_OPS, _BG_OR_PIPE_OPS, _SEQ_COMMIT_OPS = ("|", "|&"), ("|", "|&", "&"), (";", "\n", "")


class MktempState:
    """Mutable intra-command tracker for safe mktemp -d bindings and TMPDIR."""

    def __init__(self, initial_tmpdir: Optional[str] = None, tmpdir_exported: Optional[bool] = None, allow_safe_vars: bool = True) -> None:
        self.safe_vars: Set[str] = set()
        self.subpath_vars: Set[str] = set()
        self.allow_safe_vars: bool = allow_safe_vars
        self.chain_tmpdir = self.chain_base_tmpdir = initial_tmpdir
        self.tmpdir_exported = self.base_exported = ("TMPDIR" in os.environ) if tmpdir_exported is None else tmpdir_exported
        self.arith_active = self.in_and_guard = self.in_or_guard = self.negated_next = self._added_subpath_ok = self.tmpdir_readonly = False
        self.chain_added, self.cond_added = set(), set()
        self.last_brace_added, self.last_brace_subpath = set(), set()
        self.last_brace_tmpdir: Optional[Tuple[Optional[str], bool]] = None
        self.frames: List[Dict[str, Any]] = []
        self.trap_watches: List[Tuple[str, Set[str]]] = []
        self.tainted_trap_vars: Set[str] = set()

    def clear_safe_vars(self) -> None:
        """Clear safe_vars/subpath_vars atomically and taint watched trap deps."""
        self.safe_vars.clear()
        self.subpath_vars.clear()
        _taint_trap_watches(self.trap_watches, self.tainted_trap_vars)

    def discard_safe_var(self, name: str) -> None:
        """Discard name from safe_vars/subpath_vars and taint matching trap deps."""
        self.safe_vars.discard(name)
        self.subpath_vars.discard(name)
        _taint_trap_watches(self.trap_watches, self.tainted_trap_vars, name)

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
        _taint_trap_watches(self.trap_watches, self.tainted_trap_vars)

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
            "kind": kind, "added": set(), "negated": negated, "exit_subpath": set(), "g_and": (kind == "brace" and prev_sep == "&&"),
            "g_or": (kind == "brace" and prev_sep == "||"), "g_pipe": (kind == "brace" and prev_sep in _PIPE_OPS),
            "s_and": self.in_and_guard, "s_or": self.in_or_guard, "s_cond": set(self.cond_added), "s_chain": set(self.chain_added),
            "s_subpath": set(self.subpath_vars), "s_tmp": self.chain_tmpdir, "s_base": self.chain_base_tmpdir, "s_exp": self.tmpdir_exported, "s_bexp": self.base_exported,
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
        self.last_brace_added, self.last_brace_subpath, self.last_brace_tmpdir = set(fr["added"]), live_subpath, (fr["s_tmp"], fr["s_exp"])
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
            self.last_brace_added, self.last_brace_subpath, self.last_brace_tmpdir = set(), set(), None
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
        self.last_brace_added, self.last_brace_subpath, self.last_brace_tmpdir = set(), set(), None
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


def _is_tmpdir_paren_assign(tok: str, idx: int, scan: List[str], next_sep: str) -> bool:
    """Return True if tok is an unquoted TMPDIR= immediately preceding '(' array syntax."""
    return next_sep == "(" and idx == len(scan) - 1 and tok == "TMPDIR=" and not getattr(tok, "has_quotes", False)


def _apply_env_token(tok: str, persist: bool, is_export: bool, state: MktempState, inline_tmpdir: Optional[str], dir_ctx: DirCtx, is_paren_arr: bool = False, taint_tmpdir: bool = False, is_ro: bool = False) -> Optional[str]:
    """Discard assigned variable (unless non-persistent self-ref) and track TMPDIR."""
    m_env = _ENV_ASSIGN_RE.match(tok)
    vname, arr_idx, op = m_env.group(1), m_env.group(2), m_env.group(3)  # type: ignore[union-attr]
    if not taint_tmpdir and _is_preserved_self_env(vname, arr_idx, op, _slice_token(tok, m_env.start(4)), persist, is_export, is_paren_arr):
        return inline_tmpdir
    state.discard_safe_var(vname)
    if vname == "IFS":
        state.clear_safe_vars()
        return inline_tmpdir
    if vname != "TMPDIR":
        return inline_tmpdir
    if is_ro:
        state.tmpdir_readonly = True
    taint = any((state.in_or_guard, bool(arr_idx), is_paren_arr, taint_tmpdir, state.tmpdir_readonly))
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


def _apply_decl_keyword(tok: str, scan: List[str], ctx: Dict[str, Any], raw_w: Optional[str]) -> None:
    """Update declaration keyword flags for export/local/declare/typeset scanning."""
    ctx["decl"], ctx["decl_kw"], ctx["qdecl"], ctx["ro"], ctx["ro_bad"] = True, tok, (raw_w != tok), (tok == "readonly"), (raw_w != tok)
    ctx["bare"] = tok in ("local", "declare", "typeset") and "-p" not in scan and "-f" not in scan
    if raw_w != tok or tok not in _LITERAL_DECL_KWS:
        ctx["bad_lit"] = True
    if tok == "export":
        ctx["exp"], ctx["unexp"] = ("-n" not in scan), ("-n" in scan)


def _apply_decl_target(tok: str, ctx: Dict[str, Any], state: MktempState) -> None:
    """Update safe_vars/TMPDIR/export status for a bare declaration target token."""
    if ctx["ro"] and _is_ro_tmpdir_target(tok):
        state.tmpdir_readonly = True
    if ctx["decl_kw"] == "readonly" and tok == "TMPDIR" and not ctx["ro_bad"]:
        return
    if ctx["bare"] or (tok == "TMPDIR" and ctx["bad_lit"]):
        state.chain_tmpdir = _discard_var_name(tok, state.safe_vars, state.chain_tmpdir, True, state.clear_safe_vars, state.discard_safe_var)
    elif tok == "TMPDIR" and (ctx["exp"] or ctx["unexp"]):
        if state.in_or_guard:
            state.chain_tmpdir = ""
        else:
            state.tmpdir_exported = ctx["exp"]


def _is_persist_assign_tail(scan: List[str], idx: int, raw_words: Optional[List[str]], ctx: Dict[str, Any]) -> bool:
    """Return True if remaining prefix tokens are all valid unquoted-LHS assignments (or decl)."""
    if ctx["decl"]:
        return True
    if ctx["bad_lit"]:
        return False
    return bool(raw_words) and len(raw_words) == len(scan) and all(_ENV_ASSIGN_RE.match(scan[k]) and is_raw_assign_word(raw_words[k], allow_ext=True) for k in range(idx, len(scan)))


def _is_decl_tmpdir_tainted(ctx: Dict[str, Any], raw_w: Optional[str]) -> bool:
    """Return True if TMPDIR assignment cannot safely set exported scalar TMPDIR."""
    if not is_raw_assign_word(raw_w):
        return True
    return ctx["decl"] and (ctx["bad_lit"] or (ctx["decl_kw"] != "export" and not ctx["exp"]))


def _step_prefix_env(scan: List[str], idx: int, raw_w: Optional[str], raw_words: Optional[List[str]], ctx: Dict[str, Any], state: MktempState, inline_tmpdir: Optional[str], dir_ctx: DirCtx, next_sep: str) -> Tuple[List[str], int, Optional[str], bool]:
    """Handle assignment or declaration target token; return (scan, next_idx, inline_tmpdir, done)."""
    tok = scan[idx]
    if _ENV_ASSIGN_RE.match(tok):
        if not ctx["decl"] and not is_raw_assign_word(raw_w, allow_ext=True):
            return scan, idx, inline_tmpdir, True
        if ctx["assign_start"] < 0:
            ctx["assign_start"] = idx
        persist = _is_persist_assign_tail(scan, idx, raw_words, ctx)
        ctx["decl_tmp"] = ctx["decl_tmp"] or (ctx["decl"] and tok.startswith(("TMPDIR=", "TMPDIR+=", "TMPDIR[")))
        inline_tmpdir = _apply_env_token(tok, persist, ctx["exp"], state, inline_tmpdir, dir_ctx, _is_tmpdir_paren_assign(tok, idx, scan, next_sep), _is_decl_tmpdir_tainted(ctx, raw_w), ctx["ro"])
        return scan, idx + 1, inline_tmpdir, False
    if tok.startswith("TMPDIR[") and "=" in tok and (ctx["decl"] or is_raw_assign_word(raw_w, "TMPDIR", True)):
        ctx["bad_lit"] = True
        if ctx["ro"]:
            state.tmpdir_readonly = True
        state.discard_safe_var("TMPDIR")
        state.chain_tmpdir = ""
        return scan, idx + 1, "", False
    if not ctx["decl"]:
        return scan, idx, inline_tmpdir, True
    ctx["bad_lit"] = True
    _apply_decl_target(tok, ctx, state)
    return scan, idx + 1, inline_tmpdir, False


def _is_valid_lit_decl_flag(tok: str, raw_w: Optional[str], ctx: Dict[str, Any]) -> bool:
    """Return True if tok is an unquoted -x declaration flag before assignments."""
    return ctx["assign_start"] < 0 and raw_w == tok and ctx["decl_kw"] in ("declare", "typeset") and tok.startswith("-") and len(tok) > 1 and set(tok[1:]) <= {"x"}


def _step_decl_flag(tok: str, raw_w: Optional[str], ctx: Dict[str, Any], state: MktempState) -> None:
    """Update ctx and taint TMPDIR on non-scalar, nameref, or invalid declaration flags."""
    _apply_ro_and_nameref_flags(ctx, tok, raw_w, state)
    if _is_valid_lit_decl_flag(tok, raw_w, ctx):
        ctx["exp"] = True
        return
    ctx["bad_lit"] = True
    if ctx["decl_tmp"]:
        state.chain_tmpdir = ""


def _step_prefix_token(scan: List[str], idx: int, ctx: Dict[str, Any], state: MktempState, inline_tmpdir: Optional[str], dir_ctx: DirCtx, ops: Any, next_sep: str, raw_w: Optional[str], raw_words: Optional[List[str]]) -> Tuple[List[str], int, Optional[str], bool]:
    """Process one stripped prefix token; return (scan, next_idx, inline_tmpdir, done)."""
    tok = scan[idx]
    if not ctx["decl"] and ctx["assign_start"] < 0 and tok in _FLOW_KEYWORDS and raw_w == tok:
        ctx["bad_lit"] = ctx["bad_lit"] or (tok == "!")
        return scan, idx + 1, inline_tmpdir, False
    if ctx["decl"] and tok.startswith(("-", "+")):
        _step_decl_flag(tok, raw_w, ctx, state)
        return scan, idx + 1, inline_tmpdir, False
    base_tok = os.path.basename(tok)
    if base_tok in WRAPPERS or base_tok == "env":
        ctx["bad_lit"] = True
        new_scan, nxt, stop = _handle_wrapper_prefix(scan, idx, base_tok, state, ops)
        return new_scan, nxt, inline_tmpdir, stop
    if not ctx["decl"] and ctx["assign_start"] < 0 and tok in _DECL_KEYWORDS:
        _apply_decl_keyword(tok, scan, ctx, raw_w)
        return scan, idx + 1, inline_tmpdir, False
    return _step_prefix_env(scan, idx, raw_w, raw_words, ctx, state, inline_tmpdir, dir_ctx, next_sep)


def _consume_prefix_tokens(scan: List[str], state: MktempState, dir_ctx: DirCtx, ops: Any, next_sep: str, raw_words: Optional[List[str]]) -> Tuple[List[str], int, Optional[str], Dict[str, Any]]:
    """Consume flow keywords, declarations, wrappers, and env assignments."""
    idx, inline_tmpdir, done = 0, state.chain_tmpdir, False
    ctx: Dict[str, Any] = {"decl": False, "bare": False, "exp": False, "unexp": False, "qdecl": False, "bad_lit": False, "decl_tmp": False, "ro": False, "ro_bad": False, "assign_start": -1, "decl_kw": ""}
    while idx < len(scan) and not done:
        raw_w = raw_words[idx] if (raw_words is not None and len(raw_words) == len(scan)) else None
        scan, idx, inline_tmpdir, done = _step_prefix_token(scan, idx, ctx, state, inline_tmpdir, dir_ctx, ops, next_sep, raw_w, raw_words)
    return scan, idx, inline_tmpdir, ctx


def _eval_safe_temp_tok(tok: str, raw_w: str, candidate: Optional[str], dir_ctx: DirCtx, inline_tmpdir: Optional[str], ops: Any, no_literal: bool, tmpdir_readonly: bool = False) -> Tuple[bool, Optional[str]]:
    """Evaluate one (tok, raw_w) assignment pair for mktemp -d or literal temp binding."""
    m_env, m_raw = _ENV_ASSIGN_RE.match(tok), _RAW_ASSIGN_LHS_RE.match(raw_w)
    if not m_env or not m_raw or m_env.group(1) != m_raw.group(1) or m_env.group(1) == "IFS":
        return False, None
    vname, inner = m_env.group(1), _unwrap_cmd_sub(m_raw.group(2), ops)
    if inner and _check_mktemp_cmd_safe(inner, *dir_ctx, chain_tmpdir=inline_tmpdir, lex_ops=ops, tmpdir_readonly=tmpdir_readonly):
        return True, vname
    if not no_literal and not m_env.group(2) and m_env.group(3) == "=" and vname != "TMPDIR" and _is_safe_literal_temp_dir(_slice_token(tok, m_env.start(4)), *dir_ctx):
        return True, vname
    return True, (None if vname == candidate else candidate)


def _extract_safe_temp_var(orig_scan: List[str], scan: List[str], idx: int, raw_words: Optional[List[str]], ctx: Dict[str, Any], stmt: str, dir_ctx: DirCtx, inline_tmpdir: Optional[str], ops: Any, negated_next: bool, tmpdir_readonly: bool = False) -> Optional[str]:
    """Return var name if standalone assignment binds a safe mktemp -d or literal temp subdir."""
    if idx != len(scan) or negated_next or scan is not orig_scan or ctx["bad_lit"] or ctx["assign_start"] < 0 or raw_words is None or len(raw_words) != len(orig_scan):
        return None
    no_literal, candidate = ("$'" in stmt or bool(find_top_level_param_assigns(stmt))), None
    for tok, raw_w in zip(orig_scan[ctx["assign_start"] :], raw_words[ctx["assign_start"] :]):
        ok, candidate = _eval_safe_temp_tok(tok, raw_w, candidate, dir_ctx, inline_tmpdir, ops, no_literal, tmpdir_readonly)
        if not ok:
            return None
    return candidate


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
    return raw.__class__(t, False, False, tuple(p - delta for p in getattr(raw, "live_dollars", ()) if 0 <= p - delta < len(t)), getattr(raw, "has_locale_quote", False), getattr(raw, "has_backticks", False), tuple(p - delta for p in getattr(raw, "dq_dollars", ()) if 0 <= p - delta < len(t)))


def _invalidate_param_and_arith(stmt: str, state: MktempState, ops: Any) -> None:
    """Invalidate safe_vars/subpath_vars/TMPDIR mutated via ${VAR:=...} or (( ... ))."""
    for m in _PARAM_ASSIGN_RE.finditer(stmt):
        state.clear_safe_vars() if m.group(1) == "IFS" else state.discard_safe_var(m.group(1))
    if "TMPDIR" in find_top_level_param_assigns(stmt):
        state.chain_tmpdir = ""
    regions, state.arith_active = ops.extract_arith_regions(stmt, state.arith_active)
    for ident in (id_ for r in regions for id_ in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", r)):
        state.chain_tmpdir = _discard_var_name(ident, state.safe_vars, state.chain_tmpdir, True, state.clear_safe_vars, state.discard_safe_var)


def _step_mktemp_state(stmt: str, tokens: List[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str], state: MktempState, lex_ops: Any = None, next_sep: str = "") -> Optional[str]:
    """Update state for one statement and return any newly safe mktemp -d var name."""
    ops, dir_ctx = _resolve_lex_ops(lex_ops), (cwd, allowed_dirs, brain_root)
    state._added_subpath_ok = False
    _invalidate_param_and_arith(stmt, state, ops)
    orig_scan = ops.strip_redirection_tokens([t for raw in tokens for t in (_trim_group_token(raw),) if t or getattr(t, "has_quotes", False)])
    if not orig_scan:
        state.subpath_vars &= state.safe_vars
        return None
    if orig_scan == ["!"] and next_sep == "{":
        state.negated_next = True
    _apply_flow_blocks(orig_scan, state)
    raw_words = extract_raw_words(stmt)
    scan, idx, inline_tmpdir, ctx = _consume_prefix_tokens(orig_scan, state, dir_ctx, ops, next_sep, raw_words)
    if idx < len(scan):
        can_unset = not ctx["bad_lit"] and ctx["assign_start"] < 0 and scan[idx] == "unset" and not state.tmpdir_readonly
        new_tmp, ro_hit = _apply_builtin_mutation(os.path.basename(scan[idx]), scan[idx + 1 :], stmt, state.safe_vars, state.chain_tmpdir, can_unset, state.clear_safe_vars, state.discard_safe_var)
        if ro_hit:
            state.tmpdir_readonly = True
        state.chain_tmpdir = "" if (state.in_or_guard and new_tmp != state.chain_tmpdir) else new_tmp
        state.tmpdir_exported = state.tmpdir_exported and state.chain_tmpdir != _UNSET_TMPDIR
    state.subpath_vars &= state.safe_vars
    added_var = _extract_safe_temp_var(orig_scan, scan, idx, raw_words, ctx, stmt, dir_ctx, inline_tmpdir, ops, state.negated_next, state.tmpdir_readonly)
    state._added_subpath_ok = bool(added_var and not ctx["decl"])
    return added_var


def _parse_trap_action(args: List[str]) -> Tuple[Optional[str], bool]:
    """Parse trap CLI args; return (action_to_eval_or_None, bad_flag)."""
    idx = 0
    while idx < len(args):
        arg = args[idx]
        if arg == "--":
            idx += 1
            break
        if arg.startswith("-") and not arg.startswith("--") and len(arg) >= 2 and set(arg[1:]) <= {"p", "l"}:
            return None, False
        if arg == "-" or not arg.startswith("-"):
            break
        return None, True
    action = args[idx] if idx < len(args) else ""
    if not action or action == "-" or (action.isascii() and action.isdigit()):
        return None, False
    return action, False
