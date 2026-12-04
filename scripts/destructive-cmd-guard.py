#!/usr/bin/env python3
"""PreToolUse guard script enforcing deletion shielding and destructive command bans.

Intercepts toolCall.args.CommandLine in Antigravity PreToolUse hook.
Returns JSON with decision: "allow" | "deny" | "force_ask".
Pure Python 3 standard library only.
"""

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from shell_guard import (  # noqa: E402
    evaluate_command_line,
    extract_output_redir_targets,
    has_real_heredoc,
    is_path_inside_allowed,
    resolve_allowed_dirs,
    strip_redirection_tokens,
)

REASONS = {
    "en": {
        "git_clean": "Hard blocked: git clean can permanently delete uncommitted files.",
        "git_reset": "Hard blocked: git reset --hard/--merge destroys local working tree state.",
        "git_checkout": "Hard blocked: git checkout pathspec/HEAD reverts working tree files.",
        "git_restore": "Hard blocked: git restore without pure --staged modifies working tree.",
        "git_push_main": "Hard blocked: force push to main/master branch is strictly forbidden.",
        "git_push_force": "Force push detected: requires explicit confirmation.",
        "rm_catastrophic": "Hard blocked: catastrophic recursive removal targeting root/working tree.",
        "rm_outside_scratch": "Deletion requires confirmation: targets outside scratch or temp directory.",
        "rm_find_delete": "find with -delete requires explicit confirmation.",
        "python_deletion": "Inline Python deletion call requires explicit confirmation.",
        "shell_heredoc_write": "Shell heredoc file write outside temp/scratch: use native write_file or edit_file instead.",
        "parse_failure": "Command line could not be verified safely; confirmation required.",
    },
    "ru": {
        "git_clean": "Заблокировано: git clean может безвозвратно удалить незакоммиченные файлы.",
        "git_reset": "Заблокировано: git reset --hard/--merge уничтожает рабочее дерево.",
        "git_checkout": "Заблокировано: git checkout отменяет локальные изменения файлов.",
        "git_restore": "Заблокировано: git restore без флага --staged изменяет рабочее дерево.",
        "git_push_main": "Заблокировано: форс-пуш в ветку main/master строго запрещен.",
        "git_push_force": "Обнаружен форс-пуш: требуется подтверждение пользователя.",
        "rm_catastrophic": "Заблокировано: катастрофическое удаление корня или рабочего дерева.",
        "rm_outside_scratch": "Удаление требует подтверждения: цели вне scratch или temp.",
        "rm_find_delete": "Команда find с -delete требует подтверждения пользователя.",
        "python_deletion": "Вызов удаления через Python требует подтверждения пользователя.",
        "shell_heredoc_write": "Запись в файл через shell-heredoc вне temp/scratch: используйте нативные write_file или edit_file.",
        "parse_failure": "Команда не может быть проверена безопасно; требуется подтверждение.",
    },
}


def get_reason(key: str, lang: str) -> str:
    """Return localized reason message for key."""
    lang_dict = REASONS.get(lang, REASONS["en"])
    return lang_dict.get(key, REASONS["en"].get(key, "Operation requires confirmation."))


def _extract_tee_targets(unwrapped: List[str]) -> List[str]:
    """Extract target file arguments passed to tee (ignoring flags and /dev/null)."""
    targets: List[str] = []
    after_dd = False
    for tok in strip_redirection_tokens(unwrapped[1:]):
        if not after_dd and tok == "--":
            after_dd = True
            continue
        if (not after_dd and tok.startswith("-")) or tok in ("-", "/dev/null"):
            continue
        targets.append(tok)
    return targets


def check_heredoc_file_write(
    stmt: str,
    tokens: List[str],
    base_cmd: str,
    unwrapped: List[str],
    cwd: str,
    allowed_dirs: List[str],
    brain_root: Optional[str] = None,
    safe_mktemp_vars: Optional[Set[str]] = None,
    in_heredoc_pipe: bool = False,
) -> Tuple[Optional[str], Optional[str]]:
    """Check for shell heredoc or heredoc-piped tee writes targeting files outside temp/scratch."""
    if not has_real_heredoc(stmt) and not (in_heredoc_pipe and base_cmd == "tee"):
        return None, None

    targets = extract_output_redir_targets(tokens)
    if base_cmd == "tee":
        targets.extend(_extract_tee_targets(unwrapped))

    for t in targets:
        if not is_path_inside_allowed(t, cwd, allowed_dirs, brain_root, safe_mktemp_vars, stmt):
            return "force_ask", "shell_heredoc_write"
    return None, None


check_heredoc_file_write._accepts_heredoc_pipe = True  # type: ignore[attr-defined]


def process_hook(payload: Dict[str, Any], lang: str) -> Dict[str, str]:
    """Process PreToolUse payload and generate decision dictionary."""
    tool_call = payload.get("toolCall", {})
    if tool_call.get("name") != "run_command":
        return {"decision": "allow"}

    args = tool_call.get("args", {})
    cmd_line = args.get("CommandLine", "")
    if not cmd_line or not isinstance(cmd_line, str):
        return {"decision": "allow"}

    cwd = payload.get("cwd", os.getcwd())
    allowed_dirs, brain_root = resolve_allowed_dirs(payload)

    dec, reason_key = evaluate_command_line(
        cmd_line, cwd, allowed_dirs, brain_root, extra_stmt_check=check_heredoc_file_write
    )
    if dec and reason_key:
        return {"decision": dec, "reason": get_reason(reason_key, lang)}

    return {"decision": "allow"}


def main() -> None:
    """Read PreToolUse JSON payload from stdin, audit command, emit JSON result."""
    parser = argparse.ArgumentParser(description="Antigravity PreToolUse Deletion Shield")
    parser.add_argument("--lang", choices=["en", "ru"], default="en", help="Language for reason string")
    cli_args = parser.parse_args()

    try:
        raw_input = sys.stdin.read()
        payload = json.loads(raw_input) if raw_input.strip() else {}
        result = process_hook(payload, cli_args.lang)
    except Exception as exc:
        result = {
            "decision": "force_ask",
            "reason": f"Safety check failed: {exc}",
        }

    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    sys.exit(0)


if __name__ == "__main__":
    main()
