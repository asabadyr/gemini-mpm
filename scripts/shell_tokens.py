#!/usr/bin/env python3
"""Quote-aware shell statement splitting, tokenization, and redirection helpers (Python >=3.8 stdlib)."""

import re
from typing import List, Optional, Tuple

COMMENT_BOUNDARY_CHARS = set(" \t\r\n;|&({")
_HEREDOC_WORD_PAT = r"(?:'[^'\n]*'|\"(?:\\.|[^\"\\\n])*\"|\\[^\r\n]|[A-Za-z0-9_.-])+"
HEREDOC_RE = re.compile(rf"<<(?:(-)[ \t]*|(?![-])[ \t]*)({_HEREDOC_WORD_PAT})")
_HEREDOC_SEG_RE = re.compile(r"'([^'\n]*)'|\"((?:\\.|[^\"\\\n])*)\"|\\([^\r\n])")
_HEREDOC_DQ_ESC_RE = re.compile(r'\\(["\\$`])')
_ANSI_C_ESCAPES = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?"}
_ANSI_C_ESC_RE = re.compile(r"([0-7]{1,3}|x[0-9a-fA-F]{1,2}|u[0-9a-fA-F]{1,4}|U[0-9a-fA-F]{1,8}|c[^\n'])")
_REDIR_OP_PAT = r"(?:<<<|<<-|&>>|<<|>>|<>|>\||>&|<&|&>|[<>])"
_REDIR_OPS = ("<<<", "<<-", "&>>", "<<", ">>", "<>", ">|", ">&", "<&", "&>", ">", "<")
_REDIR_OP_ONLY_RE = re.compile(rf"^(?:[0-9]+|\{{[A-Za-z_][A-Za-z0-9_]*\}})?{_REDIR_OP_PAT}$")
_REDIR_WITH_TARGET_RE = re.compile(rf"^(?:[0-9]+|\{{[A-Za-z_][A-Za-z0-9_]*\}})?{_REDIR_OP_PAT}.+$")
_REDIR_EXTRACT_RE = re.compile(rf"^(?:[0-9]+|\{{[A-Za-z_][A-Za-z0-9_]*\}})?({_REDIR_OP_PAT})(.*)$", re.DOTALL)
_ATTACHED_REDIR_RE = re.compile(rf"^([^<>]+?)({_REDIR_OP_PAT})(.*)$", re.DOTALL)
_FD_VAR_RE = re.compile(r"^\{[A-Za-z_][A-Za-z0-9_]*\}$")
_OUTPUT_REDIR_CORES = {">", ">>", ">|", "<>", "&>", "&>>"}
_TWO_CHAR_SEPS, _GROUP_OPS, _CONT_OPS = ("&&", "||", "|&"), ("(", ")", "{", "}"), ("&&", "||", "|", "|&")
_BRACE_PREFIX_KWS = {"if", "elif", "then", "else", "do", "while", "until", "!"}
_VAR_STARTERS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_@*#?$!0123456789-")


class ShellToken(str):
    """String token annotated with unquoted redirection and quote-provenance flags."""

    __slots__ = ("is_redir", "has_quotes", "live_dollars", "has_locale_quote", "has_backticks", "dq_dollars")

    def __new__(cls, text: str, is_redir: bool = False, has_quotes: bool = False, live_dollars: Tuple[int, ...] = (), has_locale_quote: bool = False, has_backticks: bool = False, dq_dollars: Tuple[int, ...] = ()) -> "ShellToken":
        obj = super().__new__(cls, text)
        obj.is_redir, obj.has_quotes, obj.live_dollars = is_redir, has_quotes, live_dollars
        obj.has_locale_quote, obj.has_backticks, obj.dq_dollars = has_locale_quote, has_backticks, dq_dollars
        return obj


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


def _step_quote_or_ansi_c(s: str, idx: int, in_sq: bool, in_dq: bool, escaped: bool) -> Tuple[Optional[int], bool, bool, bool]:
    """Advance past $'...' or quote/escape char; returns (next_idx_or_neg1_eof_or_None, in_sq, in_dq, escaped)."""
    if not escaped and not in_sq and not in_dq and s.startswith("$'", idx):
        end = scan_ansi_c_quote(s, idx)
        return (-1 if end is None else end), False, False, False
    consumed, in_sq, in_dq, escaped = advance_quote_state(s[idx], in_sq, in_dq, escaped)
    return (idx + 1 if (consumed or in_sq or in_dq) else None), in_sq, in_dq, escaped


def find_arith_close(stmt: str, start: int) -> Tuple[int, Optional[bool]]:
    """Scan inside (( ... )) until )). Returns (end_idx, True=closed, False=not-arith, None=EOF)."""
    depth, in_sq, in_dq, escaped, idx, length = 0, False, False, False, start, len(stmt)
    while idx < length:
        nxt, in_sq, in_dq, escaped = _step_quote_or_ansi_c(stmt, idx, in_sq, in_dq, escaped)
        if nxt is not None:
            if nxt < 0:
                return length, None
            idx = nxt
            continue
        ch = stmt[idx]
        if ch == "(":
            depth += 1
        elif ch == ")" and depth == 0:
            return (idx, True) if stmt.startswith("))", idx) else (idx, False)
        elif ch == ")":
            depth -= 1
        idx += 1
    return length, None


def scan_balanced_pair(cmd_str: str, start: int, open_ch: str, close_ch: str) -> Optional[int]:
    """Scan balanced open_ch..close_ch starting after opener, respecting quotes/escapes."""
    depth, in_sq, in_dq, escaped, idx, length = 1, False, False, False, start, len(cmd_str)
    while idx < length:
        nxt, in_sq, in_dq, escaped = _step_quote_or_ansi_c(cmd_str, idx, in_sq, in_dq, escaped)
        if nxt is not None:
            if nxt < 0:
                return None
            idx = nxt
            continue
        if cmd_str[idx] in (open_ch, close_ch):
            depth += 1 if cmd_str[idx] == open_ch else -1
            if depth == 0:
                return idx + 1
        idx += 1
    return None


def scan_atomic_expansion(cmd_str: str, i: int) -> Optional[int]:
    """Return end index for atomic $((..)), $(..), ${..}, <(..), >(..), ((..)), or extglob."""
    if cmd_str.startswith("$((", i):
        end, closed = find_arith_close(cmd_str, i + 3)
        return (end + 2) if closed else scan_balanced_pair(cmd_str, i + 2, "(", ")")
    if cmd_str.startswith(("$(", "<(", ">("), i) and (cmd_str[i] == "$" or i == 0 or cmd_str[i - 1] not in "<>"):
        return scan_balanced_pair(cmd_str, i + 2, "(", ")")
    if cmd_str.startswith("${", i):
        return scan_balanced_pair(cmd_str, i + 2, "{", "}")
    if cmd_str.startswith("((", i):
        end, closed = find_arith_close(cmd_str, i + 2)
        return (end + 2) if closed else None
    if cmd_str[i] == "(" and i >= 2 and cmd_str[i - 1] in "@?*+" and cmd_str[i - 2] not in " \t\r\n;|&({=<>!":
        return scan_balanced_pair(cmd_str, i + 1, "(", ")")
    return None


def _read_one_heredoc(cmd_str: str, pos: int, delim: str, strip_tabs: bool) -> Tuple[str, int]:
    """Read lines from pos until matching heredoc delimiter line."""
    lines, length = [], len(cmd_str)
    while pos < length:
        nl = cmd_str.find("\n", pos)
        line, pos = (cmd_str[pos:], length) if nl == -1 else (cmd_str[pos:nl], nl + 1)
        norm = line.rstrip("\r").lstrip("\t") if strip_tabs else line.rstrip("\r")
        if norm == delim:
            break
        lines.append(line + "\n")
    return "".join(lines), pos


def _unquote_heredoc_delim(raw: str) -> str:
    """Strip POSIX shell quotes and backslash escapes from a heredoc delimiter word."""
    return _HEREDOC_SEG_RE.sub(lambda m: m.group(1) if m.group(1) is not None else (_HEREDOC_DQ_ESC_RE.sub(r"\1", m.group(2)) if m.group(2) is not None else m.group(3)), raw)


def _try_queue_heredoc(cmd_str: str, i: int, stmt_idx: int, pending: List[Tuple[int, str, bool]]) -> Optional[Tuple[str, int]]:
    """Queue a heredoc delimiter when cmd_str[i:] starts a closed <<DELIM block."""
    m = HEREDOC_RE.match(cmd_str, i) if not (cmd_str.startswith("<<<", i) or (i > 0 and cmd_str[i - 1] == "<")) else None
    if not m:
        return None
    delim = _unquote_heredoc_delim(m.group(2))
    eol, ptab = cmd_str.find("\n", m.end()), (r"\t*" if m.group(1) else "")
    if eol == -1 or not delim or not re.search(rf"(?m)^{ptab}{re.escape(delim)}[ \t]*\r?$", cmd_str[eol + 1 :]):
        return None
    pending.append((stmt_idx, delim, bool(m.group(1))))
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


def _attach_heredocs(cmd_str: str, pos: int, pending: List[Tuple[int, str, bool]], statements: List[Tuple[str, str, str]]) -> int:
    """Consume heredoc bodies after a newline and attach them to queued statements."""
    for idx, delim, strip_tabs in pending:
        btxt, pos = _read_one_heredoc(cmd_str, pos, delim, strip_tabs)
        if 0 <= idx < len(statements):
            ps, pb, pop = statements[idx]
            statements[idx] = (ps, f"{pb}{btxt}" if pb else btxt, pop)
    pending.clear()
    return pos


def _advance_unquoted(cmd_str: str, i: int, current: List[str], statements: List[Tuple[str, str, str]], pending: List[Tuple[int, str, bool]], brace_depth: int) -> Tuple[Optional[int], int]:
    """Handle comments, atomic spans, heredocs, group boundaries, and statement separators."""
    if cmd_str[i] == "#" and (i == 0 or cmd_str[i - 1] in COMMENT_BOUNDARY_CHARS):
        nl = cmd_str.find("\n", i)
        return (len(cmd_str) if nl == -1 else nl), brace_depth
    if cmd_str.startswith("$'", i):
        end = scan_ansi_c_quote(cmd_str, i)
        current.append(cmd_str[i:] if end is None else cmd_str[i:end])
        return (len(cmd_str) if end is None else end), brace_depth
    atom_end = scan_atomic_expansion(cmd_str, i)
    if atom_end is not None:
        current.append(cmd_str[i:atom_end])
        return atom_end, brace_depth
    if cmd_str.startswith("<<", i):
        hd = _try_queue_heredoc(cmd_str, i, len(statements), pending)
        if hd:
            current.append(hd[0])
            return hd[1], brace_depth
    grp_step, brace_depth = _handle_group_char(cmd_str, i, current, statements, brace_depth)
    if grp_step is not None:
        return grp_step, brace_depth
    width, op = _separator_at(cmd_str, i)
    if not width:
        return None, brace_depth
    _emit_group_or_sep(current, statements, op)
    return (_attach_heredocs(cmd_str, i + 1, pending, statements) if (op == "\n" and pending) else i + width), brace_depth


def parse_shell_statements_with_ops(cmd_str: str) -> List[Tuple[str, str, str]]:
    """Parse shell command into (statement, heredoc_body, separator) tuples outside quotes."""
    statements, current, pending = [], [], []
    in_sq = in_dq = escaped = False
    i, length, brace_depth = 0, len(cmd_str), 0
    while i < length:
        ch = cmd_str[i]
        lc_end = None if (escaped or in_sq) else _skip_line_cont(cmd_str, i)
        if lc_end is not None:
            i = lc_end
            continue
        if not escaped and not in_sq and not in_dq:
            step, brace_depth = _advance_unquoted(cmd_str, i, current, statements, pending, brace_depth)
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


def scan_backtick(stmt: str, start: int) -> Optional[int]:
    """Scan past unescaped backtick command substitution starting after opening '`'."""
    idx, length = start, len(stmt)
    while idx < length:
        if stmt[idx] == "\\" and idx + 1 < length:
            idx += 2
            continue
        if stmt[idx] == "`":
            return idx + 1
        idx += 1
    return None


class _TokState:
    """Mutable word accumulator and quote-provenance state for tokenize_shell_tokens."""

    __slots__ = ("cur", "live_d", "dq_d", "has_tok", "quoted", "locale_q", "has_bt")

    def __init__(self) -> None:
        self.cur, self.live_d, self.dq_d = [], [], []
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
        lc_end = _skip_line_cont(stmt, i)
        if lc_end is not None:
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
            while True:
                lc_end = _skip_line_cont(stmt, j)
                if lc_end is None:
                    break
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
    end = scan_atomic_expansion(stmt, i) if stmt.startswith(("$(", "${"), i) else (scan_backtick(stmt, i + 1) if ch == "`" else None)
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
    end = scan_atomic_expansion(stmt, i)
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
    op = next((o for o in _REDIR_OPS if stmt.startswith(o, i)), None)
    if op is not None:
        st.emit_redir(op, tokens)
        return i + len(op), False, False
    st.append_char(stmt, i)
    st.has_tok = True
    return i + 1, False, False


def tokenize_shell_tokens(stmt: str) -> List[ShellToken]:
    """Tokenize single shell statement preserving quote provenance and unquoted redirections."""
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
    if in_sq or in_dq:
        raise ValueError("No closing quotation")
    st.flush(tokens)
    return tokens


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
