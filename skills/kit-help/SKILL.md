---
name: kit-help
description: "Friendly, plain-language guide to all 14 skills in gemini-mpm grouped by user goal, with a 3-step quick start, topic filtering (/kit-help [topic]), and Wiki links. Manual triggers: /kit-help, /kit-help start, /kit-help code, /kit-help models, /kit-help business, /kit-help safety. Anti-trigger: do not dump internal engine flags or hook scripts unless asked."
---

# `/kit-help` — Friendly Guide to `gemini-mpm`

A practical, goal-first cheat sheet for all **14 skills** in `gemini-mpm`. No dry flag dumps — pick what you are trying to do right now.

- **Optional topic filter**: If the user passes a topic (`/kit-help start`, `code`, `models`, `business`, or `safety`), display **only** that section (plus the 3-step quick start for `start` and the Wiki link). Otherwise show the full guide below.
- **Full Documentation**: [gemini-mpm Wiki (English)](https://github.com/asabadyr/gemini-mpm/wiki)

---

## Just Joined a Project? Start Here (3 Steps)

1. **Check or create project memory**: Run `/kit-bootstrap --deep-kb` if the repo has no `.agents/knowledge/` yet (or `--lite` / `--full` for a fast adapter, `--greenfield` for an empty folder, `--migrate` if moving from older rules).
2. **Pick how you want to work**: Ask directly for tiny 1-file tweaks; use `/kit-brainstorm` first when requirements are fuzzy; use `/kit-orchestration` (or `/swarm`) when work spans multiple modules, migrations, or deployments.
3. **Wrap up cleanly**: After big changes, let `/kit-wiki-sync` keep docs accurate, or run `/kit-handoff pause` before switching chats so the next session can pick right up with `/kit-handoff resume`.

---

## 1. Start & Set Up a Project (`start`)

| Command | When to use it | Helpful modes |
|---|---|---|
| `/kit-bootstrap` | First time opening a repo, or refreshing its adapter & knowledge base | `--deep-kb` (full verified onboarding brief), `--lite` (small libs/CLIs), `--full` (production/multi-service), `--migrate` (bring over legacy rules), `--greenfield` (brand-new empty repo) |
| `/kit-wiki-sync` | Keep `GEMINI.md`, `00-INDEX.md`, and `.agents/knowledge/` accurate after code changes | Normal sync (runs automatically after reviewed work) or `--init` to build a verified knowledge base from scratch |

---

## 2. Design, Code & Scale (`code`)

| Command | When to use it | What you get |
|---|---|---|
| `/kit-brainstorm` | Requirements are open-ended or you have 2+ ways to design a feature | Competing options with trade-offs, a quick prototype/critic pass, and an agreed spec/ADR before coding |
| `/kit-architecture` | Refactoring a giant file, removing duplication, or auditing SOLID/OOP patterns | Structured audit, safe chunked refactor plan, or language-specific guidance (`audit`, `refactor`, `patterns`, `lang`) |
| `/kit-orchestration` | Multi-service rollouts, schema/data migrations, cross-repo forensics, or deciding between `teamwork` and `/swarm` | Step-by-step multi-agent playbook for heavy deployments, stateful backfills, and deep investigations |
| `/kit-roles` | Giving a subagent or swarm worker a sharp specialist persona | 15 ready-made role presets (explorer, reviewer, security auditor, docs sync, etc.) and clean boot contracts |

---

## 3. Models & Memory (`models`)

| Command | When to use it | Common actions |
|---|---|---|
| `/kit-models` | Inspect or tune which models fill your `fast`, `workhorse`, and `frontier` slots | `status` (show active models & freshness), `refresh` (force live check now), `approve <id>` (opt in to `frontier` upgrades), `override <slot> <model> [effort]`, `clear <slot>` |
| `/kit-handoff` | Switching sessions, recovering context, or turning a painful bug into a permanent rule | `pause` (save redacted snapshot), `resume` (reconcile against live `git status`/`git log`), `postmortem` (save lessons to `memories.md`) |

---

## 4. Business & Revenue (`business`)

| Command | When to use it | What you get |
|---|---|---|
| `/kit-research` | Market sizing (TAM/SAM/SOM), competitor teardowns, pricing scans, or customer review synthesis | Evidence-backed research ledger separating `[VERIFIED]` facts from `[ASSUMED]` estimates |
| `/kit-strategy` | Business plans, unit economics (CAC/LTV/payback), P&L/runway math, OKRs, or pre-mortems | Deterministic 3-scenario financial numbers plus an adversarial strategy check |
| `/kit-gtm` | Defining ICPs, positioning, channel experiments, and sales pipeline (`Lead -> MQL -> SQL -> Won`) | Focused Go-To-Market plan with ICE/RICE experiments and qualification checklists |
| `/kit-clients` | Client onboarding (30/60/90), account health checks, churn saves, QBRs, and renewals | Structured account playbook with scope-guard and NDA/PII hygiene |

---

## 5. Help, Safety & Feedback (`safety`)

| Command | When to use it | Notes |
|---|---|---|
| `/kit-help [topic]` | Quick reminder of what skill fits your task | Filter by topic: `start`, `code`, `models`, `business`, or `safety` |
| `/kit-bugreport` | You hit a bug, hang, or false guard block inside **`gemini-mpm` itself** | Builds a redacted preview first (strips secrets, paths, emails, client names) and never sends without your approval |

### Built-in Safety Nets (Active Automatically)
- **Maker + Checker split**: Non-trivial code, fixes, and strategy outputs go through an isolated reviewer (`code-critic` / `business-critic` / `security-auditor`) before completion.
- **Deletion & secret protection**: Destructive deletes outside scratch/temp folders, `git add .`, force-overwriting your uncommitted work, and committing leaked tokens are blocked automatically.
- **Frontier model lock**: High-stakes `frontier` model changes require explicit `/kit-models approve <id>` — nothing silently switches behind your back.
