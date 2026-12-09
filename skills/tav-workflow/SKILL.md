---
name: tav-workflow
description: >-
  Use for scoped code changes, bug fixes, configuration updates, feature adjustments, and local
  refactors that need evidence-based analysis, minimal execution, and verification. Use
  spec-driven-develop first when at least two L2 escalation signals hold or the bounded high-risk
  orchestration exception applies; a bare rewrite, migration, or refactor keyword is not
  sufficient. Chinese cues: 修复 bug, 改配置, 加功能, 小范围重构, 更新依赖, 补测试.
license: MIT
metadata:
  version: 3.25.1
compatibility: "Works with spec-driven-develop >=1.34.0 (spec-tav/v1 handoff), write-notes-like-deepseek >=1.4.0 (Phase 4 decision notes), and optional open-code-review-delegate >=1.0.0 (ocr CLI >=1.9.0)."
---

# TAV Workflow - Think, Act, Verify

Separates **Thinker** (read-only analysis & plan), **Actor** (minimal planned edits), and **Verifier** (independent diff, side-effect, and quality-gate review).

## Trigger Conditions

- **Use for**: bug fixes, scoped features, config updates, local refactors with a known target, dependency/workflow adjustments, or explicit change requests ("fix", "change", "implement", "add", "update", or Chinese equivalents).
- **Do not use for**: pure read-only queries, or work meeting ≥2 L2 signals or the High-Risk Orchestration Exception (run `spec-driven-develop` first, then TAV per task card; bare rewrite/migration/security keywords never select L2).

## Task Tiering

Choose the smallest safe tier (aligned with `references/change-classification.md`; `L0/L1/L2` is independent from SDD's `Tier 0/1/2` dispatch tiers):

| Tier | Scope | Workflow |
|------|-------|----------|
| L0 | Micro single-file patch or non-behavioral config value | Single-pass TAV: cite evidence, edit, baseline check. No `.tav/state*.json`, no phase templates. Config changes altering runtime defaults/public semantics are L1. |
| L1 | Standard bug fix or multi-file feature | Full TAV: Thinker → Actor → gates → Verifier. |
| L2 | ≥2 L2 signals or both High-Risk Exception conditions | Run `spec-driven-develop` first, then one TAV cycle per task card. |

### L0 vs L1 boundary

Choose L1 when **any** holds (when unsure, choose L1):
- Touches security-sensitive surfaces (auth, user input, DB queries, file paths, payments, secrets, external APIs); filename never exempts them.
- Affects runtime behavior beyond the edited file (shared state, public API, shared config).
- Needs a new or strengthened test to prove correctness.
- Diff likely exceeds ~30 lines or touches 2+ files.

Typo/display-text/local-metadata edits stay L0 only when evidence proves zero runtime, security, data, contract, or external-system impact.

### L2 Escalation Signals

Keep in sync with `spec-driven-develop` § "Escalation Signals" and `references/change-classification.md`. Escalate to L2 when **at least two** hold (otherwise stay L0/L1 unless the High-Risk Orchestration Exception applies):

- The change spans 3+ modules/subsystems, or breaks a public API/schema contract.
- The work will realistically span multiple sessions or exceed ~10 files.
- Architectural decisions are required (layering, dependency direction, technology selection).
- Acceptance criteria cannot be defined within a single Thinker-Actor-Verifier cycle.

A refactor confined to one module — however messy — stays at L1 (TAV territory) when fewer than two escalation signals hold and the high-risk orchestration exception does not apply.

Record the satisfied signals (or both exception conditions) before selecting L2. Default: stop and route to `spec-driven-develop` first; only if the user explicitly insists after seeing the satisfied signals and risks may TAV proceed under the bounded override rules in `references/change-classification.md` (Q4: full L1 with recorded risk; never collapse separately verifiable High-Risk Orchestration Exception stages).

### High-Risk Orchestration Exception

Use L2 even with fewer than two scale/complexity signals only when **both** conditions hold:

1. The work involves an irreversible data transformation, a staged production cutover, or a multi-version protocol/schema transition.
2. Safe acceptance, compatibility ordering, or rollback/forward recovery cannot be bounded within a single coherent TAV cycle and requires separately verifiable stages.

Record evidence for both conditions before routing to SDD; use its conditional Wayfinding gate only when the route is unresolved. High risk alone does not trigger L2: a bounded, safely reversible security-sensitive change stays L1 when fewer than two scale/complexity signals hold, with TAV's high-risk verification. This exception changes workflow rigor, never authority; production writes, migration execution, deployment, and other external operations still require their own explicit authorization.

## Authority and External-State Contract

Tier sets rigor, never permission. Read-only inspection and requested local edits are allowed in scope; **each** action below requires its own explicit authorization (one never implies another; README text like "commit with the repo" is not authorization):
- create/switch branch or worktree; commit or amend; push or force-push; create/edit/merge/close PR;
- write remote tracker state (Issues, Projects, milestones, labels);
- deploy, publish, restart services, purchase, or mutate external environments;
- archive/move/delete local workflow state (without cleanup authorization, leave `current_phase: complete`, `cleanup_status: awaiting_authorization`, and report pending cleanup).

## Phase 0: Continuity Check

All tiers (including L0) check `docs/progress/MASTER.md` and obey **Single active writer** before editing. L0 never creates or modifies `.tav/state*.json`, but runs a lightweight read-only check of existing `.tav/state*.json` files to detect active write-path overlaps.

- **MASTER.md**:
  - Tombstone: `**Workflow State**: archived` marks a Spec-Driven archive; never enter spec-driven task mode.
  - `Pending Operations: none` → run standalone.
  - Pending operations listed: unrelated work runs standalone and reports them. A request to finish the archived run returns the archive pointer and exact next action to the orchestrator, or stops and directs the user to `spec-driven-develop`; never execute those operations in TAV.
  - Active MASTER owning this task → follow `references/spec-driven-interop.md`.
- **Paired skill versions**: read `metadata.version` from each paired `SKILL.md` you rely on and compare it with the floors in this skill's frontmatter `compatibility`. A below-floor `write-notes-like-deepseek` takes the candidate-only path; a below-floor `spec-driven-develop` keeps the active run but records `handoff contract drift`; a missing skill follows the same fallback. Report the versions actually loaded.
- **Single active writer (all tiers, including L0)**: Task ID and state-file separation do not assign code-file ownership. Inside SDD, follow `MASTER.md` `Session Coordination`; standalone, each task has one named active writer. Before any edit (including L0), check existing active `.tav/state*.json` files (`current_phase` != `complete`) read-only: if any active state lists overlapping `coordination.owned_write_paths` or unclear ownership, stay read-only and escalate/serialize rather than editing concurrently. Takeover needs explicit handoff or user reassignment, and the receiver verifies workspace status/diff and untracked paths before editing. Unclear ownership = read-only intake only. Overlapping paths need separately authorized worktrees or serialization under one owner (never infer worktree authority or treat elapsed time as a lease; never let two cycles write one state file).
- **Task state lifecycle (L1 only)** (mechanics: `references/templates/state.json`, `references/implementation-guide.md` § "State Lifecycle"):
  - Check `.tav/state.json` (or `.tav/state-<task_id>.json` for concurrent tasks). Create state only for multi-session/multi-iteration work; otherwise use native tracking (`TaskCreate`/`TaskUpdate`, never assume `TodoWrite`/`TodoUpdate`). Store compact pointers only, never full logs.
  - Resume if task matches and `last_update` ≤ 7 days. Ask before resuming/replacing/archiving if >7 days old, different task, or non-null `origin.spec_run_id` mismatches the active MASTER/task card.
  - Multi-conversation orientation at meaningful boundaries: `SESSION: project | run/task | role | workspace` and `STATUS: COMPLETE|COMPLETE_WITH_NOTES|BLOCKED|NEEDS_INFO — result/blocker — next` (snapshot, not another task record).

> **L1 templates**: Fill `references/templates/{thinker,actor,verifier}-output.md` verbatim for multi-session, SDD-delegated, high-risk, or branch-active tasks. Routine standalone single-session L1 tasks may use **Compact L1 mode** (omit `Not applicable` optional branches/handoff boilerplate while keeping mandatory evidence, separate Standards/Spec axes, and verdicts).

## Phase 1: Thinker - Analysis and Scoping

Read-only (no edits; in Claude Code plan mode, run Thinker inside it without duplicating analysis). Classify tier & risk, gather direct evidence, diagnose root cause/target, produce atomic file/symbol-level todos, and pick stack verification commands. Ask ≤1 focused question for minor ambiguity, or run a one-question-at-a-time grilling interview (use `grilling` skill if available) for plan-changing structural ambiguity.

### Evidence rules

- Cite files, symbols, line ranges, logs, or command output; never invent paths/commands/scripts. Redact secrets, tokens, cookies, auth headers, connection strings, and private data before persisting anywhere.
- Use targeted reads/searches (or CodeGraph) and stop once todos hit file-level precision.
- Inspect existing context when present: `docs/memory/MEMORY.md` (index hooks first, confirm `applies_to`/`tags`, flag stale entries for Phase 4; `references/implementation-guide.md` § "Knowledge Consolidation"), `CONTEXT.md`/`CONTEXT-MAP.md` (`domain-modeling`), and decision records (`.agents/notes/` via `rg --hidden` excluding `archived/`, or `docs/adr/`): treat `implemented`/accepted as constraints, `proposed` as pending intent, `rejected` as do-not-repropose without new evidence; surface contradictions instead of silently overriding.

**Optional branches** (`references/branches.md`): **Hard-bug diagnosis** (intermittent/perf/non-obvious → red-capable feedback loop, minimized repro, ranked hypotheses, disposable probes via Diagnostic Actor; stop if no loop exists) and **Design-prototype** (`prototype` skill when repo evidence cannot settle state/UX feel; Verifier confirms zero residue). Emit `thinker-output.md` (or Compact L1).

## Phase 2: Actor - Atomic Implementation

Execute approved todos in order with minimal edits matching local style (prefer existing files; no unrequested refactors, abstractions, deps, comments, or reformatting). Read target files only for edit context; return structural mismatches to Thinker with evidence. Checkpoint `completed_steps` per chunk (every 3–4 todos run cheapest syntax/type gate on 5+ todos or ~300+ lines; under SDD return `XL` cards for decomposition). For new/strengthened tests or regression proofs, follow `references/branches.md` § "TDD execution branch". Emit `actor-output.md` (or Compact L1).

## Phase 3: Verifier - Closed-Loop Quality Gate

Verify independently (never rely on Actor's summary):
1. Run `git diff` and `git status --porcelain` first; read every untracked (`??`) file in full.
2. Check affected callers, run Thinker's candidate gates + missed stack checks (`references/verification-commands.md`), and verify behavior, not file presence. Explicitly log unavailable gates; never claim pass without execution.
3. Run the two-axis review below. On sensitive surfaces (auth, input, DB, paths, external APIs, crypto, payments, secrets), check hardcoded secrets, injection, path traversal, unsafe errors, missing validation, auth bypass (critical issues block completion).
4. Use an independent reviewer agent when available for security-sensitive surfaces or ≥2 rework iterations (1st rework = explicit side-effect review; 2nd consecutive failure = independent verification). Record results and flag Phase 4 consolidation candidates.

### Two-axis review

Run two separate passes after machine gates (independent agents may parallelize):
1. **Standards**: repo rules/conventions (project rules beat heuristics; label smells as heuristics). Optional `open-code-review-delegate` (never `open-code-review`'s LLM path; never install OCR during review) may scope files/rules when `ocr` is on PATH (`references/implementation-guide.md` § "Two-axis review mechanics").
2. **Spec**: task definition & acceptance criteria (missing/partial behavior, unauthorized scope, semantic bugs). Flag any change that contradicts a recorded decision (`implemented` note, accepted ADR, or `rejected` approach) unless explicitly superseded.

Do not merge the axes into one score. Emit `verifier-output.md` (or Compact L1) with separate Standards & Spec sections.

**Materiality**: L0 work, and L1 diffs under ~20 changed lines that touch no sensitive surface, no contract or behavior, and are not a rework iteration, may record both axes from a single reading pass. Every other case keeps two passes; materiality never applies to L2, sensitive surfaces, contract or behavior changes, or rework.

## Phase 4: Completion

Complete only after gates pass or are documented unavailable.

### Knowledge consolidation

Evaluate durable knowledge (≤1–3 concise rules; zero captures is normal; applies to L0 too). Capture signals govern memory/instructions only — **decision-note necessity is owned solely by `write-notes-like-deepseek`'s ordered red line** (contract/policy changes stay recorded even if cheap to reverse with no capture signal; obvious local/mechanical fixes are exempt; L2 never forces a note per mechanical child task).

- **Capture signals (≥1)**: recurring non-obvious root cause; undocumented command/env gotcha; dependency/platform rework lesson; `[ESCALATION-REPORT]` lesson; durable user constraint; stale recalled memory entry.
- **Never capture**: facts in code, `CLAUDE.md`/`AGENTS.md`, git history, or README; code-derivable facts; session-only context.
- **Write targets** (1–3 resolution order; 4–5 type-specific; format in `references/implementation-guide.md` § "Knowledge Consolidation"):
  1. declared project memory (`MASTER.md` "Governance Status" in SDD);
  2. native project memory;
  3. repo fallback `docs/memory/` only if declared/user-selected;
  4. domain surfaces: `CONTEXT.md` via `domain-modeling`, `.agents/notes/` via `write-notes-like-deepseek`. Consume `Decision Candidates` and record only genuine alternatives: zero/`无`, one, or several without inventing options. Transition delivered `proposed` notes to `implemented` in the same change. If WNLD is unavailable, list as a final-report candidate rather than hand-writing. SDD lanes return `new_decision_candidates`, `existing_notes_to_sync`, `proposed_notes_to_transition` to the coordinator;
  5. existing instruction file (`CLAUDE.md`/`AGENTS.md`) high-bar exception (≤1 line linking to memory).
- Unmatched candidates go in the final report; never create ad-hoc files.
- **Note maintenance & gates**: At all tiers (incl. L0), sync changed symbols/paths/defaults/commands in existing `implemented` notes in place. After editing any note, run `npm run verify-notes` or the 3 WNLD `.mjs` scripts (`verify-agent-note-tree.mjs`, `verify-agent-note-format.mjs`, `verify-archived-agent-notes.mjs`) via `node` from host root (errors block completion; if Node.js is unavailable, log unexecuted command, keep note marked **unverified**, downgrade to TODO, run manual `quality-gate`; ADR hosts declaring `decision-note gate: N/A (ADR host)` use the manual checklist). Report the `structural_passed`/`semantic_review` split returned by WNLD; a structural pass never implies semantic acceptance.

### Post-consolidation verification

After Phase 4 doc/memory/note edits, rerun `git diff` and `git status --porcelain`, scan added lines for secrets/sensitive data, and run the narrowest static/note gate.

### Final report

Render headings in user language (`变更摘要`, `涉及文件`, `验证结果`, `失败或未执行的命令`, `剩余风险`, `后续建议`, optional `知识沉淀` omitted when empty; fold WNLD self-check into `知识沉淀`/`剩余风险`).
- **Measurable facts only**: derive counts from `git diff --stat` + untracked (`??`); never estimate tokens/duration. Inside SDD (`references/spec-driven-interop.md`), return write-back + candidates without closing project tasks.
- **State cleanup**: remove/archive `.tav/state*.json` only with explicit cleanup authorization; else keep `current_phase: complete` + `cleanup_status: awaiting_authorization`. Never touch VCS metadata.

## Error Recovery and Escalation

- **Routes**: Ambiguity → Thinker asks ≤1 question (or grilling); Plan mismatch → Actor returns to Thinker with evidence; Gate failure → Verifier returns exact output to Actor; 2nd consecutive same blocker → `[ESCALATION-REPORT]`, independent Verifier if available, re-plan in Thinker; Critical security/data/authority breach → block & request user decision; Context pressure → save state & pause.
- **Risk levels** (escalate on Verifier evidence; downgrade needs fresh Thinker evidence): `low` (standard) → `medium` (+ side-effect check) → `high` (+ security review, independent Verifier if available) → `critical` (block, explicit user decision).

### Failure counting

Blocker key = `todo_id` (or gate command) + normalized error signature (keep stable code/rule/test name, strip line numbers/offsets/timestamps — record `TS2532`, not `TS2532-dashboard.ts:8`, from the 1st failure). Count consecutive unexpected comparable failures; 2nd consecutive failure emits `[ESCALATION-REPORT]`, triggers independent Verifier if available, and returns to Thinker (never reset to avoid escalation). Full rules: `references/escalation.md` § "Failure counting semantics".

## Operating Inside a Spec-Driven Project

When an active `docs/progress/MASTER.md` owns this task, one TAV cycle executes one task card (`spec-tav/v1` in `spec-driven-develop` § "Boundary with TAV"); the enclosing delivery batch owns branches, integration validation, and the single batch PR. Read `references/spec-driven-interop.md` before intake. Roles map flexibly (Thinker / Diagnostic Actor / Actor / Verifier / native tracker); parallelize read-only work and serialize overlapping edits unless worktrees are explicitly authorized.

## References

Read on demand: `references/branches.md` (hard-bug/prototype/TDD), `references/spec-driven-interop.md` (`spec-tav/v1`), `references/change-classification.md` (shared tiers/signals), `references/escalation.md` (counting & `[ESCALATION-REPORT]`), `references/templates/state.json`, `references/templates/thinker-output.md`, `references/templates/actor-output.md`, `references/templates/verifier-output.md`, `references/implementation-guide.md` (state, PreToolUse hook, metrics, two-axis/OCR, consolidation, safety), `references/verification-commands.md`, `scripts/check-owned-paths-hook.py` (opt-in PreToolUse file-edit guardrail; `references/implementation-guide.md` § "Optional PreToolUse Write Guardrail (Opt-In)"), `examples/bug-fix.md`, `examples/rate-limiting.md`, `examples/refactoring.md`, `examples/l0-quick-patch.md`, `examples/l1-with-ocr-and-note.md`, `examples/two-strike-escalation.md`.
