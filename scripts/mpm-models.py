#!/usr/bin/env python3
"""Dynamic abstract-slot model registry CLI (pure Python >= 3.8 stdlib, zero hardcoded vendor/model names)."""
import argparse, errno, json, math, os, re, stat, sys, tempfile, unicodedata
from datetime import date
from typing import Any, Dict, List, NamedTuple, Optional, Set, Tuple

FlowSpec = NamedTuple("FlowSpec", [("slot", str), ("effort", str), ("min_effort", str), ("locked", bool)])
SLOTS: Tuple[str, ...] = ("fast", "workhorse", "frontier")
FALLBACK_ALIASES: Dict[str, str] = {"fast": "flash", "workhorse": "flash", "frontier": "pro"}
LOWER_TIER_ALIASES = frozenset({"flash", "flash_lite", "flash-lite"})
EFFORTS: Tuple[str, ...] = ("Minimal", "Low", "Medium", "High", "XHigh")
EFFORT_MAP: Dict[str, str] = {n.lower(): n for n in EFFORTS}
EFFORT_RANK: Dict[str, int] = {n: i for i, n in enumerate(EFFORTS)}
FLOW_DEFAULTS: Dict[str, FlowSpec] = {
    "lookup": FlowSpec("fast", "Low", "Minimal", False), "data_collection": FlowSpec("fast", "Medium", "Minimal", False),
    "coding": FlowSpec("workhorse", "High", "Minimal", False), "testing": FlowSpec("workhorse", "High", "Minimal", False),
    "orchestrator": FlowSpec("workhorse", "High", "Minimal", False), "deep_synthesis": FlowSpec("frontier", "Medium", "Medium", True),
    "spec_author": FlowSpec("frontier", "Medium", "Medium", True), "reviewer": FlowSpec("frontier", "High", "High", True),
    "s1_sensitive": FlowSpec("frontier", "High", "High", True), "promote_maker": FlowSpec("frontier", "High", "High", True),
}
SCHEMA_VERSION, DEFAULT_TTL_DAYS, MAX_JSON_BYTES = 1, 7, 1_048_576
DEFAULT_REGISTRY = "~/.gemini/config/mpm-models.json"
REG_KEYS = frozenset({"schema_version", "ttl_days", "last_verified_at", "models", "active", "user_overrides", "pending", "last_diff"})
REQ_ENTRY_KEYS = frozenset({"id", "label", "slot", "strength_rank", "released_at", "available", "source", "verified_at"})
ENTRY_KEYS = REQ_ENTRY_KEYS | frozenset({"replaces", "efforts", "deprecated"})
PENDING_KEYS = frozenset({"slot", "kind", "id", "current_id", "reason", "recorded_at"})
PENDING_KINDS = frozenset({"frontier_upgrade", "deprecation", "override_warning"})
DIFF_KEYS = frozenset({"added", "removed", "promoted", "deprecated", "pending"})
PROMOTED_KEYS = frozenset({"slot", "from", "to"})
ISO_DATE_RE, MAC_SYS_SYMLINKS = re.compile(r"^\d{4}-\d{2}-\d{2}$"), frozenset({"/var", "/tmp", "/etc"})

def _is_int(v: Any) -> bool: return isinstance(v, int) and not isinstance(v, bool)
def _no_const(tok: str) -> Any: raise ValueError(f"Disallowed JSON constant: {tok}")
def _reg_path(p: Optional[str]) -> str: return os.path.abspath(os.path.expanduser(p or os.environ.get("AGY_MPM_MODELS_FILE") or DEFAULT_REGISTRY))
def _empty_diff() -> Dict[str, List[Any]]: return {"added": [], "removed": [], "promoted": [], "deprecated": [], "pending": []}
def _rank_key(e: Dict[str, Any]) -> Tuple[float, str, str]: return (float(e["strength_rank"]), e["released_at"], e["id"])
def _state_tag(e: Dict[str, Any]) -> Optional[str]: return "deprecated" if e["deprecated"] else ("unavailable" if not e["available"] else None)
def _find_entry(entries: List[Dict[str, Any]], mid: str) -> Optional[Dict[str, Any]]:
    key = mid.lower()
    return next((e for e in entries if e["id"].lower() == key), None)
def _pitem(slot: str, kind: str, mid: str, cid: Optional[str], reason: str, today: str) -> Dict[str, Any]:
    return {"slot": slot, "kind": kind, "id": mid, "current_id": cid, "reason": reason, "recorded_at": today}
def _empty_reg(ttl: int = DEFAULT_TTL_DAYS) -> Dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "ttl_days": ttl, "last_verified_at": None, "models": [],
            "active": {}, "user_overrides": {}, "pending": [], "last_diff": _empty_diff()}

def _no_dup_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"Duplicate JSON key: {k!r}.")
        out[k] = v
    return out

def _txt(val: Any, label: str, max_len: int = 128) -> str:
    if not isinstance(val, str) or not val or val != val.strip() or len(val) > max_len:
        raise ValueError(f"{label} must be a non-empty trimmed string <= {max_len} chars.")
    if any(unicodedata.category(ch).startswith("C") for ch in val):
        raise ValueError(f"{label} must not contain control characters.")
    return val

def _iso(val: Any, label: str) -> str:
    if not isinstance(val, str) or not ISO_DATE_RE.match(val):
        raise ValueError(f"{label} must be a valid YYYY-MM-DD date.")
    date.fromisoformat(val)
    return val

def _eff(val: Any, label: str = "effort") -> str:
    norm = EFFORT_MAP.get(val.strip().lower()) if isinstance(val, str) else None
    if norm is None:
        raise ValueError(f"Invalid {label} {val!r}. Allowed: {', '.join(EFFORTS)}.")
    return norm

def _check_no_symlinks(path: str) -> None:
    parts, cur = [p for p in os.path.abspath(path).split(os.sep) if p], os.sep
    for idx, part in enumerate(parts):
        cur = os.path.join(cur, part)
        if not os.path.islink(cur):
            continue
        ok = (idx < len(parts) - 1 and sys.platform == "darwin" and cur in MAC_SYS_SYMLINKS
              and os.path.realpath(cur) == "/private" + cur)
        if not ok:
            raise ValueError(f"Refusing symlink path component: {cur}")

def _parse_json_bytes(raw: bytes, label: str) -> Any:
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError(f"JSON input from {label} exceeds {MAX_JSON_BYTES} bytes.")
    return json.loads(raw.decode("utf-8"), parse_constant=_no_const, object_pairs_hook=_no_dup_keys)

def _read_json(path: str) -> Any:
    _check_no_symlinks(path)
    try: fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except OSError as exc:
        if exc.errno == errno.ELOOP: raise ValueError(f"Refusing symlink target: {path}") from exc
        raise
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise ValueError(f"Target path is not a regular file: {path}")
    except BaseException:
        os.close(fd); raise
    with os.fdopen(fd, "rb") as fh: return _parse_json_bytes(fh.read(MAX_JSON_BYTES + 1), path)

def _fsync_dir(parent: str) -> None:
    try: dfd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    except OSError: return
    try: os.fsync(dfd)
    except OSError: pass
    finally: os.close(dfd)

def _write_atomic(path: str, payload: Dict[str, Any]) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    _check_no_symlinks(path)
    os.makedirs(parent, mode=0o700, exist_ok=True)
    _check_no_symlinks(path)
    tmp_path: Optional[str] = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=parent, prefix=".mpm-models-", suffix=".tmp", delete=False) as tmp:
            tmp_path = tmp.name
            os.fchmod(tmp.fileno(), 0o600)
            json.dump(payload, tmp, indent=2, ensure_ascii=False, allow_nan=False)
            tmp.write("\n"); tmp.flush(); os.fsync(tmp.fileno())
        _check_no_symlinks(path)
        os.replace(tmp_path, path)
        tmp_path = None
        _fsync_dir(parent)
    finally:
        if tmp_path is not None:
            try: os.unlink(tmp_path)
            except OSError: pass

def _val_efforts(raw: Any) -> List[str]:
    if raw is None:
        return list(EFFORTS)
    if not isinstance(raw, list) or not raw:
        raise ValueError("efforts must be a non-empty list of effort names.")
    seen: List[str] = []
    for item in raw:
        norm = _eff(item, "efforts[]")
        if norm not in seen:
            seen.append(norm)
    return seen

def _val_bool_rank(raw: Dict[str, Any]) -> Tuple[Any, bool, bool]:
    rank, avail, dep = raw["strength_rank"], raw["available"], raw.get("deprecated", False)
    if isinstance(rank, bool) or not isinstance(rank, (int, float)):
        raise ValueError("strength_rank must be a finite non-negative number.")
    try: frank = float(rank)
    except OverflowError as exc: raise ValueError("strength_rank exceeds float range.") from exc
    if not math.isfinite(frank) or frank < 0:
        raise ValueError("strength_rank must be a finite non-negative number.")
    if not isinstance(avail, bool) or not isinstance(dep, bool):
        raise ValueError("available and deprecated must be booleans.")
    return rank, avail, dep

def _val_entry(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict) or (set(raw) - ENTRY_KEYS) or (REQ_ENTRY_KEYS - set(raw)):
        raise ValueError("Malformed catalog entry or unexpected/missing keys.")
    if raw["slot"] not in SLOTS:
        raise ValueError(f"Invalid slot {raw['slot']!r}. Allowed: {', '.join(SLOTS)}.")
    rank, avail, dep = _val_bool_rank(raw)
    rep = None if raw.get("replaces") is None else _txt(raw["replaces"], "replaces")
    return {"id": _txt(raw["id"], "id"), "label": _txt(raw["label"], "label"), "slot": raw["slot"], "strength_rank": rank,
            "released_at": _iso(raw["released_at"], "released_at"), "replaces": rep, "efforts": _val_efforts(raw.get("efforts")),
            "available": avail, "source": _txt(raw["source"], "source", 256), "verified_at": _iso(raw["verified_at"], "verified_at"), "deprecated": dep}

def _val_catalog(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        raise ValueError("Catalog must be a JSON array.")
    entries, seen = [], set()  # type: List[Dict[str, Any]], Set[str]
    for item in raw:
        entry = _val_entry(item)
        low = entry["id"].lower()
        if low in seen:
            raise ValueError(f"Duplicate model id (case-insensitive): {entry['id']!r}.")
        seen.add(low)
        entries.append(entry)
    return entries

def _val_overrides(raw: Any) -> Dict[str, Dict[str, Any]]:
    if not isinstance(raw, dict):
        raise ValueError("user_overrides must be a JSON object.")
    out: Dict[str, Dict[str, Any]] = {}
    for slot, spec in raw.items():
        if slot not in SLOTS or not isinstance(spec, dict) or (set(spec) - {"model", "effort"}):
            raise ValueError(f"Invalid user_overrides entry for {slot!r}.")
        eff = None if spec.get("effort") is None else _eff(spec["effort"], "override effort")
        out[slot] = {"model": _txt(spec.get("model"), "override model"), "effort": eff}
    return out

def _val_pending(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        raise ValueError("pending must be a JSON array.")
    out: List[Dict[str, Any]] = []
    for it in raw:
        if not isinstance(it, dict) or set(it) != PENDING_KEYS or it["slot"] not in SLOTS or it["kind"] not in PENDING_KINDS:
            raise ValueError("Malformed pending entry.")
        cid = None if it["current_id"] is None else _txt(it["current_id"], "pending.current_id")
        out.append({"slot": it["slot"], "kind": it["kind"], "id": _txt(it["id"], "pending.id"), "current_id": cid,
                    "reason": _txt(it["reason"], "pending.reason", 256), "recorded_at": _iso(it["recorded_at"], "pending.recorded_at")})
    return out

def _val_promoted(items: List[Any]) -> List[Dict[str, Optional[str]]]:
    out: List[Dict[str, Optional[str]]] = []
    for it in items:
        if not isinstance(it, dict) or set(it) != PROMOTED_KEYS or it["slot"] not in SLOTS:
            raise ValueError("Malformed last_diff.promoted entry.")
        frm = None if it["from"] is None else _txt(it["from"], "last_diff.promoted[].from")
        to = None if it["to"] is None else _txt(it["to"], "last_diff.promoted[].to")
        out.append({"slot": it["slot"], "from": frm, "to": to})
    return out

def _val_diff(diff: Any) -> Dict[str, List[Any]]:
    if not isinstance(diff, dict) or set(diff) != DIFF_KEYS or not all(isinstance(v, list) for v in diff.values()):
        raise ValueError("last_diff must contain list fields: added, removed, promoted, deprecated, pending.")
    return {"added": [_txt(x, "last_diff.added[]") for x in diff["added"]],
            "removed": [_txt(x, "last_diff.removed[]") for x in diff["removed"]],
            "deprecated": [_txt(x, "last_diff.deprecated[]") for x in diff["deprecated"]],
            "promoted": _val_promoted(diff["promoted"]), "pending": _val_pending(diff["pending"])}

def _val_active_diff(active: Any, diff: Any) -> Tuple[Dict[str, Optional[str]], Dict[str, List[Any]]]:
    if not isinstance(active, dict) or any(k not in SLOTS for k in active):
        raise ValueError("active must be a JSON object keyed by valid slots.")
    return {k: (None if v is None else _txt(v, f"active.{k}")) for k, v in active.items()}, _val_diff(diff)

def _val_reg(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict) or (set(raw) - REG_KEYS) or raw.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Invalid registry object, keys, or schema_version.")
    ttl = raw.get("ttl_days")
    if not _is_int(ttl) or not (1 <= ttl <= 365):
        raise ValueError("ttl_days must be an integer between 1 and 365.")
    active, diff = _val_active_diff(raw.get("active"), raw.get("last_diff", _empty_diff()))
    lv = raw.get("last_verified_at")
    return {"schema_version": SCHEMA_VERSION, "ttl_days": ttl, "last_verified_at": None if lv is None else _iso(lv, "last_verified_at"),
            "models": _val_catalog(raw.get("models")), "active": active, "user_overrides": _val_overrides(raw.get("user_overrides")),
            "pending": _val_pending(raw.get("pending")), "last_diff": diff}

def _load_reg(path: str, allow_missing: bool) -> Optional[Dict[str, Any]]:
    _check_no_symlinks(path)
    if not os.path.exists(path):
        if allow_missing:
            return None
        raise ValueError(f"Registry not found: {path}")
    return _val_reg(_read_json(path))

def _staleness(reg: Optional[Dict[str, Any]], today_arg: Optional[str]) -> Tuple[bool, Optional[int]]:
    if reg is None or reg["last_verified_at"] is None:
        return True, None
    t_str = _iso(today_arg, "--today") if today_arg is not None else date.today().isoformat()
    age = (date.fromisoformat(t_str) - date.fromisoformat(reg["last_verified_at"])).days
    return (age < 0 or age > reg["ttl_days"]), age

def _replaced_ids(entries: List[Dict[str, Any]], slot: str) -> Tuple[List[Dict[str, Any]], Set[str]]:
    slot_by_low = {e["id"].lower(): e for e in entries if e["slot"] == slot}
    avail = [e for e in slot_by_low.values() if e["available"] and not e["deprecated"]]
    tag: Dict[str, str] = {}
    for start in avail:
        skey, cur = start["id"].lower(), start
        while cur["replaces"] is not None:
            nkey = cur["replaces"].lower()
            prev_tag = tag.get(nkey)
            if nkey not in slot_by_low or nkey == skey or prev_tag == "" or prev_tag == skey:
                break
            tag[nkey] = skey if prev_tag is None else ""
            cur = slot_by_low[nkey]
    return avail, set(tag)

def _slot_best(entries: List[Dict[str, Any]], slot: str) -> Tuple[Optional[Dict[str, Any]], Set[str]]:
    avail, replaced = _replaced_ids(entries, slot)
    if not avail:
        return None, replaced
    return max([e for e in avail if e["id"].lower() not in replaced] or avail, key=_rank_key), replaced

def _frontier_state(cur: Optional[Dict[str, Any]]) -> Optional[str]:
    if cur is None:
        return "missing"
    if cur["slot"] != "frontier":
        return f"reclassified to '{cur['slot']}'"
    return _state_tag(cur)

def _reconcile_frontier(cur_id: Optional[str], best: Optional[Dict[str, Any]], by_id_low: Dict[str, Dict[str, Any]],
                        replaced: Set[str], today: str) -> Tuple[Optional[str], List[Dict[str, Any]], List[Dict[str, Any]]]:
    if cur_id is None:
        if not best:
            return None, [], []
        return None, [], [_pitem("frontier", "frontier_upgrade", best["id"], None, f"Frontier candidate '{best['id']}' awaiting approval", today)]
    cur = by_id_low.get(cur_id.lower())
    state = _frontier_state(cur)
    if state is not None:
        return cur_id, [], [_pitem("frontier", "deprecation", best["id"] if best else cur_id, cur_id, f"Active frontier '{cur_id}' is {state}", today)]
    assert cur is not None
    if best and best["id"].lower() != cur_id.lower() and (_rank_key(best) > _rank_key(cur) or cur_id.lower() in replaced):
        return cur_id, [], [_pitem("frontier", "frontier_upgrade", best["id"], cur_id, f"Newer frontier '{best['id']}' available", today)]
    return cur_id, [], []

def _reconcile_slot(slot: str, prev: Dict[str, Any], entries: List[Dict[str, Any]],
                    by_id_low: Dict[str, Dict[str, Any]], today: str) -> Tuple[Optional[str], List[Dict[str, Any]], List[Dict[str, Any]]]:
    best, replaced = _slot_best(entries, slot)
    cur_id, ov = prev["active"].get(slot), prev["user_overrides"].get(slot)
    if slot == "frontier":
        nxt, prom, pend = _reconcile_frontier(cur_id, best, by_id_low, replaced, today)
    elif ov is not None:
        nxt, prom, pend = cur_id, [], []
    else:
        nxt = best["id"] if best else None
        prom, pend = ([{"slot": slot, "from": cur_id, "to": nxt}] if nxt != cur_id else []), []
    if ov is not None:
        ov_e = by_id_low.get(ov["model"].lower())
        ov_state = "missing" if ov_e is None else (f"reclassified to '{ov_e['slot']}'" if ov_e["slot"] != slot else _state_tag(ov_e))
        if ov_state is not None:
            ov_id = ov_e["id"] if ov_e else ov["model"]
            pend.append(_pitem(slot, "override_warning", ov_id, ov_id, f"Overridden {slot} '{ov_id}' is {ov_state}", today))
    return nxt, prom, pend

def _reconcile_ingest(prev: Dict[str, Any], entries: List[Dict[str, Any]], today: str) -> Dict[str, Any]:
    old_by_low = {e["id"].lower(): e for e in prev["models"]}
    for e in entries:
        old = old_by_low.get(e["id"].lower())
        if old is not None and old["slot"] != "frontier" and e["slot"] == "frontier":
            raise ValueError(f"Refusing upward slot reclassification of {e['id']!r} from '{old['slot']}' to 'frontier'.")
    old_by_id, by_id = {e["id"]: e for e in prev["models"]}, {e["id"]: e for e in entries}
    by_id_low = {e["id"].lower(): e for e in entries}
    new_active, promoted, pending = dict(prev["active"]), [], []  # type: Dict[str, Optional[str]], List[Dict[str, Any]], List[Dict[str, Any]]
    for slot in SLOTS:
        new_active[slot], prom, pend = _reconcile_slot(slot, prev, entries, by_id_low, today)
        promoted.extend(prom); pending.extend(pend)
    dep = sorted(eid for eid, e in by_id.items() if e["deprecated"] and not (old_by_id.get(eid) or {}).get("deprecated"))
    diff = {"added": sorted(set(by_id) - set(old_by_id)), "removed": sorted(set(old_by_id) - set(by_id)), "promoted": promoted, "deprecated": dep, "pending": pending}
    return {"schema_version": SCHEMA_VERSION, "ttl_days": prev["ttl_days"], "last_verified_at": today, "models": entries,
            "active": new_active, "user_overrides": dict(prev["user_overrides"]), "pending": pending, "last_diff": diff}

def _cmd_init(args: argparse.Namespace) -> None:
    path = _reg_path(args.registry)
    if not _is_int(args.ttl_days) or not (1 <= args.ttl_days <= 365):
        raise ValueError("--ttl-days must be an integer between 1 and 365.")
    existing, reg = _load_reg(path, True), _empty_reg(args.ttl_days)
    if existing is not None and not args.force:
        reg["user_overrides"] = existing["user_overrides"]
    _write_atomic(path, reg)
    print(json.dumps({"registry": path, "ttl_days": reg["ttl_days"], "preserved_overrides": sorted(reg["user_overrides"])}))

def _cmd_ingest(args: argparse.Namespace) -> None:
    path = _reg_path(args.registry)
    today = _iso(args.today, "--today") if args.today is not None else date.today().isoformat()
    raw = (_read_json(os.path.abspath(os.path.expanduser(args.file))) if args.file is not None
           else _parse_json_bytes(sys.stdin.buffer.read(MAX_JSON_BYTES + 1), "stdin"))
    updated = _reconcile_ingest(_load_reg(path, True) or _empty_reg(), _val_catalog(raw), today)
    _write_atomic(path, updated)
    print(json.dumps({"registry": path, "count": len(updated["models"]), "active": updated["active"],
                      "pending_count": len(updated["pending"]), "last_diff": updated["last_diff"]}))

def _cmd_approve(args: argparse.Namespace) -> None:
    path, mid = _reg_path(args.registry), _txt(args.id, "--id")
    reg = _load_reg(path, False)
    assert reg is not None
    entry = next((e for e in reg["models"] if e["id"] == mid), None)
    if entry is None or entry["slot"] != args.slot or not entry["available"] or entry["deprecated"]:
        raise ValueError(f"Model {mid!r} is not an available non-deprecated '{args.slot}' catalog entry.")
    reg["active"][args.slot] = mid
    reg["pending"] = [p for p in reg["pending"] if not (p["slot"] == args.slot and p["kind"] in ("frontier_upgrade", "deprecation"))]
    _write_atomic(path, reg)
    print(json.dumps({"registry": path, "slot": args.slot, "active": mid, "pending_count": len(reg["pending"])}))

def _cmd_override(args: argparse.Namespace) -> None:
    path = _reg_path(args.registry)
    reg = _load_reg(path, True) or _empty_reg()
    if args.clear:
        if args.effort is not None:
            raise ValueError("--effort cannot be used with --clear.")
        reg["user_overrides"].pop(args.slot, None)
    else:
        mid = _txt(args.model, "--model")
        eff = None if args.effort is None else _eff(args.effort)
        if args.slot == "frontier":
            entry = _find_entry(reg["models"], mid)
            if not ((entry is not None and entry["slot"] == "frontier") or (entry is None and mid == FALLBACK_ALIASES["frontier"])):
                raise ValueError(f"Cannot override slot 'frontier' with non-frontier model {mid!r}.")
            if eff is not None and EFFORT_RANK[eff] < EFFORT_RANK["High"]:
                raise ValueError(f"Cannot override slot 'frontier' with effort < High (got '{eff}').")
        reg["user_overrides"][args.slot] = {"model": mid, "effort": eff}
    reg["pending"] = [p for p in reg["pending"] if not (p["slot"] == args.slot and p["kind"] == "override_warning")]
    _write_atomic(path, reg)
    print(json.dumps({"registry": path, "slot": args.slot, "override": reg["user_overrides"].get(args.slot)}))

def _resolve_model(reg: Optional[Dict[str, Any]], slot: str, cli_model: Optional[str]) -> Tuple[str, str]:
    if cli_model is not None:
        return _txt(cli_model, "--override-model"), "cli_override"
    if reg and slot in reg["user_overrides"]:
        return reg["user_overrides"][slot]["model"], "user_override"
    return (str(reg["active"][slot]), "active") if (reg and reg["active"].get(slot)) else (FALLBACK_ALIASES[slot], "fallback")

def _enforce_lock(flow: str, slot: str, model: str, effort: str, min_effort: str, entry: Optional[Dict[str, Any]]) -> None:
    if EFFORT_RANK[effort] < EFFORT_RANK[min_effort]:
        raise ValueError(f"Flow '{flow}' is locked to effort >= {min_effort} (got '{effort}').")
    allowed = (entry["slot"] == slot) if entry is not None else (slot == "frontier" and model == FALLBACK_ALIASES["frontier"])
    if not allowed:
        raise ValueError(f"Flow '{flow}' is locked to slot '{slot}'; rejecting model {model!r}.")

def _resolve_warnings(reg: Optional[Dict[str, Any]], stale: bool, age: Optional[int], slot: str,
                      model: str, source: str, entry: Optional[Dict[str, Any]]) -> List[str]:
    if reg is None:
        return ["Registry missing; using generic fallback alias."]
    warnings: List[str] = []
    if age is not None and age < 0:
        warnings.append(f"future_verified_at: last_verified_at is ahead of today (age_days={age}).")
    elif stale:
        warnings.append(f"Registry stale (age_days={age}, ttl_days={reg['ttl_days']}).")
    if source == "user_override" and entry is None:
        warnings.append(f"Overridden model {model!r} is missing from catalog.")
    elif entry and _state_tag(entry):
        warnings.append(f"Selected model {model!r} is {_state_tag(entry)}.")
    if source in ("active", "user_override") and entry is not None and entry["slot"] != slot:
        warnings.append(f"Selected {source} model {model!r} slot mismatch ('{entry['slot']}' != '{slot}').")
    return warnings

def _cmd_resolve(args: argparse.Namespace) -> None:
    reg = _load_reg(_reg_path(args.registry), True)
    spec = FLOW_DEFAULTS[args.flow]
    model, source = _resolve_model(reg, spec.slot, args.override_model)
    ov_eff = reg["user_overrides"][spec.slot].get("effort") if (reg and source == "user_override") else None
    effort = _eff(next(c for c in (args.override_effort, args.effort, ov_eff, spec.effort) if c is not None))
    entry = _find_entry(reg["models"], model) if reg else None
    if spec.locked:
        _enforce_lock(args.flow, spec.slot, model, effort, spec.min_effort, entry)
    stale, age = _staleness(reg, args.today)
    warnings = _resolve_warnings(reg, stale, age, spec.slot, model, source, entry)
    out = {"flow": args.flow, "slot": spec.slot, "model": model, "effort": effort, "source": source,
           "locked": spec.locked, "stale": stale, "age_days": age, "pending_count": len(reg["pending"]) if reg else 0, "warnings": warnings}
    print(json.dumps(out, indent=2) if args.json else f"{args.flow}: {model} ({effort}) [slot={spec.slot}, source={source}, locked={spec.locked}, stale={stale}]")

def _cmd_status(args: argparse.Namespace) -> None:
    path = _reg_path(args.registry)
    reg = _load_reg(path, True)
    stale, age = _staleness(reg, args.today)
    amap = reg["active"] if reg else {}
    active = {s: amap.get(s) or FALLBACK_ALIASES[s] for s in SLOTS}
    warnings = [f"future_verified_at: last_verified_at is ahead of today (age_days={age})."] if (age is not None and age < 0) else []
    out = {"registry": path, "exists": reg is not None, "stale": stale, "age_days": age,
           "ttl_days": reg["ttl_days"] if reg else DEFAULT_TTL_DAYS, "last_verified_at": reg["last_verified_at"] if reg else None,
           "catalog_count": len(reg["models"]) if reg else 0, "active": active, "user_overrides": reg["user_overrides"] if reg else {},
           "pending_count": len(reg["pending"]) if reg else 0, "pending": reg["pending"] if reg else [], "warnings": warnings}
    print(json.dumps(out, indent=2) if args.json else f"registry={path} exists={out['exists']} stale={stale} age_days={age} pending={out['pending_count']} active={active}")

def _cmd_diff(args: argparse.Namespace) -> None:
    reg = _load_reg(_reg_path(args.registry), True)
    diff = reg["last_diff"] if reg else _empty_diff()
    print(json.dumps({"exists": reg is not None, "last_diff": diff}, indent=2) if args.json else json.dumps(diff))

_CMD_FLAGS: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {
    "init": [("--force", {"action": "store_true"}), ("--ttl-days", {"type": int, "default": DEFAULT_TTL_DAYS})],
    "ingest": [("--today", {"default": None})], "diff": [("--json", {"action": "store_true"})],
    "approve": [("--slot", {"required": True, "choices": SLOTS}), ("--id", {"required": True})],
    "override": [("--slot", {"required": True, "choices": SLOTS}), ("--effort", {"default": None})],
    "status": [("--today", {"default": None}), ("--json", {"action": "store_true"})],
    "resolve": [("--flow", {"required": True, "choices": sorted(FLOW_DEFAULTS)}), ("--effort", {"default": None}),
                ("--override-model", {"default": None}), ("--override-effort", {"default": None}),
                ("--today", {"default": None}), ("--json", {"action": "store_true"})],
}

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Dynamic abstract-slot model registry CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, flags in _CMD_FLAGS.items():
        p = sub.add_parser(name)
        p.add_argument("--registry", default=None)
        for flag, kw in flags:
            p.add_argument(flag, **kw)
        if name == "ingest":
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--file", default=None); g.add_argument("--stdin", action="store_true")
        elif name == "override":
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--model", default=None); g.add_argument("--clear", action="store_true")
    return parser

def main() -> int:
    dispatch = {"init": _cmd_init, "ingest": _cmd_ingest, "approve": _cmd_approve,
                "override": _cmd_override, "resolve": _cmd_resolve, "status": _cmd_status, "diff": _cmd_diff}
    try:
        args = _build_parser().parse_args()
        dispatch[args.command](args)
        return 0
    except (ValueError, OSError, json.JSONDecodeError, OverflowError, RecursionError) as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1

if __name__ == "__main__":
    sys.exit(main())
