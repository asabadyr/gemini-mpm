#!/usr/bin/env python3
"""Quote-aware shell statement splitting, tokenization, and redirection helpers (Python >=3.8 stdlib)."""

import re
from typing import List, Optional, Tuple

from shell_scan_ops import (  # noqa: F401
    COMMENT_BOUNDARY_CHARS, HEREDOC_RE, _BRACE_PREFIX_KWS, _enter_unquoted_quote, _skip_line_cont,
    _skip_quoted_span, advance_quote_state, find_arith_close, is_atomic_opener, read_one_heredoc,
    scan_ansi_c_quote, scan_atomic_expansion, scan_atomic_with_eof, scan_backtick, scan_balanced_pair,
    unquote_heredoc_delim,
)

_REDIR_OP_PAT = r"(?:<<<|<<-|&>>|<<|>>|<>|>\||>&|<&|&>|[<>])"
_REDIR_OPS_BY_CH = {"<": ("<<<", "<<-", "<<", "<>", "<&", "<"), ">": (">>", ">|", ">&", ">"), "&": ("&>>", "&>")}
_REDIR_OP_ONLY_RE = re.compile(rf"^(?:[0-9]+|\{{[A-Za-z_][A-Za-z0-9_]*\}})?{_REDIR_OP_PAT}$")
_REDIR_WITH_TARGET_RE = re.compile(rf"^(?:[0-9]+|\{{[A-Za-z_][A-Za-z0-9_]*\}})?{_REDIR_OP_PAT}.+$")
_REDIR_EXTRACT_RE = re.compile(rf"^(?:[0-9]+|\{{[A-Za-z_][A-Za-z0-9_]*\}})?({_REDIR_OP_PAT})(.*)$", re.DOTALL)
_ATTACHED_REDIR_RE = re.compile(rf"^([^<>]+?)({_REDIR_OP_PAT})(.*)$", re.DOTALL)
_FD_VAR_RE = re.compile(r"^\{[A-Za-z_][A-Za-z0-9_]*\}$")
_OUTPUT_REDIR_CORES = {">", ">>", ">|", "<>", "&>", "&>>"}
_TWO_CHAR_SEPS, _GROUP_OPS, _CONT_OPS = ("&&", "||", "|&"), ("(", ")", "{", "}"), ("&&", "||", "|", "|&")
_VAR_STARTERS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_@*#?$!0123456789-")


class HeredocBody(str):
    """Heredoc body string carrying concatenated unquoted (expanding) heredoc bodies."""

    __slots__ = ("expand_body",)

    def __new__(cls, text: str, expand_body: str = "") -> "HeredocBody":
        obj = super().__new__(cls, text)
        obj.expand_body = expand_body
        return obj


class ShellToken(str):
    """String token annotated with unquoted redirection and quote-provenance flags."""

    __slots__ = ("is_redir", "has_quotes", "live_dollars", "has_locale_quote", "has_backticks", "dq_dollars")

    def __new__(cls, text: str, is_redir: bool = False, has_quotes: bool = False, live_dollars: Tuple[int, ...] = (), has_locale_quote: bool = False, has_backticks: bool = False, dq_dollars: Tuple[int, ...] = ()) -> "ShellToken":
        obj = super().__new__(cls, text)
        obj.is_redir, obj.has_quotes, obj.live_dollars = is_redir, has_quotes, live_dollars
        obj.has_locale_quote, obj.has_backticks, obj.dq_dollars = has_locale_quote, has_backticks, dq_dollars
        return obj


def _try_queue_heredoc(cmd_str: str, i: int, stmt_idx: int, pending: List[Tuple[int, str, bool, bool]]) -> Optional[Tuple[str, int]]:
    """Queue a heredoc delimiter when cmd_str[i:] starts a <<DELIM block (closed or EOF-terminated)."""
    m = HEREDOC_RE.match(cmd_str, i) if not (cmd_str.startswith("<<<", i) or (i > 0 and cmd_str[i - 1] == "<")) else None
    if not m:
        return None
    raw_delim = m.group(2)
    delim = unquote_heredoc_delim(raw_delim)
    if cmd_str.find("\n", m.end()) == -1 or not delim:
        return None
    expand = not any(c in raw_delim for c in ("'", '"', "\\"))
    pending.append((stmt_idx, delim, bool(m.group(1)), expand))
    return m.group(0), m.end()


def _separator_at(cmd_str: str, i: int) -> Tuple[int, str]:
    """Return (char_width, op_str) if cmd_str[i:] starts an unquoted statement separator."""
    ch = cmd_str[i]
    if ch == "|" and i > 0 and cmd_str[i - 1] == ">":
        return 0, ""
    if ch in ("\n", ";", "|"):
        two = next((op for op in _TWO_CHAR_SEPS if cmd_str.startswith(op, i)), "")
        return (2, two) if two else (1, ch)
    if cmd_str.startswith("&&", i):
        return 2, "&&"
    if ch == "&" and not cmd_str.startswith("&>", i) and (i == 0 or cmd_str[i - 1] not in ("<", ">")):
        return 1, "&"
    return 0, ""


def _emit_group_or_sep(current: List[str], statements: List[Tuple[str, str, str]], op: str) -> None:
    """Flush accumulated statement and emit group boundary or separator tuple."""
    stmt = "".join(current).strip()
    current.clear()
    if op in _GROUP_OPS:
        if stmt:
            statements.append((stmt, "", ""))
        statements.append(("", "", op))
    elif stmt or (op and not (op == "\n" and statements and statements[-1][2] in _CONT_OPS)):
        statements.append((stmt, "", op))


def _is_brace_open(cmd_str: str, i: int, current: List[str]) -> bool:
    """Return True if unquoted '{' opens a brace group rather than brace expansion."""
    head = "".join(current).strip()
    if head and head.split()[-1] not in _BRACE_PREFIX_KWS:
        return False
    if i + 1 >= len(cmd_str) or cmd_str[i + 1] in " \t\r\n({<>":
        return True
    word = re.split(r"[\s;}]", cmd_str[i + 1 :], 1)[0]
    return not head and "," not in word and ".." not in word


def _handle_group_char(cmd_str: str, i: int, current: List[str], statements: List[Tuple[str, str, str]], brace_depth: int) -> Tuple[Optional[int], int]:
    """Handle unquoted '(', ')', and compound '{' / '}' boundaries."""
    ch = cmd_str[i]
    if ch in ("(", ")"):
        _emit_group_or_sep(current, statements, ch)
        return i + 1, brace_depth
    if ch == "{" and _is_brace_open(cmd_str, i, current):
        _emit_group_or_sep(current, statements, "{")
        return i + 1, brace_depth + 1
    if ch == "}" and brace_depth > 0 and (not "".join(current).strip() or (i > 0 and cmd_str[i - 1] in " \t\r\n;|&)}")):
        _emit_group_or_sep(current, statements, "}")
        return i + 1, brace_depth - 1
    return None, brace_depth


def _attach_heredocs(cmd_str: str, pos: int, pending: List[Tuple[int, str, bool, bool]], statements: List[Tuple[str, str, str]]) -> int:
    """Consume heredoc bodies after a newline and attach them to queued statements."""
    for idx, delim, strip_tabs, expand in pending:
        btxt, pos, _ = read_one_heredoc(cmd_str, pos, delim, strip_tabs)
        if 0 <= idx < len(statements):
            ps, pb, pop = statements[idx]
            prev_exp = getattr(pb, "expand_body", "")
            new_exp = f"{prev_exp}{btxt}" if expand else prev_exp
            statements[idx] = (ps, HeredocBody(f"{pb}{btxt}" if pb else btxt, new_exp), pop)
    pending.clear()
    return pos


def _advance_unquoted_atom(cmd_str: str, i: int, current: List[str]) -> Tuple[Optional[int], bool]:
    """Handle unquoted comments, ANSI-C quotes, and atomic expansions; return (next_idx, hit_eof)."""
    if cmd_str[i] == "#" and (i == 0 or cmd_str[i - 1] in COMMENT_BOUNDARY_CHARS):
        nl = cmd_str.find("\n", i)
        return (len(cmd_str) if nl == -1 else nl), False
    if cmd_str.startswith("$'", i):
        end = scan_ansi_c_quote(cmd_str, i)
        current.append(cmd_str[i:] if end is None else cmd_str[i:end])
        return (len(cmd_str) if end is None else end), False
    atom_end, hit_eof = scan_atomic_with_eof(cmd_str, i)
    if hit_eof:
        current.append(cmd_str[i:])
        return len(cmd_str), True
    if atom_end is not None:
        current.append(cmd_str[i:atom_end])
    return atom_end, False


def _advance_unquoted(
    cmd_str: str, i: int, current: List[str], statements: List[Tuple[str, str, str]],
    pending: List[Tuple[int, str, bool, bool]], brace_depth: int,
) -> Tuple[Optional[int], int, bool]:
    """Handle comments, atomic spans, heredocs, group boundaries, and statement separators."""
    atom_step, hit_eof = _advance_unquoted_atom(cmd_str, i, current)
    if atom_step is not None or hit_eof:
        return atom_step, brace_depth, hit_eof
    if cmd_str.startswith("<<", i):
        hd = _try_queue_heredoc(cmd_str, i, len(statements), pending)
        if hd:
            current.append(hd[0])
            return hd[1], brace_depth, False
    grp_step, brace_depth = _handle_group_char(cmd_str, i, current, statements, brace_depth)
    if grp_step is not None:
        return grp_step, brace_depth, False
    width, op = _separator_at(cmd_str, i)
    if not width:
        return None, brace_depth, False
    _emit_group_or_sep(current, statements, op)
    return (_attach_heredocs(cmd_str, i + 1, pending, statements) if (op == "\n" and pending) else i + width), brace_depth, False


def _step_stmt_char(
    cmd_str: str, i: int, in_dq: bool, current: List[str],
    statements: List[Tuple[str, str, str]], pending: List[Tuple[int, str, bool, bool]], brace_depth: int,
) -> Tuple[Optional[int], int, bool]:
    """Dispatch unquoted or double-quoted atomic expansion in parse_shell_statements_with_ops."""
    if not in_dq:
        return _advance_unquoted(cmd_str, i, current, statements, pending, brace_depth)
    if not cmd_str.startswith(("$(", "${"), i):
        return None, brace_depth, False
    step, hit_eof = scan_atomic_with_eof(cmd_str, i, in_dq=True)
    if hit_eof:
        current.append(cmd_str[i:])
        return len(cmd_str), brace_depth, True
    if step is not None:
        current.append(cmd_str[i:step])
    return step, brace_depth, False


def parse_shell_statements_with_ops(cmd_str: str) -> List[Tuple[str, str, str]]:
    """Parse shell command into (statement, heredoc_body, separator) tuples outside quotes."""
    statements, current, pending = [], [], []
    in_sq = in_dq = escaped = False
    i, length, brace_depth = 0, len(cmd_str), 0
    while i < length:
        ch = cmd_str[i]
        if not (escaped or in_sq) and (lc_end := _skip_line_cont(cmd_str, i)) is not None:
            i = lc_end
            continue
        if not escaped and not in_sq:
            step, brace_depth, hit_eof = _step_stmt_char(cmd_str, i, in_dq, current, statements, pending, brace_depth)
            if hit_eof:
                break
            if step is not None:
                i = step
                continue
        _, in_sq, in_dq, escaped = advance_quote_state(ch, in_sq, in_dq, escaped)
        current.append(ch)
        i += 1
    _emit_group_or_sep(current, statements, "")
    return statements


def parse_shell_statements(cmd_str: str) -> List[Tuple[str, str]]:
    """Parse shell command into (statement, heredoc_body) pairs outside quotes."""
    return [(stmt, body) for stmt, body, _ in parse_shell_statements_with_ops(cmd_str) if stmt]


def split_shell_statements(cmd_str: str) -> List[str]:
    """Split shell command line into individual statements outside quotes."""
    return [stmt for stmt, _ in parse_shell_statements(cmd_str)]


class _TokState:
    """Mutable word accumulator and quote-provenance state for tokenize_shell_tokens."""

    __slots__ = ("cur", "live_d", "dq_d", "has_tok", "quoted", "locale_q", "has_bt", "unclosed_exp")

    def __init__(self) -> None:
        self.cur, self.live_d, self.dq_d = [], [], []
        self.unclosed_exp = False
        self.reset()

    def reset(self) -> None:
        """Clear accumulated characters and provenance flags."""
        for seq in (self.cur, self.live_d, self.dq_d):
            seq.clear()
        self.has_tok = self.quoted = self.locale_q = self.has_bt = False

    def step_escape(self, stmt: str, i: int, in_dq: bool) -> int:
        """Consume backslash escape or line continuation; return next index."""
        if i + 1 >= len(stmt):
            raise ValueError("No closing quotation" if in_dq else "Trailing backslash")
        if (lc_end := _skip_line_cont(stmt, i)) is not None:
            return lc_end
        nxt = stmt[i + 1]
        self.cur.append(nxt if (not in_dq or nxt in ('"', "\\")) else "\\" + nxt)
        if not in_dq:
            self.has_tok = self.quoted = True
        return i + 2

    def append_live(self, chunk: str, in_dq: bool = False) -> None:
        """Append live expansion chunk and record offsets of '$' (and double-quoted '$')."""
        if "$" in chunk:
            base = sum(len(x) for x in self.cur)
            offs = [base + k for k, c in enumerate(chunk) if c == "$"]
            self.live_d.extend(offs)
            if in_dq:
                self.dq_d.extend(offs)
        self.cur.append(chunk)

    def append_char(self, stmt: str, i: int, in_dq: bool = False) -> None:
        """Append stmt[i], marking '$' live only before a valid expansion starter."""
        if stmt[i] == "$":
            j = i + 1
            while (lc_end := _skip_line_cont(stmt, j)) is not None:
                j = lc_end
            if j < len(stmt) and stmt[j] in _VAR_STARTERS:
                pos = sum(len(x) for x in self.cur)
                self.live_d.append(pos)
                if in_dq:
                    self.dq_d.append(pos)
        self.cur.append(stmt[i])

    def flush(self, tokens: List[ShellToken]) -> None:
        """Emit accumulated word as a non-redir ShellToken."""
        if self.has_tok or self.cur:
            tokens.append(ShellToken("".join(self.cur), False, self.quoted, tuple(self.live_d), self.locale_q, self.has_bt, tuple(self.dq_d)))
            self.reset()

    def emit_redir(self, op: str, tokens: List[ShellToken]) -> None:
        """Emit unquoted redirection operator (joining valid FD prefix) and flush prior word."""
        word = "".join(self.cur)
        if not self.quoted and word and not op.startswith("&") and (word.isdigit() or bool(_FD_VAR_RE.match(word))):
            tokens.append(ShellToken(f"{word}{op}", is_redir=True, has_quotes=False))
            self.reset()
            return
        self.flush(tokens)
        tokens.append(ShellToken(op, is_redir=True, has_quotes=False))


def _step_dq_char(stmt: str, i: int, st: _TokState) -> Tuple[int, bool]:
    """Consume one unit inside double/locale quotes; return (next_idx, still_in_dq)."""
    ch = stmt[i]
    if ch == "\\":
        return st.step_escape(stmt, i, True), True
    if ch == '"':
        return i + 1, False
    want_exp = not st.unclosed_exp and stmt.startswith(("$(", "${"), i)
    if want_exp:
        end, hit_eof = scan_atomic_with_eof(stmt, i, in_dq=True)
        if hit_eof:
            st.unclosed_exp = True
    else:
        end = scan_backtick(stmt, i + 1) if ch == "`" else None
    if end is not None:
        st.append_live(stmt[i:end], True)
        st.has_bt = st.has_bt or (ch == "`")
        return end, True
    st.append_char(stmt, i, True)
    return i + 1, True


def _step_dollar_quote(stmt: str, i: int, st: _TokState) -> Tuple[int, bool, bool]:
    """Consume $'...' or opening $\" of locale quote; return (next_idx, in_sq, in_dq)."""
    st.has_tok = st.quoted = True
    if stmt[i + 1] == '"':
        st.locale_q = True
        return i + 2, False, True
    nxt = scan_ansi_c_quote(stmt, i, st.cur)
    if nxt is None:
        raise ValueError("No closing quotation")
    return nxt, False, False


def _step_unquoted_expansion(stmt: str, i: int, st: _TokState) -> Optional[int]:
    """Consume atomic $(..), ${..}, $((..)), extglob, or `...` span if starting at i."""
    if st.unclosed_exp:
        end = None
    else:
        end, hit_eof = scan_atomic_with_eof(stmt, i)
        if hit_eof:
            st.unclosed_exp = True
    if end is None and stmt[i] == "`":
        end = scan_backtick(stmt, i + 1)
        if end is None:
            raise ValueError("No closing backtick")
        st.has_bt = True
    if end is not None:
        st.append_live(stmt[i:end])
        st.has_tok = True
    return end


def _step_unquoted_char(stmt: str, i: int, st: _TokState, tokens: List[ShellToken]) -> Tuple[int, bool, bool]:
    """Consume one unquoted unit; return (next_idx, in_sq, in_dq)."""
    ch = stmt[i]
    if ch == "\\":
        return st.step_escape(stmt, i, False), False, False
    if ch in ("'", '"'):
        st.has_tok = st.quoted = True
        return i + 1, (ch == "'"), (ch == '"')
    if stmt.startswith(("$'", '$"'), i):
        return _step_dollar_quote(stmt, i, st)
    if ch in " \t\r\n":
        st.flush(tokens)
        return i + 1, False, False
    if ch == "#" and not st.has_tok:
        nl = stmt.find("\n", i)
        return (len(stmt) if nl == -1 else nl), False, False
    exp_end = _step_unquoted_expansion(stmt, i, st)
    if exp_end is not None:
        return exp_end, False, False
    if ch in "<>&":
        op = next((o for o in _REDIR_OPS_BY_CH[ch] if stmt.startswith(o, i)), None)
        if op is not None:
            st.emit_redir(op, tokens)
            return i + len(op), False, False
    st.append_char(stmt, i)
    st.has_tok = True
    return i + 1, False, False


_UNCLOSED_SPECIAL_RE = re.compile(r"['\"\\$]")


def _finish_unclosed_tokens(
    stmt: str, i: int, in_sq: bool, in_dq: bool, st: _TokState, tokens: List[ShellToken],
) -> Tuple[List[ShellToken], bool]:
    """Validate remaining quotes/escapes after an unclosed expansion without allocating dead tokens."""
    escaped, length, start = False, len(stmt), i
    while i < length:
        if in_sq or in_dq or escaped:
            i, in_sq, in_dq, escaped, eof = _skip_quoted_span(stmt, i, in_sq, in_dq, escaped)
            if eof:
                break
            continue
        m = _UNCLOSED_SPECIAL_RE.search(stmt, i)
        if not m:
            break
        i = m.start()
        nxt, in_sq, in_dq, escaped = _enter_unquoted_quote(stmt, i, False)
        if nxt == -1:
            raise ValueError("No closing quotation")
        i = (i + 1) if nxt is None else nxt
    if escaped:
        raise ValueError("No closing quotation" if in_dq else "Trailing backslash")
    if in_sq or in_dq:
        raise ValueError("No closing quotation")
    st.cur.append(stmt[start:])
    st.flush(tokens)
    return tokens, True


def tokenize_shell_tokens_with_state(stmt: str) -> Tuple[List[ShellToken], bool]:
    """Tokenize single shell statement and return (tokens, saw_unclosed_expansion)."""
    tokens: List[ShellToken] = []
    st, in_sq, in_dq, i, length = _TokState(), False, False, 0, len(stmt)
    while i < length:
        if in_sq:
            in_sq = stmt[i] != "'"
            if in_sq:
                st.cur.append(stmt[i])
            i += 1
        elif in_dq:
            i, in_dq = _step_dq_char(stmt, i, st)
        else:
            i, in_sq, in_dq = _step_unquoted_char(stmt, i, st, tokens)
        if st.unclosed_exp:
            return _finish_unclosed_tokens(stmt, i, in_sq, in_dq, st, tokens)
    if in_sq or in_dq:
        raise ValueError("No closing quotation")
    st.flush(tokens)
    return tokens, False


def tokenize_shell_tokens(stmt: str) -> List[ShellToken]:
    """Tokenize single shell statement preserving quote provenance and unquoted redirections."""
    return tokenize_shell_tokens_with_state(stmt)[0]


def skip_redirection_at(tokens: List[str], idx: int) -> int:
    """Return index past unquoted redirection at tokens[idx] (including separate target)."""
    tok, n = (tokens[idx] if idx < len(tokens) else ""), len(tokens)
    if isinstance(tok, ShellToken):
        return min(n, idx + 2) if tok.is_redir else idx
    return min(n, idx + 2) if _REDIR_OP_ONLY_RE.match(tok) else (idx + 1 if _REDIR_WITH_TARGET_RE.match(tok) else idx)


def strip_attached_redir_at(tokens: List[str], idx: int) -> Tuple[str, int]:
    """Strip unquoted attached redirection on tokens[idx]; consume target if separate."""
    tok = tokens[idx]
    if isinstance(tok, ShellToken):
        return tok, idx + 1
    m = _ATTACHED_REDIR_RE.match(tok)
    return (m.group(1), (min(len(tokens), idx + 2) if not m.group(3) else idx + 1)) if m else (tok, idx + 1)


def strip_redirection_tokens(tokens: List[str]) -> List[str]:
    """Remove unquoted standalone/attached redirections and their targets."""
    out, idx = [], 0
    while idx < len(tokens):
        nxt = skip_redirection_at(tokens, idx)
        if nxt > idx:
            idx = nxt
        else:
            clean_tok, idx = strip_attached_redir_at(tokens, idx)
            out.append(clean_tok)
    return out


def strip_attached_redir(tok: str) -> str:
    """Strip trailing unquoted redirection suffix attached to a command/var token."""
    m = None if isinstance(tok, ShellToken) else _ATTACHED_REDIR_RE.match(tok)
    return m.group(1) if m else tok


def _extract_redir_pair_at(tokens: List[str], idx: int) -> Tuple[int, Optional[Tuple[str, str]]]:
    """Extract (next_idx, (op, target) or None) from redirection token at idx."""
    tok, n = tokens[idx], len(tokens)
    if isinstance(tok, ShellToken):
        m = _REDIR_EXTRACT_RE.match(tok) if tok.is_redir else None
        return (min(n, idx + 2), (m.group(1) if m else "", tokens[idx + 1] if idx + 1 < n else "")) if tok.is_redir else (idx + 1, None)
    m = _REDIR_EXTRACT_RE.match(tok) or _ATTACHED_REDIR_RE.match(tok)
    if not m:
        return idx + 1, None
    op, inline = (m.group(1), m.group(2)) if len(m.groups()) == 2 else (m.group(2), m.group(3))
    return (idx + 1, (op, inline)) if inline else (min(n, idx + 2), (op, tokens[idx + 1] if idx + 1 < n else ""))


def extract_output_redir_targets(tokens: List[str]) -> List[str]:
    """Extract all unquoted output redirection file targets (>, >>, &>, &>>, >|, <>)."""
    targets, idx = [], 0
    while idx < len(tokens):
        idx, pair = _extract_redir_pair_at(tokens, idx)
        if pair:
            op, tgt = pair
            bad_amp = tgt == "-" or tgt.isdigit() or tgt.startswith("&")
            if tgt and tgt != "/dev/null" and not (bad_amp if op == ">&" else (op not in _OUTPUT_REDIR_CORES or tgt.startswith(("&", ">&")))):
                targets.append(tgt)
    return targets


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


def has_real_heredoc(stmt: str) -> bool:
    """Return True if stmt contains a real << / <<- heredoc (excluding <<< here-strings)."""
    return any((m.start() == 0 or stmt[m.start() - 1] != "<") and not stmt.startswith("<<<", m.start()) for m in HEREDOC_RE.finditer(stmt))


def _skip_redirs_loop(tokens: List[str], idx: int) -> int:
    """Advance idx past zero or more consecutive unquoted redirections."""
    while idx < len(tokens):
        nxt = skip_redirection_at(tokens, idx)
        if nxt == idx:
            break
        idx = nxt
    return idx
