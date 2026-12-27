#!/usr/bin/env python3
"""Stdlib-only anonymized bug-report packer and delivery CLI for AGY MPM Kit."""

import argparse
import importlib
import ipaddress
import json
import os
import platform
import posixpath
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Match, Optional, Pattern, Sequence, Set, Tuple

_SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from guard_common import SECRET_PATTERNS  # noqa: E402

DISCLAIMER = "Automated redaction removes known patterns but cannot guarantee 100% anonymization — please review before sending."
GITHUB_REPO = "asabadyr/gemini-mpm"
GITHUB_ISSUE_URL = f"https://github.com/{GITHUB_REPO}/issues/new"
DEFAULT_WORKER_URL = "https://gemini-mpm-bugreport-worker.icehive.workers.dev/v1/report"
MAX_JSON_BYTES = 61440
MAX_WORKER_BYTES = 65536
MAX_DRAFT_BYTES = 2 * 1024 * 1024
MAX_REDACT_CHARS = 65536
MAX_GH_BODY_CHARS = 5800
MAX_GH_URL_CHARS = 7800
TRUNC_SUFFIX = "... [truncated]"
GH_TRUNC_NOTE = "\n\n[Truncated for GitHub URL length limit; attach full redacted report.]"
GENERIC_CWD_NAMES = frozenset({"app", "bin", "build", "code", "dev", "dist", "docs", "etc", "home", "lib", "main", "opt", "project", "projects", "repo", "root", "scripts", "src", "test", "tests", "tmp", "users", "usr", "var", "work", "workspace"})
FIELD_CAPS: Dict[str, int] = {"title": 160, "component": 64, "error_code": 64, "summary": 4000, "expected": 2000, "actual": 2000, "structural_trace": 12000, "user_note": 2000}
REQUIRED_FIELDS = ("component", "title", "summary")
OPTIONAL_STR_FIELDS = ("expected", "actual", "error_code", "structural_trace", "user_note")
SHRINK_ORDER = ("structural_trace", "actual", "expected", "summary", "user_note")
_SAFE_ASSIGN_VALS = frozenset({"", "none", "null", "true", "false", "redacted"})
_LEAD = r"(?:(?<![A-Za-z0-9_])|(?<=\\[nrt]))"
_HDR_LEAD = r"(?:(?<![A-Za-z0-9_-])|(?<=\\[nrt]))"
_TOKEN_BODY = (
    r"(?:sk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{10,}|(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{12,}"
    r"|gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{12,}|(?:AKIA|ASIA)[0-9A-Z]{16}"
    r"|AIza[0-9A-Za-z_-]{20,}|(?:xox(?:[bpars]|e)|xapp)-[A-Za-z0-9-]{8,}|npm_[A-Za-z0-9]{12,}"
    r"|glpat-[A-Za-z0-9_-]{12,}|(?:hf|r8)_[A-Za-z0-9]{16,}|\d{8,12}:AA[A-Za-z0-9_-]{30,}"
    r"|ey(?:J|Ai)[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]*)"
)
_BEARER_BASIC_BODY = r"(?:Bearer\s+[A-Za-z0-9._~+/=-]{12,}|Basic\s+(?=[A-Za-z0-9+/=]{12,4096}(?![A-Za-z0-9+/=]))(?=[A-Za-z]*[0-9+/=])[A-Za-z0-9+/=]{12,4096})"
_PEM_BLOCK_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.DOTALL)
_PEM_OPEN_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[^\n]*(?:\n(?![ \t]*$)[^\n]*)*")
_SECRET_PREFIX_RE = re.compile(_LEAD + _TOKEN_BODY)
_AUTH_HDR_RE = re.compile(r"(?i)" + _HDR_LEAD + r"(?P<k>[\"']?(?:(?:proxy-)?authorization|(?:set-)?cookie)[\"']?\s*[:=]\s*)(?:\"(?P<dq>(?:\\.|[^\"\\\r\n])*)\"|'(?P<sq>(?:\\.|[^'\\\r\n])*)'|(?P<uv>[^\r\n]+))")
_BEARER_BASIC_RE = re.compile(_LEAD + _BEARER_BASIC_BODY)
_ASSIGN_RE = re.compile(r"(?i)" + _HDR_LEAD + r"(?P<k>[\"']?[A-Za-z0-9_-]{0,64}(?:api[_-]?key|secret[_-]?access[_-]?key|access[_-]?key|client[_-]?secret|secret|token|password|passwd)[\"']?\s*[:=]\s*)(?:\"(?P<dq>(?:\\.|[^\"\\\r\n])*)\"|'(?P<sq>(?:\\.|[^'\\\r\n])*)'|(?P<uv>[^\s\"',;}{)\]]+))")
_HOME_POSIX_RE = re.compile(r"/(?:Users|home)/[^/\s\"'`,;:)\]]+")
_HOME_WIN_RE = re.compile(r"[A-Za-z]:[\\/]Users[\\/][^\\/\s\"'`,;:)\]]+")
_URL_RE = re.compile(r"(?:https?|wss?|s?ftp|ssh|postgres(?:ql)?|mysql|redis|mongodb(?:\+srv)?)://[^\s\"'<>]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?![A-Za-z0-9-])")
_IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
_IPV6_RE = re.compile(r"(?<![A-Za-z0-9:])([0-9A-Fa-f:]{2,39}(?:%[A-Za-z0-9._-]+)?)(?![A-Za-z0-9:])")
_UUID_RE = re.compile(r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
_PHONE_INTL_RE = re.compile(r"(?<!\w)\+\d{1,3}(?:[\s.-]?\(\d{1,4}\)[\s.-]?\d{2,4}[\s.-]?\d{2,4}(?:[\s.-]\d{2})?|[\s.-]\d{1,4}[\s.-]\d{2,6}(?:[\s.-]\d{2,4})?(?:[\s.-]\d{2})?|\d{7,14})(?!\w)")
_PHONE_NA_RE = re.compile(r"(?<!\w)(?:\(\d{3}\)[\s.-]?\d{3}[\s.-]\d{4}|\d{3}[\s.-]\d{3}[\s.-]\d{4})(?!\w)")
_CTRL_LINE_RE = re.compile(r"[\r\n]+")
_AUTH_SCAN_RE = re.compile(r"(?i)" + _HDR_LEAD + r"(?:(?:proxy-)?authorization|(?:set-)?cookie)(?:\\?[\"'])?\s*[:=]\s*(?:\\?[\"'](?!<REDACTED:|(?:none|null|true|false|redacted)(?:\\?[\"']|\s*[,;}]|$))[^\s\"',;\\]+|(?!(?:\\?[\"'])|<REDACTED:|(?:none|null|true|false|redacted)(?:\s*[,;}]|$))[^\s\"',;]+)")
ALL_SECRET_PATTERNS: List[Tuple[str, Pattern[str]]] = [(lbl, re.compile(_LEAD + pat.pattern[2:], pat.flags) if pat.pattern.startswith(r"\b") else pat) for lbl, pat in SECRET_PATTERNS] + [("Token Prefix", _SECRET_PREFIX_RE), ("Bearer/Basic Credential", _BEARER_BASIC_RE), ("Auth/Cookie Header", _AUTH_SCAN_RE)]

def create_redact_context(redact_terms: Optional[Sequence[str]] = None, cwd_basename: Optional[str] = None) -> Dict[str, Any]:
    """Create a deterministic redaction context shared across all report fields."""
    raw = [str(x).strip() for x in (redact_terms or []) if len(str(x).strip()) >= 2]
    base = (cwd_basename or "").strip()
    if len(base) >= 3 and base.lower() not in GENERIC_CWD_NAMES:
        raw.append(base)
    seen: Set[str] = set()
    terms = [t for t in raw if not (t.lower() in seen or seen.add(t.lower()))]
    terms.sort(key=lambda s: (-len(s), s.lower()))
    return {"uuids": {}, "projects": {}, "terms": terms}

def _redact_assignment(match: Match[str]) -> str:
    dq, sq = match.group("dq"), match.group("sq")
    val = dq if dq is not None else (sq if sq is not None else match.group("uv"))
    if val.startswith("<REDACTED:") or val.strip().lower() in _SAFE_ASSIGN_VALS:
        return match.group(0)
    quote = '"' if dq is not None else ("'" if sq is not None else "")
    return f"{match.group('k')}{quote}<REDACTED:SECRET>{quote}"

def _is_allowed_url(raw_url: str) -> bool:
    lower = raw_url.lower()
    if any(tok in lower for tok in ("?", "#", "\\", "%2e", "%2f", "%5c")):
        return False
    try:
        parsed = urllib.parse.urlsplit(raw_url)
    except ValueError:
        return False
    if parsed.scheme.lower() != "https" or ":" in parsed.netloc or "@" in parsed.netloc or ".." in parsed.path.split("/"):
        return False
    host, norm, prefix = (parsed.hostname or "").lower(), posixpath.normpath(parsed.path or "/"), "/" + GITHUB_REPO
    return host == "antigravity.google" or (host == "github.com" and (norm == prefix or norm.startswith(prefix + "/")))

def _split_url_tail(raw: str) -> Tuple[str, str]:
    idx, op, cp, ob, cb = len(raw), raw.count("("), raw.count(")"), raw.count("["), raw.count("]")
    while idx > 0 and raw[idx - 1] in ".,;:!?)>]":
        ch = raw[idx - 1]
        if (ch == ")" and op >= cp) or (ch == "]" and ob >= cb):
            break
        cp, cb, idx = cp - (ch == ")"), cb - (ch == "]"), idx - 1
    return raw[:idx], raw[idx:]

def _redact_ipv6(text: str) -> str:
    def _replace(match: Match[str]) -> str:
        cand = match.group(1)
        addr = cand.split("%", 1)[0]
        if cand.count(":") < 2:
            return cand
        try:
            ipaddress.IPv6Address(addr)
        except ValueError:
            return cand
        return "<IP>" if (addr.count(":") >= 3 or any(ch.isdigit() for ch in addr)) else cand
    return _IPV6_RE.sub(_replace, text)

def _redact_terms(text: str, ctx: Dict[str, Any]) -> str:
    terms = ctx.get("terms") or []
    if not terms:
        return text
    saved: List[str] = []
    def _stash(match: Match[str]) -> str:
        core, tail = _split_url_tail(match.group(0))
        if not _is_allowed_url(core):
            return match.group(0)
        saved.append(core)
        return f"\x00URL_{len(saved) - 1}\x00{tail}"
    out, projects = _URL_RE.sub(_stash, text), ctx["projects"]
    for term in terms:
        left, right, key = r"(?<![A-Za-z0-9])" if term[0].isalnum() else "", r"(?![A-Za-z0-9])" if term[-1].isalnum() else "", term.lower()
        out = re.sub(f"{left}{re.escape(term)}{right}", lambda _m, k=key: projects.setdefault(k, f"<PROJECT_{len(projects) + 1}>"), out, flags=re.IGNORECASE)
    for idx, url in enumerate(saved):
        out = out.replace(f"\x00URL_{idx}\x00", url)
    return out

def redact_text(text: str, ctx: Dict[str, Any]) -> str:
    """Apply deterministic multi-layer redaction to a single text field."""
    if not text:
        return ""
    if len(text) > MAX_REDACT_CHARS:
        text = text[: MAX_REDACT_CHARS - len(TRUNC_SUFFIX)] + TRUNC_SUFFIX
    out = text.replace("\r\n", "\n").replace("\r", "\n")
    out = _PEM_OPEN_RE.sub("<REDACTED:PEM_KEY>", _PEM_BLOCK_RE.sub("<REDACTED:PEM_KEY>", out))
    out = _URL_RE.sub(lambda m: (lambda c, t: f"{c}{t}" if _is_allowed_url(c) else f"<URL>{t}")(*_split_url_tail(m.group(0))), out)
    out = _SECRET_PREFIX_RE.sub("<REDACTED:SECRET>", out)
    out = _BEARER_BASIC_RE.sub("<REDACTED:SECRET>", _AUTH_HDR_RE.sub(_redact_assignment, out))
    out = _ASSIGN_RE.sub(_redact_assignment, out)
    out = _HOME_WIN_RE.sub("<HOME>", _HOME_POSIX_RE.sub("<HOME>", out))
    out = _EMAIL_RE.sub("<EMAIL>", out) if "@" in out else out
    out = _IPV4_RE.sub("<IP>", out)
    out = _redact_ipv6(out) if ":" in out else out
    uuids = ctx["uuids"]
    out = _UUID_RE.sub(lambda m: uuids.setdefault(m.group(0).lower(), f"<ID_{len(uuids) + 1}>"), out)
    out = _PHONE_INTL_RE.sub(lambda m: "<PHONE>" if 8 <= sum(ch.isdigit() for ch in m.group(0)) <= 15 else m.group(0), out)
    return _redact_terms(_PHONE_NA_RE.sub("<PHONE>", out), ctx)

def scan_secrets(serialized: str) -> List[str]:
    """Return labels of any secret patterns found in text."""
    return [label for label, pattern in ALL_SECRET_PATTERNS if pattern.search(serialized)]

def _scan_payload(payload: Dict[str, Any], serialized: str) -> List[str]:
    texts = [serialized] + [v for v in payload.values() if isinstance(v, str)]
    texts += [x for v in payload.values() if isinstance(v, list) for x in v if isinstance(x, str)]
    seen: Set[str] = set()
    return [lbl for t in texts for lbl in scan_secrets(t) if not (lbl in seen or seen.add(lbl))]

def _normalize_repro_steps(raw: Any) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [line.strip() for line in raw.replace("\r\n", "\n").splitlines() if line.strip()]
    if isinstance(raw, list) and all(isinstance(x, str) for x in raw):
        return [x.strip() for x in raw if x.strip()]
    raise ValueError("Field 'repro_steps' must be a list of strings or a string.")

def _validate_str_list(raw: Any, field: str) -> List[str]:
    if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        raise ValueError(f"Field '{field}' must be a list of strings.")
    return raw

def _read_draft_raw(input_path: str) -> str:
    if input_path == "-":
        return sys.stdin.read(MAX_DRAFT_BYTES + 1)
    with Path(input_path).open("r", encoding="utf-8") as fh:
        return fh.read(MAX_DRAFT_BYTES + 1)

def load_and_validate_draft(input_path: str) -> Dict[str, Any]:
    """Load and validate draft bug-report JSON from file path or stdin."""
    raw = _read_draft_raw(input_path)
    if len(raw.encode("utf-8")) > MAX_DRAFT_BYTES:
        raise ValueError("Draft input exceeds 2 MiB limit.")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Draft input must be a JSON object.")
    draft: Dict[str, Any] = {}
    for key in REQUIRED_FIELDS:
        val = data.get(key)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Required field '{key}' must be a non-empty string.")
        draft[key] = val.strip()
    for key in OPTIONAL_STR_FIELDS:
        draft[key] = "" if data.get(key) is None else str(data.get(key))
    draft["repro_steps"] = _normalize_repro_steps(data.get("repro_steps"))
    draft["redact_terms"] = _validate_str_list(data.get("redact_terms", []), "redact_terms")
    draft["edition"] = data.get("edition", "en")
    if draft["edition"] not in ("en", "ru"):
        raise ValueError("Field 'edition' must be 'en' or 'ru'.")
    return draft

def _load_json_safe(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    except (OSError, ValueError):
        return None

def _read_plugin_meta(plugin_root: Path) -> Tuple[str, List[str]]:
    meta = _load_json_safe(plugin_root / "plugin.json")
    version = str(meta.get("version") or "unknown") if isinstance(meta, dict) else "unknown"
    raw_hooks = _load_json_safe(plugin_root / "hooks.json")
    entries = raw_hooks.values() if isinstance(raw_hooks, dict) else ()
    hooks = {str(k) for entry in entries if isinstance(entry, dict) for k in entry.keys()}
    return version, sorted(hooks)

def _detect_node_version() -> Optional[str]:
    node_bin = shutil.which("node")
    if not node_bin:
        return None
    try:
        res = subprocess.run([node_bin, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3, shell=False, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.match(r"^v?(\d+\.\d+\.\d+)", res.stdout.decode("utf-8", errors="replace").strip()) if res.returncode == 0 else None
    return match.group(1) if match else None

def collect_environment(edition: str, plugin_root: Path) -> Dict[str, Any]:
    """Collect safe non-identifying environment metadata."""
    plugin_version, hooks_active = _read_plugin_meta(plugin_root)
    sys_name, rel_match = platform.system() or "unknown", re.match(r"(\d+)", platform.release() or "")
    os_label = f"{sys_name} {rel_match.group(1) if rel_match else platform.machine()}"
    node_ver = _detect_node_version()
    return {
        "schema_version": 1, "plugin_version": _cap_str(plugin_version, 32), "edition": edition, "os": _cap_str(os_label.strip(), 80),
        "hooks_active": [_cap_str(h, 64) for h in hooks_active[:20]],
        "python_version": _cap_str(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}", 32),
        "node_version": _cap_str(node_ver, 32) if node_ver else None,
    }

def _utf16_len(value: str) -> int:
    return len(value.encode("utf-16-le")) // 2

def _cap_str(value: str, limit: int) -> str:
    if _utf16_len(value) <= limit:
        return value
    suffix = TRUNC_SUFFIX if limit > len(TRUNC_SUFFIX) else ""
    budget, out, used = max(0, limit - len(suffix)), [], 0
    for ch in value:
        units = 2 if ord(ch) > 0xFFFF else 1
        if used + units > budget:
            break
        out.append(ch); used += units
    return "".join(out) + suffix

def _shrink_payload(payload: Dict[str, Any], limit: int) -> str:
    serialized = json.dumps(payload, ensure_ascii=False)
    while len(serialized.encode("utf-8")) > limit:
        key = next((k for k in SHRINK_ORDER if _utf16_len(payload[k]) > 64), None)
        if key is None:
            break
        payload[key] = _cap_str(payload[key], max(64, int(_utf16_len(payload[key]) * 0.7)))
        serialized = json.dumps(payload, ensure_ascii=False)
    return serialized

def _precap_redact(text: str, limit: int, ctx: Dict[str, Any]) -> str:
    raw_cap = max(limit * 4, 2048)
    clipped, redacted = len(text) > raw_cap, redact_text(text[:raw_cap], ctx)
    return _cap_str(redacted + (TRUNC_SUFFIX if clipped and not redacted.endswith(TRUNC_SUFFIX) else ""), limit)

def build_payload(draft: Dict[str, Any], env: Dict[str, Any], ctx: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    """Redact draft fields, combine with safe env metadata, and cap JSON <= 60 KiB."""
    payload: Dict[str, Any] = dict(env)
    for key in REQUIRED_FIELDS + OPTIONAL_STR_FIELDS:
        payload[key] = _precap_redact(draft[key], FIELD_CAPS[key], ctx)
    payload["repro_steps"] = [_precap_redact(s, 400, ctx) for s in draft["repro_steps"][:20]]
    return payload, _shrink_payload(payload, MAX_JSON_BYTES)

def _inline_md(value: str) -> str:
    return _CTRL_LINE_RE.sub(" ", value).replace("`", "'").strip()

def _fence_for(text: str) -> str:
    return "`" * max([3] + [len(m.group(0)) + 1 for m in re.finditer(r"`+", text)])

def render_markdown(payload: Dict[str, Any]) -> str:
    """Render redacted payload as a reviewable Markdown preview."""
    hooks, node_ver = ", ".join(payload["hooks_active"]) or "none", payload["node_version"] or "not detected"
    lines = [
        f"> {DISCLAIMER}", "", f"# {_inline_md(payload['title'])}", "",
        f"- **Component:** `{_inline_md(payload['component'])}`",
        f"- **Edition:** `{payload['edition']}` | **Plugin:** `{payload['plugin_version']}` | **Schema:** `{payload['schema_version']}`",
        f"- **OS:** `{payload['os']}` | **Python:** `{payload['python_version']}` | **Node:** `{node_ver}`",
        f"- **Hooks Active:** {hooks}",
    ] + ([f"- **Error Code:** `{_inline_md(payload['error_code'])}`"] if payload["error_code"] else []) + ["", "## Summary", payload["summary"]]
    for heading, key in (("Expected", "expected"), ("Actual", "actual"), ("User Note", "user_note")):
        if payload[key]:
            lines.extend(["", f"## {heading}", payload[key]])
    if payload["repro_steps"]:
        lines.extend(["", "## Reproduction Steps"] + [f"{i}. {_inline_md(s)}" for i, s in enumerate(payload["repro_steps"], 1)])
    if payload["structural_trace"]:
        fence = _fence_for(payload["structural_trace"])
        lines.extend(["", "## Structural Trace", f"{fence}text", payload["structural_trace"], fence])
    return "\n".join(lines) + "\n"

def _gh_url(title: str, body: str) -> str:
    return f"{GITHUB_ISSUE_URL}?{urllib.parse.urlencode({'template': 'bug_report.yml', 'title': title, 'body': body})}"

def build_github_url(payload: Dict[str, Any], markdown: str) -> str:
    """Return URL-encoded GitHub issue link with body <=5800 chars and URL <=7800 chars."""
    title = _inline_md(payload["title"])
    raw = markdown if len(markdown) <= MAX_GH_BODY_CHARS else markdown[: MAX_GH_BODY_CHARS - len(GH_TRUNC_NOTE)]
    url = _gh_url(title, markdown if len(markdown) <= MAX_GH_BODY_CHARS else raw + GH_TRUNC_NOTE)
    if len(url) <= MAX_GH_URL_CHARS:
        return url
    lo, hi, best = 0, len(raw), _gh_url(title, GH_TRUNC_NOTE.strip())
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = _gh_url(title, raw[:mid].rstrip() + GH_TRUNC_NOTE)
        best, lo, hi = (cand, mid + 1, hi) if len(cand) <= MAX_GH_URL_CHARS else (best, lo, mid - 1)
    return best

class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None

def _validate_worker_url(url: str) -> Optional[str]:
    if not url:
        return "Intake URL not configured (pass --worker-url or set AGY_MPM_BUGREPORT_URL)."
    if url != url.strip() or any(ord(ch) < 32 or ord(ch) == 127 for ch in url):
        return "Intake URL must not contain leading/trailing whitespace or control characters."
    try:
        parsed = urllib.parse.urlsplit(url)
        _ = parsed.port
    except ValueError:
        return "Intake URL is malformed."
    host, scheme = (parsed.hostname or "").lower(), parsed.scheme.lower()
    if parsed.username or parsed.password or not host:
        return "Intake URL must not contain credentials and must include a valid host."
    if scheme == "https" or (scheme == "http" and host in ("127.0.0.1", "localhost")):
        return None
    return "Intake URL must use https:// (http:// allowed only for 127.0.0.1 or localhost)."

def _safe_http_error_msg(exc: urllib.error.HTTPError) -> str:
    try:
        data = json.loads(exc.read(1024).decode("utf-8", errors="replace"))
        msg = (data.get("error") or data.get("message")) if isinstance(data, dict) else None
        if isinstance(msg, str) and msg.strip():
            return _cap_str(msg.strip(), 200) if not scan_secrets(msg) else f"HTTP {exc.code}"
    except (OSError, ValueError):
        pass
    return f"HTTP {exc.code}: {exc.reason}"

def _make_ssl_context() -> ssl.SSLContext:
    """Create a strict TLS context, loading a system CA bundle when the default store is empty."""
    ctx = ssl.create_default_context()
    if ctx.verify_mode != ssl.CERT_REQUIRED or not ctx.check_hostname:
        raise ssl.SSLError("TLS verification must remain enabled.")
    if ctx.cert_store_stats().get("x509_ca", 0) == 0:
        cands: List[str] = []
        try:
            cands.append(str(importlib.import_module("certifi").where()))
        except (ImportError, OSError, ValueError, AttributeError):
            pass
        for cafile in cands + ["/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"]:
            if cafile and os.path.isfile(cafile):
                try:
                    ctx.load_verify_locations(cafile=cafile); break
                except (OSError, ssl.SSLError):
                    continue
    if ctx.verify_mode != ssl.CERT_REQUIRED or not ctx.check_hostname:
        raise ssl.SSLError("TLS verification must remain enabled.")
    return ctx

def send_to_worker(url: str, body: bytes, plugin_version: str) -> Tuple[int, Dict[str, Any]]:
    """POST redacted JSON to the secure anonymous intake endpoint without redirects or retries."""
    err = _validate_worker_url(url) or ("Payload exceeds 64 KiB." if len(body) > MAX_WORKER_BYTES else None)
    if err:
        return 1, {"ok": False, "status": None, "reportId": None, "delivered": False, "error": err}
    req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json", "X-Report-Client": "gemini-mpm", "User-Agent": f"gemini-mpm-bugreport/{plugin_version}"})
    handlers: List[Any] = [_NoRedirectHandler()]
    try:
        if urllib.parse.urlsplit(url).scheme.lower() == "https":
            handlers.append(urllib.request.HTTPSHandler(context=_make_ssl_context()))
        with urllib.request.build_opener(*handlers).open(req, timeout=15) as resp:
            status = getattr(resp, "status", resp.getcode())
            data = json.loads(resp.read(4096).decode("utf-8", errors="replace") or "{}")
            ok_d = isinstance(data, dict)
            return 0, {"ok": True, "status": status, "reportId": data.get("reportId") if ok_d else None, "delivered": data.get("delivered", True) if ok_d else True}
    except urllib.error.HTTPError as exc:
        return 1, {"ok": False, "status": exc.code, "reportId": None, "delivered": False, "error": _safe_http_error_msg(exc)}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return 1, {"ok": False, "status": None, "reportId": None, "delivered": False, "error": _cap_str(str(exc), 200)}

def _run_external(cmd: List[str], timeout: int, stdin_bytes: Optional[bytes] = None) -> Tuple[int, str, str]:
    try:
        res = subprocess.run(cmd, input=stdin_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, shell=False, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)
    return res.returncode, res.stdout.decode("utf-8", errors="replace").strip(), res.stderr.decode("utf-8", errors="replace").strip()

def create_gh_issue(title: str, markdown: str) -> Tuple[int, str]:
    """Create a GitHub issue via gh CLI using list args."""
    gh_bin = shutil.which("gh")
    if not gh_bin:
        return 1, "gh CLI not found on PATH."
    code, out, err = _run_external([gh_bin, "issue", "create", "--repo", GITHUB_REPO, "--title", title, "--body", markdown, "--label", "bug"], 20)
    return (0, out) if code == 0 else (1, err or out or "gh issue create failed.")

def copy_to_clipboard(markdown: str) -> Tuple[int, str]:
    """Copy Markdown preview using the first available OS clipboard command."""
    for tool, extra in (("pbcopy", []), ("xclip", ["-selection", "clipboard"]), ("xsel", ["--clipboard", "--input"]), ("clip", [])):
        exe = shutil.which(tool)
        if exe:
            code, _, err = _run_external([exe] + extra, 5, markdown.encode("utf-8"))
            return (0, "Copied Markdown preview to clipboard.") if code == 0 else (1, err or f"{tool} failed.")
    return 1, "No clipboard utility found (tried pbcopy, xclip, xsel, clip)."

def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    p = argparse.ArgumentParser(description="Anonymized bug-report packer and delivery CLI.")
    p.add_argument("--input", required=True, help="Draft JSON file path, or '-' for stdin.")
    p.add_argument("--out", help="Write redacted Markdown preview to this path.")
    p.add_argument("--json-out", help="Write redacted JSON payload to this path.")
    p.add_argument("--format", choices=("md", "json"), default="md", help="Stdout preview format.")
    p.add_argument("--confirmed", action="store_true", help="Confirm outbound delivery/gh/clipboard action.")
    p.add_argument("--send-worker", action="store_true", help="POST redacted JSON to the secure anonymous intake endpoint.")
    p.add_argument("--worker-url", help="Override default secure anonymous intake endpoint / AGY_MPM_BUGREPORT_URL for --send-worker.")
    p.add_argument("--github-url", action="store_true", help="Print safe URL-encoded GitHub issue URL.")
    p.add_argument("--gh-issue", action="store_true", help="Create GitHub issue via gh CLI.")
    p.add_argument("--copy", action="store_true", help="Copy Markdown preview to clipboard.")
    return p

def _emit_status(code: int, message: str) -> int:
    (sys.stdout if code == 0 else sys.stderr).write(message + "\n")
    return code

def _execute_actions(args: argparse.Namespace, payload: Dict[str, Any], markdown: str, serialized: str) -> int:
    for path, content in ((args.out, markdown), (args.json_out, serialized + "\n")):
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True); Path(path).write_text(content, encoding="utf-8")
    url = args.worker_url if args.worker_url is not None else (os.environ.get("AGY_MPM_BUGREPORT_URL", "").strip() or DEFAULT_WORKER_URL)
    plan: List[Tuple[bool, Callable[[], int]]] = [
        (args.copy, lambda: _emit_status(*copy_to_clipboard(markdown))),
        (args.gh_issue, lambda: _emit_status(*create_gh_issue(_inline_md(payload["title"]), markdown))),
        (args.send_worker, lambda: (lambda c, r: _emit_status(c, json.dumps(r, ensure_ascii=False)))(*send_to_worker(url, serialized.encode("utf-8"), payload["plugin_version"]))),
    ]
    selected = [fn for enabled, fn in plan if enabled]
    if not selected:
        sys.stdout.write(build_github_url(payload, markdown) + "\n" if args.github_url else (serialized + "\n" if args.format == "json" else markdown))
        return 0
    return int(any(fn() != 0 for fn in selected))

def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint returning exit code (0 ok, 1 error, 2 secret leak, 3 unconfirmed)."""
    args = build_parser().parse_args(argv)
    try:
        draft = load_and_validate_draft(args.input)
    except (OSError, ValueError) as exc:
        return _emit_status(1, f"Error: {exc}")
    ctx = create_redact_context(draft["redact_terms"], os.path.basename(os.getcwd()))
    env = collect_environment(draft["edition"], Path(__file__).resolve().parent.parent)
    payload, serialized = build_payload(draft, env, ctx)
    hits = _scan_payload(payload, serialized)
    if hits:
        sys.stderr.write(f"BLOCKED: Secret pattern(s) survived redaction ({', '.join(hits)}). Nothing written or sent.\n")
        return 2
    if (args.send_worker or args.gh_issue or args.copy) and not args.confirmed:
        return _emit_status(3, "Refused: outbound/gh/clipboard actions require explicit --confirmed.")
    return _execute_actions(args, payload, render_markdown(payload), serialized)

if __name__ == "__main__":
    sys.exit(main())
