# Deep Engineering Stack Packs & Decision Tables

On-demand engineering playbooks complementing `rules/02-code-debug-and-critic.md` and `rules/21..28`. All mainline modules strictly follow `02` §1.3 (`400` LOC split warning, `600` LOC hard file cap, `<=300` LOC class / `<=200` LOC UI component, `<=30/50` LOC function, CC `<=10`, nesting `<=3`).

---

## 1. Universal Base Engineering Habits

| Habit | Mandatory Practice | Trap Prevented |
|---|---|---|
| **Pre-Edit History** | Run `git log --oneline -5 <target_path>` before editing unfamiliar modules | Blindly reverting recent invariants or duplicating active refactors |
| **Search-Before-Implement** | Grep existing utilities/services first and state: `Found existing <X> at <path> -> reusing` OR `Verified none -> creating` | Parallel duplicate helpers and reinvented stdlib wrappers |
| **Enum / Constants Over Magic Strings** | Centralize statuses, error codes, and repeated UI/API messages in `Enum` / `as const` / constants modules *(keep one-off internal log lines inline)* | Silent typos across switch statements and brittle i18n/error checks |
| **Fail-Fast Entry Validation** | Validate `None`/`null`/empty/bounds (`0`, `-1`, max) at public function/API boundaries using schema validators or explicit typed errors | Deferred validation 3+ call layers deep or partial state corruption |
| **Local Pattern Mimicry** | Match existing project naming (`snake_case`/`camelCase`), folder layout, and DI style; flag harmful patterns cleanly instead of silent drift | Mixed conventions inside the same module |
| **Mainline Size Guardrails (`02` §1.3)** | Plan modular split at **`400` LOC**, hard cap **`600` LOC** (`<=300` LOC class, `<=50` LOC function); exempt ONLY `scratch/` throwaway prototypes (`<200–300` LOC) | God files (`600–800+` LOC) and nested arrow-spaghetti |
| **Handoff & Scope Hygiene** | Cap `OUT-OF-SCOPE` improvement notes at `1–2` per task (log to `.agents/knowledge/active-tasks.md`; critical security/data-loss exempt); end with `Objective / Approach / Trade-offs / Risks / LOC Delta` | Scope creep and context-heavy handoffs |

---

## 2. Python (`21-domain-python.md` Deep Pack)

### A. DI / SOA vs `<200`-LOC Lightweight Script Decision Tree
| Workload Signal | Chosen Architecture | Rules |
|---|---|---|
| One-off CLI, CSV/JSON ETL, data report, `<200` LOC utility (`scratch/` or single-entry script) | **Lightweight Script** (plain typed functions + `Path` + `if __name__ == "__main__":`) | **SKIP** `ABC` interfaces, DI containers, and multi-file Factory/Repository boilerplate |
| Multi-service app, FastAPI/worker domain, `>=2` backends/test doubles, persistent state | **Constructor DI + `typing.Protocol` / `ABC`** | Inject repo/cache/client abstractions into `@dataclass(frozen=True)` services; zero global singletons or import-time I/O |

### B. Asyncio, Complexity & Pydantic v2 Checklists
- **Asyncio Safety**: Wrap every external call in `async with asyncio.timeout(s):` (Python `3.11+`) or `asyncio.wait_for`; use `asyncio.gather(..., return_exceptions=True)` or `TaskGroup` so one failure never orphans siblings; bound worker pools with `asyncio.Semaphore`; use `asyncio.to_thread` for blocking CPU/disk ops; use `collections.deque` (`O(1)`) over `list.pop(0)` (`O(n)`).
- **Pydantic v2 Boundaries**: Use `model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)`, `@field_validator` / `@model_validator`, and `.model_validate()` / `.model_dump()` (never v1 `.dict()`/`.parse_obj()`). Zero `Any` on public signatures (`mypy --strict`).
- **Verification**: Execute inside project env (`uv run` / `poetry run` / `.venv/bin/`): `ruff check . && ruff format --check . && mypy --strict src/ && pytest`.

---

## 3. Rust (`26-domain-rust.md` Deep Pack)

- **MSRV Governance (`Cargo.lock`)**: Minimum Supported Rust Version is governed by the **most-constrained transitive dependency**, not merely the edition syntax floor (e.g., Rust 2024 Edition requires `>=1.85`, while cloud/SDK crates like `aws-smithy-*` frequently require `>=1.91+`). Verify `rust-version` against locked transitive crates before downgrading toolchains.
- **`tokio` Async & Ownership**: Accept borrowed slices (`&str`, `&[T]`, `impl AsRef<Path>`) over `.clone()`/`Arc<Mutex<T>>`; NEVER hold `std::sync::Mutex` across `.await` or run blocking `std::fs`/CPU loops on reactor threads (`tokio::task::spawn_blocking`); coordinate backpressure with bounded `tokio::sync::mpsc` and `CancellationToken`; isolate unavoidable `unsafe` with `// SAFETY:` proofs.
- **4-Command Quality Bar (run in sequence; stop on first failure, report literal `test result: ok.` line)**:
  ```bash
  cargo check && cargo clippy --all-targets -- -D warnings && cargo test && cargo fmt --check
  ```
  *(Note: run `cargo fmt --check` first when iterating quickly on style, then `check -> clippy -> test`.)*

---

## 4. TypeScript / React / Next.js (`22` & `28` Deep Pack)

| Area | Mandatory Practice | Verification / Anti-Pattern |
|---|---|---|
| **TypeScript Core** | Enable `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `verbatimModuleSyntax`; use `unknown`, `satisfies`, `const` type params, discriminated unions + `assertNever(x: never)`; avoid `index.ts` barrel cycles | **ZERO `any`** and zero unnarrowed `as MyType` casts on I/O or `catch (e)` |
| **Runtime Boundary Validation** | Parse all API payloads, webhooks, forms, and Next.js Server Actions at boundary (`Zod` for full-stack/tRPC, `TypeBox` for OpenAPI/high-throughput, `Valibot` for minimal edge bundles) | TS types vanish at runtime; unvalidated `req.json()` => security/runtime bug |
| **Watch-Mode Prevention (`🔴`)** | Inspect `package.json` `"test"` script BEFORE executing tests. Force CI single-run mode (`CI=true npm test`, `npx vitest run`, `npx jest --ci`) | **NEVER** run bare `npm test` if watch mode is default (hangs agent + leaks Chromium/Node procs) |
| **React & Next.js Hooks / CWV** | Compute derived values during render (`useMemo` / `$derived` / `computed`); split contexts by update rate; default to Server Components (`'use client'` only at interactive leaves + `<Suspense>` streaming); `next/image`, stable `key`s, virtualize `>200` rows | **Ban** `useEffect` prop-sync loops; target **`LCP < 2.5s`**, **`INP < 200ms` / `FID < 100ms`**, **`CLS < 0.1`**; run `tsc --noEmit && eslint && CI=true npm test` |

---

## 5. Go (`25-domain-go.md` Deep Pack)

- **1–3 Method Consumer Interfaces**: *"Accept interfaces, return structs."* Declare small interfaces (`1–3` methods max) in the **consuming** domain package, favor struct composition over fat producer `IFooService` hierarchies, wire dependencies explicitly in `main()`, and ban `init()` side effects.
- **`context.Context` & Structured Concurrency**: Pass `ctx context.Context` as the first parameter (never store inside structs); bound worker pools and fan-out/fan-in pipelines via `errgroup.WithContext` + `SetLimit` and buffered channels; close HTTP bodies immediately (`defer resp.Body.Close()`); configure explicit `http.Server`/`http.Client` timeouts.
- **Error Wrapping & Verification**: Wrap causal chains with `fmt.Errorf("...: %w", err)` and match via `errors.Is`/`errors.As`; write table-driven `testing.T` subtests; always gate completion on **`go vet ./... && go test -race ./...`** (+ `golangci-lint`).

---

## 6. Safe Incremental Refactoring (`refactoring-god-files.md` Overlay)

| Step | Mandatory Action | Gate |
|---|---|---|
| **1. `git` Pre-Checkpoint** | Inspect `git status -s` + `git log --oneline -5 <target>`; run `mpm-git-guard.py snapshot` (or branch/worktree) and ensure baseline characterization tests are green | **Zero** uncheckpointed edits; **never** touch unrelated dirty user WIP |
| **2. `<=200` LOC Chunks** | Extract one cohesive responsibility/strategy/collaborator (`<=200` LOC max per step), rewire imports immediately, and run full lint + test suite after **every chunk** | Immediate chunk rollback (`<=200` LOC) if any test fails |
| **3. Delete First & LOC Delta** | Search callers, remove dead/commented/parallel legacy paths in the same wave, confirm `0` circular imports, and report **`Added: X \| Removed: Y \| Net: Z` LOC** | `Added/Removed/Net` delta + raw passing test count (`>0`) + `code-critic` `APPROVE` |
