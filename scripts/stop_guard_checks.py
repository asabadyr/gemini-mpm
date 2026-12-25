"""Helper checks for Stop Guard dangling question-promise and Visible Self-Check enforcement."""
import re
from typing import Callable, List, Optional, Set, Tuple

_MD_BOLD_RE = re.compile(r"\*{2,}")
_MD_UNDER_BOLD_RE = re.compile(r"(?<!\w)__([^\s_](?:[^\n_]|_(?!_))*?)__(?!\w)")
_MD_ITALIC_STAR_RE = re.compile(r"(?<!\w)\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?!\w)")
_MD_ITALIC_UNDER_RE = re.compile(r"(?<!\w)_([^\s_](?:[^_\n]*?[^\s_])?)_(?!\w)")
_REAL_QMARK_RE = re.compile(r"\?(?=\s|$|[)\"'\u00bb])")
_ASKING_THEM_RE = re.compile(r"^(?:i['\u2019]m\s+)?asking\s+them\b", re.IGNORECASE)
_QUESTION_ANTECEDENT_RE = re.compile(r"\bquestions?\b", re.IGNORECASE)
DONE_RE = re.compile(r"(?:\b(?:заверш[её]н[аоы]?|закончен[аоы]?|выполнен[аоы]?|готово|одобрен[ао]?)\b|\bverdict\s*:\s*approve\b|\ball\s+(?:done|completed?|finished)\b|\b(?:task|work|wave|analysis|rollout|fix|audit|review)\s+(?:is\s+)?(?:completed?|finished|done|approved)\b)", re.IGNORECASE)
_FUTURE_PREFIX_RE = re.compile(r"(?:(?:^|\b)(?:буд(?:ет|ут|ем|ете|у|ешь)|стан(?:ет|ут)|было|(?:will|would|shall|to)\s+be)|['\u2019]ll\s+be)(?:\s+\w+){0,2}\s*$", re.IGNORECASE)
_RU_ADJ = r"(?:(?:ключев\w+|уточняющ\w+|важн\w+|коротк\w+|быстр\w+)\s+)*"
_RU_LEAD = r"(?:^|[.!?;\n\u2014,])\s*(?:(?:пожалуйста,?\s+|(?:перед|до|после)\s+\w+(?:\s+\w+){0,2},?\s+|(?:сначала|теперь|сейчас|затем|дальше|далее|поэтому|итак|для\s+начала),?\s+))?"
_RU_CORE = rf"ответьте(?:\s*,?\s*пожалуйста\s*,?)?\s+на\s+(?:(?:несколько|следующ\w+|эти|ключев\w+|ряд|пар[уа])\s+)?{_RU_ADJ}вопрос\w*|задам\s+(?:вам\s+)?(?:несколько|ряд|пар[уа])\s+{_RU_ADJ}вопрос\w*|задаю\s+(?:их|вопросы)\s+(?:сейчас|прямо\s+сейчас|ниже)|у\s+меня\s+(?:к\s+вам\s+)?(?:есть\s+)?(?:несколько|ряд|пар[уа])\s+{_RU_ADJ}вопрос\w*|нужно\s+уточнить\s+(?:следующее|(?:следующ(?:ие|их)|несколько|ключевые|пар[уа])\s+(?:параметр\w*|вопрос\w*|детал\w*|момент\w*|пункт\w*))"
_RU_TAIL = r"(?:\s+(?:ниже|выше|прямо\s+сейчас|сейчас|далее))?(?:(?:\s*[,;\u2014-]\s*|\s+)(?:чтобы\b[^.?!\n]{0,180}|(?:перед\s+тем\s+как|до\s+того\s+как|прежде\s+чем)\b[^.?!\n]{0,120}|когда\s+вс[её]\s+будет\s+готово\b[^.?!\n]{0,40}|и\s+(?:задача|работа|вс[её]|проект)\s+будет\s+(?:выполнен\w*|готов\w*|завершен\w*)|для\s+(?:подготовки(?!\s+к\b)|настройки|запуска|старта|фиксации|расч[её]та|выбора|продолжения|формирования|выдачи)\b[^.?!\n]{0,120}))?\s*[.!\u2026:]?\s*$"
_EN_QUANT, _EN_ADJ = r"(?:a\s+few|a\s+couple\s+of|several|some)", r"(?:(?:key|quick|clarifying|short|brief|important)\s+)*"
_EN_LEAD = r"(?:^|[.!?;\n\u2014,])\s*(?:(?:(?:before|after)\s+\w+(?:\s+\w+){0,2}|when\s+ready|first|next|now|then|to\s+(?:start|begin|proceed)),?\s+)?"
_EN_CORE = rf"(?:please\s+)?answer\s+(?:a\s+few|a\s+couple\s+of|the\s+following|these|several|some)\s+{_EN_ADJ}questions?\b|i\s+have\s+{_EN_QUANT}\s+{_EN_ADJ}questions?\b|let\s+me\s+ask(?:\s+you)?\s+{_EN_QUANT}\s+{_EN_ADJ}questions?\b|(?:i['\u2019]m\s+)?asking\s+(?:the\s+questions|them)\s+(?:now|right\s+now|below)\b|sending\s+the\s+questions\s+(?:now|right\s+now|below)\b"
_EN_TAIL = r"(?:\s+(?:below|above|first|now|right\s+now|here|please))?(?:(?:\s*[,;\u2014-]\s*|\s+)(?:before\s+(?:i|we|starting|proceeding|drafting|moving|continuing|running|generating|building|writing|finalizing|setting\s+up)\b[^.?!\n]{0,100}|to\s+(?:start|begin|proceed|continue|finalize|lock\s+down|confirm(?!\s+with\b)|clarify|scope|draft|prepare(?!\s+for\b)|set\s+up|configure|align)\b[^.?!\n]{0,120}|so\s+(?:i|we)\s+can\b[^.?!\n]{0,100}|for\s+(?:me|us)\s+to\b[^.?!\n]{0,80}|and\s+(?:it|this|that|we|everything|all|the\s+(?:task|work|project))(?:\s+will|['\u2019]ll)\s+be\s+(?:done|ready|finished|completed?)\b[^.?!\n]{0,40}|(?:once|when)\s+(?:you['\u2019]re|everything\s+is|all\s+is)?\s*ready\b[^.?!\n]{0,40}))?\s*[.!\u2026:]?\s*$"
_QUESTION_PROMISE_RE = re.compile(rf"(?:{_RU_LEAD}(?P<ru_core>{_RU_CORE}){_RU_TAIL}|{_EN_LEAD}(?P<en_core>{_EN_CORE}){_EN_TAIL})", re.IGNORECASE)

_SC_HANDLING_TOOLS: Set[str] = {"send_message", "post_message", "invoke_subagent", "swarm", "ask_question", "run_workflow"}
_SC_FENCE_RE = re.compile(r"(?m)^[ \t]*(?:(`{3,})[^`\n]*\n[\s\S]*?^[ \t]*\1`*[ \t]*$|(~{3,})[^\n]*\n[\s\S]*?^[ \t]*\2~*[ \t]*$)")
_SC_INLINE_RE = re.compile(r"`+[^`\n]*`+")
_SC_ATX_RE = re.compile(r"^[ \t]*(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_SC_BOLD_RE = re.compile(r"^[ \t]*(?:\*\*|__)(.+?)(?:\*\*|__)[ \t]*(?:\([^)\n]{1,40}\))?:?[ \t]*$")
_SC_TITLE_RE = re.compile(r"^(?:\d+[.)]\s+)?(?:[\w-]+\s+){0,2}visible\s+self[- ]check\b", re.IGNORECASE)
_SC_DISP_RE = re.compile(r"^(?:\d+[.)]\s+)?(?:(?:visible\s+)?self[- ]check\s+disposition|(?:ответ\s+по|разбор(?:\s+по)?)\s+(?:visible\s+)?self[- ]check)\b", re.IGNORECASE)
_SC_BT_TOK = r"`((?i:ACTION_REQUIRED|NEED_WORK|FIXED|DISMISSED|RESOLVED)|BLOCKED|(?i:blocked)|(?i:(?:status|статус)[ \t]*:[ \t]*blocked))`"
_SC_BT_CELL_RE = re.compile(r"(\|[ \t]*[*_]{0,3}(?:(?i:status|статус)[ \t]*:[ \t]*)?[*_]{0,3})" + _SC_BT_TOK)
_SC_BT_LINE_RE = re.compile(r"(?m)^([ \t]*(?:[-*+][ \t]+)?(?:[*_]{0,3}\d+[.)]?[*_]{0,3}[ \t]*)?(?:(?:status|статус)[ \t]*:[ \t]*|[*_]{0,3}[^|`\n:]{1,120}:[*_]{0,3}[ \t]*)?[*_]{0,3})" + _SC_BT_TOK)
_SC_SKIP_PRE_RE = re.compile(r"^(?:pass|ok|n/a|fixed|dismissed|resolved|note)$", re.IGNORECASE)
_SC_LABEL_RE = re.compile(r"(?:status|статус)[ \t]*:[ \t]*[*_]{0,3}$", re.IGNORECASE)
_SC_CLAUSE_RE = re.compile(r"[|;:\n.,\u2014\u2013()]")
_SC_NEG_PRE_RE = re.compile(r"(?:^|\b)(?:0|zero|no|none|not|without|never|neither|nor|нет|без|ни|не|ноль|отсутству\w*)(?:\s+\w+){0,2}\s*$", re.IGNORECASE)
_SC_NEG_POST_RE = re.compile(r"^[ \t]*(?:[:=][ \t]*(?:0(?![\d.])(?=[ \t]*(?:$|\n|[|;,.)\u2014\u2013]|items?\b|пункт\w*\b))|(?:none|n/a|nil|нет)\b)|\(\s*0\s*\))", re.IGNORECASE)
_SC_OPEN_RE = re.compile(r"(?i:\bACTION_REQUIRED\b)|\bBLOCKED\b|(?i:\b(?:status|статус)\s*:\s*blocked\b)")
_SC_OPEN_DISP_RE = re.compile(r"(?i:\b(?:ACTION_REQUIRED|NEED_WORK|still\s+open)\b|\b(?:status|статус)\s*:\s*(?:blocked|open|открыт[оа]?)\b|(?:^|[|;\n\u2014\u2013:]\s*)открыто\b)|\bBLOCKED\b")
_SC_BRK_NEG_RE = re.compile(r"\b(?:0|zero|no|none|not|never|haven['\u2019]t|hasn['\u2019]t|didn['\u2019]t|won['\u2019]t|before|until|нет|без|не)(?:\s+(?!(?:after|at|in|за|после|через)\b)[\w'\u2019/]+){0,3}\s*$", re.IGNORECASE)
_SC_RESOLVED_RE = re.compile(r"\b(?:fixed|dismissed|resolved|исправлен\w*|отклонен\w*|закрыт\w*|устранен\w*|решен\w*)\b", re.IGNORECASE)
_SC_BREAKER_RE = re.compile(r"(?<!\d)3/3(?!\d)|\bcircuit[- ]breaker\b|\bпредохранител\w*", re.IGNORECASE)
_SC_ESCALATE_RE = re.compile(r"\b(?:escalat\w*|operator|user|human|decision|override|waiv\w*|manual|stop|halt|pause|approve|confirm|choose|unblock|эскалац\w*|эскалир\w*|оператор\w*|пользовател\w*|решени\w*|подтверд\w*|выбор\w*|выберите|пауз\w*|останов\w*|вручную|разблокир\w*)\b", re.IGNORECASE)
_SC_REASON = (
    "Stop Guard: Visible Self-Check lists unresolved ACTION_REQUIRED/BLOCKED item(s) without delegation, "
    "a closing Self-Check Disposition (FIXED/DISMISSED/RESOLVED), or a 3/3 circuit-breaker escalation '?' "
    "to the operator. Resolve or delegate them now, emit a closing disposition, or escalate with a '?'."
)

def strip_md_emphasis(text: str) -> str:
    """Strip **, __, *, and _ emphasis markers without mangling snake_case."""
    cleaned = _MD_UNDER_BOLD_RE.sub(r"\1", _MD_BOLD_RE.sub("", text))
    return _MD_ITALIC_UNDER_RE.sub(r"\1", _MD_ITALIC_STAR_RE.sub(r"\1", cleaned))

def has_real_question_mark(text: str) -> bool:
    """Return True when text contains a prose '?' rather than query syntax like foo?bar."""
    return bool(_REAL_QMARK_RE.search(text))

def _active_clause_before(text: str, start: int, clause_split_re: re.Pattern) -> str:
    seg = text[max(0, start - 96) : start]
    last_sep = max((sep.end() for sep in clause_split_re.finditer(seg)), default=-1)
    return seg[last_sep:] if last_sep >= 0 else seg

def _last_valid_promise_pos(text: str, neg_prefix_re: re.Pattern, clause_split_re: re.Pattern) -> int:
    last_pos = -1
    for match in _QUESTION_PROMISE_RE.finditer(text):
        en_core = match.group("en_core")
        core_pos = match.start("ru_core") if match.group("ru_core") is not None else match.start("en_core")
        if en_core and _ASKING_THEM_RE.match(en_core) and not _QUESTION_ANTECEDENT_RE.search(text[:core_pos]):
            continue
        if neg_prefix_re.search(_active_clause_before(text, core_pos, clause_split_re)):
            continue
        last_pos = core_pos
    return last_pos

def _last_completed_pos(text: str, clause_split_re: re.Pattern) -> int:
    return max((m.start() for m in DONE_RE.finditer(text) if not _FUTURE_PREFIX_RE.search(_active_clause_before(text, m.start(), clause_split_re))), default=-1)

def has_dangling_question_promise(
    final_text: str, tools_in_turn: Set[str], strip_for_intent: Callable[[str], str],
    neg_prefix_re: re.Pattern, clause_split_re: re.Pattern,
) -> bool:
    """Return True when closing reply promises questions without ask_question or a real '?'."""
    if not final_text.strip() or "ask_question" in tools_in_turn:
        return False
    cleaned = strip_md_emphasis(strip_for_intent(final_text))
    if has_real_question_mark(cleaned):
        return False
    q_pos = _last_valid_promise_pos(cleaned, neg_prefix_re, clause_split_re)
    return q_pos >= max(0, len(cleaned) - 600) and q_pos > _last_completed_pos(cleaned, clause_split_re)

def _unwrap_bt(match: re.Match) -> str:
    prefix, token = match.group(1), match.group(2)
    label = re.sub(r"^[\s\-*+\d.)_]+|[:\s*_]+$", "", prefix)
    if _SC_SKIP_PRE_RE.fullmatch(label) or (token.lower() == "blocked" and token != "BLOCKED" and not _SC_LABEL_RE.search(prefix)):
        return match.group(0)
    return f"{prefix}{token}"

def _clean_sc(section_text: str) -> str:
    unwrapped = _SC_BT_LINE_RE.sub(_unwrap_bt, _SC_BT_CELL_RE.sub(_unwrap_bt, section_text))
    return strip_md_emphasis(_SC_INLINE_RE.sub(" ", unwrapped))

def _parse_sc_sections(unfenced: str) -> Tuple[str, str]:
    lines = unfenced.splitlines()
    headings: List[Tuple[int, int, str]] = []
    for idx, line in enumerate(lines):
        clean = _SC_INLINE_RE.sub(" ", line)
        m = _SC_ATX_RE.match(clean) or _SC_BOLD_RE.match(clean)
        if m:
            txt = strip_md_emphasis(m.group(2) if m.re is _SC_ATX_RE else m.group(1)).strip()
            lvl = len(m.group(1)) if m.re is _SC_ATX_RE else (6 if _SC_TITLE_RE.search(txt) or _SC_DISP_RE.search(txt) else 7)
            headings.append((idx, lvl, txt))
    sc_pos = max((i for i, (_, _, t) in enumerate(headings) if _SC_TITLE_RE.search(t) and not _SC_DISP_RE.search(t)), default=-1)
    if sc_pos < 0:
        return "", ""
    sc_line, sc_lvl, _ = headings[sc_pos]
    sc_end = next((ln for ln, lv, t in headings[sc_pos + 1 :] if lv <= sc_lvl or _SC_DISP_RE.search(t)), len(lines))
    disp_pos = max((i for i in range(sc_pos + 1, len(headings)) if _SC_DISP_RE.search(headings[i][2])), default=-1)
    if disp_pos < 0:
        return "\n".join(lines[sc_line:sc_end]), ""
    d_line, d_lvl, _ = headings[disp_pos]
    d_end = next((ln for ln, lv, _ in headings[disp_pos + 1 :] if lv <= d_lvl), len(lines))
    return "\n".join(lines[sc_line:sc_end]), "\n".join(lines[d_line:d_end])

def _has_open_status(cleaned: str, pattern: re.Pattern) -> bool:
    return any(
        not _SC_NEG_PRE_RE.search(_active_clause_before(cleaned, m.start(), _SC_CLAUSE_RE))
        and not _SC_NEG_POST_RE.match(cleaned[m.end() : m.end() + 40])
        for m in pattern.finditer(cleaned)
    )
def _has_breaker_escalation(intent_text: str) -> bool:
    if not has_real_question_mark(intent_text):
        return False
    b_spans = [(m.start(), m.end()) for m in _SC_BREAKER_RE.finditer(intent_text) if not _SC_BRK_NEG_RE.search(_active_clause_before(intent_text, m.start(), _SC_CLAUSE_RE))]
    e_spans = [(m.start(), m.end()) for m in _SC_ESCALATE_RE.finditer(intent_text)]
    return any(bs - ee <= 160 and es - be <= 160 for bs, be in b_spans for es, ee in e_spans)
def check_unresolved_self_check(final_text: str, tools_in_turn: Set[str], strip_for_intent: Callable[[str], str]) -> Optional[str]:
    """Return continuation reason when Visible Self-Check has unresolved ACTION_REQUIRED/BLOCKED items."""
    if not final_text.strip() or (tools_in_turn & _SC_HANDLING_TOOLS):
        return None
    unfenced = _SC_FENCE_RE.sub("\n", final_text)
    sc_text, disp_text = _parse_sc_sections(unfenced)
    if not sc_text or not _has_open_status(_clean_sc(sc_text), _SC_OPEN_RE):
        return None
    disp_clean = _clean_sc(disp_text) if disp_text else ""
    if (disp_clean and not _has_open_status(disp_clean, _SC_OPEN_DISP_RE) and _SC_RESOLVED_RE.search(disp_clean)) or _has_breaker_escalation(strip_md_emphasis(strip_for_intent(unfenced))):
        return None
    return _SC_REASON
