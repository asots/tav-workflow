---
name: tav-workflow
description: Use for scoped code changes, bug fixes, configuration updates, feature adjustments, and local refactors that need evidence-based analysis, minimal execution, and verification. Use spec-driven-develop first when at least two L2 escalation signals hold or the bounded high-risk orchestration exception applies; a bare rewrite, migration, or refactor keyword is not sufficient.
license: MIT
metadata:
  version: 3.24.0
compatibility:
  spec-driven-develop: ">=1.33.0"  # coordinator/worker contract and spec-tav/v1 handoff
  write-notes-like-deepseek: ">=1.3.0"    # Phase 4 knowledge consolidation; note necessity owned by its red line
  open-code-review: ">=1.1.0"       # Verifier Standards axis, delegation only; requires ocr CLI >=1.9.0
---

# TAV Workflow - Think, Act, Verify

Disciplined workflow separating **Thinker** (read-only analysis and plan), **Actor** (minimal planned edits), and **Verifier** (independent diff, side-effect, and quality-gate check) to prevent unplanned edits and unverified completion claims.

---

## Trigger Conditions

- **Use for**: bug fixes, scoped feature implementation, configuration updates, local refactors with a known target, dependency/workflow adjustments, or explicit change requests ("fix", "change", "implement", "add", "update", or Chinese equivalents).
- **Do not use for**: pure read-only explanations/searches, or work satisfying at least two L2 escalation signals below or the High-Risk Orchestration Exception (run `spec-driven-develop` first, then TAV per scoped task; a bare rewrite, migration, or security-sensitive keyword does not select L2).

---

## Task Tiering

Choose the smallest workflow that is still safe. See `references/change-classification.md` for detailed definitions aligned with WNLD and SDD.

| Tier | Scope | Required workflow |
|------|-------|-------------------|
| L0 | Micro change, localized single-file patch, non-behavioral config value | Lightweight TAV in a single pass: cite evidence, edit, run a baseline check. No state file, no templated phase outputs. A config value change that alters runtime defaults or public configuration semantics is L1, not L0. |
| L1 | Standard bug fix or feature touching multiple files | Full TAV: Thinker plan, Actor implementation, quality gates, Verifier review. |
| L2 | Work satisfying at least two L2 escalation signals below, or both conditions of the High-Risk Orchestration Exception | Run `spec-driven-develop` first; then execute independent scoped tasks with TAV. |

`L0/L1/L2` is the TAV task tier for scope and risk. It is independent from Spec-Driven Develop's `Tier 0/1/2` delivery-batch dispatch tier for direct, delegated, or parallel execution.

### L0 vs L1 boundary

Tier is about risk and blast radius, not just file count. Choose L1 when **any** of these hold; otherwise L0:

- The change touches a security-sensitive surface (auth, user input, DB queries, file paths, payments, secrets, external APIs).
- The change can affect runtime behavior beyond the edited file (shared state, public API, config consumed by other services).
- The fix needs a new or strengthened test to prove correctness.
- The diff will likely exceed ~30 lines or touch 2+ files.

A one-line typo, display-text correction, or local metadata change stays L0 only when evidence proves it cannot change runtime, security, data, public-contract, or external-system behavior. The containing filename never creates an exception to the sensitive-surface rules. When unsure, choose the higher tier.

### L2 Escalation Signals

Keep this list in sync with `spec-driven-develop` § "Escalation Signals" and `references/change-classification.md` — all workflows must apply the same test. By default, escalate to L2 when **at least two** of these hold; fewer signals stay at L0/L1 unless the High-Risk Orchestration Exception applies:

- The change spans 3+ modules/subsystems, or breaks a public API/schema contract.
- The work will realistically span multiple sessions or exceed ~10 files.
- Architectural decisions are required (layering, dependency direction, technology selection).
- Acceptance criteria cannot be defined within a single Thinker-Actor-Verifier cycle.

A refactor confined to one module — however messy — stays at L1 (TAV territory) when fewer than two escalation signals hold and the high-risk orchestration exception does not apply.

When unsure between L0 and L1, choose L1. Record the satisfied signals or both exception conditions before selecting L2.

### High-Risk Orchestration Exception

Use L2 even with fewer than two scale/complexity signals only when **both** conditions hold:

1. The work involves an irreversible data transformation, a staged production cutover, or a multi-version protocol/schema transition.
2. Safe acceptance, compatibility ordering, or rollback/forward recovery cannot be bounded within a single coherent TAV cycle and requires separately verifiable stages.

Record evidence for both conditions before routing to SDD; use its conditional Wayfinding gate only when the route is unresolved. High risk alone does not trigger L2: a bounded, safely reversible security-sensitive change stays L1 when fewer than two scale/complexity signals hold, with TAV's high-risk verification. This exception changes workflow rigor, never authority; production writes, migration execution, deployment, and other external operations still require their own explicit authorization.

---

## Authority and External-State Contract

TAV tiering determines engineering rigor, not permission. Read-only inspection and user-requested local edits are allowed within scope; every action below requires its own explicit authorization and one permission never implies another:

- create or switch a branch/worktree;
- commit or amend;
- push or force-push;
- create, edit, merge, or close a PR;
- create or update Issues, Projects, milestones, labels, or other remote tracker state;
- deploy, publish, restart services, purchase, or mutate any external environment;
- archive, move, or delete local workflow state.

Without cleanup authorization, leave task state at `current_phase: complete`, set `cleanup_status: awaiting_authorization`, and report the pending cleanup. Never interpret README guidance such as "commit with the repo" as authorization to run Git commands.

---

## Phase 0: Continuity Check

Every tier (including L0) runs the `docs/progress/MASTER.md` check below. L0 skips only `.tav/state*.json` checks and never creates state files.

**MASTER.md check (all tiers)**:
- If `docs/progress/MASTER.md` contains `**Workflow State**: archived`, it is a Spec-Driven tombstone, not an active plan; TAV never enters spec-driven task mode from it. When `Pending Operations` is `none`, run standalone. When pending operations are listed: an unrelated request runs standalone and lists them in the final report; a request to finish the archived run returns the archive pointer and exact next action to the Spec-Driven orchestrator (or stops and instructs the user to resume with `spec-driven-develop` — never execute pending operations in TAV).
- If an active (non-tombstone) MASTER exists and this task belongs to that plan, follow `references/spec-driven-interop.md` for intake, write-back, and state ownership.

**Task state & session ownership (L1 only)**:
- Check `.tav/state.json` (or `.tav/state-<task_id>.json` when concurrent L1 tasks share one project; resume only the file matching `task_id`). Create state only when work may span sessions or require multiple Actor-Verifier iterations; otherwise the platform's native task tracker suffices (`TaskCreate`/`TaskUpdate` in Claude Code — never assume `TodoWrite`/`TodoUpdate`).
- Resume if the state matches the current task and `last_update` is within 7 days. Ask the user before resuming, replacing, or archiving if `last_update` is older than 7 days, if it describes a different task, or if a non-null `origin.spec_run_id` mismatches the active MASTER/task card (run ID, task-card ID, delivery-batch ID, or rollback boundary).
- **Single active writer**: Task ID and state-file separation do not assign code-file ownership. Inside SDD, follow `MASTER.md` `Session Coordination` and `spec-driven-develop` § "Independent Conversation Coordination". Standalone, each task has one named active writer; another session may edit its state only after an explicit handoff or user reassignment, and verifies workspace status/diff and untracked paths before editing. Missing/unclear ownership means read-only intake only. Overlapping write paths require separately authorized worktrees or serialization under one owner; never infer worktree authority or treat elapsed time as a lease. Never let two cycles write the same state file.
- Read `references/templates/state.json` before creating state and keep exact snake_case fields (`references/implementation-guide.md` § "State Lifecycle" owns full lifecycle mechanics); store only compact commands, results, and evidence pointers, never full logs.
- For multiple conversations, orient meaningful task/phase/handoff/blocker boundaries with `SESSION: project | run/task | role | workspace` and `STATUS: COMPLETE|COMPLETE_WITH_NOTES|BLOCKED|NEEDS_INFO — result/blocker — next` (see SDD "Independent Conversation Coordination"). It is a snapshot, not another task record.

---

## Phase 1: Thinker - Analysis and Scoping

Thinker is read-only. Do not edit files in this phase.

In Claude Code, when native plan mode is active, run the Thinker phase inside it: the approved plan becomes the todo list. Do not duplicate the analysis afterwards.

### Required actions

1. Identify task tier and risk level.
2. Gather direct evidence from files, searches, diagnostics, or logs.
3. Diagnose the root cause or implementation target.
4. Produce atomic todo items with file-level or symbol-level specificity.
5. Select verification commands based on the project stack.
6. Ask at most one focused clarification question if requirements are ambiguous. When the ambiguity is structural — competing interpretations that would change the todo list — run a grilling interview instead: one question at a time, each led by a recommended answer, until the plan-changing decisions are resolved. Use the `grilling` skill when the platform provides it; do not act on the plan until shared understanding is confirmed.

### Evidence rules

- Every conclusion must cite file paths, symbols, line ranges, logs, or command output.
- Redact secrets, credentials, cookies, authorization headers, connection strings, private user data, and sensitive payloads before placing evidence in state, reports, memory, or remote trackers. Keep full logs only in an approved local location and cite a compact pointer.
- Prefer targeted reads and searches over broad file dumps.
- If the project has a memory index (`docs/memory/MEMORY.md`), read **only the index lines** (one hook per entry) and shortlist entries whose hook mentions the task's files, modules, or topic. Open only the shortlisted entry files, then use their `applies_to`/`tags` frontmatter to confirm relevance and discard mismatches — previously captured knowledge is first-class evidence, but loading every entry wastes context. If a recalled entry contradicts the current code or reality, flag it as a stale-entry candidate for Phase 4 (update or delete).
- If the project has a domain glossary (`CONTEXT.md`, or a `CONTEXT-MAP.md` pointing at per-context glossaries), read the entries relevant to the task and use the canonical terms in the diagnosis, todo items, and any new names. When the user's phrasing, the glossary, and the code disagree, surface the contradiction instead of silently picking one side; term resolution routes through the `domain-modeling` skill when available, and decision recording follows the Phase 4 write targets. When that skill is unavailable, apply the same evidence-first terminology challenge directly and return any confirmed glossary or decision write-back candidate for Phase 4.
- If the project keeps decision records (decision notes under `.agents/notes/`, or an ADR directory such as `docs/adr/`), search them for the touched modules and mechanism names before planning; `.agents/` is hidden, so include hidden paths in the search (for example `rg --hidden`) and skip `.agents/notes/archived/`. Treat implemented notes and accepted ADRs as constraints, proposed notes for the touched modules as pending intent (when the task implements one, Phase 4 moves it to implemented), and rejected notes as approaches not to re-propose unless new evidence removes the reason they were rejected. When the requested change contradicts a recorded decision, surface the conflict instead of silently overriding it.
- If the project has CodeGraph available, use it before grep-style exploration.
- Do not invent file paths, commands, package managers, or test scripts.
- Stop exploring once the todo list can be written at file-level precision — evidence gathering serves the plan, not completeness.

### Hard-bug diagnosis branch

Trigger: intermittent, performance, non-obvious failures, or explicit diagnosis requests. Follow `references/branches.md` § "Hard-bug diagnosis branch" (red-capable feedback loop, minimized repro, ranked falsifiable hypotheses, one-variable probes via the diagnostic Actor micro-loop while Thinker stays read-only). Stop with a report if no usable feedback loop can be built.

### Design-prototype branch

Trigger: a plan decision hinges on how a state model, interaction, or interface should feel and repo evidence cannot settle it. Follow `references/branches.md` § "Design-prototype branch" (use the `prototype` skill when available): record the question, run command, and validated decision; Verifier confirms zero prototype residue remains.

### Required Thinker output

For L1, fill `references/templates/thinker-output.md` verbatim (mark unused optional branches `Not applicable`), then update native task tracking and `.tav/state.json` (if active).

---

## Phase 2: Actor - Atomic Implementation

Execute the approved todo list in order using minimal edits matching surrounding style; prefer editing existing files and avoid unrelated refactors, unrequested comments, abstractions, dependencies, or reformatting.

- **Boundaries**: May read target files only to confirm exact edit context — never do new requirement discovery or silently improvise. Any structural contradiction returns to Thinker with evidence.
- **Checkpointing**: Update `completed_steps` per meaningful chunk. For long cards (5+ todos or ~300+ lines), persist progress and run the cheapest syntax/type gate every 3–4 todos. Under SDD, an `XL` task card is invalid — return it for decomposition rather than widening it.

### TDD execution branch

Trigger: plan requires new/strengthened automated tests, hard-bug regression proof, or explicit test-first work. Follow `references/branches.md` § "TDD execution branch" (Thinker-chosen highest stable public seam, vertical red-green slices, independent expected values, recorded RED/GREEN command evidence).

### Required Actor output

For L1, fill `references/templates/actor-output.md` (mark unused diagnostic-probe/TDD sections `Not applicable`).

---

## Phase 3: Verifier - Closed-Loop Quality Gate

Verifier checks the change independently. Do not rely on Actor's summary.

### Required actions

1. Run `git diff` and `git status --porcelain` (or the VCS equivalents) first and review the actual changes, not the reported ones. `git diff` does not show untracked files; read every new (`??`) file in full.
2. Check surrounding code and references affected by the change.
3. Treat Thinker's `verification plan` as candidate commands; confirm each still matches the project stack (re-read the evidence if unsure), run them, and add any stack-appropriate checks Thinker missed. Do not silently re-derive the whole list from scratch.
4. Check security-sensitive surfaces when relevant.
5. Perform the two-axis review below after machine checks; keep Standards and Spec findings separate.
6. Verify behavior, not just file presence.
7. Record pass/fail results in native task tracking (and `.tav/state.json` if it exists).
8. Flag knowledge consolidation candidates observed during review — rework lessons, non-obvious root causes, undocumented project commands — for evaluation in Phase 4.

### Verification command selection

Use project evidence before choosing commands. Read `references/verification-commands.md` when selecting application-stack or configuration/IaC gates; it contains the evidence-to-command table and external-state safety limits.

If no reliable command exists, state that explicitly under failed or unexecuted commands. Never claim verification passed without running or justifying the gate.

### Two-axis review

Machine gates prove that configured checks ran; they do not prove that the right change was made. Review the actual diff through two independent axes:

1. **Standards** — compare the diff with repository instruction and coding-standard sources. Project rules override generic heuristics. Where tooling does not already enforce the issue, look for judgment-call smells such as unclear naming, duplicated logic, misplaced responsibility, data clumps, repeated conditionals, shotgun/divergent change, speculative generality, long navigation chains, delegation-only middle layers, or inheritance that does not fit. Label heuristics as possible smells, not hard violations.
2. **Spec** — compare the diff with the task definition and acceptance criteria. Identify requested behavior that is missing or partial, behavior added without authorization, and implementation that appears present but does not satisfy the requirement. Flag a change that contradicts a recorded decision found during Phase 1 evidence gathering (an implemented note, accepted ADR, or rejected approach) unless the task explicitly supersedes it.

Do not merge the axes into one score: a change can satisfy standards while implementing the wrong thing, or satisfy the spec while violating project rules. When independent reviewer agents are available and their cold-start cost is justified, the axes may run in parallel; otherwise the Verifier performs two explicit passes. This review supplements, never replaces, tests, type/lint checks, compatibility review, security review, and configuration/IaC validation.

**OCR Integration for the Standards Axis (optional)**: When `ocr` is on PATH (`ocr --version` and `ocr delegate --help` succeed), use `open-code-review-delegate` (`ocr delegate preview/rule --format json`) to scope files and rules while keeping judgment, Spec axis, machine gates, and security review in the Verifier; never use `open-code-review`'s LLM path or install OCR during a review. Full mechanics: `references/implementation-guide.md` § "Two-axis review mechanics".

### Security-sensitive branch

When touching auth, authorization, user input, DB queries, file paths, external APIs, crypto, payments, or secrets, run a security review pass checking hardcoded secrets, injection, path traversal, unsafe error disclosure, missing validation, and auth bypass; block completion on critical issues.

### Verifier independence escalation

Use an independent reviewer agent when available for security-sensitive surfaces or ≥2 rework iterations (first rework triggers explicit side-effect review; second consecutive failure requires independent verification).

### Required Verifier output

For L1, fill `references/templates/verifier-output.md` verbatim with separate Standards and Spec axes even when both pass.

---

## Phase 4: Completion

Only complete after verification gates pass or are explicitly documented as unavailable.

### Knowledge consolidation

Before the final report, evaluate durable knowledge (at most 1–3 concise memory/instruction rules; zero captures is the normal default; applies to L0 too). These signals govern memory/instruction rules only — **decision-note necessity is owned solely by `write-notes-like-deepseek`'s ordered red line** (durable contracts/policies are still recorded even when cheap to reverse and no capture signal fires; obvious local/mechanical fixes are exempt; L2 does not force a note per mechanical child task).

- **Capture signals (≥1 must hold)**: non-obvious recurring root cause; undocumented project command/environment requirement; dependency/version/platform gotcha that caused rework; lesson behind an `[ESCALATION-REPORT]`; user mid-task correction expressing a durable preference/constraint; or a recalled memory entry proved stale/wrong (update or delete it).
- **Never capture**: facts already in code, `CLAUDE.md`/`AGENTS.md`, git history, or README; code-derivable facts; or session-only context.

**Write targets** (1–3 are memory-resolution priority order; 4–5 are type-specific destinations):
1. **Existing governance or declared project memory surface** (`docs/progress/MASTER.md` "Governance Status" in SDD, else project-declared surface).
2. **Platform native project memory** (default when no project surface takes precedence).
3. **Repo-local fallback (`docs/memory/`)** — only if already declared or explicitly chosen by the user (`MEMORY.md` index + one file per entry; commit with repo).
4. **Domain surfaces (`CONTEXT.md` glossary; decision notes)** — confirmed terms go through `domain-modeling` when available. `write-notes-like-deepseek` alone owns note necessity, location, format, verification, and archival: consume Thinker's `Decision Candidates`; record only genuinely considered alternatives (zero/`无`, one, or several — never invent options for a quota); move an implemented `proposed` note to `implemented` in the same change. If `write-notes-like-deepseek` is unavailable, list the decision as a final-report candidate instead of hand-writing a note. Standalone or orchestrator-direct cycles write in Phase 4; lanes/delegated workers return structured candidates (`new_decision_candidates`, `existing_notes_to_sync`, `proposed_notes_to_transition`) for coordinator integration.
5. **Existing instruction surface (`CLAUDE.md`, `AGENTS.md`, or existing platform rule file)** — high-bar exception for rules needed unconditionally in every session (≤1 line, linking to memory for detail).

Unmatched candidates go into the final report; never create ad-hoc files outside resolved surfaces. Mechanics (entry format, dedupe, layout): `references/implementation-guide.md` § "Knowledge Consolidation".

### Note maintenance and verification

At every tier (including L0), check Phase 1's decision-record evidence and update any existing `implemented` note in place when symbols, paths, defaults, commands, or config keys changed — never create a second note for the same decision.

After writing or editing any note, run `npm run verify-notes` (when configured) or the three `write-notes-like-deepseek` verification scripts (`verify-agent-note-tree.ts`, `verify-agent-note-format.ts`, `verify-archived-agent-notes.ts`) from the host project root via `npx tsx`. A failing gate blocks completion. If Node/tsx is unavailable, record the attempted command as unexecuted, keep the written note on disk marked **unverified** (never delete it or claim pass), downgrade to a final-report TODO, and run `write-notes-like-deepseek`'s manual `quality-gate` checklist; actual gate errors still block. Hosts declaring `decision-note gate: N/A (ADR host)` in `AGENTS.md`/`CLAUDE.md` (mirrored to MASTER.md Governance Status under SDD) use the manual checklist instead.

### Post-consolidation verification

After Phase 4 writes to any memory, instruction, glossary, or decision-note surface, rerun `git diff` and `git status --porcelain`, inspect added lines for secrets/sensitive data, and run the narrowest applicable static/note gate. Phase 3 does not verify post-Phase-3 doc edits.

### Final report

Render headings in the user's working language (Chinese reference layout below). Append `## 知识沉淀` only when a surface was written; fold any WNLD semantic self-check result into `知识沉淀` (or `剩余风险` if gaps remain) instead of emitting a second report.

```markdown
## 变更摘要
- What changed and why.

## 涉及文件
- `path/to/file` (Modified): summary.

## 验证结果
- ✅ `command` passed, or exact observed result.

## 失败或未执行的命令
- `command` - reason.

## 剩余风险
- Known limitations or edge cases.

## 后续建议
- Practical next steps.

## 知识沉淀  <!-- omit when nothing was captured -->
- `surface or file` - rule or decision captured, one line per item.
```

- **Measurable facts only**: counts come from `git diff --stat` plus untracked (`??`) files in `git status --porcelain`; never estimate tokens or wall-clock duration.
- **Handoffs**: Inside SDD (`references/spec-driven-interop.md`), delegated workers return the write-back payload + governance/note candidates without marking project tasks complete. Between independent conversations, include run/task/batch IDs, coordinator/owner IDs, workspace/branch, owned and changed/untracked paths, commands/results, commit state, remaining work/blocker, and next action/owner (a snapshot, not a second task ledger).
- **State cleanup**: Archive or remove `.tav/state.json` only after completion, only for the completed workflow, and only with explicit cleanup authorization; otherwise leave `current_phase: complete` and `cleanup_status: awaiting_authorization`. Never delete VCS metadata.

---

## Error Recovery and Escalation

| Failure | Detection | Action |
|---------|-----------|--------|
| Ambiguous requirement | Thinker | Ask one focused question, then update plan |
| Incomplete plan | Actor | Stop and return to Thinker with evidence |
| Quality gate failure | Verifier | Return to Actor with exact command output |
| Same blocker fails twice | Any phase | Emit `[ESCALATION-REPORT]`, run verification escalation, and re-plan before more implementation |
| Critical security issue | Verifier | Block completion and request explicit user decision |
| Token/context pressure | Any phase | Save state, summarize progress, pause |

### Risk level dynamics

Risk level is set in Thinker and may change as evidence accumulates. Escalate (never silently downgrade) when the Verifier surfaces new information:

| Level | Typical trigger | Required action |
|-------|-----------------|-----------------|
| low | Localized, obvious change, no security/data surface | Standard TAV |
| medium | Multi-file or behavior-affecting change, no sensitive surface | Standard TAV; Verifier checks side effects |
| high | Touches a security-sensitive surface or evidence shows materially wider blast radius | Explicit side-effect and relevant security review; use an independent Verifier when available |
| critical | Confirmed security issue, data-loss risk, irreversible operation, or authority/spec boundary crossing | Block completion; request explicit user decision before proceeding |

Risk escalation is independent from rework counting. A rework iteration can increase verification independence without changing risk; run the security-sensitive branch only when the affected surface warrants it. Downgrading requires fresh Thinker evidence that the original trigger no longer applies — record the reason in the Verifier output.

### Failure counting

The blocker key is `todo_id` (or the gate command) plus a normalized error signature: keep the stable part (error code, failing rule or test name) and strip volatile parts (line numbers, file offsets, timestamps), so record `TS2532`, not `TS2532-dashboard.ts:8`, from the first failure on. Only consecutive, unexpected, comparable failures of the same key count; expected TDD RED results, pre-change baseline failures, hypothesis probes, intentionally incomplete intermediate checks, and confirmed environment failures do not. The second consecutive failure emits `[ESCALATION-REPORT]`, requires an independent Verifier when available, and returns to Thinker for a re-plan, which clears the superseded keys. Never reset a counter to avoid escalation. When a failure first repeats, read `references/escalation.md` for the reset semantics and the report format.

---

## Operating Inside a Spec-Driven Project

When an active (non-tombstone) `docs/progress/MASTER.md` exists and the current task comes from a `spec-driven-develop` plan, one TAV cycle executes exactly one task card and the enclosing delivery batch owns branches, integration validation, and the single batch PR. This skill implements the execution half of the `spec-tav/v1` handoff contract defined in `spec-driven-develop` § "Boundary with TAV". Before task intake, read `references/spec-driven-interop.md`; it owns the task-intake, completion write-back, and state-ownership rules.

---

## Tool and Agent Mapping

Role names are responsibilities, not hard dependencies on exact agent names.

| TAV role | Preferred implementation | Fallback |
|----------|--------------------------|----------|
| Thinker | Native plan mode, planning/exploration agent, read-only tools | Main agent read-only analysis |
| Diagnostic Actor | Actor role executing one disposable probe and cleanup micro-step | Main agent with the recorded probe contract |
| Actor | Coding/execution agent or main agent edits | Main agent with strict todo list |
| Verifier | Reviewer agent, test tools, security reviewer when needed | Main agent independent verification |
| Progress tracking | `TaskCreate` / `TaskUpdate` / native todo tool | `.tav/state.json` only |

For independent read-only analysis, use parallel agents when helpful. For edits, avoid uncontrolled parallel modification unless isolated worktrees are explicitly requested or provided.

---

## References

Read these on demand, not upfront:

- `references/branches.md` - full contracts for the hard-bug diagnosis, diagnostic Actor micro-loop, design-prototype, and TDD execution branches; read when a branch trigger fires.
- `references/spec-driven-interop.md` - execution half of the `spec-tav/v1` handoff contract; read when an active MASTER.md is present.
- `references/change-classification.md` - L0/L1/L2 tiers and the L2 escalation signals; kept in sync with spec-driven-develop and write-notes-like-deepseek.
- `references/escalation.md` - failure-counting rules and the `[ESCALATION-REPORT]` format; read when a failure first repeats.
- `references/templates/state.json` - read before creating `.tav/state.json` for the first time.
- `references/templates/thinker-output.md`, `references/templates/actor-output.md`, `references/templates/verifier-output.md` - canonical L1 phase-output schemas; read the matching template before producing each phase output.
- `references/implementation-guide.md` - operational details: state lifecycle, native task tracking, metrics rules, knowledge consolidation mechanics, safety notes.
- `references/verification-commands.md` - evidence-to-command selection for application stacks and configuration/IaC.
- `examples/bug-fix.md` - two-iteration loop where Verifier catches an incomplete fix.
- `examples/rate-limiting.md` - full L1 walkthrough including state file evolution.
- `examples/refactoring.md` - behavior-preserving extraction with plan-mismatch recovery.
- `examples/l0-quick-patch.md` - L0 single-pass patch without state or templated phase outputs.
- `examples/l1-with-ocr-and-note.md` - L1 cycle using the OCR delegate for the Standards axis and a decision note in Phase 4.
- `examples/two-strike-escalation.md` - the second consecutive same-key failure and the escalation report.

---

**End of TAV Workflow Skill**
