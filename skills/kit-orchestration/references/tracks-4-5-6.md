# Operational & Deep Forensics Tracks (`4`, `5`, `6`)

On-demand execution playbooks for heavy deployment rollouts, stateful data/schema migrations, and deep multi-repo or multi-MB transcript archaeology. All shared multi-agent plans and intermediates MUST reside under `<appDataDir>/scratch/<slug>/`.

---

## Track 4: Deployment & Infra Rollout

**Entry Triggers**: Docker/Cloud Build, GKE/K8s rollout, Helm, Terraform/IaC, CI/CD release runs, secret/env flag rollouts, or any post-`APPROVE` build/rollout/verify sequence exceeding `30–60s`.

**Core Invariant (`🔴`)**: Never execute 15–30 minute builds, `kubectl` rollouts, or live verification sweeps inline inside the Main Agent. Delegate via this 4-stage flow anchored on `<appDataDir>/scratch/<slug>/rollout_plan.md`.

### Stage 1 — `Pre-Flight Checker` (`<frontier-model> (High)` / `pro High`)
1. Read `knowledge_refs` + `.agents/rules/10-project-operations.md` (if present) + `23-domain-k8s-and-infra.md` + target deployment manifests.
2. Validate project red lines before any command is approved:
   - **Dynamic `spec.replicas` ownership**: verify whether HPA or a custom orchestrator scales pods so `kubectl apply` never resets live replicas to `0`.
   - **Registry-anchored image regexes**: ensure replacements match full `<registry>/<project>/<image>:...` or `image:` YAML keys rather than bare `<service>:[0-9.]+` ports.
   - **Folder-to-namespace/workspace mapping**: confirm actual target `metadata.namespace` / cloud project / environment.
3. Capture live pre-rollout snapshot (current replica counts, active image tags/SHAs, healthy pod counts) and compile exact deterministic rollout commands + exact `rollback_cmd` into `<appDataDir>/scratch/<slug>/rollout_plan.md`.

### Stage 2 — `Prod Confirmation Gate` (`🔴`)
- When targeting **production** or **shared stateful workloads**, present the `rollout_plan.md` summary (target namespace, exact commands, live replica baseline, `rollback_cmd`) and obtain **explicit user approval** before Stage 3 executes mutations (unless the user already explicitly authorized the exact production rollout command in-turn).

### Stage 3 — `Deploy Runner` (`<fast-workhorse-model> (High)` / `flash High`)
1. **Strict Execution Boundary (`🔴`)**: Execute **ONLY** the exact pre-approved deterministic commands documented in `rollout_plan.md`.
2. **Halt & Escalate on ANY Failure (`🔴`)**: Strictly forbidden from improvising recovery commands (`kubectl apply`, ad-hoc replica guesses, emergency manifest edits). On **any** build, push, rollout, or health failure:
   - Stop immediately,
   - Capture verbatim stderr, exit status, and pod/event output,
   - Escalate immediately to **`<frontier-model> (High)`** (or execute the pre-approved `rollback_cmd` only when authorized).
3. Drain all non-daemon `manage_task` processes before reporting via `send_message`.

### Stage 4 — `Post-Deploy Verifier` (`<frontier-model> (High)` / `pro High`)
- Aligned with `02-code-debug-and-critic.md` Infrastructure Hard Veto (**never** downgraded to `Medium`/`Low` or `workhorse`).
- Context-isolated from Deploy Runner prose: inspect live cluster state (`kubectl get pods/deploy`, running image tag/SHA, ready replicas, recent error logs, live HTTP/DB observable per `Artifact Over Abstraction`).
- Emit `VERDICT: APPROVE` or `VERDICT: BLOCK` (citing verbatim live observable and rollback steps if degraded).

---

## Track 5: Data, Schema & Stateful Migration

**Entry Triggers**: SQL, MongoDB, ClickHouse, or ORM DDL; index or TTL modifications; non-ephemeral data backfills; or stateful batch-vs-streaming parity rewrites.

**Core Invariant (`🔴`)**: Aligned with `02-code-debug-and-critic.md` §4 (`S1` Data & Storage Hard Veto), **ALL** Track 5 stages run unconditionally at **`<frontier-model> (High)` (`pro High`)** — **ZERO `<fast-workhorse-model>` backfill loophole**.

### Stage 1 — `Impact & Invariant Analyst` (`<frontier-model> (High)`)
1. Map every reader, writer, ORM model, index consumer, and downstream analytical report touching the target tables/collections.
2. Audit data-layer traps per `24-domain-sql-mongo-migrations.md` and `03` §1:
   - Table/collection lock risks (`ALTER TABLE`, missing concurrent index flags, expand-contract phasing).
   - ID and timestamp representations (`ObjectId` vs hex `string`, Unix `s` vs `ms` vs `Date` / UTC).
   - Multi-tenant predicates (`tenantId`/`companyId`) and active-population filters (`deleted: false`).
   - Driver return-shape differences (`findOneAndUpdate`, `upsert`) and ClickHouse/time-series `FINAL` / TTL / partitioning semantics.
   - Batch-vs-streaming parity, deduplication keys, and non-causal lookahead bias.
3. Write `<appDataDir>/scratch/<slug>/migration_plan.md` specifying forward steps, batched idempotent backfill logic, verification queries, and a reversible `rollback_step`.

### Stage 2 — `Migration Maker + Dry-Run` (`<frontier-model> (High)`)
1. Author idempotent, resumable, batch-bounded migration/backfill scripts (explicit `tenantId` & active-population scoping, zero unbounded `.toArray()` / `SELECT *` sweeps).
2. Run and verify on an **ephemeral or dev target** first, saving verbatim pre/post check output.
3. Before touching live production data: capture a **pre-mutation backup or row-count + checksum baseline** in `<appDataDir>/scratch/<slug>/`, and enforce **explicit Prod user confirmation**.

### Stage 3 — `DBA / Parity Critic` (`<frontier-model> (High)`, Read-Only `code-critic` Overlay)
- Context-isolated from Maker rationale; audits `migration_plan.md`, script diff, and dry-run artifacts for:
  - Lock safety and expand-contract zero-downtime ordering,
  - Idempotency and safe re-run/resume behavior,
  - Mandatory `tenantId` scoping and survival filters,
  - Zero non-causal lookahead bias and strict `s`/`ms` timestamp + driver shape consistency,
  - Tested `rollback_step` and verified pre-mutation baseline.
- Emits `VERDICT: APPROVE` or `VERDICT: BLOCK`.

---

## Track 6: Deep Cross-Repo / Transcript Forensics

**Entry Triggers**: Historical archaeology (`"find when/why X changed across chats"`), large multi-repo audits (`>5` repositories), or searching multi-MB `transcript.jsonl` / raw log archives.

**Anti-Pattern Prevented**: Loading multi-MB logs or sweeping 50+ files directly in Main Agent or unanchored Explorers (`T0` creep, unbounded reads, `stream interrupted` context exhaustion, secret/PII leakage).

### Stage 1 — `Index Surveyor` (`<fast-workhorse-model> (High)` / `flash High`)
1. **Search/Metadata Tools ONLY (`🔴`)**: Run ONLY `rg`, `grep`, `find`, or small stdlib Python indexing/metadata scripts. **STRICTLY FORBIDDEN** to execute full `read_file` on multi-MB logs or `transcript.jsonl` dumps.
2. **Bounded Excerpt Manifest**: Emit `<appDataDir>/scratch/<slug>/search_targets.json` listing matched files, hit counts, and strictly capped line/byte windows (`<=150` lines or `<=12 KB` per excerpt window).
3. **Mandatory Secret & PII Redaction (`🔴`)**: Scrub credential patterns (`sk-`, `ghp_`, `AKIA`, `npm_`, `xox`, `AIza`, PEM private keys, bearer tokens, DSN passwords) and sensitive user/tenant PII (honoring `.agents/rules/11-*` if present) **before** writing `search_targets.json` or summaries.

### Stage 2 — `Partitioned Analysts` (`<frontier-model> (Medium)`, Parallel Waves)
- Dispatch disjoint partitions of `search_targets.json` across parallel analysts (`workspace: "inherit"`).
- Analysts read **ONLY** the bounded `(path, start_line, end_line)` windows in `search_targets.json` (plus targeted `Grep-Before-Read` hops when tracing an exact code symbol) and write source-cited findings into `<appDataDir>/scratch/<slug>/track_<n>.md`.

### Stage 3 — `Synthesizer & Verifier` (`<frontier-model> (High)`)
- Context-isolated verification auditing every synthesized timeline, root cause, or numerical claim verbatim against cited file paths and line ranges (`Artifact Over Abstraction`).
- Strictly separates directly observed facts from inferences, appends `03` §1 `Visible Self-Check` whenever counts/metrics are presented, and ensures zero unredacted secrets/PII appear in final deliverables.
