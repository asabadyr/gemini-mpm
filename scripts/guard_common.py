#!/usr/bin/env python3
"""Shared common helpers, regex patterns, and git utilities for MPM guards.

Pure Python 3 standard library only.
"""

import os
import re
import subprocess
import sys
from typing import List, Optional, Set, Tuple

_SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from shell_guard import (  # noqa: F401
    HEREDOC_RE,
    check_git_command,
    check_rm_targets,
    evaluate_command_line,
    is_path_inside_allowed,
    parse_shell_statements,
    resolve_allowed_dirs,
    split_shell_statements,
)
from watch_helpers import decode_str_list, decode_tool_arg  # noqa: F401

SECRET_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("OpenAI/Stripe Secret Key", re.compile(r"\bsk-[A-Za-z0-9]{10,}\b")),
    ("GitHub Personal Token", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("NPM Access Token", re.compile(r"\bnpm_[A-Za-z0-9]{20,}\b")),
    ("Slack API Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]+\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("Generic Bearer Token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{20,}\b")),
]

DANGEROUS_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("git clean", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*clean\b")),
    ("git reset --hard", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*reset\s+.*--hard\b")),
    ("git checkout worktree", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*checkout\s+(?:.*--\s+|\s*\.\s*$)")),
    ("git restore worktree", re.compile(r"\bgit\s+(?:-[^\s]+\s+)*restore\b")),
    ("bare rm", re.compile(r"\brm\s+")),
]


def run_git_cmd(repo: str, args: List[str]) -> Tuple[int, str, str]:
    """Execute git command in repository directory returning (code, stdout, stderr)."""
    res = subprocess.run(["git", "-C", repo] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=False)
    return res.returncode, res.stdout.decode("utf-8", errors="replace"), res.stderr.decode("utf-8", errors="replace")


def parse_porcelain_status(repo: str) -> Tuple[List[str], List[str], List[str]]:
    """Parse git status --porcelain -z into (modified, deleted, untracked)."""
    code, out, _ = run_git_cmd(repo, ["status", "--porcelain", "-z"])
    if code != 0:
        return [], [], []
    modified: List[str] = []
    deleted: List[str] = []
    untracked: List[str] = []
    for item in out.split("\0"):
        if len(item) < 4:
            continue
        status, path = item[:2], item[3:].strip()
        if "->" in path:
            path = path.split("->")[-1].strip()
        (untracked if "?" in status else (deleted if "D" in status else modified)).append(path)
    return sorted(modified), sorted(deleted), sorted(untracked)


def load_baseline_files(baseline_dir: str) -> List[str]:
    """Read baseline untracked paths from baseline-untracked.txt if present."""
    txt_path = os.path.join(baseline_dir, "baseline-untracked.txt")
    if not os.path.isfile(txt_path):
        return []
    with open(txt_path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def find_missing_baseline(repo: str, baseline_files: List[str], allowed: Set[str]) -> List[str]:
    """Return list of baseline files that no longer exist on disk."""
    return [rel for rel in baseline_files if rel not in allowed and not os.path.exists(os.path.join(repo, rel))]


def is_dangerous_command_text(
    cmd: str, cwd: str = "", allowed_dirs: Optional[List[str]] = None, brain_root: Optional[str] = None,
) -> Optional[str]:
    """Check if command line contains dangerous operations using full shell parsing."""
    decoded = str(decode_tool_arg(cmd) or "")
    if not decoded.strip():
        return None
    eff_cwd = cwd or os.getcwd()
    eff_dirs, eff_brain = resolve_allowed_dirs({}) if allowed_dirs is None else (allowed_dirs, brain_root)
    dec, reason_key = evaluate_command_line(decoded, eff_cwd, eff_dirs, eff_brain)
    return None if (not dec or reason_key in (None, "shell_heredoc_write", "git_push_force")) else reason_key
