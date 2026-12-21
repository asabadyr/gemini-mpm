#!/usr/bin/env python3
"""Leaf quote-, comment-, case-, heredoc-, and expansion-boundary scanners (Python >=3.8 stdlib)."""

import re
from typing import List, Optional, Tuple

COMMENT_BOUNDARY_CHARS = set(" \t\r\n;|&({")
_CASE_BOUNDARY_CHARS = set(" \t\r\n;|&(){}<>")
_BRACE_PREFIX_KWS = {"if", "elif", "then", "else", "do", "while", "until", "!"}
_CASE_PREFIX_KWS = _BRACE_PREFIX_KWS | {"time", "coproc"}
HEREDOC_RE = re.compile(r"<<(?:(-)[ \t]*|(?![-])[ \t]*)((?:'[^'\n]*'|\"(?:\\.|[^\"\\\n])*\"|\\[^\r\n]|[^\s;&|()<>'\"\\])+)")
_HEREDOC_SEG_RE = re.compile(r"'([^'\n]*)'|\"((?:\\.|[^\"\\\n])*)\"|\\([^\r\n])")
_HEREDOC_DQ_ESC_RE = re.compile(r'\\(["\\$`])')
_ANSI_C_ESCAPES = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?"}
_ANSI_C_ESC_RE = re.compile(r"([0-7]{1,3}|x[0-9a-fA-F]{1,2}|u[0-9a-fA-F]{1,4}|U[0-9a-fA-F]{1,8}|c[^\n'])")
_CASE_WORD_RE = re.compile(r"[A-Za-z0-9_./:-]+")
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_LEADING_REDIR_RE = re.compile(r"(?:[0-9]+|\{[A-Za-z_][A-Za-z0-9_]*\})?(?:&>>|&>|>>|<>|>\||>&|<&|[<>])(?![<])[ \t]*")
_DQ_SPECIAL_RE = re.compile(r'["\\]')
_ARITH_SPECIAL_RE = re.compile(r"['\"\\$#()`]")
_BACKTICK_SPECIAL_RE = re.compile(r"[\\`]")
_PLAIN_PAIR_RES = {("(", ")"): re.compile(r"[^'\"\\$()]+"), ("{", "}"): re.compile(r"[^'\"\\${}]+")}
_NONCMD_PAIR_RES = {("(", ")"): re.compile(r"[^'\"\\$#<()\n;&|{]+"), ("{", "}"): re.compile(r"[^'\"\\$#<(){}\n;&|]+")}


def advance_quote_state(ch: str, in_sq: bool, in_dq: bool, escaped: bool) -> Tuple[bool, bool, bool, bool]:
    """Advance (consumed_quote_or_escape, in_sq, in_dq, escaped) by one character."""
    if escaped:
        return True, in_sq, in_dq, False
    if ch == "\\" and not in_sq:
        return True, in_sq, in_dq, True
    if ch == "'" and not in_dq:
        return True, not in_sq, in_dq, False
    if ch == '"' and not in_sq:
        return True, in_sq, not in_dq, False
    return False, in_sq, in_dq, False


def _decode_ansi_c_escape(stmt: str, idx: int) -> Tuple[str, int]:
    """Decode one ANSI-C backslash escape starting after '\\'; return (char, next_idx)."""
    ch = stmt[idx]
    if ch in _ANSI_C_ESCAPES:
        return _ANSI_C_ESCAPES[ch], idx + 1
    m = _ANSI_C_ESC_RE.match(stmt, idx)
    if not m:
        return "\\" + ch, idx + 1
    tok = m.group(1)
    if tok[0] in "01234567":
        return chr(int(tok, 8) & 0xFF), m.end()
    if tok[0] == "c":
        return ("\x7f" if tok[1] == "?" else chr(ord(tok[1].upper()) & 0x1F)), m.end()
    val = int(tok[1:], 16)
    return (chr(val), m.end()) if val <= 0x10FFFF else ("\\" + ch, idx + 1)


def scan_ansi_c_quote(s: str, i: int, out: Optional[List[str]] = None) -> Optional[int]:
    """Scan (and optionally decode into out) $'...' ANSI-C quoted span starting at i."""
    if not s.startswith("$'", i):
        return None
    idx, length = i + 2, len(s)
    while idx < length:
        ch = s[idx]
        if ch == "'":
            return idx + 1
        if ch == "\\":
            if idx + 1 >= length:
                return None
            dec, idx = _decode_ansi_c_escape(s, idx + 1) if out is not None else ("", idx + 2)
        else:
            dec, idx = ch, idx + 1
        if out is not None:
            out.append(dec)
    return None


def _skip_line_cont(s: str, i: int) -> Optional[int]:
    """Return index past backslash line continuation at s[i], or None."""
    return (i + 2) if s.startswith("\\\n", i) else ((i + 3) if s.startswith("\\\r\n", i) else None)


def _skip_unquoted_lit_in_lc(text: str, i: int) -> Optional[int]:
    """Return end index past comment, $'...', or '...' span starting at i, else None."""
    ch = text[i]
    if ch == "#" and (i == 0 or text[i - 1] in COMMENT_BOUNDARY_CHARS):
        nl = text.find("\n", i)
        return len(text) if nl == -1 else nl + 1
    if ch == "$" and text.startswith("$'", i):
        end = scan_ansi_c_quote(text, i)
        return len(text) if end is None else end
    if ch == "'":
        end = text.find("'", i + 1)
        return len(text) if end == -1 else end + 1
    return None


def strip_line_conts(text: str, sticky_dq: bool = False) -> str:
    """Strip POSIX \\\\n / \\\\r\\\\n line continuations outside single, $'...', and comment spans."""
    if "\\\n" not in text and "\\\r\n" not in text:
        return text
    out, in_dq, i, length = [], False, 0, len(text)
    while i < length:
        if not in_dq and not sticky_dq and (end := _skip_unquoted_lit_in_lc(text, i)) is not None:
            out.append(text[i:end])
            i = end
            continue
        ch = text[i]
        if ch == "\\":
            lc = _skip_line_cont(text, i)
            if lc is None:
                out.append(text[i : i + 2])
            i = (i + 2) if lc is None else lc
            continue
        if ch == '"' and not sticky_dq:
            in_dq = not in_dq
        out.append(ch)
        i += 1
    return "".join(out)


def unquote_heredoc_delim(raw: str) -> str:
    """Strip POSIX shell quotes and backslash escapes from a heredoc delimiter word."""
    return _HEREDOC_SEG_RE.sub(lambda m: m.group(1) if m.group(1) is not None else (_HEREDOC_DQ_ESC_RE.sub(r"\1", m.group(2)) if m.group(2) is not None else m.group(3)), raw)


def read_one_heredoc(cmd_str: str, pos: int, delim: str, strip_tabs: bool) -> Tuple[str, int, bool]:
    """Read lines from pos until matching heredoc delimiter line; return (body, next_pos, closed)."""
    lines, length = [], len(cmd_str)
    while pos < length:
        nl = cmd_str.find("\n", pos)
        line, pos = (cmd_str[pos:], length) if nl == -1 else (cmd_str[pos:nl], nl + 1)
        norm = line.rstrip("\r").lstrip("\t") if strip_tabs else line.rstrip("\r")
        if norm == delim:
            return "".join(lines), pos, True
        lines.append(line + "\n")
    return "".join(lines), pos, False


def _consume_pending_heredocs(s: str, pos: int, pending: List[Tuple[str, bool]]) -> Optional[int]:
    """Skip queued heredoc bodies verbatim after newline; return next_idx or None if unclosed."""
    for delim, strip_tabs in pending:
        _, pos, closed = read_one_heredoc(s, pos, delim, strip_tabs)
        if not closed:
            return None
    pending.clear()
    return pos


def _skip_quoted_span(s: str, idx: int, in_sq: bool, in_dq: bool, escaped: bool) -> Tuple[int, bool, bool, bool, bool]:
    """Advance past escaped char, single-quoted span, or double-quoted span; return (..., hit_eof)."""
    if escaped:
        return idx + 1, in_sq, in_dq, False, False
    if in_sq:
        end = s.find("'", idx)
        return (len(s), True, False, False, True) if end == -1 else (end + 1, False, False, False, False)
    m = _DQ_SPECIAL_RE.search(s, idx)
    if not m:
        return len(s), False, True, False, True
    p = m.start()
    return (p + 1, False, True, True, False) if s[p] == "\\" else (p + 1, False, False, False, False)


def _enter_unquoted_quote(s: str, idx: int, sticky_dq: bool) -> Tuple[Optional[int], bool, bool, bool]:
    """Handle unquoted $'...', \\, ', or \"; return (next_idx_or_neg1_eof_or_None, in_sq, in_dq, escaped)."""
    ch = s[idx]
    if ch == "$" and s.startswith("$'", idx):
        end = scan_ansi_c_quote(s, idx)
        return (-1 if end is None else end), False, False, False
    if ch == "\\":
        return idx + 1, False, False, True
    if ch == "'" and not sticky_dq:
        return idx + 1, True, False, False
    return (idx + 1, False, True, False) if ch == '"' else (None, False, False, False)


def _step_arith_char(stmt: str, idx: int, ch: str, depth: int) -> Tuple[Optional[int], int, Optional[bool]]:
    """Handle #, `, (, ) inside find_arith_close; return (done_idx_or_None, new_depth, closed)."""
    if ch == "`":
        return idx, depth, False
    if ch == "#":
        return (idx, depth, False) if (idx == 0 or stmt[idx - 1] in COMMENT_BOUNDARY_CHARS) else (None, depth, None)
    if ch == "(":
        return None, depth + 1, None
    return (idx, depth, stmt.startswith("))", idx)) if depth == 0 else (None, depth - 1, None)


def find_arith_close(stmt: str, start: int) -> Tuple[int, Optional[bool]]:
    """Scan inside (( ... )) until )). Returns (end_idx, True=closed, False=not-arith, None=EOF)."""
    depth, in_sq, in_dq, escaped, idx, length = 0, False, False, False, start, len(stmt)
    while idx < length:
        if in_sq or in_dq or escaped:
            idx, in_sq, in_dq, escaped, eof = _skip_quoted_span(stmt, idx, in_sq, in_dq, escaped)
            if eof:
                return length, None
            continue
        m = _ARITH_SPECIAL_RE.search(stmt, idx)
        if not m:
            return length, None
        idx, ch = m.start(), stmt[m.start()]
        if ch in "'\"\\$":
            nxt, in_sq, in_dq, escaped = _enter_unquoted_quote(stmt, idx, False)
            if nxt == -1:
                return length, None
            idx = (idx + 1) if nxt is None else nxt
            continue
        done, depth, closed = _step_arith_char(stmt, idx, ch, depth)
        if done is not None:
            return done, closed
        idx += 1
    return length, None


def _step_in_case_frame(s: str, idx: int, open_ch: str, close_ch: str, case_stack: List[Tuple[int, str]]) -> Optional[Tuple[int, bool]]:
    """Consume active case pattern parens or branch terminator; return (next_idx, next_cmd_pos) or None."""
    f_depth, state = case_stack[-1]
    ch = s[idx]
    if state in ("pattern", "pattern_lp") and close_ch == ")" and ch == close_ch:
        case_stack[-1] = (f_depth, "body")
        return idx + 1, True
    if state == "pattern" and open_ch == "(" and ch == open_ch and (idx == 0 or s[idx - 1] not in "$<>"):
        case_stack[-1] = (f_depth, "pattern_lp")
        return idx + 1, False
    if state == "body" and s.startswith((";;&", ";&", ";;"), idx):
        case_stack[-1] = (f_depth, "pattern")
        return idx + (3 if s.startswith(";;&", idx) else 2), True
    return None


def _is_word_bounded(s: str, idx: int, end: int, start: int) -> bool:
    """Return True if s[idx:end] sits on shell word boundaries (skipping trailing line conts)."""
    aft = end
    while (lc := _skip_line_cont(s, aft)) is not None:
        aft = lc
    return (idx == start or s[idx - 1] in _CASE_BOUNDARY_CHARS) and (aft == len(s) or s[aft] in _CASE_BOUNDARY_CHARS)


def _read_word_across_lc(s: str, idx: int) -> Tuple[str, int]:
    """Read one _CASE_WORD_RE word across POSIX \\\\n / \\\\r\\\\n line continuations."""
    parts, pos = [], idx
    while (m := _CASE_WORD_RE.match(s, pos)):
        parts.append(m.group(0))
        pos = m.end()
        lc = _skip_line_cont(s, pos)
        if lc is None:
            break
        pos = lc
    return "".join(parts), pos


def _next_prefix_state(word: str, cmd_pos: bool, pstate: List[str]) -> bool:
    """Update pstate[0] ('', 'time', 'coproc', 'redir') for word and return next cmd_pos."""
    mode = pstate[0]
    pstate[0] = ""
    if not cmd_pos:
        return False
    if mode == "redir":
        return True
    if word in ("time", "coproc"):
        pstate[0] = word
        return True
    if mode == "time" and word == "-p":
        pstate[0] = "time"
        return True
    if mode == "coproc" and _IDENT_RE.match(word):
        return True
    return word in _CASE_PREFIX_KWS


def _update_case_frame(word: str, cmd_pos: bool, case_stack: List[Tuple[int, str]], pstate: List[str]) -> bool:
    """Advance top case frame on 'in' or 'esac'; return whether next token stays in command position."""
    f_depth, state = case_stack[-1]
    if state == "wait_in" and word == "in":
        case_stack[-1] = (f_depth, "pattern")
        pstate[0] = ""
        return False
    if cmd_pos and state in ("body", "pattern") and word == "esac":
        case_stack.pop()
        pstate[0] = ""
        return False
    return _next_prefix_state(word, cmd_pos and state == "body", pstate)


def _step_case_word(
    s: str, idx: int, start: int, depth: int, case_stack: List[Tuple[int, str]], cmd_pos: bool, pstate: List[str],
) -> Tuple[int, bool]:
    """Consume one unquoted word while tracking case/in/esac and prefix words; return (next_idx, next_cmd_pos)."""
    word, end = _read_word_across_lc(s, idx)
    if not word:
        is_bang = cmd_pos and s[idx] == "!" and _is_word_bounded(s, idx, idx + 1, start) and (idx + 1 == len(s) or s[idx + 1] in " \t\r\n;|&{}")
        pstate[0] = ""
        return idx + 1, is_bang
    if not _is_word_bounded(s, idx, end, start):
        pstate[0] = ""
        return end, False
    if cmd_pos and pstate[0] != "redir" and word == "case":
        case_stack.append((depth, "wait_in"))
        pstate[0] = ""
        return end, False
    if case_stack and case_stack[-1][0] == depth:
        return end, _update_case_frame(word, cmd_pos, case_stack, pstate)
    return end, _next_prefix_state(word, cmd_pos, pstate)


def _step_comment_special(s: str, idx: int, start: int, pending_hd: List[Tuple[str, bool]]) -> Tuple[Optional[int], bool, bool]:
    """Handle #, << heredocs, and heredoc-flushing newlines; return (next_idx, next_cmd_pos, fail)."""
    ch = s[idx]
    if ch == "#" and (idx == start or s[idx - 1] in COMMENT_BOUNDARY_CHARS):
        nl = s.find("\n", idx)
        nxt = None if nl == -1 else (_consume_pending_heredocs(s, nl + 1, pending_hd) if pending_hd else nl + 1)
        return (None, False, True) if nxt is None else (nxt, True, False)
    if ch == "\n" and pending_hd:
        nxt = _consume_pending_heredocs(s, idx + 1, pending_hd)
        return (None, False, True) if nxt is None else (nxt, True, False)
    if ch == "<" and s.startswith("<<", idx):
        return _step_heredoc_op(s, idx, pending_hd)
    return None, False, False


def _step_heredoc_op(s: str, idx: int, pending_hd: List[Tuple[str, bool]]) -> Tuple[Optional[int], bool, bool]:
    """Queue <<DELIM heredoc (or skip <<< herestring); fail closed on malformed <<."""
    if s.startswith("<<<", idx) or (idx > 0 and s[idx - 1] == "<"):
        return idx + (3 if s.startswith("<<<", idx) else 1), False, False
    m = HEREDOC_RE.match(s, idx)
    delim = unquote_heredoc_delim(m.group(2)) if m else ""
    if not m or not delim:
        return None, False, True
    pending_hd.append((delim, bool(m.group(1))))
    return m.end(), False, False


def _match_leading_redir(s: str, idx: int, cmd_pos: bool, pstate: List[str]) -> Optional[int]:
    """Advance past a leading redirection operator at command position and flag target mode."""
    if not (cmd_pos and s[idx] in "<>0123456789&{"):
        return None
    rm = _LEADING_REDIR_RE.match(s, idx)
    if not rm:
        return None
    pstate[0] = "redir"
    return rm.end()


def _step_delim_or_ws(ch: str, open_ch: str, close_ch: str, depth: int, case_stack: List[Tuple[int, str]], cmd_pos: bool, pstate: List[str]) -> Optional[Tuple[int, bool]]:
    """Handle open/close delimiters, whitespace, and separators; return (new_depth, next_cmd_pos) or None."""
    if ch in " \t\r":
        return depth, cmd_pos
    if ch in (open_ch, close_ch):
        pstate[0] = ""
        return depth + (1 if ch == open_ch else -1), ch == open_ch
    if ch in ";\n&|{":
        pstate[0] = ""
        in_pat = bool(case_stack and case_stack[-1][0] == depth and case_stack[-1][1] in ("pattern", "pattern_lp"))
        return depth, (cmd_pos if (in_pat and ch == "|") else True)
    return None


def _step_scan_char(
    s: str, idx: int, start: int, open_ch: str, close_ch: str, depth: int,
    case_stack: List[Tuple[int, str]], cmd_pos: bool, pending_hd: List[Tuple[str, bool]], pstate: List[str],
) -> Tuple[Optional[int], int, bool]:
    """Advance one unquoted char in skip_comments scan_balanced_pair; return (next_idx_or_None, depth, cmd_pos)."""
    sp_idx, sp_cmd, failed = _step_comment_special(s, idx, start, pending_hd)
    if failed or sp_idx is not None:
        pstate[0] = ""
        return (None if failed else sp_idx), depth, sp_cmd
    if case_stack and case_stack[-1][0] == depth:
        hit = _step_in_case_frame(s, idx, open_ch, close_ch, case_stack)
        if hit is not None:
            pstate[0] = ""
            return hit[0], depth, hit[1]
    redir_end = _match_leading_redir(s, idx, cmd_pos, pstate)
    if redir_end is not None:
        return redir_end, depth, True
    delim = _step_delim_or_ws(s[idx], open_ch, close_ch, depth, case_stack, cmd_pos, pstate)
    if delim is not None:
        return idx + 1, delim[0], delim[1]
    nxt, next_cmd = _step_case_word(s, idx, start, depth, case_stack, cmd_pos, pstate)
    return nxt, depth, next_cmd


def _scan_plain_pair(s: str, start: int, open_ch: str, close_ch: str, sticky_dq: bool) -> Optional[int]:
    """Fast regex-jump balanced scan without comments, heredocs, or case tracking."""
    depth, in_sq, in_dq, escaped, idx, length = 1, False, False, False, start, len(s)
    plain_re = _PLAIN_PAIR_RES.get((open_ch, close_ch))
    while idx < length:
        if in_sq or in_dq or escaped:
            idx, in_sq, in_dq, escaped, eof = _skip_quoted_span(s, idx, in_sq, in_dq, escaped)
            if eof:
                return None
            continue
        if plain_re and (m := plain_re.match(s, idx)):
            idx = m.end()
            if idx >= length:
                return None
        ch = s[idx]
        if ch in (open_ch, close_ch):
            depth += 1 if ch == open_ch else -1
            idx += 1
            if depth == 0:
                return idx
            continue
        nxt, in_sq, in_dq, escaped = _enter_unquoted_quote(s, idx, sticky_dq)
        if nxt == -1:
            return None
        idx = (idx + 1) if nxt is None else nxt
    return None


def _fast_step_comment(s: str, idx: int, open_ch: str, close_ch: str, depth: int, noncmd_re: Optional[re.Pattern], cmd_pos: bool) -> Optional[Tuple[int, int, bool]]:
    """Inline fast path when outside quotes, case frames, and pending heredocs."""
    ch = s[idx]
    if ch == open_ch:
        return idx + 1, depth + 1, True
    if ch == close_ch:
        return idx + 1, depth - 1, False
    if not cmd_pos and ch == "<" and not s.startswith("<<", idx):
        return idx + 1, depth, False
    if not cmd_pos and noncmd_re and (m := noncmd_re.match(s, idx)):
        return m.end(), depth, False
    return None


def _after_quote_cmd_pos(in_sq: bool, in_dq: bool, escaped: bool, pstate: List[str]) -> bool:
    """Resolve cmd_pos after closing a quoted span (preserving redir target completion)."""
    if in_sq or in_dq or escaped:
        return False
    was_redir = pstate[0] == "redir"
    pstate[0] = ""
    return was_redir


def _slow_step_comment(
    cmd_str: str, idx: int, start: int, open_ch: str, close_ch: str, depth: int,
    case_stack: List[Tuple[int, str]], cmd_pos: bool, pending_hd: List[Tuple[str, bool]], sticky_dq: bool, pstate: List[str],
) -> Tuple[Optional[int], int, bool, bool, bool, bool]:
    """Handle line continuations, unquoted quote entry, or full comment/heredoc/case step."""
    if cmd_str[idx] == "\\" and (lc := _skip_line_cont(cmd_str, idx)) is not None:
        return lc, depth, cmd_pos, False, False, False
    nxt, in_sq, in_dq, escaped = _enter_unquoted_quote(cmd_str, idx, sticky_dq)
    if nxt is not None:
        next_cmd = _after_quote_cmd_pos(in_sq, in_dq, escaped, pstate) if nxt >= 0 else False
        return (None if nxt < 0 else nxt), depth, next_cmd, in_sq, in_dq, escaped
    idx, depth, cmd_pos = _step_scan_char(cmd_str, idx, start, open_ch, close_ch, depth, case_stack, cmd_pos, pending_hd, pstate)
    return idx, depth, cmd_pos, False, False, False


def scan_balanced_pair(
    cmd_str: str, start: int, open_ch: str, close_ch: str, skip_comments: bool = False, sticky_dq: bool = False,
) -> Optional[int]:
    """Scan balanced open_ch..close_ch starting after opener, respecting quotes, comments, heredocs, and case."""
    if not skip_comments:
        return _scan_plain_pair(cmd_str, start, open_ch, close_ch, sticky_dq)
    depth, in_sq, in_dq, escaped, idx, length = 1, False, False, False, start, len(cmd_str)
    case_stack, pending_hd, cmd_pos, pstate, noncmd_re = [], [], True, [""], _NONCMD_PAIR_RES.get((open_ch, close_ch))
    while idx < length:
        if in_sq or in_dq or escaped:
            idx, in_sq, in_dq, escaped, eof = _skip_quoted_span(cmd_str, idx, in_sq, in_dq, escaped)
            if eof:
                return None
            cmd_pos = _after_quote_cmd_pos(in_sq, in_dq, escaped, pstate)
            continue
        fast = None if (case_stack or pending_hd or pstate[0]) else _fast_step_comment(cmd_str, idx, open_ch, close_ch, depth, noncmd_re, cmd_pos)
        if fast is not None:
            idx, depth, cmd_pos = fast
        else:
            idx, depth, cmd_pos, in_sq, in_dq, escaped = _slow_step_comment(cmd_str, idx, start, open_ch, close_ch, depth, case_stack, cmd_pos, pending_hd, sticky_dq, pstate)
            if idx is None:
                return None
        if depth == 0:
            return None if (case_stack or pending_hd) else idx
    return None


def is_atomic_opener(cmd_str: str, i: int) -> bool:
    """Return True if cmd_str[i:] opens $(, ${, <(, or >( (excluding << / >> redirections)."""
    return cmd_str.startswith(("$(", "${"), i) or (cmd_str.startswith(("<(", ">("), i) and (i == 0 or cmd_str[i - 1] not in "<>"))


def scan_atomic_with_eof(cmd_str: str, i: int, in_dq: bool = False) -> Tuple[Optional[int], bool]:
    """Scan atomic $((..)), $(..), ${..}, <(..), >(..), ((..)), or extglob; return (end, hit_eof)."""
    if cmd_str.startswith("$((", i):
        end, closed = find_arith_close(cmd_str, i + 3)
        if closed:
            return end + 2, False
        if closed is None:
            return None, True
        p_end = scan_balanced_pair(cmd_str, i + 2, "(", ")", skip_comments=True)
        return p_end, p_end is None
    if is_atomic_opener(cmd_str, i):
        is_br = cmd_str.startswith("${", i)
        end = scan_balanced_pair(cmd_str, i + 2, "{" if is_br else "(", "}" if is_br else ")", skip_comments=not is_br, sticky_dq=(in_dq and is_br))
        return end, end is None
    if cmd_str.startswith("((", i):
        end, closed = find_arith_close(cmd_str, i + 2)
        return ((end + 2), False) if closed else (None, closed is None)
    if cmd_str[i] == "(" and i >= 2 and cmd_str[i - 1] in "@?*+" and cmd_str[i - 2] not in " \t\r\n;|&({=<>!":
        end = scan_balanced_pair(cmd_str, i + 1, "(", ")")
        return end, end is None
    return None, False


def scan_atomic_expansion(cmd_str: str, i: int) -> Optional[int]:
    """Return end index for atomic $((..)), $(..), ${..}, <(..), >(..), ((..)), or extglob."""
    return scan_atomic_with_eof(cmd_str, i)[0]


def scan_backtick(stmt: str, start: int) -> Optional[int]:
    """Scan past unescaped backtick command substitution starting after opening '`'."""
    idx, length = start, len(stmt)
    while idx < length:
        m = _BACKTICK_SPECIAL_RE.search(stmt, idx)
        if not m:
            return None
        if stmt[m.start()] == "`":
            return m.start() + 1
        idx = m.start() + 2
    return None
