---
name: landscape
description: Surface a one-click Agent Landscape pill in chat when active multi-agent flows, status checks, or nested teamwork/swarm trees benefit from a live read-only auxiliary pane view.
---

# Agent Landscape

Use this skill when the `agy-mpm-landscape` UI plugin is enabled and running, and the user would benefit from seeing the live tree of active multi-agent flows outside the main chat turn.

## When to surface the pill

Emit the link below when:
- Launching or monitoring one or more nested multi-agent flows (`invoke_subagent`, `teamwork`, or native swarm).
- Answering a status check where a parent coordinator is waiting on nested children.
- Immediately after enabling the `agy-mpm-landscape` plugin for the first time.

## Pill link

```markdown
[Agent Landscape](sidecar://agy-mpm-landscape/landscape/)
```

## Guidelines

- Emit at most one pill per response and do not repeat it unnecessarily once the user has opened or dismissed the pane.
- Do not emit the pill if the plugin is disabled or not running.
- The pane is strictly read-only metadata: it never mutates conversations and never exposes prompts, message bodies, commands, thinking text, or secrets.
