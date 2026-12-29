#!/usr/bin/env python3
"""MPM Git Guard: Snapshot, audit, restore, and secret scanning for multi-agent workflows.

Subcommands:
  snapshot     Capture pre-wave baseline (untracked files, modified files, stash, metadata).
  audit        Detect tracked/untracked deletions, missing baseline files, or dangerous tool calls.
  restore      Recover deleted files from baseline tarball without clobbering new work.
  secret-scan     Audit changed files for secret and credential patterns.
  review-trailer  Emit sanitized reviewer-only commit/PR/merge audit trailers.
  review-config   Read or persist per-project .agents/mpm-config.json trailer opt-in.
  review-log      Append or query local .agents/audit/review-log.jsonl audit entries.

Pure Python 3 standard library only.
"""

import argparse
from datetime import datetime, timezone
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple

# Ensure scripts directory is on sys.path for guard_common
SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from guard_common import (  # noqa: E402
    SECRET_PATTERNS,
    DANGEROUS_PATTERNS,
    run_git_cmd as run_git,
    parse_porcelain_status,
    load_baseline_files as load_baseline_untracked,
    find_missing_baseline as check_missing_untracked,
)


def verify_git_repo(repo: str) -> None:
    """Verify repo directory is a valid git repository or exit with error."""
    if not os.path.isdir(repo):
        _die_error(ValueError(f"Repository directory '{repo}' does not exist."))
    if not _is_git_repo(repo):
        _die_error(ValueError(f"'{repo}' is not inside a git work tree."))


def get_git_head_and_branch(repo: str) -> Tuple[Optional[str], str]:
    """Get HEAD commit SHA (or None if 0 commits) and current branch name."""
    code, out, _ = run_git(repo, ["rev-parse", "--verify", "HEAD"])
    code_br, out_br, _ = run_git(repo, ["symbolic-ref", "--short", "HEAD"])
    return (out.strip() if code == 0 else None), (out_br.strip() if code_br == 0 else "HEAD")


def get_untracked_files(repo: str) -> List[str]:
    """Get sorted list of untracked non-ignored files in repository."""
    res = subprocess.run(["git", "-C", repo, "ls-files", "--others", "--exclude-standard", "-z"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return sorted(p for raw in res.stdout.split(b"\0") for p in [raw.decode("utf-8", errors="replace").strip()] if p)


def get_modified_tracked_files(repo: str) -> List[str]:
    """Get list of tracked files that are currently modified or staged on disk."""
    modified, _, _ = parse_porcelain_status(repo)
    return [p for p in modified if os.path.exists(os.path.join(repo, p))]


def build_backup_tarball(repo: str, files_to_backup: List[str], tar_path: str) -> int:
    """Archive specified relative paths into a compressed tarball."""
    count = 0
    with tarfile.open(tar_path, "w:gz") as tar:
        for rel_path in files_to_backup:
            full_path = os.path.join(repo, rel_path)
            if os.path.exists(full_path):
                tar.add(full_path, arcname=rel_path, recursive=False)
                count += 1
    return count


def cmd_snapshot(args: argparse.Namespace) -> None:
    """Create a pre-wave baseline backup with untracked/modified files and metadata."""
    repo, out_dir = os.path.abspath(args.repo), os.path.abspath(args.out)
    verify_git_repo(repo)
    os.makedirs(out_dir, exist_ok=True)
    head_sha, branch = get_git_head_and_branch(repo)
    untracked, modified = get_untracked_files(repo), get_modified_tracked_files(repo)
    stash_sha: Optional[str] = None
    if head_sha:
        code, out, _ = run_git(repo, ["stash", "create"])
        stash_sha = out.strip() if code == 0 and out.strip() else None
    with open(os.path.join(out_dir, "baseline-untracked.txt"), "w", encoding="utf-8") as f:
        f.write("".join(p + "\n" for p in untracked))
    archived_count = build_backup_tarball(repo, sorted(set(untracked + modified)), os.path.join(out_dir, "pre-wave-backup.tar.gz"))
    _, status_out, _ = run_git(repo, ["status", "--short"])
    meta = {
        "repo": repo, "head": head_sha, "branch": branch, "stash_sha": stash_sha,
        "untracked_count": len(untracked), "modified_count": len(modified),
        "archived_count": archived_count, "status_lines": [ln for ln in status_out.splitlines() if ln.strip()],
    }
    with open(os.path.join(out_dir, "baseline-meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"[SNAPSHOT] Baseline created in {out_dir}")
    print(f"  Head: {head_sha or '0-commit (EMPTY)'} | Branch: {branch}")
    print(f"  Untracked: {len(untracked)} | Modified: {len(modified)} | Archived: {archived_count}")
    if stash_sha:
        print(f"  Stash SHA: {stash_sha}")


def check_tracked_deletions(repo: str, allowed: Set[str]) -> List[str]:
    """Scan git status for tracked deletions not covered by allowed list."""
    _, deleted, _ = parse_porcelain_status(repo)
    return [p for p in deleted if p not in allowed]


def check_transcript_commands(transcript_path: str) -> List[Dict[str, str]]:
    """Scan recent run_command tool calls in transcript for dangerous patterns."""
    if not os.path.isfile(transcript_path):
        return []
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            lines = f.readlines()[-50:]
    except Exception:
        return []
    hits: List[Dict[str, str]] = []
    for line in lines:
        try:
            entry = json.loads(line.strip()) if line.strip() else {}
        except Exception:
            continue
        for call in entry.get("tool_calls", []):
            cmd = call.get("args", {}).get("CommandLine", "")
            hits.extend({"pattern": lbl, "command": cmd} for lbl, pat in DANGEROUS_PATTERNS if pat.search(cmd))
    return hits


def cmd_audit(args: argparse.Namespace) -> None:
    """Audit working tree against baseline for deletions and missing files."""
    repo, baseline_dir = os.path.abspath(args.repo), os.path.abspath(args.baseline)
    verify_git_repo(repo)
    allowed = set(args.allowed_deletes or [])
    deleted_tracked = check_tracked_deletions(repo, allowed)
    missing_untracked = check_missing_untracked(repo, load_baseline_untracked(baseline_dir), allowed)
    transcript_hits = check_transcript_commands(os.path.abspath(args.transcript)) if args.transcript else []
    is_clean = not deleted_tracked and not missing_untracked and not transcript_hits
    print(json.dumps({"status": "PASS" if is_clean else "FAIL", "deleted_tracked": deleted_tracked, "missing_untracked": missing_untracked, "transcript_hits": transcript_hits}, indent=2))
    if not is_clean:
        print("\n[FAIL] Deletions or dangerous operations detected!", file=sys.stderr)
        if deleted_tracked:
            print(f"  Tracked deletions: {deleted_tracked}", file=sys.stderr)
        if missing_untracked:
            print(f"  Missing baseline files: {missing_untracked}", file=sys.stderr)
        if transcript_hits:
            print(f"  Dangerous commands in transcript: {len(transcript_hits)}", file=sys.stderr)
        sys.exit(2)
    print("\n[PASS] Working tree audit clean: zero unapproved deletions.", file=sys.stdout)
    sys.exit(0)


def cmd_restore(args: argparse.Namespace) -> None:
    """Restore deleted files from baseline tarball."""
    repo = os.path.abspath(args.repo)
    baseline_dir = os.path.abspath(args.baseline)
    tar_path = os.path.join(baseline_dir, "pre-wave-backup.tar.gz")

    if not os.path.isfile(tar_path):
        sys.stderr.write(f"Error: Baseline archive '{tar_path}' not found.\n")
        sys.exit(1)

    restored = 0
    with tarfile.open(tar_path, "r:gz") as tar:
        for member in tar.getmembers():
            dest = os.path.join(repo, member.name)
            if args.only_missing and os.path.exists(dest):
                continue
            if sys.version_info >= (3, 12):
                tar.extract(member, path=repo, filter="data")
            else:
                tar.extract(member, path=repo)
            restored += 1

    mode_str = "missing only" if args.only_missing else "forced overwrite"
    print(f"[RESTORE] Successfully restored {restored} files ({mode_str}) into {repo}")


def cmd_secret_scan(args: argparse.Namespace) -> None:
    """Scan given files for secret and credential patterns."""
    repo = os.path.abspath(args.repo)
    findings: List[Tuple[str, int, str]] = []

    for rel_path in args.files:
        full_path = rel_path if os.path.isabs(rel_path) else os.path.join(repo, rel_path)
        if not os.path.isfile(full_path):
            continue
        try:
            with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                for line_no, line in enumerate(f, start=1):
                    for label, pattern in SECRET_PATTERNS:
                        if pattern.search(line):
                            findings.append((rel_path, line_no, label))
        except Exception as exc:
            sys.stderr.write(f"Warning: Could not scan {rel_path}: {exc}\n")

    if findings:
        print("[FAIL] Potential secrets detected:")
        for path, line_no, label in findings:
            print(f"  {path}:{line_no} [{label}]")
        sys.exit(1)

    print("[PASS] Secret scan clean: zero detected credential patterns.")
    sys.exit(0)


REVIEWER_ROLES: FrozenSet[str] = frozenset({
    "code-critic",
    "security-auditor",
    "incident-verifier",
    "business-critic",
    "victory-auditor",
    "reviewer",
    "challenger",
})
_MAX_MODEL_LEN = 64
_MAX_EFFORT_LEN = 24
_MAX_BRANCH_LEN = 128
_CONFIG_REL = (".agents", "mpm-config.json")
_AUDIT_LOG_REL = (".agents", "audit", "review-log.jsonl")
_GITIGNORE_HINT = ".agents/audit/"
_HEX_SHA_RE = re.compile(r"\A[0-9a-fA-F]{7,40}\Z")
_HEX_PREFIX_RE = re.compile(r"\A[0-9a-fA-F]{4,40}\Z")
_FORBIDDEN_UNICODE_CATEGORIES: FrozenSet[str] = frozenset({"Cc", "Cf", "Zl", "Zp"})
_FORBIDDEN_DELIMITERS: FrozenSet[str] = frozenset({"|", "(", ")"})


def _has_control_chars(value: str) -> bool:
    """Return True if value contains control, format/bidi, or Unicode line/paragraph separator chars."""
    return any(
        ord(ch) < 32 or ord(ch) == 127 or unicodedata.category(ch) in _FORBIDDEN_UNICODE_CATEGORIES
        for ch in value
    )


def _validate_trailer_field(field: str, value: str, max_len: int) -> str:
    """Validate a single trailer field for emptiness, control chars, delimiters, length, and secrets."""
    if not value:
        raise ValueError(f"Empty {field} in --reviewer spec.")
    if _has_control_chars(value):
        raise ValueError(f"Invalid control character in {field}.")
    if any(ch in _FORBIDDEN_DELIMITERS for ch in value):
        raise ValueError(f"Delimiters '|', '(', and ')' are not allowed in {field}.")
    if len(value) > max_len:
        raise ValueError(f"{field} exceeds maximum length of {max_len} characters.")
    _check_secret_free(field, value)
    return value


def _validate_round(round_num: Optional[int]) -> Optional[int]:
    """Validate optional review round integer (1..99), explicitly rejecting booleans."""
    if round_num is None:
        return None
    if isinstance(round_num, bool) or not isinstance(round_num, int) or not (1 <= round_num <= 99):
        raise ValueError(f"--round must be an integer between 1 and 99 (got {round_num!r}).")
    return round_num


def _parse_reviewer_spec(spec: str) -> Tuple[str, str, str]:
    """Parse and validate a ROLE:MODEL:EFFORT reviewer specification."""
    if _has_control_chars(spec):
        raise ValueError("Reviewer spec must be single-line without control characters.")
    parts = spec.split(":")
    if len(parts) != 3:
        raise ValueError(
            f"Invalid --reviewer format (got {len(parts)} colon-separated fields; expected ROLE:MODEL:EFFORT)."
        )
    role = parts[0].strip().lower().replace("_", "-")
    model, effort = parts[1].strip(), parts[2].strip()
    if role not in REVIEWER_ROLES:
        allowed = ", ".join(sorted(REVIEWER_ROLES))
        raise ValueError(
            f"Rejected non-reviewer role '{role}': maker/worker/implementer/orchestrator metadata "
            f"is banned in commit/PR/merge trailers. Allowed roles: {allowed}."
        )
    return (
        role,
        _validate_trailer_field("model", model, _MAX_MODEL_LEN),
        _validate_trailer_field("effort", effort, _MAX_EFFORT_LEN),
    )


def _dedup_reviewers(reviewers: List[Tuple[str, str, str]]) -> List[Tuple[str, str, str]]:
    """Deduplicate parsed (role, model, effort) tuples preserving first-seen order."""
    seen: Set[Tuple[str, str, str]] = set()
    return [entry for entry in reviewers if not (entry in seen or seen.add(entry))]


def _build_review_trailers(
    reviewers: List[Tuple[str, str, str]], verdict: str, round_num: Optional[int]
) -> List[str]:
    """Build deduplicated RFC-822/Git trailer lines preserving reviewer order."""
    validated_round = _validate_round(round_num)
    trailers = [f"Reviewed-By-Model: {r} | {m} ({e})" for r, m, e in _dedup_reviewers(reviewers)]
    trailers.append(f"Review-Verdict: {verdict}")
    if validated_round is not None:
        trailers.append(f"Review-Round: {validated_round}")
    return trailers


def _resolve_safe_path(repo: str, rel_parts: Tuple[str, ...]) -> str:
    """Resolve repo/rel_parts rejecting symlinks on any segment that escape repo."""
    repo_real = os.path.realpath(repo)
    cur = repo
    for part in rel_parts:
        cur = os.path.join(cur, part)
        real = os.path.realpath(cur)
        if os.path.commonpath([repo_real, real]) != repo_real or real == repo_real:
            raise ValueError(f"Path '{os.path.join(*rel_parts)}' escapes repository via symlink.")
    return cur


def _check_secret_free(field: str, value: str) -> None:
    """Raise ValueError if value matches any credential pattern."""
    for label, pattern in SECRET_PATTERNS:
        if pattern.search(value):
            raise ValueError(f"Potential secret detected in {field} [{label}].")


def _is_git_repo(repo: str) -> bool:
    code, out, _ = run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    return code == 0 and out.strip() == "true"


def _is_audit_gitignored(repo: str) -> bool:
    """Return True if .agents/audit/review-log.jsonl is ignored by git or .gitignore."""
    if _is_git_repo(repo):
        return run_git(repo, ["check-ignore", "-q", "/".join(_AUDIT_LOG_REL)])[0] == 0
    gi = os.path.join(repo, ".gitignore")
    accepted = {".agents", ".agents/", "/.agents", "/.agents/", ".agents/audit", ".agents/audit/", "/.agents/audit", "/.agents/audit/"}
    if not os.path.isfile(gi):
        return False
    with open(gi, "r", encoding="utf-8", errors="replace") as f:
        return any(line.strip() in accepted for line in f)


def _load_review_config(repo: str) -> Tuple[str, Dict[str, Any], Optional[bool]]:
    """Read and validate .agents/mpm-config.json -> (path, data, opt_in_or_None)."""
    cfg_path = _resolve_safe_path(repo, _CONFIG_REL)
    if not os.path.exists(cfg_path) and not os.path.islink(cfg_path):
        return cfg_path, {}, None
    if not os.path.isfile(cfg_path):
        raise ValueError(f"Config path '{cfg_path}' is not a regular file.")
    with open(cfg_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Config file '.agents/mpm-config.json' must contain a JSON object.")
    val = data.get("review_trailers_in_commit")
    if val is not None and not isinstance(val, bool):
        raise ValueError("'review_trailers_in_commit' must be a JSON boolean or null.")
    return cfg_path, data, val


def _atomic_write_json(path: str, data: Dict[str, Any]) -> None:
    """Atomically write JSON dict (0o644, UTF-8, trailing newline)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".mpm-config.", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _die_error(exc: Exception) -> None:
    sys.stderr.write(f"Error: {exc}\n")
    sys.exit(1)


def cmd_review_config(args: argparse.Namespace) -> None:
    """Read or persist per-project .agents/mpm-config.json trailer opt-in state."""
    repo = os.path.abspath(args.repo)
    try:
        if not os.path.isdir(repo):
            raise ValueError(f"Repository directory '{repo}' does not exist.")
        cfg_path, data, val = _load_review_config(repo)
        if args.trailers is not None:
            val = args.trailers == "on"
            data["review_trailers_in_commit"] = val
            _atomic_write_json(cfg_path, data)
        ignored = _is_audit_gitignored(repo)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        _die_error(exc)
    out: Dict[str, Any] = {
        "repo": repo, "config_path": cfg_path, "review_trailers_in_commit": val,
        "state": "unset" if val is None else ("on" if val else "off"), "audit_gitignored": ignored,
    }
    if not ignored:
        out["gitignore_hint"] = _GITIGNORE_HINT
    print(json.dumps(out, indent=2, ensure_ascii=False))


def _resolve_commit_and_branch(repo: str, commit_arg: Optional[str], branch_arg: Optional[str]) -> Tuple[Optional[str], str]:
    git_head, git_branch = get_git_head_and_branch(repo) if _is_git_repo(repo) else (None, "")
    commit = git_head.lower() if git_head else None
    if commit_arg is not None:
        if not _HEX_SHA_RE.match(commit_arg):
            raise ValueError("--commit must be a 7..40 character hex SHA.")
        commit = commit_arg.lower()
    branch = git_branch if branch_arg is None else branch_arg.strip()
    if _has_control_chars(branch) or len(branch) > _MAX_BRANCH_LEN:
        raise ValueError(f"--branch must be single-line and <= {_MAX_BRANCH_LEN} characters.")
    _check_secret_free("--branch", branch)
    return commit, branch


def _cmd_review_log_record(repo: str, args: argparse.Namespace) -> None:
    round_num = _validate_round(args.round)
    reviewers = _dedup_reviewers([_parse_reviewer_spec(s) for s in args.reviewer])
    commit, branch = _resolve_commit_and_branch(repo, args.commit, args.branch)
    trailers_flag = (args.trailers_in_commit == "true") if args.trailers_in_commit is not None else (_load_review_config(repo)[2] is True)
    log_path = _resolve_safe_path(repo, _AUDIT_LOG_REL)
    if os.path.islink(log_path) or (os.path.exists(log_path) and not os.path.isfile(log_path)):
        raise ValueError(f"Audit log path '{log_path}' must be a regular non-symlink file.")
    entry: Dict[str, Any] = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "commit": commit, "branch": branch,
        "reviewers": [{"role": r, "model": m, "effort": e} for r, m, e in reviewers],
        "verdict": args.verdict, "round": round_num, "trailers_in_commit": trailers_flag,
    }
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(log_path, flags, 0o644), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps(entry, indent=2, ensure_ascii=False))


def _matches_log_filters(obj: Dict[str, Any], commit_prefix: Optional[str], role_filter: Optional[str]) -> bool:
    if commit_prefix and not str(obj.get("commit") or "").lower().startswith(commit_prefix):
        return False
    if role_filter:
        revs = obj.get("reviewers")
        return isinstance(revs, list) and any(
            isinstance(rv, dict) and str(rv.get("role") or "").strip().lower().replace("_", "-") == role_filter
            for rv in revs
        )
    return True


def _read_log_entries(log_path: str, commit_prefix: Optional[str], role_filter: Optional[str]) -> Tuple[List[Dict[str, Any]], int]:
    matched: List[Dict[str, Any]] = []
    corrupt = 0
    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                corrupt += 1
                continue
            if not isinstance(obj, dict):
                corrupt += 1
            elif _matches_log_filters(obj, commit_prefix, role_filter):
                matched.append(obj)
    return matched, corrupt


def _cmd_review_log_query(repo: str, args: argparse.Namespace) -> None:
    if not (1 <= args.limit <= 500):
        raise ValueError("--limit must be between 1 and 500.")
    if args.commit is not None and not _HEX_PREFIX_RE.match(args.commit):
        raise ValueError("--commit prefix in --query mode must be 4..40 hex characters.")
    role_filter = None if args.role is None else args.role.strip().lower().replace("_", "-")
    if role_filter is not None and (not role_filter or _has_control_chars(role_filter)):
        raise ValueError("--role must be a non-empty single-line string.")
    log_path = _resolve_safe_path(repo, _AUDIT_LOG_REL)
    if not os.path.exists(log_path) and not os.path.islink(log_path):
        print(json.dumps({"count": 0, "total_matched": 0, "corrupt_lines": 0, "entries": []}, indent=2))
        return
    if not os.path.isfile(log_path):
        raise ValueError(f"Audit log path '{log_path}' is not a regular file.")
    matched, corrupt = _read_log_entries(log_path, args.commit.lower() if args.commit else None, role_filter)
    if corrupt:
        sys.stderr.write(f"Warning: Skipped {corrupt} corrupt line(s) in '{log_path}'.\n")
    matched.reverse()
    page = matched[:args.limit]
    print(json.dumps({"count": len(page), "total_matched": len(matched), "corrupt_lines": corrupt, "entries": page}, indent=2, ensure_ascii=False))


def cmd_review_log(args: argparse.Namespace) -> None:
    """Append a reviewer-only audit entry or query .agents/audit/review-log.jsonl."""
    repo = os.path.abspath(args.repo)
    try:
        if not os.path.isdir(repo):
            raise ValueError(f"Repository directory '{repo}' does not exist.")
        if bool(args.query) == bool(args.reviewer):
            raise ValueError("Specify exactly one mode: --reviewer (record) or --query (query).")
        (_cmd_review_log_query if args.query else _cmd_review_log_record)(repo, args)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        _die_error(exc)


def cmd_review_trailer(args: argparse.Namespace) -> None:
    """Validate and emit reviewer-only audit trailers for commits, PRs, or merges."""
    try:
        round_num = _validate_round(args.round)
        reviewers = [_parse_reviewer_spec(spec) for spec in args.reviewer]
    except ValueError as exc:
        _die_error(exc)
    trailers = _build_review_trailers(reviewers, args.verdict, round_num)
    if args.format == "json":
        git_args = [tok for line in trailers for tok in ("--trailer", line)]
        print(json.dumps({"trailers": trailers, "git_args": git_args}, indent=2))
    else:
        print("\n".join(trailers))


def _add_reviewer_args(parser: argparse.ArgumentParser, required: bool) -> None:
    parser.add_argument("--reviewer", action="append", required=required, help="Approving reviewer ROLE:MODEL:EFFORT (repeatable)")
    parser.add_argument("--verdict", default="APPROVE", choices=("APPROVE",), help="Review verdict (APPROVE)")
    parser.add_argument("--round", type=int, default=None, help="Optional review round number (1..99)")


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for git-guard subcommands."""
    parser = argparse.ArgumentParser(description="MPM Git Guard & Deletion Shield")
    subparsers = parser.add_subparsers(dest="command", required=True)
    snap = subparsers.add_parser("snapshot", help="Create pre-wave baseline backup")
    snap.add_argument("--repo", required=True, help="Repository root directory")
    snap.add_argument("--out", required=True, help="Output scratch directory")
    audit = subparsers.add_parser("audit", help="Audit working tree against baseline")
    audit.add_argument("--repo", required=True, help="Repository root directory")
    audit.add_argument("--baseline", required=True, help="Baseline directory containing snapshot")
    audit.add_argument("--allowed-deletes", nargs="*", help="File paths approved for deletion")
    audit.add_argument("--transcript", help="Path to transcript.jsonl for command auditing")
    restore = subparsers.add_parser("restore", help="Restore files from baseline backup")
    restore.add_argument("--repo", required=True, help="Repository root directory")
    restore.add_argument("--baseline", required=True, help="Baseline directory containing snapshot")
    restore.add_argument("--only-missing", action="store_true", default=True, help="Restore only missing files (default)")
    restore.add_argument("--force", dest="only_missing", action="store_false", help="Force overwrite existing files")
    scan = subparsers.add_parser("secret-scan", help="Scan specified files for secrets")
    scan.add_argument("--repo", required=True, help="Repository root directory")
    scan.add_argument("--files", nargs="+", required=True, help="File paths to scan")
    trailer = subparsers.add_parser("review-trailer", help="Emit sanitized reviewer-only audit trailers")
    _add_reviewer_args(trailer, required=True)
    trailer.add_argument("--format", default="text", choices=("text", "json"), help="Output format: text or json")
    rcfg = subparsers.add_parser("review-config", help="Read or set .agents/mpm-config.json trailer opt-in")
    rcfg.add_argument("--repo", default=".", help="Repository root directory")
    rcfg.add_argument("--trailers", choices=("on", "off"), default=None, help="Persist review_trailers_in_commit")
    rlog = subparsers.add_parser("review-log", help="Append or query .agents/audit/review-log.jsonl")
    rlog.add_argument("--repo", default=".", help="Repository root directory")
    _add_reviewer_args(rlog, required=False)
    rlog.add_argument("--commit", default=None, help="Hex commit SHA (record: 7..40; query prefix: 4..40)")
    rlog.add_argument("--branch", default=None, help="Branch name (record mode; defaults to active branch)")
    rlog.add_argument("--trailers-in-commit", choices=("true", "false"), default=None, help="Override config flag")
    rlog.add_argument("--query", action="store_true", help="Query existing audit log entries")
    rlog.add_argument("--role", default=None, help="Filter query results by reviewer role")
    rlog.add_argument("--limit", type=int, default=20, help="Max query results (1..500, default 20)")
    return parser


def main() -> None:
    """Main CLI entrypoint for mpm-git-guard."""
    args = build_parser().parse_args()
    dispatch = {
        "snapshot": cmd_snapshot, "audit": cmd_audit, "restore": cmd_restore,
        "secret-scan": cmd_secret_scan, "review-trailer": cmd_review_trailer,
        "review-config": cmd_review_config, "review-log": cmd_review_log,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
