/**
 * Visible Self-Check detector aligned with rules/03 §2.1 and stop_guard_checks.py.
 * Pure read-only analysis: returns only { open, cycle, hasHeading, resolvedStandalone }.
 */
const MD_BOLD_RE = /\*{2,}/g;
const MD_UNDER_BOLD_RE = /(?<![\p{L}\p{N}_])__([^\s_](?:[^\n_]|_(?!_))*?)__(?![\p{L}\p{N}_])/gu;
const MD_ITALIC_STAR_RE = /(?<![\p{L}\p{N}_])\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?![\p{L}\p{N}_])/gu;
const MD_ITALIC_UNDER_RE = /(?<![\p{L}\p{N}_])_([^\s_](?:[^_\n]*?[^\s_])?)_(?![\p{L}\p{N}_])/gu;
const REAL_QMARK_RE = /\?(?=\s|$|[)"'»])/;
const INLINE_BT_RE = /`+[^`\n]*`+/g;
const FENCE_OPEN_RE = /^[ \t]*(`{3,}|~{3,})/;
const ATX_RE = /^[ \t]*(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$/;
const BOLD_HEAD_RE = /^[ \t]*(?:\*\*|__)(.+?)(?:\*\*|__)[ \t]*(?:\([^)\n]{1,40}\))?:?[ \t]*$/;
const TITLE_RE = /^(?:\d+[.)]\s+)?(?:[\p{L}\p{N}_-]+\s+){0,2}visible\s+self[- ]check(?![\p{L}\p{N}_])/iu;
const DISP_RE = /^(?:\d+[.)]\s+)?(?:(?:visible\s+)?self[- ]check\s+disposition|(?:ответ\s+по|разбор(?:\s+по)?)\s+(?:visible\s+)?self[- ]check)(?![\p{L}\p{N}_])/iu;
const BT_TOKEN_SRC = '`((?:ACTION_REQUIRED|NEED_WORK|FIXED|DISMISSED|RESOLVED)|(?:action_required|need_work|fixed|dismissed|resolved)|BLOCKED|blocked|(?:status|статус)[ \\t]*:[ \\t]*blocked)`';
const BT_CELL_RE = new RegExp(`(\\|[ \\t]*[*_]{0,3}(?:(?:status|статус)[ \\t]*:[ \\t]*)?[*_]{0,3})${BT_TOKEN_SRC}`, 'giu');
const BT_LINE_RE = new RegExp(`^([ \\t]*(?:[-*+][ \\t]+)?(?:[*_]{0,3}\\d+[.)]?[*_]{0,3}[ \\t]*)?(?:(?:status|статус)[ \\t]*:[ \\t]*|[*_]{0,3}[^|\`\\n:]{1,120}:[*_]{0,3}[ \\t]*)?[*_]{0,3})${BT_TOKEN_SRC}`, 'gimu');
const SKIP_PRE_RE = /^(?:pass|ok|n\/a|fixed|dismissed|resolved|note)$/i;
const LABEL_STATUS_RE = /(?:status|статус)[ \t]*:[ \t]*[*_]{0,3}$/iu;
const CLAUSE_SPLIT_RE = /[|;:\n.,—–()]/g;
const NEG_PRE_RE = /(?:^|[^\p{L}\p{N}_])(?:0|zero|no|none|not|without|never|neither|nor|нет|без|ни|не|ноль|отсутству[\p{L}\p{N}_]*)(?:\s+[\p{L}\p{N}_]+){0,2}\s*$/iu;
const NEG_POST_RE = /^[ \t]*(?:[:=][ \t]*(?:0(?![\d.])(?=[ \t]*(?:$|\n|[|;,.)—–]|items?(?![\p{L}\p{N}_])|пункт[\p{L}\p{N}_]*))|(?:none|n\/a|nil|нет)(?![\p{L}\p{N}_]))|\(\s*0\s*\))/iu;
const BRK_NEG_RE = /(?:^|[^\p{L}\p{N}_])(?:0|zero|no|none|not|never|haven['’]t|hasn['’]t|didn['’]t|won['’]t|before|until|нет|без|не)(?:\s+(?!(?:after|at|in|за|после|через)(?![\p{L}\p{N}_]))[\p{L}\p{N}_'’/]+){0,3}\s*$/iu;
const RESOLVED_RE = /(?:^|[^\p{L}\p{N}_])(?:fixed|dismissed|resolved|исправлен[\p{L}\p{N}_]*|отклонен[\p{L}\p{N}_]*|закрыт[\p{L}\p{N}_]*|устранен[\p{L}\p{N}_]*|решен[\p{L}\p{N}_]*)(?![\p{L}\p{N}_])/iu;
const BREAKER_RE = /(?<!\d)3\/3(?!\d)|(?:^|[^\p{L}\p{N}_])(?:circuit[- ]breaker|предохранител[\p{L}\p{N}_]*)/giu;
const ESCALATE_RE = /(?:^|[^\p{L}\p{N}_])(?:escalat[\p{L}\p{N}_]*|operator|user|human|decision|override|waiv[\p{L}\p{N}_]*|manual|stop|halt|pause|approve|confirm|choose|unblock|эскалац[\p{L}\p{N}_]*|эскалир[\p{L}\p{N}_]*|оператор[\p{L}\p{N}_]*|пользовател[\p{L}\p{N}_]*|решени[\p{L}\p{N}_]*|подтверд[\p{L}\p{N}_]*|выбор[\p{L}\p{N}_]*|выберите|пауз[\p{L}\p{N}_]*|останов[\p{L}\p{N}_]*|вручную|разблокир[\p{L}\p{N}_]*)(?![\p{L}\p{N}_])/giu;
const OPEN_SC_PATTERNS = [/(?<![\p{L}\p{N}_])ACTION_REQUIRED(?![\p{L}\p{N}_])/giu, /(?<![\p{L}\p{N}_])BLOCKED(?![\p{L}\p{N}_])/gu, /(?<![\p{L}\p{N}_])(?:status|статус)\s*:\s*blocked(?![\p{L}\p{N}_])/giu];
const OPEN_DISP_PATTERNS = [...OPEN_SC_PATTERNS, /(?<![\p{L}\p{N}_])(?:NEED_WORK|still\s+open)(?![\p{L}\p{N}_])/giu, /(?<![\p{L}\p{N}_])(?:status|статус)\s*:\s*(?:open|открыт[оа]?)(?![\p{L}\p{N}_])/giu, /(?:^|[|;\n—–:]\s*)открыто(?![\p{L}\p{N}_])/giu];
const CYCLE_LABELED_RE = /\b(?:cycle|round|retry|iter(?:ation)?|attempt)\s*[:#]?\s*([1-9]\d?\/[1-9]\d?)\b/i;
const CYCLE_PLAIN_RE = /\(([1-9]\d?\/[1-9]\d?)\)|(?<!\d)([1-3]\/3)(?!\d)/;

/** Strip closed fenced code blocks (``` / ~~~) in linear time. */
function stripFences(text) {
  const out = [];
  let fenceChar = '', fenceLen = 0, buffered = [];
  for (const line of text.split('\n')) {
    if (!fenceChar) {
      const open = FENCE_OPEN_RE.exec(line);
      if (open && (open[1][0] !== '`' || !line.slice(open[0].length).includes('`'))) {
        fenceChar = open[1][0];
        fenceLen = open[1].length;
        buffered = [line];
      } else out.push(line);
      continue;
    }
    buffered.push(line);
    if (new RegExp(`^[ \\t]*${fenceChar}{${fenceLen},}[ \\t]*$`).test(line)) {
      out.push('');
      fenceChar = '';
      fenceLen = 0;
      buffered = [];
    }
  }
  if (fenceChar) out.push(...buffered);
  return out.join('\n');
}

const stripMdEmphasis = (text) => text.replace(MD_BOLD_RE, '').replace(MD_UNDER_BOLD_RE, '$1').replace(MD_ITALIC_STAR_RE, '$1').replace(MD_ITALIC_UNDER_RE, '$1');

function unwrapBacktickToken(match, prefix, token) {
  const label = prefix.replace(/^[\s\-*+\d.)_]+|[:\s*_]+$/g, '');
  if (SKIP_PRE_RE.test(label) || (token.toLowerCase() === 'blocked' && token !== 'BLOCKED' && !LABEL_STATUS_RE.test(prefix))) return match;
  return `${prefix}${token}`;
}

const cleanSelfCheckText = (text) => stripMdEmphasis(text.replace(BT_CELL_RE, unwrapBacktickToken).replace(BT_LINE_RE, unwrapBacktickToken).replace(INLINE_BT_RE, ' '));

function parseHeadings(lines) {
  const headings = [];
  for (let idx = 0; idx < lines.length; idx += 1) {
    const clean = lines[idx].replace(INLINE_BT_RE, ' ');
    const atx = ATX_RE.exec(clean);
    const m = atx || BOLD_HEAD_RE.exec(clean);
    if (!m) continue;
    const txt = stripMdEmphasis(atx ? m[2] : m[1]).trim();
    const lvl = atx ? m[1].length : (TITLE_RE.test(txt) || DISP_RE.test(txt) ? 6 : 7);
    headings.push({ idx, lvl, txt });
  }
  return headings;
}

function parseSections(unfenced) {
  const lines = unfenced.split('\n');
  const headings = parseHeadings(lines);
  let scPos = -1, lastDisp = -1;
  for (let i = 0; i < headings.length; i += 1) {
    if (TITLE_RE.test(headings[i].txt) && !DISP_RE.test(headings[i].txt)) scPos = i;
    else if (DISP_RE.test(headings[i].txt)) lastDisp = i;
  }
  const endOf = (pos, stopDisp) => headings.slice(pos + 1).find((h) => h.lvl <= headings[pos].lvl || (stopDisp && DISP_RE.test(h.txt)))?.idx ?? lines.length;
  if (scPos < 0) {
    return lastDisp < 0
      ? { scText: '', dispText: '', hasDispOnly: false }
      : { scText: '', dispText: lines.slice(headings[lastDisp].idx, endOf(lastDisp, false)).join('\n'), hasDispOnly: true };
  }
  const dispText = lastDisp > scPos ? lines.slice(headings[lastDisp].idx, endOf(lastDisp, false)).join('\n') : '';
  return { scText: lines.slice(headings[scPos].idx, endOf(scPos, true)).join('\n'), dispText, hasDispOnly: false };
}

function activeClauseBefore(text, start) {
  const seg = text.slice(Math.max(0, start - 96), start);
  let lastEnd = -1;
  CLAUSE_SPLIT_RE.lastIndex = 0;
  let m;
  while ((m = CLAUSE_SPLIT_RE.exec(seg)) !== null) lastEnd = m.index + m[0].length;
  return lastEnd >= 0 ? seg.slice(lastEnd) : seg;
}

function hasOpenStatus(cleaned, isDisp) {
  for (const base of isDisp ? OPEN_DISP_PATTERNS : OPEN_SC_PATTERNS) {
    const re = new RegExp(base.source, base.flags);
    let m;
    while ((m = re.exec(cleaned)) !== null) {
      if (!NEG_PRE_RE.test(activeClauseBefore(cleaned, m.index)) && !NEG_POST_RE.test(cleaned.slice(m.index + m[0].length, m.index + m[0].length + 40))) return true;
    }
  }
  return false;
}

function findCycle(text) {
  const m = CYCLE_LABELED_RE.exec(text) || CYCLE_PLAIN_RE.exec(text);
  const raw = m?.[1] || m?.[2];
  if (!raw) return null;
  const [a, b] = raw.split('/').map(Number);
  return Number.isInteger(a) && Number.isInteger(b) && a >= 1 && b >= 1 && a <= b && b <= 10 ? `${a}/${b}` : null;
}

function hasBreakerEscalation(unfenced) {
  const intent = stripMdEmphasis(unfenced.replace(INLINE_BT_RE, ' ').replace(/^[ \t]*>.*$/gm, ' '));
  if (!REAL_QMARK_RE.test(intent)) return false;
  const bSpans = [];
  BREAKER_RE.lastIndex = 0;
  let m;
  while ((m = BREAKER_RE.exec(intent)) !== null) {
    if (!BRK_NEG_RE.test(activeClauseBefore(intent, m.index))) bSpans.push([m.index, m.index + m[0].length]);
  }
  if (!bSpans.length) return false;
  ESCALATE_RE.lastIndex = 0;
  while ((m = ESCALATE_RE.exec(intent)) !== null) {
    const es = m.index, ee = m.index + m[0].length;
    if (bSpans.some(([bs, be]) => bs - ee <= 160 && es - be <= 160)) return true;
  }
  return false;
}

function isResolvedDisposition(dispText) {
  if (!dispText) return false;
  const clean = cleanSelfCheckText(dispText);
  return Boolean(clean && !hasOpenStatus(clean, true) && RESOLVED_RE.test(clean));
}

/** Detect Visible Self-Check open/resolved status and standalone closures. */
export function detectSelfCheck(content) {
  if (typeof content !== 'string' || !content) return { open: false, cycle: null, hasHeading: false, resolvedStandalone: false };
  const unfenced = stripFences(content);
  const { scText, dispText, hasDispOnly } = parseSections(unfenced);
  const escalated = hasBreakerEscalation(unfenced);
  if (!scText) return { open: false, cycle: null, hasHeading: false, resolvedStandalone: (hasDispOnly && isResolvedDisposition(dispText)) || escalated };
  const scClean = cleanSelfCheckText(scText);
  if (!hasOpenStatus(scClean, false) || isResolvedDisposition(dispText) || escalated) {
    return { open: false, cycle: null, hasHeading: true, resolvedStandalone: false };
  }
  let cycle = null;
  for (const line of scClean.split('\n')) {
    if (hasOpenStatus(line, false)) cycle = cycle || findCycle(line);
  }
  return { open: true, cycle: cycle || findCycle(scClean), hasHeading: true, resolvedStandalone: false };
}
