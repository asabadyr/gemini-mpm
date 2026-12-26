# AGY MPM Agent Landscape

Standalone, read-only Antigravity companion UI plugin (`sidecar_sdk` + Node.js ESM, zero npm dependencies) that displays all active multi-agent flows and nested subagent trees in the auxiliary side pane, independent of main chat turns.

## Features

- **Nested tree discovery**: Parses `transcript.jsonl` (`invoke_subagent` `step_index` pairing with spawned child IDs) and `.system_generated/swarm/{swarm,members,plan}.json` (dict or array formats).
- **Accurate parent wait state**: Marks a parent whose own turn ended as `WAITING_CHILDREN` whenever any descendant is `ACTIVE` or `WAITING_CHILDREN`, avoiding false "stuck" alarms.
- **Metadata-only privacy & read-only enforcement**: Strictly read-only `GET /api/landscape` with zero mutation endpoints. Never returns prompts, message bodies, command strings, thinking text, tool arguments (beyond bare `Role`/`TypeName`/`Model` for `invoke_subagent`), task descriptions, filesystem paths, or secrets.
- **Zero-token ETA & EWMA >25% self-calibration**: Computes range-based ETAs (`ETA ~min–maxm`) anchored to the active wave from task counts, worker counts, or bounded heuristics, and self-calibrates per `(engine, basis)` bucket via EWMA (`alpha = 0.25`) whenever actual duration misses the predicted midpoint by `> 25%` (persisting bounded JSON atomically without symlinks or sensitive content).
- **Incremental caching & bounded reads**: Reuses parsed transcripts when `(mtimeMs, size, ino)` are unchanged, skips ancient conversations outside the selected time window, and reads head + tail slices for transcripts over `32 MiB`.
- **No truncation**: Returns all matching flows (no 20-item UI cap).
- **Strict CSP & safe DOM**: Serves strict `Content-Security-Policy` headers and renders strictly via `textContent` / `createElement` (zero `innerHTML` or `eval`).

## Structure

- `plugin.json` — Plugin manifest
- `assets/logo.svg` — Plugin icon
- `skills/landscape/SKILL.md` — Pill link guidance (`sidecar://agy-mpm-landscape/landscape/`)
- `sidecars/landscape/sidecar.json` — Auxiliary pane sidecar config
- `sidecars/landscape/scanner.mjs` — Pure stdlib ESM transcript & swarm tree scanner
- `sidecars/landscape/eta.mjs` — Zero-token range-based ETA estimator
- `sidecars/landscape/eta_calibrator.mjs` — Bounded atomic EWMA (`>25%` miss) calibrator
- `sidecars/landscape/main.mjs` — Read-only `SidecarApp` HTTP server
- `sidecars/landscape/{index.html,styles.css,app.js}` — Vanilla UI
- `tests/scanner.test.mjs` — Built-in `node:test` suite

## Install

### Via Repo Root `install.sh` (Recommended)

Running `./install.sh` from the repository root installs both `agy-mpm-core` and `agy-mpm-landscape` automatically (pass `--no-landscape` to opt out):

```bash
./install.sh
```

### Standalone Local Install (Symlink)

From inside `companions/landscape`:

```bash
ln -s "$(pwd)" ~/.gemini/config/plugins/agy-mpm-landscape
```

Then enable **AGY MPM Agent Landscape** in Antigravity's Plugins Manager, **restart the Antigravity App on first enable** so the sidecar process registers cleanly, and open the **Landscape** auxiliary pane (or click `[Agent Landscape](sidecar://agy-mpm-landscape/landscape/)`).

## Validate & Test

```bash
node --test tests/scanner.test.mjs
agy plugin validate . --strict
```
