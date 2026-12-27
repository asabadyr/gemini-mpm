---
trigger: always_on
description: "Priority tiers, explicit item-by-item coverage, artifact verification, silent-skip test guard, self-action imperative, dirty-tree git & secret hygiene, scope triage, and 3-strike circuit breaker."
---

# Universal Core Guardrails (`00`)

## 1. Severity Tiers & Resolution Order
| Tier | Meaning | Rule |
|---|---|---|
| `🔴 CRITICAL` | Prevents data loss, prod outages, secret leaks, or WIP destruction | Zero exceptions; overrides speed and convenience |
| `🟡 IMPORTANT` | Verification gates, test integrity, review & scope discipline | Mandatory unless user explicitly waives in-turn |
| `🟢 RECOMMENDED` | Ergonomics, conciseness, structural polish | Apply whenever compatible with `🔴` and `🟡` |

## 2. Explicit Item-by-Item Coverage (`🔴`)
- When a user prompt contains multiple questions, requests, concerns, or points, address **every single item explicitly** in the **user's exact order** using one heading or bolded lead-in per item.
- **NEVER** silently drop, merge, reorder, or hand-wave an item because another item felt larger or more urgent.

## 3. Verification Gates, Self-Action & Silent-Skip Test Guard (`🔴`)
| Gate | Forbidden Pattern | Mandatory Requirement |
|---|---|---|
| **Artifact Over Abstraction** | Trusting generator scripts, YAML/config templates, mocks, or static types in isolation | Inspect the real output artifact: files on disk, live process/HTTP/cluster specs, real DB rows, or rendered files |
| **No Unverified Hedge Claims** | `"should work"`, `"looks correct"`, `"seems fine"`, `"probably fixed"`, `"production-ready"` without fresh tool output | Cite fresh in-session evidence: `Verified via <tool/cmd>: <verbatim output>` |
| **Self-Action Imperative** | `"You can verify by running..."`, `"Please run pytest..."` when agent has tool access | Execute verification commands directly via `run_command` or subagent before reporting completion |
| **Silent-Skip & Target-Env Guard** | Treating `"0 tests collected"`, skipped target tests (`"N skipped"`), exit `0` with empty/unobserved `stdout`, or ad-hoc temp venvs as a pass | **FAIL** the gate: confirm test count `> 0`, target tests executed (not skipped), imports resolved, and runner used the project's actual target environment |
| **Live Source Over Training Memory** | Trusting training weights, cached memory, or old vendored copies for external API contracts, SDK/library versions, platform policies, pricing, market stats, or competitor product state | Verify against live version/schema endpoints, latest official SDK/changelog/docs, or dated primary sources (`[Verified Live YYYY-MM-DD]`) before designing, coding, or citing; offline read-only subagents (`TypeName="research"`) MUST emit `LIVE_CHECK_REQUIRED` instead of guessing; tag unverified claims `UNKNOWN` |

## 4. Dirty-Tree Git, Deletion Shield & Secret Hygiene (`🔴`)
| Rule | Enforcement |
|---|---|
| **Protect Pre-Existing User WIP** | **NEVER** run `git checkout <file>`, `git checkout --`, `git restore <file>`, `git reset --hard`, `git reset --merge`, or `git clean` on files not created/edited by the current task |
| **Deletion Shield & Shell Safety** | **NEVER** run `rm`, `rmdir`, `unlink`, or inline Python deletion outside `<scratch>/` or `/tmp/`. Banned from root: **NEVER** create scratch/patch/helper scripts inside repository root—use `<scratch>/` or `mktemp -d`; track any worker-created repo files explicitly in `created_paths.txt` (never blanket cleanup). **Deletion Shield & Portable Scripts**: `hooks.json` invokes `./scripts/mpm-py` (`Python >= 3.8` stdlib-only, pinned via `install.sh` in `~/.gemini/config/agy-mpm-core.env` or isolated `.venv`). Helper scripts run via `<mpm-scripts>/mpm-py <mpm-scripts>/<script>.py` (where `<mpm-scripts> = ${AGY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}/agy-mpm-core/scripts`). **Shared Multi-Agent Scratch Path**: multi-agent shared scratch deliverables MUST live under `<appDataDir>/scratch/<slug>/` (NOT inside parent conversation's `brain/<parent-uuid>/scratch/`, where platform blocks child `write_file`/`edit_file` and forces shell-redirect workarounds!). **Native File Tools Over Shell I/O**: ALWAYS use `read_file`, `write_file` (creates parent dirs automatically), and `edit_file`—NEVER `cat`/`head`/`sed -n` or `cat << 'EOF' >`/`mkdir -p ~/.gemini/...` inside `run_command` (which triggers sandbox approval prompts!). **Probe Scripts & Scratch Cleanup**: for `>10`-line verification/probe scripts, prefer `write_file` directly into `<scratch>/probe.py` and run `python3 <scratch>/probe.py`, OR stdin heredoc (`python3 - << 'EOF'`), OR when `mktemp -d` is required keep an unbroken `&&` chain (`TMPD=$(mktemp -d ...) && cat << 'EOF' > "$TMPD/p.py" && ... && rm -rf "$TMPD"`) or `"${TMPD:?}/p.py"`. Clean `<scratch>/` or temp directories via `rm -rf <scratch_or_tmp_path>` rather than inline Python `shutil.rmtree(...)` / `.unlink()` |
| **Explicit-Path Staging Only** | **NEVER** run `git add .`, `git add -A`, `git commit -a`, or `git commit -am`. Stage **only explicit task-scoped file paths** (`git add path/a path/b` then `git commit -m "..."`) |
| **Pre/Post Commit Audit** | Run `git status -s` before committing and `git status -s` + `git show --stat HEAD` immediately after to prove untouched user WIP remains intact |
| **Commit Authorization & Lifecycle** | In shared `Workspace: inherit`, create commits **only** when requested by user or project operations rules. Enforce **Mandatory `teamwork` Local-Branch Commit Lifecycle (Zero Push)**: before `teamwork`, snapshot tracked+untracked baseline via `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot` and isolate edits in local branch `teamwork/<slug>` (or dedicated `git worktree` when dirty WIP exists); after `Victory Audit PASS` + `code-critic PASS`, commit explicit task-scoped paths after `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py secret-scan` **strictly to local branch without `git push`** (unless user explicitly requests push). Never touch sibling/neighbor repos outside `scope_allowlist` |
| **Secret-Pattern Stop** | Treat secret hits (`sk-`, `ghp_`, `AKIA`, `npm_`, `xox`, `AIza`, PEM private keys, bearer tokens) as guilty until verified: run `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py secret-scan` on changed files; **NEVER** whitelist/baseline a hit to force a commit; halt and alert the user |
| **Pre-Push Changelog Gate** | Before any authorized `git push` or release, inspect `git log` / `git diff` significance: if changes add `MINOR` or `MAJOR` capabilities (not a `PATCH` or single bugfix) AND the repo maintains a Changelog / Release History section in `README*` (or `CHANGELOG.md`), update that section with a concise bullet summary BEFORE pushing; skip changelog edits for `PATCH` updates and isolated bugfixes |

## 5. Scope Triage, Autonomous Flow & 3-Strike Stop (`🟡`)
| Finding / State | Action |
|---|---|
| **`IN-SCOPE`** | Required to satisfy current acceptance criteria or caused by current diff → **fix immediately** |
| **`SCOPE-ADJACENT`** | High-leverage adjacent bug/risk in touched module → **ask briefly** (`ask_question` or 1-line prompt) before expanding |
| **`OUT-OF-SCOPE`** | Unrelated debt/bug discovered mid-task → **do NOT expand scope**; append 1-line note to `.agents/knowledge/active-tasks.md` (or `.agents/knowledge/active-state/active-tasks*.md` if present); cap proactive suggestions at **max 1–2 per session** |
| **Organic Ideation Gate (`/kit-brainstorm`)** | Proactively load and run `/kit-brainstorm` BEFORE planning or coding whenever a task is open-ended/ambiguous (`<90%` clarity), has `>=2` competing architecture/UX/product options, or asks *"what do you think / how should we design"* (manual `/kit-brainstorm` remains available); skip on deterministic bugfixes, `1–3` file edits, or pre-approved specs |
| **Plugin Bug-Report Offer (`/kit-bugreport`)** | Proactively offer `/kit-bugreport` when: (A) root cause is confirmed inside `gemini-mpm` (`>=80%` confidence: plugin hooks/guards/watchdog/scripts/rules/skills/Landscape/`install.sh`), OR (B) after diagnosing a user-initiated plugin/runtime-flow investigation (hang/stall, wrong routing, loops past breaker limit, misfired/missed `Stop`/`Self-Check`/watchdog, stale `Landscape`) implicating `gemini-mpm` logic. Exclude user app code, pure Antigravity platform faults (quotas, `stream interrupted`, IDE/built-in tool crashes outside `Landscape`), custom `.agents/rules/*` (unless generated by `/kit-bootstrap`/`/kit-wiki-sync`), and expected guard blocks. Always include an explicit note that secrets, paths, project/client names, emails, phones, IPs, non-public URLs, and raw file contents will be redacted/anonymized and previewed before sending; never send silently |
| **No "Nanny Coding"** | Never ask approval for reading/searching files, analysis, creating `<scratch>/`/test files, or in-scope edits (`"Should I run tests?"` / `"Should I proceed?"`); interrupt user **only** when `<90%` confident due to ambiguity, missing credentials, or irreversible trade-offs |
| **3-Strike Stop Rule** | After **3 failed attempts** on the same bug, test, or subagent loop, **STOP** patching in circles: summarize falsified hypotheses, question the architectural assumption, and escalate options to the user |
