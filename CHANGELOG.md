# TAV Workflow Changelog

## Version 3.25.1 (2026-12-09)

### Strict YAML frontmatter gate, bounded L2 override, and L0 write-ownership check

- **Fixed**: `skills/tav-workflow/SKILL.md` frontmatter `description` uses a YAML folded block scalar (`>-`) so unquoted `Chinese cues:` no longer fails strict YAML 1.2 parsers (such as `skills@1.7.1`).
- **Added**: `scripts/verify.ps1` check `1b` validates `SKILL.md` YAML frontmatter syntax (zero-dep plain-scalar guard plus `yaml.safe_load` when PyYAML is available), and `.github/workflows/verify.yml` adds an isolated `skills@1.7.1` install job.
- **Changed**: `Single active writer` now applies to all tiers including L0: before L0 edits, TAV runs a read-only overlap check against active `.tav/state*.json` files (`coordination.owned_write_paths`) without creating or modifying state files (`SKILL.md`, `references/implementation-guide.md`).
- **Changed**: `SKILL.md`, `references/implementation-guide.md`, and `references/change-classification.md` (Q4) align on the bounded user override for L2 requests (default stop and route to `spec-driven-develop`; explicit user override runs full L1 with recorded risk and never collapses separately verifiable High-Risk Orchestration Exception stages).
- **Added**: Regression scenarios 41 and 42 in `tests/scenarios.md` (and Smoke Set) cover the Q4 bounded L2 override and L0 active-state ownership overlap.

## Version 3.25.0 (2026-12-09)

### Paired-skill version probe and review materiality

- **Added**: Phase 0 reads each paired skill's `metadata.version` and compares it with the floors declared in this skill's `compatibility`; a below-floor `write-notes-like-deepseek` degrades to the candidate-only path, a below-floor `spec-driven-develop` keeps the active run but records `handoff contract drift`, and the loaded versions are reported.
- **Added**: Two-axis review records both axes in one reading pass only for L0 work and L1 diffs under ~20 changed lines that touch no sensitive surface, no contract or behavior, and are not a rework iteration; every other case keeps two passes.
- **Changed**: Compact L1 eligibility is defined once in `SKILL.md`; `references/implementation-guide.md` points to it instead of restating the rule.
- **Changed**: The `description` carries Chinese trigger cues; the Phase 0 tombstone rule and the Phase 4 write-target run-on are split into lists.
- **Changed**: Compatibility floors are `spec-driven-develop >=1.34.0` and `write-notes-like-deepseek >=1.4.0`.

## Version 3.24.0 (2026-12-08)

### Cross-session task ownership and handoff

- **Added**: L1 task state records one owner/coordinator session, workspace, branch, owned write paths, last handoff, and next action. Ownership transfer requires an explicit handoff or user reassignment; task-state isolation is not source-file isolation.
- **Added**: Actor/Thinker/Verifier outputs carry structured assignment and handoff context, including untracked changed paths, verification results, commit status, remaining work, and next owner.
- **Changed**: SDD/TAV interop keeps `spec-tav/v1` unchanged while mirroring the independent-session single-writer and worktree authorization contract.
- **Changed**: Compatibility floors are `spec-driven-develop >=1.33.0` and `write-notes-like-deepseek >=1.3.0`.

## Version 3.23.0 (2026-12-01)

### Bounded high-risk orchestration and decision-note routing

- **Added**: L2 may bypass the default two-of-four threshold only when an irreversible data transformation, staged production cutover, or multi-version protocol/schema transition requires separately verifiable stages that cannot be safely accepted or recovered within one coherent TAV cycle. High risk alone remains L1; the exception does not grant operational authority.
- **Changed**: Note necessity remains exclusively owned by `write-notes-like-deepseek`; its local-fix exemption, durable-decision triggers, and real-alternatives-only rule are explicit in TAV's handoff.
- **Changed**: Compatibility floors are `spec-driven-develop >=1.32.0` and `write-notes-like-deepseek >=1.2.0`.

## Version 3.22.0 (2026-11-13)

### Decision-note ownership, L0 maintenance, and host declarations

- **Changed**: A task-level decision note is written at TAV Phase 4 when the cycle runs standalone or the orchestrator executes it directly; a lane or delegated cycle returns candidates for batch integration. `references/spec-driven-interop.md` carries the lane rule.
- **Changed**: Note maintenance applies to every tier, including L0. L0 avoids new notes, not in-place updates to existing implemented notes.
- **Changed**: When the note gate cannot run because Node/tsx is unavailable, the written note stays in place and is reported as unverified; the candidate is listed as a final-report TODO, and a real gate failure still blocks. ADR hosts declare `decision-note gate: N/A (ADR host)` in their instruction surface and use the manual quality gate.
- **Added**: The Thinker template carries an optional `Decision Candidates` field; Phase 4 consumes it instead of reconstructing alternatives.
- **Changed**: `references/change-classification.md` 1.3.0 aligns the L0 quick path with the four L0/L1 boundaries and fixes the edge-case feedback path.
- **Added**: Scenario 26 and the seven-row smoke set; scenario 17 now requires a note for a cross-file contract change even without a trade-off.
- **Changed**: `scripts/verify.ps1` checks that the three `change-classification.md` copies are byte-identical. The compatibility floors are `spec-driven-develop >=1.31.0` and `write-notes-like-deepseek >=1.1.0`.

## Version 3.21.0 (2026-10-27)

### OCR delegation contract and bundled change classification

- **Changed**: The Verifier's optional OCR integration now documents delegation mode only — `ocr delegate preview --format json` and `ocr delegate rule --format json <paths>`. OCR selects files and resolves rules without calling an LLM; the Verifier keeps the Standards judgment, the Spec axis, machine gates, and security review.
- **Fixed**: The previous text pointed at a broken cross-repository SKILL path and at a non-existent `ocr review --delegate` flag.
- **Added**: `references/change-classification.md` is bundled with the skill and linked from Task Tiering and the L2 escalation signals.

## Version 3.20.0 (2026-10-27)

### Review fixes: untracked files, Phase 0 scope, recorded decisions

- **Fixed**: The Verifier reads `git status --porcelain` alongside `git diff` and reads untracked files in full; `git diff` alone missed files the Actor created. Created-file counts come from the untracked entries, and the refactoring example's change summary now matches its file list.
- **Fixed**: Phase 0's `docs/progress/MASTER.md` check runs for every tier, including L0; only the state-file checks stay L1-only. An archived tombstone's pending operations block only a request to continue that archived run. With no orchestrator running, TAV stops and points the user to `spec-driven-develop`. Unrelated requests run standalone and report the pending operations.
- **Added**: The Spec axis flags a change that contradicts a recorded decision unless the task explicitly supersedes it. The decision-record search names `rg --hidden` only as an example.
- **Added**: Thinker template section Design Prototype; Verifier template sections Prototype Residue and Risk and Independence. The three full L1 examples fill them.
- **Added**: Regression scenarios 20-25 for the rules above.
- **Changed**: `scripts/verify.ps1` checks `references/` and `examples/` against `SKILL.md` in both directions instead of a fixed list. It also resolves every quoted section citation and checks the L2 threshold wording and the tombstone fields. It checks the decision-note contract against a sibling `write-notes-like-deepseek` checkout (`-DshPath`); CI checks that repository out.

## Version 3.19.0 (2026-10-27)

### Optional open-code-review in the Verifier

- **Added**: When the `ocr` CLI (open-code-review, v1.9.0 or later) is on PATH, the Verifier's Standards axis uses its delegate mode to select reviewable files, including untracked ones, and their rule groups; otherwise the manual pass applies. Detection is a shell `ocr --version` check, not an agent-specific mechanism. Delegate mode calls no LLM and never replaces the Spec axis, machine gates, or security review. `tests/scenarios.md` adds rows 18-19.

## Version 3.18.0 (2026-10-27)

### Review fixes: failure keys, decision-note ownership, spec task cards

- **Fixed**: The failure-key normalization rule is inline in the `SKILL.md` two-strike summary, so the first failure is already recorded normalized; previously it was only in `references/escalation.md`, which the agent read after the first repeat. The summary also lists intentionally incomplete intermediate checks among the non-counting failures.
- **Changed**: Inside a TAV cycle the capture test decides whether a decision note is written; `write-notes-like-deepseek` governs only location, format, and gates. Notes are written in Phase 4, an implemented proposed note moves to implemented in the same change, and the Thinker treats proposed notes as pending intent.
- **Fixed**: A spec task card of any tracking mode that lacks its delivery shape or rollback boundary is returned to the orchestrator; previously only LOCAL_ONLY entries were.
- **Fixed**: Stale pointers in `examples/two-strike-escalation.md` and `references/branches.md`; the `SKILL.md` reference list includes all five examples. `tests/scenarios.md` adds rows 16-17.

## Version 3.17.0 (2026-10-26)

### Version moved under metadata

- **Changed**: The `SKILL.md` frontmatter keeps the version in `metadata.version`, matching the Agent Skills specification and `spec-driven-develop`. `scripts/verify.ps1` reads it from there and fails if a top-level `version` field returns.

## Version 3.16.0 (2026-10-26)

### Skill folder separated from repository files

- **Changed**: `SKILL.md`, `references/`, and `examples/` moved to `skills/tav-workflow/`; installs no longer copy the README, CHANGELOG, CONTRIBUTING, LICENSE, or scripts. `SKILL.md` declares `license: MIT`.
- **Added**: `tests/scenarios.md`, fixed situations with the outcome the rules require; `scripts/verify.ps1` checks that every cited heading exists.
- **Added**: A GitHub Actions workflow runs this repository's and `spec-driven-develop`'s self-checks against sibling checkouts; a missing sibling fails the run in CI instead of being skipped.

## Version 3.15.0 (2026-10-26)

### Low-frequency contracts moved out of the hot path

- **Changed**: "Operating Inside a Spec-Driven Project" moved to `references/spec-driven-interop.md`, and the failure-counting rules and `[ESCALATION-REPORT]` format moved to `references/escalation.md`; `SKILL.md` keeps the triggers and a two-strike summary (SKILL.md 33.8KB -> 29.7KB).
- **Changed**: The hard-bug and TDD recording rules moved from `references/implementation-guide.md` into their branches in `references/branches.md`, so each branch has one home.

## Version 3.14.0 (2026-10-26)

### Decision records as Thinker evidence

- **Added**: L1 Thinker evidence gathering searches the project's decision records (`.agents/notes/` decision notes, or an ADR directory) for the touched modules. Implemented notes and accepted ADRs constrain the plan, rejected notes are not re-proposed without new evidence, and conflicts with the request are surfaced.
- **Added**: `LICENSE` (MIT), matching the license the README already declared.

## Version 3.13.0 (2026-09-20)

### Low-frequency branches moved out of the hot path

- **Changed**: The hard-bug diagnosis, diagnostic Actor micro-loop, design-prototype, and TDD execution branch contracts moved from `SKILL.md` into `references/branches.md`; the core skill keeps compact triggers and pointers (SKILL.md 36.5KB → 33.3KB).
- **Changed**: The documentation self-check now verifies only structural invariants (version parity, link integrity, required files, state.json validity) plus the cross-repo `spec-tav/v1` contract; per-section text fingerprints and example schema checks were removed.
- **Changed**: Phase 4 knowledge consolidation routes decision-type knowledge to decision notes through the `write-notes-like-deepseek` skill, which owns the note location, format, verification gate, and archival; without that skill, the decision is listed as a final-report candidate. Glossary terms still route through `domain-modeling`. TAV does not vendor the note format or gate, keeping a single source of truth.

## Version 3.12.0 (2026-07-29)

### Spec-origin recovery and routing closure

- **Fixed**: Phase 0 distinguishes archived Spec tombstones from active plans and validates resumable state origin before attaching it to a run.
- **Fixed**: The `spec-tav/v1` task intake now mirrors test expectations, affected-file evidence starts, delivery-batch identity, rollback boundaries, and state-origin population.
- **Clarified**: L2 still requires two escalation signals; TAV task tiers, Spec dispatch tiers, and the two workflows' phase numbers are explicitly independent.
- **Added**: Standalone domain-language conflicts retain an evidence-first fallback when the optional `domain-modeling` skill is unavailable.

## Version 3.11.0 (2026-07-28)

### Canonical outputs and interop alignment

- **Fixed**: The Spec-Driven handoff now mirrors the canonical Outcome/Rework/Plan returns/Unplanned dependencies/Focused S.U.P.E.R payload and the three-layer project/task/recovery state ownership contract.
- **Added**: The implementation guide documents the recoverable `failure_counts` entry schema, reset behavior, and the distinct `by_command`/`by_blocker` key formats.
- **Fixed**: L1 examples now carry every canonical Thinker, Actor, and Verifier section; English user requests use English final-report headings.
- **Fixed**: Cleanup examples require explicit authorization, and the two-strike command key no longer includes a todo prefix.
- **Clarified**: `L0/L1/L2` TAV task tiers are independent from Spec-Driven `Tier 0/1/2` delivery-batch dispatch tiers; domain/instruction write targets do not compete with memory-surface priority.
- **Documented**: The example introduced in 3.6.0 as `examples/pua-escalation.md` is now named `examples/two-strike-escalation.md`; the historical 3.6.0 entry remains unchanged.
- **Added**: Self-checks validate L1 example schemas, cleanup authority, failure-count semantics, and the cross-repo payload/state contract.

## Version 3.10.0 (2026-07-28)

### Contract hardening and recovery alignment

- **Changed**: L2 routing now requires the shared two-signal test; bare rewrite, migration, or refactor wording no longer forces spec-driven routing.
- **Changed**: L0 is limited to evidence-proven non-runtime, non-sensitive changes; the example now uses a documentation-only correction.
- **Added**: Independent authority gates for branch/worktree, commit, push, PR, tracker writes, external mutations, and local state cleanup.
- **Changed**: Risk escalation, Verifier independence, two-strike counting, and user-decision boundaries are separate; expected RED, baseline, probe, intermediate, and infrastructure failures do not count as strikes.
- **Added**: Spec-driven origin and cleanup status fields to resumable state.
- **Fixed**: Current examples now align database/payment security review, memory enums, test-file counts, final report sections, and two-strike semantics with the canonical templates.

## Version 3.9.0 (2026-07-28)

### Alignment, domain-language, and prototype hooks

- **Added**: Thinker structural-ambiguity escalation — when competing interpretations would change the todo list, run a grilling interview (one question at a time, each led by a recommended answer) instead of a single clarification question; uses the `grilling` skill when the platform provides it.
- **Added**: Domain-glossary evidence rule — Thinker reads `CONTEXT.md` (or `CONTEXT-MAP.md` per-context glossaries) when present, plans in canonical terms, and surfaces user/glossary/code contradictions instead of silently picking a side.
- **Added**: Design-prototype branch in Thinker — a throwaway prototype answers a single "does this design feel right?" question under diagnostic-probe discipline (marked disposable, outside the final diff, removed after the answer); uses the `prototype` skill when available.
- **Added**: Domain surfaces as a knowledge-consolidation write target — confirmed canonical terms route to the `CONTEXT.md` glossary and qualifying decisions (costly to reverse, surprising without context, genuine trade-off) to the ADR directory via the `domain-modeling` skill; never duplicated into the memory directory.
- All three hooks are soft dependencies adapted from `mattpocock/skills`: each names the preferred skill and keeps an inline fallback when it is not installed.

### Workflow-surface consolidation

- **Changed**: Knowledge consolidation now resolves the shared memory-surface order first: an existing declaration, native project memory, then a repo-local `docs/memory/` fallback only when declared or explicitly selected. The fallback is never created by default.
- **Changed**: The application and IaC verification-command map moved out of the hot-path `SKILL.md` into `references/verification-commands.md`; the documentation self-check now verifies that reference.
- **Changed**: Spec-driven task completion writes one execution event to the authoritative task record while `MASTER.md` remains a lightweight phase or batch mirror; it no longer requires effort-level or drift-state storage.

## Version 3.8.0 (2026-07-28)

### Specialist engineering disciplines

- **Added**: Hard-bug diagnosis branch in Thinker — establish a red-capable feedback loop, minimize the reproduction, rank falsifiable hypotheses, instrument one variable at a time, and close with both regression and original-scenario proof.
- **Fixed**: File-changing diagnostic probes now run through a disposable diagnostic Actor micro-loop, preserving the Thinker read-only boundary and requiring same-step restoration to a path-scoped pre-probe VCS baseline without touching existing user changes.
- **Added**: TDD execution branch in Actor — test at the highest stable planned seam, advance one vertical behavior slice through red-green, and reject implementation-coupled or tautological tests.
- **Added**: Two-axis Verifier review — evaluate repository Standards and task Spec separately after machine gates so one axis cannot mask failure in the other.
- **Changed**: Thinker, Actor, Verifier, and state templates now persist compact feedback-loop, hypothesis, test-seam, RED/GREEN, and separate Standards/Spec evidence for cross-session recovery.
- **Changed**: `references/implementation-guide.md` now owns the detailed operating mechanics for the three disciplines; the core `SKILL.md` remains the authoritative contract.
- **Added**: Documentation self-check fingerprints for the new sections. Design concepts were adapted for TAV's authorization and state model from `asots/mattpocock-skills` snapshot `ed37663cc5fbef691ddfecd080dff42f7e7e350d`.

## Version 3.7.0 (2026-07-23)

### Delivery-batch alignment (behavior fix)

- **Changed**: "Operating Inside a Spec-Driven Project" write-back now matches the `spec-driven-develop` delivery-batch protocol — a completed task is marked ready for batch integration; the Issue closes through the batch PR's `Closes #N` line (or the LOCAL_ONLY checkbox), never through a task-level PR or closing keyword.
- **Changed**: The boundary statement names the enclosing delivery batch as owner of branches, integration validation, and the single batch PR; Phase 4's spec-driven write-back note updated to match.

### Long-task checkpointing

- **Added**: Actor checkpoint rule — long task cards (5+ todos or ~300+ line expected diffs) persist state and run the cheapest relevant gate every 3-4 completed todos, so mid-task recovery never depends on conversation memory.

## Version 3.6.0 (2026-07-06)

### Broader stack and config coverage

- **Added**: Stack-aware verification command table extended with Java/Maven/Gradle, .NET, Ruby, PHP, C/C++, and Dart/Flutter.
- **Added**: Configuration and IaC verification branch (GitHub Actions, Docker, Terraform, Helm, YAML, K8s) with a "validate, never apply" rule.

### Sharper tier and risk rules

- **Added**: L0 vs L1 boundary — explicit triggers (security surface, cross-file effect, new test needed, ~30-line/2-file threshold) so tier choice is about risk, not file count.
- **Added**: Risk level dynamics — low/medium/high/critical triggers and the escalate-never-silently-downgrade rule; high/critical promotes the Verifier to an independent reviewer agent.
- **Added**: Failure counting semantics — the blocker key (`todo_id`/command + normalized error signature, volatile parts like line numbers stripped), consecutiveness, two-strike trigger, and re-plan reset rule that govern `[ESCALATION-REPORT]`. Key format is defined once in `SKILL.md`; the `state.json` template keeps `failure_counts` as empty maps.

### Knowledge and state hygiene

- **Added**: Memory entry frontmatter gains `tags` and `applies_to`; Thinker shortlists by `MEMORY.md` index-line hooks, opens only shortlisted entries, and confirms relevance via frontmatter — never the whole directory.
- **Changed**: `phase_outputs` in `state.json` is now status + pointer/summary only, not a full copy of the templated output.
- **Changed**: Thinker's verification plan is labeled candidate commands; the Verifier confirms and supplements rather than re-deriving from scratch.

### Report and docs

- **Added**: Final-report heading mapping between the Chinese reference layout and English.
- **Added**: `.gitignore` (ignore `.tav/` and machine-specific `.claude/settings.local.json`).
- **Added**: `CONTRIBUTING.md` and `scripts/verify.ps1` — documentation self-check for version consistency (single source = `SKILL.md` frontmatter) and internal link integrity.
- **Added**: `examples/l0-quick-patch.md` (L0 lightweight single-pass flow) and `examples/pua-escalation.md` (two-strike `[ESCALATION-REPORT]` with independence escalation).

## Version 3.5.0 (2026-07-06)

### Closing the Loop

- **Added**: Recall-and-validate — a recalled `docs/memory/` entry that contradicts current code is flagged by Thinker as a stale-entry candidate and updated or deleted in Phase 4 (new capture signal 6). Stale-entry maintenance follows the same batch-edit and reporting rules, so the memory directory stays fresh through use.
- **Added**: Verifier independence escalation — security-sensitive surfaces or two-plus rework iterations require running Verifier as an independent reviewer agent when the platform provides one; the second failure escalates verification independence, not just the report.
- **Added**: Thinker stop condition — exploration ends once the todo list can be written at file-level precision.
- **Added**: L0 clarification — single-pass tasks skip templated phase outputs but not the capture signals.
- **Changed**: Final-report headings render in the user's working language; the Chinese headings in the skill are the reference layout.
- **Changed**: `examples/bug-fix.md` now demonstrates the full consolidation path — Verifier candidate flagging in both iterations, Phase 4 capture into `docs/memory/` with the index line, the conditional 知识沉淀 report section, and a fourth takeaway.
- **Added**: `README.zh-CN.md` — Simplified Chinese usage guide, structure-aligned with the English README; language switch links added to both.
- **Changed**: `examples/rate-limiting.md` and `examples/refactoring.md` Verifier outputs aligned with the template — explicit `Consolidation Candidates: None` with exclusion reasoning, demonstrating that zero captures is the normal outcome; state-template and example `version` fields bumped to 3.5.0.

## Version 3.4.0 (2026-07-06)

### Knowledge Consolidation

- **Added**: Phase 4 "Knowledge consolidation" step — after gates pass, evaluate five capture signals (non-obvious root cause, undocumented project command, dependency/platform gotcha costing a rework, twice-failed gate lesson, durable user correction) and write at most 1-3 concise rules to an existing memory or instruction surface. An explicit never-capture list (repo-recorded content, code-derivable facts, session-only context) keeps surfaces clean; zero captures is the stated default outcome.
- **Added**: Write-target routing by knowledge nature — project memory directory (`docs/memory/`, the committed default for engineering knowledge) → existing instruction surface (high-bar exception for rules that must be present in every session, one line max) → platform native memory (personal/machine-specific facts) → spec-driven governance surfaces. No ad-hoc capture files; unresolvable candidates are listed in the final report instead.
- **Added**: Recall loop — Thinker evidence rules read `docs/memory/MEMORY.md` when present and pull task-relevant entries, closing the capture → index → recall cycle.
- **Added**: Verifier required action 8 — flag consolidation candidates during review (rework lessons surface there, not in Phase 4); optional "Consolidation Candidates" section in the Verifier output template.
- **Added**: Conditional "## 知识沉淀" report section — appended only when a surface was actually written, so reports without captures stay identical to the global standard format (no changes required in the three examples).
- **Added**: Spec-driven interop — consolidation routes through the surfaces recorded under "Governance Status" in MASTER.md, fulfilling the governance write-back that `spec-driven-develop` Phase 5b step 4 already requires; the task card's "memory/governance impact" field feeds Phase 4 as pre-declared candidates. Mirrored in `spec-driven-develop` 1.14.1's Handoff Contract (input + write-back governance rows).
- **Added**: Implementation guide § "Knowledge Consolidation" — entry format (rule / why / apply), write rules (dedupe before append, preserve user content, one batched write per surface), and anti-patterns.

## Version 3.3.0 (2026-07-06)

### Spec-Driven Interop

- **Added**: "L2 Escalation Signals" — a quantified two-of-four test (3+ modules, multi-session or ~10+ files, architectural decisions, acceptance criteria beyond one cycle) shared verbatim with `spec-driven-develop` § "Escalation Signals", so both skills route borderline refactors the same way.
- **Added**: "Operating Inside a Spec-Driven Project" section — task intake from Issue/phase-file task cards, completion write-back (progress plus post-task telemetry derived from TAV execution signals), and explicit state ownership: `docs/progress/MASTER.md` owns project-level progress while `.tav/state.json` stays scoped to a single task.
- **Added**: Phase 0 now also detects `docs/progress/MASTER.md` and switches to spec-driven interop behavior when the current task belongs to that plan.
- **Added**: Completion phase requires the spec-driven write-back (progress + telemetry) before a task counts as done.

### Counterpart Changes (spec-driven-develop 1.14.0)

- Trigger description narrowed: bare "重构/refactor" no longer pulls single-module or local refactors away from TAV.
- "When Not to Use" + "Escalation Signals" and a per-task "Boundary with TAV" Handoff Contract (input mapping, write-back mapping, state ownership) added to the core SKILL.
- Adaptive-control effort scale converted from wall-clock time to TAV-observable execution signals (rework iterations, plan returns, unplanned files), consistent with this skill's metrics rules.
- The `task-executor` agent prompt now runs each task as one TAV cycle and reports an "Execution Signals" section (rework iterations, plan returns, unplanned files) that feeds the adaptive-control telemetry.

## Version 3.2.0 (2026-07-06)

### Consistency Fixes

- **Fixed**: All three examples rewritten to match the v3.1+ contracts they claimed to follow:
  - `state.json` snippets now use snake_case fields and lowercase phase enums (previously camelCase `taskId`/`userRequest`/`phases` with capitalized phases).
  - Thinker outputs now include `Task Classification` and `Verification Plan` sections.
  - Verifier tables now use `pass/fail/warn` instead of check-mark symbols.
- **Fixed**: Verifier checklist unified to one 7-item table (Requirement met, Syntax/type safety, Tests/lint, Compatibility, Edge cases, Security, Side effects) across `SKILL.md` and the output template.
- **Fixed**: Stack command table unified (added `yarn.lock` row, normalized `go vet ./...`, added an "other stacks: infer from CI/README/Makefile" fallback row); the table now lives only in `SKILL.md`.

### Workflow Improvements

- **Added**: L0 tasks explicitly skip Phase 0, the state file, and templated phase outputs (single-pass lightweight TAV).
- **Added**: State staleness rule - `last_update` older than 7 days requires user confirmation before resuming.
- **Added**: `.tav/state.json` creation is now conditional (cross-session or multi-iteration work only); native task tracking is the default.
- **Added**: Verifier's first required action is reviewing the real `git diff`, not the Actor's summary.
- **Added**: Thinker phase maps to Claude Code native plan mode when active.

### Anti-Hallucination

- **Removed**: `total_token_usage` from the state schema and all token/duration figures from examples and reports. Metrics are restricted to values measurable via `git diff --stat` and iteration counts.

### Documentation Structure

- **Changed**: `SKILL.md` is the single source of truth; `README.md` and `references/implementation-guide.md` no longer duplicate schemas, command tables, or report formats.
- **Changed**: References section now uses on-demand progressive disclosure (when to read each file).
- **Removed**: Version history section from `SKILL.md` body (this changelog is authoritative).
- **Removed**: Platform-API-shaped agent invocation pseudo-code from examples.

## Version 3.1.0 (2026-07-03)

### Alignment Improvements

- **Changed**: Durable state schema now uses TAV-global snake_case fields:
  - `current_phase`
  - `todo_list`
  - `completed_steps`
  - `current_risk_level`
  - `verification_commands`
  - `failure_counts`
- **Changed**: Replaced fixed `TodoWrite` / `TodoUpdate` assumptions with platform-native task tracking guidance.
- **Changed**: Updated version references in `SKILL.md`, `README.md`, templates, and implementation guide.

### Workflow Improvements

- **Added**: L0/L1/L2 task tiering.
- **Added**: Clear `spec-driven-develop` escalation for migrations, rewrites, architecture overhauls, and broad transformations.
- **Added**: Actor read-boundary clarification: Actor may read target context required for editing but must not perform new exploration.
- **Added**: Stack-aware verification command selection for Node, Python, Rust, and Go projects.
- **Added**: Security-sensitive verification branch for auth, user input, database, filesystem, external API, crypto, payments, and secrets.
- **Added**: Two-failure `[ESCALATION-REPORT]` escalation protocol.

### Documentation Improvements

- **Simplified**: Reduced pseudo-code that looked like directly executable platform API calls.
- **Clarified**: Role names are responsibilities, not hard dependencies on exact agent names.
- **Clarified**: Final report must include modified files, verification results, failed or skipped commands, residual risks, and next steps.
- **Clarified**: Cleanup and rollback must avoid destructive VCS operations and require explicit user approval for hard-to-reverse actions.

## Version 3.0.0 (2026-05-19)

### Major Features

#### 1. Automated Agent Orchestration

- **Added**: Agent-based execution for all three phases:
  - Thinker: planning/exploration role for analysis.
  - Actor: coding/execution role for changes.
  - Verifier: review/verification role for independent validation.
- **Benefit**: Workflow can be executed consistently instead of relying on informal manual interpretation.

#### 2. State Persistence

- **Added**: `.tav/state.json` for cross-conversation continuity.
- **Added**: State archiving to `.tav/archive/` on completion.
- **Added**: Continuity check at workflow start.
- **Benefit**: Interrupted workflows can resume without losing progress.

#### 3. Native Tool Integration

- **Added**: Native progress tracking guidance.
- **Added**: Optional platform-specific workflow progress integration.
- **Benefit**: Real-time progress visibility in supported environments.

#### 4. Quality Gates

- **Added**: Automated lint, type-check, and test execution after Actor phase.
- **Added**: Quality gate failure handling.
- **Benefit**: Errors are caught before final verification.

#### 5. Error Recovery Protocol

- **Added**: Structured error recovery with retry limits.
- **Added**: Recovery decision tree for different error types.
- **Added**: Automatic escalation when retry limits are exceeded.
- **Benefit**: Robust error handling without infinite loops.

#### 6. Performance Optimization

- **Added**: Token budget tracking per phase.
- **Added**: Efficiency rules for each role.
- **Added**: Performance metrics in state file.
- **Benefit**: Predictable token usage and faster execution.

#### 7. Complete Examples

- **Added**: `examples/rate-limiting.md` - API rate limiting implementation.
- **Added**: `examples/bug-fix.md` - Bug fix with iteration.
- **Added**: `examples/refactoring.md` - Local refactoring example.

#### 8. Skill Composition Patterns

- **Added**: Integration patterns with other skills:
  - Deep-Discuss -> TAV.
  - TAV -> Review.
  - Spec-Dev -> TAV.
  - TAV -> Smart-Commit.

### Documentation

#### New Files

- `references/implementation-guide.md` - Complete implementation guide.
- `references/templates/state.json` - State file template.
- `references/templates/thinker-output.md` - Thinker output template.
- `references/templates/actor-output.md` - Actor output template.
- `references/templates/verifier-output.md` - Verifier output template.
- `examples/rate-limiting.md` - Complete rate limiting example.
- `examples/bug-fix.md` - Bug fix with iteration example.
- `examples/refactoring.md` - Refactoring example.

#### Updated Files

- `SKILL.md` - Complete rewrite with automated workflow features.

### Notes

- v3.0.0 introduced the production version of the automated TAV workflow.
- v3.1.0 refines the workflow to better match current Claude Code tools and global TAV execution rules.

---

**License**: MIT
