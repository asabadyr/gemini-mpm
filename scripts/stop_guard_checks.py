"""Helper checks for non-/swarm Stop Guard dangling question-promise detection (stdlib-only)."""

import re
from typing import Callable, Set

_MD_BOLD_RE = re.compile(r"\*{2,}")
_MD_UNDER_BOLD_RE = re.compile(r"(?<!\w)__([^\s_](?:[^\n_]|_(?!_))*?)__(?!\w)")
_MD_ITALIC_STAR_RE = re.compile(r"(?<!\w)\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?!\w)")
_MD_ITALIC_UNDER_RE = re.compile(r"(?<!\w)_([^\s_](?:[^_\n]*?[^\s_])?)_(?!\w)")
_REAL_QMARK_RE = re.compile(r"\?(?=\s|$|[)\"'\u00bb])")
_ASKING_THEM_RE = re.compile(r"^(?:i['\u2019]m\s+)?asking\s+them\b", re.IGNORECASE)
_QUESTION_ANTECEDENT_RE = re.compile(r"\bquestions?\b", re.IGNORECASE)

DONE_RE = re.compile(
    r"(?:\b(?:заверш[её]н[аоы]?|закончен[аоы]?|выполнен[аоы]?|готово|одобрен[ао]?)\b|"
    r"\bverdict\s*:\s*approve\b|\ball\s+(?:done|completed?|finished)\b|"
    r"\b(?:task|work|wave|analysis|rollout|fix|audit|review)\s+(?:is\s+)?(?:completed?|finished|done|approved)\b)",
    re.IGNORECASE,
)
_FUTURE_PREFIX_RE = re.compile(
    r"(?:(?:^|\b)(?:буд(?:ет|ут|ем|ете|у|ешь)|стан(?:ет|ут)|было|(?:will|would|shall|to)\s+be)|['\u2019]ll\s+be)"
    r"(?:\s+\w+){0,2}\s*$",
    re.IGNORECASE,
)

_RU_QUANT = r"(?:несколько|следующ\w+|эти|ключев\w+|ряд|пар[уа])"
_RU_ADJ = r"(?:(?:ключев\w+|уточняющ\w+|важн\w+|коротк\w+|быстр\w+)\s+)*"
_RU_LEAD = (
    r"(?:^|[.!?;\n\u2014,])\s*"
    r"(?:(?:пожалуйста,?\s+"
    r"|(?:перед|до|после)\s+\w+(?:\s+\w+){0,2},?\s+"
    r"|(?:сначала|теперь|сейчас|затем|дальше|далее|поэтому|итак|для\s+начала),?\s+))?"
)
_RU_CORE = (
    r"ответьте(?:\s*,?\s*пожалуйста\s*,?)?\s+на\s+"
    + rf"(?:{_RU_QUANT}\s+)?{_RU_ADJ}вопрос\w*"
    + r"|задам\s+(?:вам\s+)?(?:несколько|ряд|пар[уа])\s+"
    + rf"{_RU_ADJ}вопрос\w*"
    + r"|задаю\s+(?:их|вопросы)\s+(?:сейчас|прямо\s+сейчас|ниже)"
    + r"|у\s+меня\s+(?:к\s+вам\s+)?(?:есть\s+)?(?:несколько|ряд|пар[уа])\s+"
    + rf"{_RU_ADJ}вопрос\w*"
    + r"|нужно\s+уточнить\s+(?:следующее|"
    r"(?:следующ(?:ие|их)|несколько|ключевые|пар[уа])\s+"
    r"(?:параметр\w*|вопрос\w*|детал\w*|момент\w*|пункт\w*))"
)
_RU_TAIL = (
    r"(?:\s+(?:ниже|выше|прямо\s+сейчас|сейчас|далее))?"
    r"(?:(?:\s*[,;\u2014-]\s*|\s+)"
    r"(?:чтобы\b[^.?!\n]{0,180}"
    r"|(?:перед\s+тем\s+как|до\s+того\s+как|прежде\s+чем)\b[^.?!\n]{0,120}"
    r"|когда\s+вс[её]\s+будет\s+готово\b[^.?!\n]{0,40}"
    r"|и\s+(?:задача|работа|вс[её]|проект)\s+будет\s+(?:выполнен\w*|готов\w*|завершен\w*)"
    r"|для\s+(?:подготовки(?!\s+к\b)|настройки|запуска|старта|фиксации|расч[её]та|"
    r"выбора|продолжения|формирования|выдачи)\b[^.?!\n]{0,120}))?"
    r"\s*[.!\u2026:]?\s*$"
)

_EN_QUANT = r"(?:a\s+few|a\s+couple\s+of|several|some)"
_EN_ADJ = r"(?:(?:key|quick|clarifying|short|brief|important)\s+)*"
_EN_LEAD = (
    r"(?:^|[.!?;\n\u2014,])\s*"
    r"(?:(?:(?:before|after)\s+\w+(?:\s+\w+){0,2}|when\s+ready|first|next|now|then|to\s+(?:start|begin|proceed)),?\s+)?"
)
_EN_CORE = (
    r"(?:please\s+)?answer\s+"
    + rf"(?:a\s+few|a\s+couple\s+of|the\s+following|these|several|some)\s+{_EN_ADJ}questions?\b"
    + rf"|i\s+have\s+{_EN_QUANT}\s+{_EN_ADJ}questions?\b"
    + rf"|let\s+me\s+ask(?:\s+you)?\s+{_EN_QUANT}\s+{_EN_ADJ}questions?\b"
    + r"|(?:i['\u2019]m\s+)?asking\s+(?:the\s+questions|them)\s+(?:now|right\s+now|below)\b"
    + r"|sending\s+the\s+questions\s+(?:now|right\s+now|below)\b"
)
_EN_TAIL = (
    r"(?:\s+(?:below|above|first|now|right\s+now|here|please))?"
    r"(?:(?:\s*[,;\u2014-]\s*|\s+)"
    r"(?:before\s+(?:i|we|starting|proceeding|drafting|moving|continuing|"
    r"running|generating|building|writing|finalizing|setting\s+up)\b[^.?!\n]{0,100}"
    r"|to\s+(?:start|begin|proceed|continue|finalize|lock\s+down|confirm(?!\s+with\b)|"
    r"clarify|scope|draft|prepare(?!\s+for\b)|set\s+up|configure|align)\b[^.?!\n]{0,120}"
    r"|so\s+(?:i|we)\s+can\b[^.?!\n]{0,100}"
    r"|for\s+(?:me|us)\s+to\b[^.?!\n]{0,80}"
    r"|and\s+(?:it|this|that|we|everything|all|the\s+(?:task|work|project))"
    r"(?:\s+will|['\u2019]ll)\s+be\s+(?:done|ready|finished|completed?)\b[^.?!\n]{0,40}"
    r"|(?:once|when)\s+(?:you['\u2019]re|everything\s+is|all\s+is)?\s*ready\b[^.?!\n]{0,40}))?"
    r"\s*[.!\u2026:]?\s*$"
)

_QUESTION_PROMISE_RE = re.compile(
    rf"(?:{_RU_LEAD}(?P<ru_core>{_RU_CORE}){_RU_TAIL}"
    rf"|{_EN_LEAD}(?P<en_core>{_EN_CORE}){_EN_TAIL})",
    re.IGNORECASE,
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
    last_sep = -1
    for sep in clause_split_re.finditer(seg):
        last_sep = sep.end()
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
    last_pos = -1
    for match in DONE_RE.finditer(text):
        if _FUTURE_PREFIX_RE.search(_active_clause_before(text, match.start(), clause_split_re)):
            continue
        last_pos = match.start()
    return last_pos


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
