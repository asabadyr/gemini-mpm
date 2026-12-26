const URL_PATTERN = /\b[a-z][a-z0-9+.-]{1,15}:\/\/[^\s<>"'`]+/gi;
const UUID_PATTERN = /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi;
const IPV4_PART = '(?:25[0-5]|2[0-4]\\d|1\\d\\d|[1-9]?\\d)';
const IPV4_STR = `${IPV4_PART}(?:\\.${IPV4_PART}){3}`;
const IPV4_PATTERN = new RegExp(`\\b${IPV4_STR}\\b`, 'g');
const IPV6_MAPPED_PATTERN = new RegExp(
  `(?<![A-Za-z0-9:])(?:[0-9a-fA-F]{1,4}:){1,4}:${IPV4_STR}(?![A-Za-z0-9:])|(?<![A-Za-z0-9:])::(?:[fF]{4}(?::0{1,4})?:)?${IPV4_STR}(?![A-Za-z0-9:])`,
  'g',
);
const IPV6_FULL_PATTERN = /(?<![A-Za-z0-9:])(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}(?![A-Za-z0-9:])/g;
const IPV6_COMP_PATTERN =
  /(?<![A-Za-z0-9:])([0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4}){0,5})?::([0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4}){0,5})?(?![A-Za-z0-9:])/g;
const IPV6_KNOWN_PREFIX = /^(?:fe[89ab][0-9a-f]|f[cd][0-9a-f]{2}|ff[0-9a-f]{2}|[23][0-9a-f]{3})$/i;
const INTL_PHONE_PATTERN = /(?<!\w)\+[1-9]\d{0,2}[\s().-]{0,2}(?:\d[\s().-]{0,2}){6,13}\d\b/g;
const LOCAL_PHONE_PATTERN = /(?<!\d)(?:\(\d{3}\)[\s.-]?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?!\d)/g;
const EMAIL_PATTERN =
  /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]{1,63}\.){1,16}[A-Za-z]{2,24}\b/g;

const SECRET_KEY_GROUP =
  '(?:api[_-]?key|client[_-]?secret|access[_-]?token|auth[_-]?token|refresh[_-]?token|session[_-]?token|private[_-]?key|secret[_-]?key|secret[_-]?access[_-]?key|access[_-]?key(?:[_-]?id)?|bot[_-]?token|secret|password|passwd|authorization|token)';

const STATIC_RULES = [
  [/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----/g, '<REDACTED_PEM_KEY>'],
  [/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*/g, '<REDACTED_PEM_KEY>'],
  [
    /(?<![A-Za-z0-9_-])((?:["']?(?:(?:proxy[-_])?authorization|(?:set[-_])?cookie)["']?)[ \t]*[:=])(?![ \t]*<REDACTED_(?:SECRET|URL|TOKEN)>(?=$|[\r\n,}\]]))([ \t]*)(?:"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*'|[^\r\n]+)/gi,
    '$1$2<REDACTED_SECRET>',
  ],
  [/\b(Bearer|Basic)\s+(?!<REDACTED_)[A-Za-z0-9._~+/=-]{8,}/gi, '$1 <REDACTED_TOKEN>'],
  [/\bey[JA][A-Za-z0-9_-]{7,}\.ey[JA][A-Za-z0-9_-]{7,}(?:\.[A-Za-z0-9_-]*)?(?![A-Za-z0-9_-])/g, '<REDACTED_JWT>'],
  [/(?<![A-Za-z0-9])(?:sk-(?:ant-|proj-|live-|test-)?[A-Za-z0-9_-]{8,}|[sr]k_(?:live|test)_[A-Za-z0-9_-]{8,})/g, '<REDACTED_TOKEN>'],
  [/\b(?:gh[pousr]_[A-Za-z0-9_]{8,}|github_pat_[A-Za-z0-9_]{12,})\b/g, '<REDACTED_TOKEN>'],
  [/\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/g, '<REDACTED_TOKEN>'],
  [/\bnpm_[A-Za-z0-9]{10,}\b/g, '<REDACTED_TOKEN>'],
  [/\b(?:xox[baprse]|xoxe\.xox[bp]|xapp)-[A-Za-z0-9-]{8,}\b/g, '<REDACTED_TOKEN>'],
  [/\bAIza[0-9A-Za-z_-]{20,}\b/g, '<REDACTED_TOKEN>'],
  [/\b(?:glpat-[A-Za-z0-9_-]{10,}|hf_[A-Za-z0-9]{12,}|r8_[A-Za-z0-9]{12,})\b/g, '<REDACTED_TOKEN>'],
  [/(?<!\d)\d{8,12}:AA[A-Za-z0-9_-]{20,}\b/g, '<REDACTED_TOKEN>'],
  [
    new RegExp(
      `((?:["']?[a-z0-9_-]{0,32}${SECRET_KEY_GROUP}["']?)[ \\t]*[:=])(?![ \\t]*<REDACTED_(?:SECRET|URL|TOKEN|JWT|PEM_KEY)>(?=$|[\\s,;}\\]\\)]))([ \\t]*)(?:"(?:\\\\.|[^"\\\\\\r\\n])*"|'(?:\\\\.|[^'\\\\\\r\\n])*'|(?:Bearer|Basic|Token|ApiKey)\\s+[^\\s,;}\\]\\)]+|[^\\s,;}\\]\\)]+)`,
      'gi',
    ),
    '$1$2<REDACTED_SECRET>',
  ],
];

const PATH_RULES = [
  [/\/Users\/[^/\s"'<>:\\)]+/g, '/Users/<USER>'],
  [/\/home\/[^/\s"'<>:\\)]+/g, '/home/<USER>'],
  [/([A-Za-z]):([\\/]+)Users\2[^\s\\/"'<>:)]+/g, '$1:$2Users$2<USER>'],
];

export function createRedactionState() {
  return { ids: new Map(), nextId: 1 };
}

function isAllowlistedUrl(raw) {
  if (!/^https:\/\//i.test(raw) || raw.includes('?') || raw.includes('#') || raw.includes('\\') || /%2e|%2f|%5c/i.test(raw)) {
    return false;
  }
  const authority = raw.slice(8).split('/')[0];
  if (authority.includes(':') || authority.includes('@')) {
    return false;
  }
  let parsed;
  try {
    parsed = new URL(raw);
  } catch {
    return false;
  }
  if (parsed.protocol !== 'https:' || parsed.port || parsed.username || parsed.password || parsed.search || parsed.hash) {
    return false;
  }
  if (parsed.hostname === 'antigravity.google') {
    return true;
  }
  return (
    parsed.hostname === 'github.com' &&
    (parsed.pathname === '/asabadyr/gemini-mpm' || parsed.pathname.startsWith('/asabadyr/gemini-mpm/'))
  );
}

function trimUnmatchedSuffix(raw) {
  let openP = 0;
  let closeP = 0;
  let openB = 0;
  let closeB = 0;
  for (let i = 0; i < raw.length; i += 1) {
    const ch = raw[i];
    if (ch === '(') openP += 1;
    else if (ch === ')') closeP += 1;
    else if (ch === '[') openB += 1;
    else if (ch === ']') closeB += 1;
  }
  let end = raw.length;
  while (end > 0) {
    const ch = raw[end - 1];
    if ('.,;:!?\'"'.includes(ch)) {
      end -= 1;
      continue;
    }
    if (ch === ')' && closeP > openP) {
      closeP -= 1;
      end -= 1;
      continue;
    }
    if (ch === ']' && closeB > openB) {
      closeB -= 1;
      end -= 1;
      continue;
    }
    break;
  }
  return raw.slice(0, end);
}

function scrubUrls(text) {
  return text.replace(URL_PATTERN, (match) => {
    const trimmed = trimUnmatchedSuffix(match);
    const suffix = match.slice(trimmed.length);
    return isAllowlistedUrl(trimmed) ? match : `<REDACTED_URL>${suffix}`;
  });
}

function scrubUuids(text, state) {
  return text.replace(UUID_PATTERN, (match) => {
    const key = match.toLowerCase();
    let alias = state.ids.get(key);
    if (!alias) {
      alias = `<ID_${state.nextId}>`;
      state.nextId += 1;
      state.ids.set(key, alias);
    }
    return alias;
  });
}

function scrubIps(text) {
  let out = text.replace(IPV6_MAPPED_PATTERN, '<REDACTED_IP>');
  out = out.replace(IPV6_FULL_PATTERN, '<REDACTED_IP>');
  out = out.replace(IPV6_COMP_PATTERN, (match, left = '', right = '') => {
    const leftParts = left ? left.split(':') : [];
    const rightParts = right ? right.split(':') : [];
    const totalGroups = leftParts.length + rightParts.length;
    if (totalGroups === 0 || totalGroups > 7) return match;
    if (match === '::1') return '<REDACTED_IP>';
    if (leftParts.length === 0 || rightParts.length === 0) {
      return totalGroups >= 2 || /\d/.test(match) ? '<REDACTED_IP>' : match;
    }
    if (totalGroups >= 3) return '<REDACTED_IP>';
    return IPV6_KNOWN_PREFIX.test(leftParts[0]) ? '<REDACTED_IP>' : match;
  });
  return out.replace(IPV4_PATTERN, '<REDACTED_IP>');
}

function scrubPhones(text) {
  const out = text.replace(INTL_PHONE_PATTERN, (match) => {
    const digits = match.replace(/\D/g, '');
    return digits.length >= 8 && digits.length <= 15 ? '<REDACTED_PHONE>' : match;
  });
  return out.replace(LOCAL_PHONE_PATTERN, '<REDACTED_PHONE>');
}

function applyRules(text, rules) {
  let out = text;
  for (const [pattern, replacement] of rules) {
    out = out.replace(pattern, replacement);
  }
  return out;
}

export function redactText(input, state = createRedactionState()) {
  if (typeof input !== 'string' || input.length === 0) return input;
  let out = scrubUrls(input);
  out = applyRules(out, STATIC_RULES);
  out = applyRules(out, PATH_RULES);
  if (out.includes('@')) {
    out = out.replace(EMAIL_PATTERN, '<REDACTED_EMAIL>');
  }
  out = scrubUuids(out, state);
  out = scrubIps(out);
  return scrubPhones(out);
}
