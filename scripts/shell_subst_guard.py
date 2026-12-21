#!/usr/bin/env python3
"""Quote-aware recursive command-substitution extractor and guard (Python >=3.8 stdlib)."""

import re
from typing import Any, Callable, List, Optional, Tuple

from shell_scan_ops import (
    COMMENT_BOUNDARY_CHARS, _skip_line_cont, find_arith_close, scan_ansi_c_quote, scan_backtick,
    scan_balanced_pair, strip_line_conts,
)

MAX_SUBST_DEPTH = 4
_MAX_SCAN_DEPTH = 16
_BT_UNESC_RE = re.compile(r"\\([\\`$])")
_BT_UNESC_DQ_RE = re.compile(r'\\([\\`$"])')


def _scan_arith_or_cmd_sub(text: str, i: int, out: List[str], in_dq: bool, depth: int) -> Tuple[Optional[int], bool]:
    """Scan $((...)) or $(...)/<(...)/>(...) starting at i; return (next_idx, unclosed)."""
    if text.startswith("$((", i):
        end, closed = find_arith_close(text, i + 3)
        if closed is True:
            return end + 2, _scan_substs(strip_line_conts(text[i + 3 : end], in_dq), out, in_dq, depth + 1, False, in_dq)
        if closed is None:
            return None, True
        p_end = scan_balanced_pair(text, i + 2, "(", ")", skip_comments=True)
        if p_end is not None:
            out.append(text[i + 2 : p_end - 1])
        return p_end, p_end is None
    end = scan_balanced_pair(text, i + 2, "(", ")", skip_comments=True)
    if end is not None:
        out.append(text[i + 2 : end - 1])
    return end, end is None


def _scan_expansion(text: str, i: int, out: List[str], in_dq: bool, depth: int) -> Tuple[Optional[int], bool]:
    """Scan live $((..)), $(..), ${..}, <(..), >(..), or `..` starting at i."""
    is_proc = not in_dq and text.startswith(("<(", ">("), i) and (i == 0 or text[i - 1] not in "<>")
    if text.startswith("$(", i) or is_proc:
        return _scan_arith_or_cmd_sub(text, i, out, in_dq, depth)
    if text.startswith("${", i):
        end = scan_balanced_pair(text, i + 2, "{", "}", sticky_dq=in_dq)
        return (end, _scan_substs(strip_line_conts(text[i + 2 : end - 1], in_dq), out, in_dq, depth + 1, False, in_dq)) if end is not None else (None, True)
    if text[i] == "`":
        end = scan_backtick(text, i + 1)
        if end is not None:
            raw = text[i + 1 : end - 1]
            out.append((_BT_UNESC_DQ_RE if in_dq else _BT_UNESC_RE).sub(r"\1", raw))
        return end, end is None
    return None, False


def _skip_non_code(text: str, i: int, in_dq: bool, allow_comments: bool = True) -> Tuple[Optional[int], bool]:
    """Skip single quotes, ANSI-C quotes, escapes, or unquoted comments; return (next_idx, unclosed)."""
    ch = text[i]
    if ch == "\\":
        lc = _skip_line_cont(text, i)
        return (lc, False) if lc is not None else ((i + 2, False) if i + 1 < len(text) else (len(text), False))
    if in_dq:
        return None, False
    if ch == "'":
        end = text.find("'", i + 1)
        return (len(text), True) if end == -1 else (end + 1, False)
    if text.startswith("$'", i):
        end = scan_ansi_c_quote(text, i)
        return (len(text), True) if end is None else (end, False)
    if allow_comments and ch == "#" and (i == 0 or text[i - 1] in COMMENT_BOUNDARY_CHARS):
        nl = text.find("\n", i)
        return (len(text) if nl == -1 else nl + 1), False
    return None, False


def _scan_substs(
    text: str, out: List[str], in_dq: bool = False, depth: int = 0,
    allow_comments: bool = True, sticky_dq: bool = False,
) -> bool:
    """Append command-substitution bodies from text into out; return True if unclosed/too deep."""
    if depth >= _MAX_SCAN_DEPTH:
        return True
    i, length = 0, len(text)
    while i < length:
        skip_end, bad = _skip_non_code(text, i, in_dq, allow_comments)
        if skip_end is not None:
            if bad:
                return True
            i = skip_end
            continue
        if text[i] == '"':
            if not sticky_dq:
                in_dq = not in_dq
            i += 1
            continue
        exp_end, bad = _scan_expansion(text, i, out, in_dq, depth)
        if bad:
            return True
        i = exp_end if exp_end is not None else (i + 1)
    return False


def extract_command_substitutions(stmt: str) -> List[str]:
    """Extract live command-substitution bodies from stmt while respecting shell quoting."""
    bodies: List[str] = []
    _scan_substs(stmt, bodies)
    return bodies


def _eval_bodies(
    bodies: List[str], unclosed: bool, cwd: str, allowed_dirs: List[str], brain_root: Optional[str],
    extra_stmt_check: Optional[Callable[..., Any]], eval_fn: Callable[..., Tuple[Optional[str], Optional[str]]],
    depth: int, initial_tmpdir: Optional[str], initial_tmpdir_exported: Optional[bool],
) -> Tuple[Optional[str], Optional[str]]:
    """Evaluate extracted command-substitution bodies with bounded recursion."""
    if unclosed or (bodies and depth >= MAX_SUBST_DEPTH):
        return "force_ask", "parse_failure"
    for body in bodies:
        dec, rk = eval_fn(
            body, cwd, allowed_dirs, brain_root, extra_stmt_check,
            initial_tmpdir, initial_tmpdir_exported, True, _subst_depth=depth + 1,
        )
        if dec:
            return dec, rk
    return None, None


def check_substitutions(
    stmt: str, cwd: str, allowed_dirs: List[str], brain_root: Optional[str],
    extra_stmt_check: Optional[Callable[..., Any]], eval_fn: Callable[..., Tuple[Optional[str], Optional[str]]],
    depth: int = 0, initial_tmpdir: Optional[str] = None, initial_tmpdir_exported: Optional[bool] = None,
    heredoc_body: str = "",
) -> Tuple[Optional[str], Optional[str]]:
    """Recursively evaluate live command substitutions in stmt and unquoted heredoc bodies."""
    bodies: List[str] = []
    unclosed = _scan_substs(stmt, bodies)
    dec, rk = _eval_bodies(bodies, unclosed, cwd, allowed_dirs, brain_root, extra_stmt_check, eval_fn, depth, initial_tmpdir, initial_tmpdir_exported)
    exp_hd = getattr(heredoc_body, "expand_body", "")
    if dec or not exp_hd:
        return dec, rk
    hd_bodies: List[str] = []
    hd_unclosed = _scan_substs(strip_line_conts(exp_hd, True), hd_bodies, True, 0, False, True)
    return _eval_bodies(hd_bodies, hd_unclosed, cwd, allowed_dirs, brain_root, extra_stmt_check, eval_fn, depth, initial_tmpdir, initial_tmpdir_exported)
