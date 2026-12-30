#!/usr/bin/env python3
"""mktemp -d validation, safe root checks, and intra-command variable tracking."""

import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from guard_common import _DECL_KEYWORDS, _LIT_ENV_HIJACK_EXACT, _LIT_ENV_HIJACK_PREFIXES, _SCALAR_VAR_RE, _apply_builtin_mutation, _apply_ro_and_nameref_flags, _discard_var_name, _is_ro_tmpdir_target, _taint_trap_watches
from tmpdir_guard import (  # noqa: F401
    DirCtx, ENV_ASSIGN_RE as _ENV_ASSIGN_RE, PARAM_ASSIGN_RE as _PARAM_ASSIGN_RE, _EMPTY_TMPDIR, _FORBIDDEN_MKTEMP_CHARS, _FORBIDDEN_MKTEMP_ROOT_CHARS, _MKTEMP_VAR_TARGET_RE, _MktempVarSet, _RAW_ASSIGN_LHS_RE, _TMPDIR_EXPR_RE, _UNSET_TMPDIR,
    _check_mktemp_cmd_safe, _classify_mktemp_cmd, _consume_one_mktemp_flag, _extract_mktemp_args, _has_dq_dollar0, _has_forbidden_mktemp_chars, _has_forbidden_mktemp_root_chars, _has_nonlive_var_in_stmt, _has_root_split_or_glob_chars, _is_dir_inside_allowed,
    _is_preserved_self_env, _is_rel_inside, _classify_literal_temp_dir, _is_safe_literal_temp_dir, _is_safe_mktemp_root, _is_safe_mktemp_var_target, _parse_mktemp_flags, _parse_mktemp_opt_dir, _parse_mktemp_opt_suffix, _resolve_mktemp_dir, _resolve_tmpdir_joined, _resolve_tmpdir_var, _slice_token,
    _unwrap_cmd_sub, _validate_mktemp_positional, apply_env_flag_to_tmpdir, extract_raw_words, find_top_level_param_assigns, has_live_tmpdir_ref, has_outer_expansion, is_concrete_safe_tmpdir, is_path_inside_allowed, is_raw_assign_word, maybe_update_tmpdir, resolve_sub_shell_tmpdir, resolve_tmpdir_assign,
)

WRAPPERS = {"sudo", "time", "nohup", "command", "builtin", "exec"}
_FLOW_KEYWORDS = {"if", "elif", "then", "else", "do", "while", "until", "!", "{", "}", "(", ")"}
_LITERAL_DECL_KWS = {"export", "declare", "typeset"}
_OPEN_KIND_MAP = {"if": "if", "case": "case", "while": "loop", "until": "loop", "for": "loop", "select": "loop"}
_BRANCH_RESET_KWS, _CLOSE_KIND_MAP = {"elif", "else"}, {"fi": ("if",), "done": ("loop",), "esac": ("case",)}
_PIPE_OPS, _BG_OR_PIPE_OPS, _SEQ_COMMIT_OPS = ("|", "|&"), ("|", "|&", "&"), (";", "\n", "")
_SAFE_LOOP_LITERAL_RE, _FORBIDDEN_LOOP_RAW_CHARS = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$"), set("$`\\*?[]{}~")
_FUNC_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.:-]*$")

class MktempState:
    """Mutable intra-command tracker for safe mktemp/scratch bindings, loop vars, funcs, and TMPDIR."""
    def __init__(self, initial_tmpdir: Optional[str] = None, tmpdir_exported: Optional[bool] = None, allow_safe_vars: bool = True) -> None:
        self.safe_vars, self.subpath_vars, self.file_only_vars, self.lit_subpath_vars, self.lit_persist_vars, self.lit_leaf_only_vars = set(), set(), set(), set(), set(), set()
        self.allow_safe_vars, self.defined_funcs, self._pending_func = allow_safe_vars, set(), ""
        self.chain_tmpdir = self.chain_base_tmpdir = initial_tmpdir
        self.tmpdir_exported = self.base_exported = ("TMPDIR" in os.environ) if tmpdir_exported is None else tmpdir_exported
        self.arith_active = self.in_and_guard = self.in_or_guard = self.negated_next = self.tmpdir_readonly = self.ifs_tainted = self.lit_fs_tainted = self.alias_tainted = False
        self._added_kind, self.last_brace_tmpdir = "", None
        self.chain_added, self.cond_added, self.last_brace_added, self.last_brace_subpath, self.frames, self.trap_watches, self.tainted_trap_vars = set(), set(), set(), set(), [], [], set()
    def _sync_subsets(self) -> None:
        """Intersect subpath, file-only, literal-subpath, and leaf-only sets with current safe_vars."""
        self.file_only_vars &= self.safe_vars
        self.lit_subpath_vars &= self.safe_vars
        self.lit_persist_vars &= self.lit_subpath_vars
        self.lit_leaf_only_vars &= self.safe_vars
        self.subpath_vars &= self.safe_vars
    def loop_vars(self) -> Set[str]:
        """Return active literal-only for-loop variables unless IFS/eval tainted."""
        return set() if self.ifs_tainted else {fr["for_var"] for fr in self.frames if fr.get("for_var")}
    def clear_safe_vars(self) -> None:
        """Clear all tracked safe/loop vars atomically and taint watched trap deps."""
        for s in (self.safe_vars, self.subpath_vars, self.file_only_vars, self.lit_subpath_vars, self.lit_persist_vars, self.lit_leaf_only_vars):
            s.clear()
        self.ifs_tainted = self.lit_fs_tainted = self.alias_tainted = True
        for fr in self.frames:
            fr["for_var"] = None
        _taint_trap_watches(self.trap_watches, self.tainted_trap_vars)
    def clear_lit_subpath_vars(self, keep_leaf: Optional[str] = None) -> None:
        """Invalidate literal scratch subpath vars (or downgrade keep_leaf to non-recursive leaf-only)."""
        self.lit_fs_tainted = True
        for v in list(self.lit_subpath_vars):
            if v == keep_leaf:
                self.lit_leaf_only_vars.add(v)
                _taint_trap_watches(self.trap_watches, self.tainted_trap_vars, v)
            else:
                self.discard_safe_var(v, _clear_lit=False)
    def discard_safe_var(self, name: str, _clear_lit: bool = True) -> None:
        """Discard name from tracked safe/loop vars and taint matching trap deps."""
        for s in (self.safe_vars, self.subpath_vars, self.file_only_vars, self.lit_subpath_vars, self.lit_persist_vars, self.lit_leaf_only_vars):
            s.discard(name)
        for fr in self.frames:
            if fr.get("for_var") == name:
                fr["for_var"] = None
        _taint_trap_watches(self.trap_watches, self.tainted_trap_vars, name)
        if _clear_lit and (name in _LIT_ENV_HIJACK_EXACT or name.startswith(_LIT_ENV_HIJACK_PREFIXES)):
            self.clear_safe_vars()
    def effective_child_tmpdir(self) -> Optional[str]:
        """Return TMPDIR visible to child commands spawned from the current shell."""
        if self.chain_tmpdir == "" or self.chain_tmpdir in (None, _UNSET_TMPDIR, _EMPTY_TMPDIR):
            return self.chain_tmpdir
        return self.chain_tmpdir if self.tmpdir_exported else _UNSET_TMPDIR
    def _restore_tmpdir_if_not_tainted(self, tmp: Optional[str], exp: bool) -> None:
        """Restore TMPDIR and export flag unless current state is tainted ('')."""
        if self.chain_tmpdir != "":
            self.chain_tmpdir, self.tmpdir_exported = tmp, exp
    def reset_on_parse_error(self) -> None:
        """Fail closed when tokenizer cannot parse a statement safely."""
        for s in (self.safe_vars, self.subpath_vars, self.file_only_vars, self.lit_subpath_vars, self.lit_persist_vars, self.lit_leaf_only_vars, self.defined_funcs, self.chain_added, self.cond_added, self.last_brace_added, self.last_brace_subpath, self.frames):
            s.clear()
        self.arith_active = self.in_and_guard = self.in_or_guard = self.negated_next = False
        self._added_kind, self._pending_func, self.ifs_tainted, self.lit_fs_tainted, self.alias_tainted, self.chain_tmpdir, self.chain_base_tmpdir, self.last_brace_tmpdir = "", "", True, True, True, "", "", None
        _taint_trap_watches(self.trap_watches, self.tainted_trap_vars)
    def _clear_cond_guard(self) -> None:
        """Roll back &&/|| conditional vars and reset active branch guard flags."""
        self.safe_vars -= self.cond_added
        self._sync_subsets()
        self.cond_added.clear()
        if self.in_and_guard or self.in_or_guard:
            self._restore_tmpdir_if_not_tainted(self.chain_base_tmpdir, self.base_exported)
        self.in_and_guard = self.in_or_guard = False
    def push_frame(self, kind: str, prev_sep: str = "") -> None:
        """Enter a subshell, brace group, or conditional/loop compound block."""
        negated, self.negated_next = self.negated_next, False
        self.frames.append({"kind": kind, "added": set(), "negated": negated, "exit_subpath": set(), "g_and": (kind == "brace" and prev_sep == "&&"), "g_or": (kind == "brace" and prev_sep == "||"), "g_pipe": (kind == "brace" and prev_sep in _PIPE_OPS), "s_and": self.in_and_guard, "s_or": self.in_or_guard, "s_cond": set(self.cond_added), "s_chain": set(self.chain_added), "s_subpath": set(self.subpath_vars), "s_tmp": self.chain_tmpdir, "s_base": self.chain_base_tmpdir, "s_exp": self.tmpdir_exported, "s_bexp": self.base_exported})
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
                self._sync_subsets()
                self._restore_tmpdir_if_not_tainted(fr["s_tmp"], fr["s_exp"])
                self.chain_base_tmpdir, self.base_exported = ("" if self.chain_tmpdir == "" else fr["s_tmp"]), fr["s_exp"]
                return
    def _restore_pipe_brace(self, fr: Dict[str, Any]) -> None:
        """Isolate piped brace group from leaking vars or permissive TMPDIR outward."""
        self.safe_vars -= fr["added"]
        self.subpath_vars = set(fr["s_subpath"]) & self.safe_vars
        self._sync_subsets()
        if self.chain_tmpdir != fr["s_tmp"] or self.tmpdir_exported != fr["s_exp"]:
            self.chain_tmpdir = ""
        self.chain_base_tmpdir, self.base_exported = ("" if self.chain_tmpdir == "" else fr["s_base"]), fr["s_bexp"]
    def _discard_branch_frame(self, fr: Dict[str, Any]) -> None:
        """Roll back subshell/non-taken/conditional branch vars and permissive TMPDIR changes."""
        self.safe_vars -= fr["added"]
        self.subpath_vars = set(fr["s_subpath"]) & self.safe_vars
        self._sync_subsets()
        self._restore_tmpdir_if_not_tainted(fr["s_tmp"], fr["s_exp"])
        self.chain_base_tmpdir, self.base_exported = ("" if self.chain_tmpdir == "" else fr["s_base"]), fr["s_bexp"]
    def _finish_brace_pop(self, fr: Dict[str, Any]) -> None:
        """Propagate non-piped, non-or brace bindings, subpath eligibility, and TMPDIR."""
        live_subpath = (set(self.subpath_vars) | fr["exit_subpath"]) & self.safe_vars
        if fr["g_and"]:
            self.cond_added.update(fr["added"])
            self.subpath_vars, self.last_brace_subpath, self.last_brace_tmpdir = (set(fr["s_subpath"]) & self.safe_vars) | live_subpath, live_subpath, None
            self.last_brace_added.clear()
            self.chain_base_tmpdir, self.base_exported = ("" if self.chain_tmpdir == "" else fr["s_base"]), fr["s_bexp"]
            return
        if self.frames:
            self.frames[-1]["added"].update(fr["added"])
            if self.frames[-1]["kind"] == "brace":
                self.frames[-1]["exit_subpath"] = set(live_subpath)
        self.last_brace_added, self.last_brace_subpath, self.last_brace_tmpdir = set(fr["added"]), live_subpath, (fr["s_tmp"], fr["s_exp"])
        self.subpath_vars = set(fr["s_subpath"]) & self.safe_vars
        self.chain_base_tmpdir, self.base_exported = ("" if self.chain_tmpdir == "" else fr["s_tmp"]), fr["s_exp"]
    def pop_frame(self, expected_kinds: Tuple[str, ...]) -> None:
        """Exit top matching compound/group frame and enforce binding scope."""
        if not self.frames or self.frames[-1]["kind"] not in expected_kinds:
            return
        fr = self.frames.pop()
        self.safe_vars -= self.cond_added
        self._sync_subsets()
        self.cond_added, self.in_and_guard, self.in_or_guard, self.chain_added = fr["s_cond"], fr["s_and"], fr["s_or"], set(fr["s_chain"])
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
            if sep != "(":
                self._pending_func = ""
            return True
        if sep == "}":
            self._pending_func = ""
            self.pop_frame(("brace",))
            return True
        if sep != ")":
            if sep != "":
                self._pending_func = ""
            return False
        if prev_sep == "(" and self._pending_func:
            self.defined_funcs.add(self._pending_func)
        self._pending_func = ""
        top = self.frames[-1]["kind"] if self.frames else None
        if top in ("subshell", "case"):
            self.pop_frame(("subshell",)) if top == "subshell" else self.reset_top_branch("case")
        return True
    def _apply_added_kind(self, sep: str, added_var: str) -> None:
        """Classify newly bound var into file-only, &&-subpath, or literal-scratch subpath sets."""
        if self._added_kind == "file":
            self.file_only_vars.add(added_var)
            return
        if self.alias_tainted or (self._added_kind != "dir" and self.lit_fs_tainted):
            return
        if self._added_kind in ("lit", "scratch", "lit_decl"):
            self.lit_subpath_vars.add(added_var)
        if sep == "&&" and self._added_kind in ("dir", "lit", "scratch"):
            self.subpath_vars.add(added_var)
        elif sep == "\n" and self._added_kind == "scratch" and not (self.in_and_guard or self.frames):
            self.lit_persist_vars.add(added_var)
            self.subpath_vars.add(added_var)
    def _record_added_var(self, prev_sep: str, sep: str, added_var: Optional[str]) -> None:
        """Record newly bound safe mktemp/scratch var unless disabled, piped, '&', or '||'."""
        if not self.allow_safe_vars or not added_var or prev_sep in _PIPE_OPS or sep in _BG_OR_PIPE_OPS or self.in_or_guard or sep == "||":
            return
        if self.alias_tainted or (self._added_kind not in ("dir", "file") and self.lit_fs_tainted):
            return
        self.safe_vars.add(added_var)
        self.chain_added.add(added_var)
        self._apply_added_kind(sep, added_var)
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
            self.chain_base_tmpdir, self.base_exported, self.in_and_guard = ("" if self.chain_tmpdir == "" else self.last_brace_tmpdir[0]), self.last_brace_tmpdir[1], True
    def _update_brace_exit_subpath(self, prev_sep: str, sep: str, added_var: Optional[str]) -> None:
        """Track variables eligible for subpath use if an enclosing brace group exits next."""
        if not self.frames or self.frames[-1]["kind"] != "brace":
            return
        fr = self.frames[-1]
        if added_var and self._added_kind in ("dir", "lit", "scratch") and not self.in_or_guard and prev_sep not in _PIPE_OPS and sep not in _BG_OR_PIPE_OPS and sep != "||":
            fr["exit_subpath"] = set(self.subpath_vars) | {added_var}
        elif sep in (";", "\n") and not added_var:
            fr["exit_subpath"] = set(self.subpath_vars) | (set(self.last_brace_subpath) if prev_sep == "}" else set())
        else:
            fr["exit_subpath"].clear()
    def finish_statement(self, prev_sep: str, sep: str, added_var: Optional[str]) -> None:
        """Commit or roll back mktemp bindings across groups, branches, pipes, and '&'."""
        if self._handle_group_sep(prev_sep, sep):
            self._added_kind = ""
            return
        self._update_brace_exit_subpath(prev_sep, sep, added_var)
        if sep in _BG_OR_PIPE_OPS or sep == "||":
            self.safe_vars -= self.last_brace_added
            self._sync_subsets()
            if self.last_brace_tmpdir is not None:
                self._restore_tmpdir_if_not_tainted(*self.last_brace_tmpdir)
        elif sep == "&&":
            self._merge_last_brace_and()
        self.last_brace_added, self.last_brace_subpath, self.last_brace_tmpdir = set(), set(), None
        self._record_added_var(prev_sep, sep, added_var)
        self._added_kind = ""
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
            self.subpath_vars = set(self.lit_persist_vars) & self.safe_vars
        if sep in ("||", "&"):
            self._clear_cond_guard()
            self.safe_vars -= self.chain_added
            self._sync_subsets()
            self.chain_added.clear()
            if sep == "||":
                self.chain_base_tmpdir, self.base_exported, self.in_or_guard = self.chain_tmpdir, self.tmpdir_exported, True
            else:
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
    res = "" if any((state.in_or_guard, bool(arr_idx), is_paren_arr, taint_tmpdir, state.tmpdir_readonly)) else resolve_tmpdir_assign(tok, inline_tmpdir, dir_ctx)
    if persist or arr_idx or is_paren_arr:
        state.chain_tmpdir, state.tmpdir_exported = res, (state.tmpdir_exported or is_export)
    return res
def _handle_wrapper_prefix(scan: List[str], idx: int, tok: str, state: MktempState, ops: Any) -> Tuple[List[str], int, bool]:
    """Unwrap one wrapper prefix token in mktemp state; return (scan, next_idx, done)."""
    w = os.path.basename(tok)
    nxt, new_scan, bad = ops.skip_wrapper_flags(scan, idx + 1, w, env_re=_ENV_ASSIGN_RE, on_env=(lambda v: state.clear_safe_vars() if v == "IFS" else state.discard_safe_var(v)) if w == "env" else None)
    if bad is None:
        return new_scan, nxt, False
    state.clear_safe_vars()
    state.chain_tmpdir = ""
    return new_scan, len(new_scan), True

def _apply_decl_keyword(tok: str, scan: List[str], ctx: Dict[str, Any], raw_w: Optional[str]) -> None:
    """Update declaration keyword flags for export/local/declare/typeset scanning."""
    ctx["decl"], ctx["decl_kw"], ctx["qdecl"], ctx["ro"], ctx["ro_bad"] = True, tok, (raw_w != tok), (tok == "readonly"), (raw_w != tok)
    ctx["bare"] = tok in ("local", "declare", "typeset") and "-p" not in scan and "-f" not in scan
    ctx["bad_lit"] = ctx["bad_lit"] or raw_w != tok or tok not in _LITERAL_DECL_KWS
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
        state.chain_tmpdir, state.tmpdir_exported = ("", state.tmpdir_exported) if state.in_or_guard else (state.chain_tmpdir, ctx["exp"])

def _is_persist_assign_tail(scan: List[str], idx: int, raw_words: Optional[List[str]], ctx: Dict[str, Any]) -> bool:
    """Return True if remaining prefix tokens are all valid unquoted-LHS assignments (or decl)."""
    return True if ctx["decl"] else (False if ctx["bad_lit"] else bool(raw_words) and len(raw_words) == len(scan) and all(_ENV_ASSIGN_RE.match(scan[k]) and is_raw_assign_word(raw_words[k], allow_ext=True) for k in range(idx, len(scan))))

def _is_decl_tmpdir_tainted(ctx: Dict[str, Any], raw_w: Optional[str]) -> bool:
    """Return True if TMPDIR assignment cannot safely set exported scalar TMPDIR."""
    return (not is_raw_assign_word(raw_w)) or (ctx["decl"] and (ctx["bad_lit"] or (ctx["decl_kw"] != "export" and not ctx["exp"])))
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
    if ctx["assign_start"] < 0 and not ctx["decl"] and tok in _FLOW_KEYWORDS and raw_w == tok:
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
def _eval_safe_temp_tok(tok: str, raw_w: str, candidate: Optional[str], cand_kind: str, dir_ctx: DirCtx, inline_tmpdir: Optional[str], ops: Any, no_literal: bool, tmpdir_readonly: bool = False) -> Tuple[bool, Optional[str], str]:
    """Evaluate one (tok, raw_w) assignment pair returning (ok, var_name, 'dir'|'file'|'lit'|'')."""
    m_env, m_raw = _ENV_ASSIGN_RE.match(tok), _RAW_ASSIGN_LHS_RE.match(raw_w)
    if not m_env or not m_raw or m_env.group(1) != m_raw.group(1) or m_env.group(1) == "IFS":
        return False, None, ""
    vname, inner = m_env.group(1), _unwrap_cmd_sub(m_raw.group(2), ops)
    kind = _classify_mktemp_cmd(inner, *dir_ctx, chain_tmpdir=inline_tmpdir, lex_ops=ops, tmpdir_readonly=tmpdir_readonly) if inner else None
    if kind:
        return True, vname, kind
    if not no_literal and not m_env.group(2) and m_env.group(3) == "=" and vname != "TMPDIR" and (lit_kind := _classify_literal_temp_dir(_slice_token(tok, m_env.start(4)), *dir_ctx)):
        return True, vname, lit_kind
    return (True, None, "") if vname == candidate else (True, candidate, cand_kind)

def _extract_safe_temp_var(orig_scan: List[str], scan: List[str], idx: int, raw_words: Optional[List[str]], ctx: Dict[str, Any], stmt: str, dir_ctx: DirCtx, inline_tmpdir: Optional[str], ops: Any, negated_next: bool, tmpdir_readonly: bool = False) -> Tuple[Optional[str], str]:
    """Return (var_name, kind) if standalone assignment binds safe mktemp or literal temp subdir."""
    if idx != len(scan) or negated_next or scan is not orig_scan or ctx["bad_lit"] or ctx["assign_start"] < 0 or raw_words is None or len(raw_words) != len(orig_scan):
        return None, ""
    no_literal, candidate, cand_kind = ("$'" in stmt or bool(find_top_level_param_assigns(stmt))), None, ""
    for tok, raw_w in zip(orig_scan[ctx["assign_start"] :], raw_words[ctx["assign_start"] :]):
        ok, candidate, cand_kind = _eval_safe_temp_tok(tok, raw_w, candidate, cand_kind, dir_ctx, inline_tmpdir, ops, no_literal, tmpdir_readonly)
        if not ok:
            return None, ""
    return candidate, cand_kind

def _extract_safe_for_var(orig_scan: List[str], raw_words: Optional[List[str]]) -> Optional[str]:
    """Return loop var name if stmt is a literal-only `for v in tok...` header."""
    if len(orig_scan) < 4 or not raw_words or len(raw_words) != len(orig_scan) or orig_scan[0] != "for" or raw_words[0] != "for" or orig_scan[2] != "in" or raw_words[2] != "in":
        return None
    vname = orig_scan[1]
    if raw_words[1] != vname or vname in ("TMPDIR", "IFS") or not _SCALAR_VAR_RE.fullmatch(vname):
        return None
    ok = all(not has_outer_expansion(t) and not any(c in _FORBIDDEN_LOOP_RAW_CHARS for c in rw) and ".." not in t and bool(_SAFE_LOOP_LITERAL_RE.fullmatch(t)) for t, rw in zip(orig_scan[3:], raw_words[3:]))
    return vname if ok else None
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


def _maybe_bind_for_frame(orig_scan: List[str], raw_words: Optional[List[str]], state: MktempState) -> None:
    """Attach safe literal-only for-loop var to the newly opened loop frame."""
    if not state.ifs_tainted and state.frames and state.frames[-1]["kind"] == "loop" and orig_scan[0] == "for":
        state.frames[-1]["for_var"] = _extract_safe_for_var(orig_scan, raw_words)

def _is_indirect_or_cb_call(tail: List[str], state: MktempState) -> bool:
    """Return True for indirect $func calls (when funcs exist) or mapfile/readarray -C."""
    if state.defined_funcs and (has_outer_expansion(tail[0]) or "$" in tail[0]):
        return True
    head = tail[1 : tail.index("--", 1)] if "--" in tail[1:] else tail[1:]
    return os.path.basename(tail[0]) in ("mapfile", "readarray") and any(a.startswith("-") and not a.startswith("--") and "C" in a[1:] for a in head)
def _is_alias_or_expand(cmd: str, args: List[str]) -> bool:
    """Return True for `alias name=val` or `shopt -s ... expand_aliases`."""
    if cmd not in ("alias", "shopt"):
        return False
    head, tail = (args[: args.index("--")], args[args.index("--") + 1 :]) if "--" in args else (args, [])
    pos = [a for a in head if not a.startswith("-")] + tail
    return any("=" in a for a in pos) if cmd == "alias" else ("expand_aliases" in pos and any(a.startswith("-") and not a.startswith("--") and "s" in a[1:] for a in head))
def _track_func_stmt(tail: List[str], next_sep: str, ctx: Dict[str, Any], state: MktempState) -> None:
    """Record shell-function definitions and clear tracked vars on invocation/indirect/callback."""
    is_plain = ctx["assign_start"] < 0 and not ctx["decl"]
    if is_plain and tail[0] == "function" and len(tail) >= 2 and _FUNC_NAME_RE.fullmatch(tail[1]):
        state.defined_funcs.add(tail[1])
    elif not ctx["decl"] and (tail[0] in state.defined_funcs or _is_indirect_or_cb_call(tail, state) or _is_alias_or_expand(tail[0], tail[1:])):
        state.clear_safe_vars()
        state.chain_tmpdir = ""
    elif is_plain and len(tail) == 1 and next_sep == "(" and _FUNC_NAME_RE.fullmatch(tail[0]):
        state._pending_func = tail[0]

def _apply_step_builtin(scan: List[str], idx: int, stmt: str, ctx: Dict[str, Any], state: MktempState, next_sep: str = "") -> None:
    """Apply mutating builtin and shell-function definition/invocation tracking to state."""
    state._pending_func = ""
    if idx >= len(scan):
        return
    tail = scan[idx:]
    _track_func_stmt(tail, next_sep, ctx, state)
    can_unset = not ctx["bad_lit"] and ctx["assign_start"] < 0 and tail[0] == "unset" and not state.tmpdir_readonly
    new_tmp, ro_hit = _apply_builtin_mutation(os.path.basename(tail[0]), scan[idx + 1 :], stmt, state.safe_vars, state.chain_tmpdir, can_unset, state.clear_safe_vars, state.discard_safe_var)
    state.tmpdir_readonly = state.tmpdir_readonly or ro_hit
    state.chain_tmpdir = "" if (state.in_or_guard and new_tmp != state.chain_tmpdir) else new_tmp
    state.tmpdir_exported = state.tmpdir_exported and state.chain_tmpdir != _UNSET_TMPDIR

def _step_mktemp_state(stmt: str, tokens: List[str], cwd: str, allowed_dirs: List[str], brain_root: Optional[str], state: MktempState, lex_ops: Any = None, next_sep: str = "") -> Optional[str]:
    """Update state for one statement and return any newly safe mktemp/scratch var name."""
    ops, dir_ctx, state._added_kind = _resolve_lex_ops(lex_ops), (cwd, allowed_dirs, brain_root), ""
    _invalidate_param_and_arith(stmt, state, ops)
    orig_scan = ops.strip_redirection_tokens([t for raw in tokens for t in (_trim_group_token(raw),) if t or getattr(t, "has_quotes", False)])
    if not orig_scan:
        state._sync_subsets()
        return None
    if orig_scan == ["!"] and next_sep == "{":
        state.negated_next = True
    _apply_flow_blocks(orig_scan, state)
    raw_words = extract_raw_words(stmt)
    scan, idx, inline_tmpdir, ctx = _consume_prefix_tokens(orig_scan, state, dir_ctx, ops, next_sep, raw_words)
    _apply_step_builtin(scan, idx, stmt, ctx, state, next_sep)
    _maybe_bind_for_frame(orig_scan, raw_words, state)
    state._sync_subsets()
    added_var, kind = _extract_safe_temp_var(orig_scan, scan, idx, raw_words, ctx, stmt, dir_ctx, inline_tmpdir, ops, state.negated_next, state.tmpdir_readonly)
    state._added_kind = "" if not added_var else (kind if (kind == "file" or not ctx["decl"]) else ("lit_decl" if kind in ("lit", "scratch") else ""))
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
