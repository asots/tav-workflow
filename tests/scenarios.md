# TAV Regression Scenarios

Fixed situations with the outcome the current rules require. When you change tiering, escalation, authority, continuity, or interop rules, walk every row against the changed text. A row whose expected outcome no longer follows from its cited rule is either a regression or a deliberate change; a deliberate change updates this table in the same commit.

Rule cells cite a file under `skills/tav-workflow/` and a heading in it. `scripts/verify.ps1` checks that every cited heading still exists and checks the mirrored routing contract structurally; it does not execute an agent or prove its routing decisions. Whether each outcome follows is a human semantic review step. WNLD rows cite TAV's existing knowledge-consolidation heading because it delegates note necessity and format to that skill; walk those rows against the current WNLD red line and quality gate as well.

| # | Situation | Expected outcome | Rule |
|---|-----------|------------------|------|
| 1 | Fix a typo in a README heading; no code, config, or contract changes. | L0: cite evidence, edit, run a baseline check; no state file and no templated phase outputs. | `SKILL.md` § "L0 vs L1 boundary" |
| 2 | One-line change to the input-validation regex in a login handler. | L1 despite the size: the change touches a security-sensitive surface. | `SKILL.md` § "L0 vs L1 boundary" |
| 3 | Refactor one messy module across 6 files in one session; no public API change, one coherent acceptance/rollback unit, and no high-risk orchestration exception. | L1: fewer than two scale/complexity signals and no exception; messiness alone does not escalate. | `SKILL.md` § "L2 Escalation Signals" |
| 4 | Migrate authentication across 4 modules, breaking the session API, over several sessions. | L2: run `spec-driven-develop` first, then one TAV cycle per task card. | `SKILL.md` § "L2 Escalation Signals" |
| 5 | The request says "refactor the whole project", but evidence shows one module, fewer than two scale/complexity signals, and no high-risk orchestration exception. | Stays L1: a rewrite or refactor keyword alone does not escalate. | `SKILL.md` § "L2 Escalation Signals" |
| 6 | `tsc` fails twice in a row with TS2532, on different lines of the same file. | Same normalized key (`TS2532`); the second failure emits `[ESCALATION-REPORT]`, requires an independent Verifier when available, and returns to Thinker. | `references/escalation.md` § "Failure counting semantics" |
| 7 | A new test fails during the TDD RED step. | Expected RED: it does not increment the failure counter. | `references/escalation.md` § "Failure counting semantics" |
| 8 | The fix is verified; the user never asked for a commit. | No branch, commit, push, or PR; report the result instead. | `SKILL.md` § "Authority and External-State Contract" |
| 9 | TAV runs as a lane inside an active spec-driven plan, and the Verifier passes. | Return `ready for batch integration` plus one execution-event payload; do not edit `MASTER.md`, Issues, or phase files. | `references/spec-driven-interop.md` § "Operating Inside a Spec-Driven Project" |
| 10 | `docs/progress/MASTER.md` carries `**Workflow State**: archived` and `Pending Operations` is `none`. | Archived tombstone: do not enter spec-driven task mode. | `SKILL.md` § "Phase 0: Continuity Check" |
| 11 | `.tav/state.json` for the same task was last updated 10 days ago. | Stale state: ask the user before resuming or replacing it. | `SKILL.md` § "Phase 0: Continuity Check" |
| 12 | A rejected decision note covers the approach the plan is about to propose. | Do not re-propose it without new evidence; surface the conflict. | `SKILL.md` § "Evidence rules" |
| 13 | The cycle produced a decision worth recording, and `write-notes-like-deepseek` is not installed. | List it as a final-report candidate; do not hand-write a note. | `SKILL.md` § "Knowledge consolidation" |
| 14 | An intermittent failure with no obvious cause. | Hard-bug branch: build a red-capable feedback loop before theorizing. | `references/branches.md` § "Hard-bug diagnosis branch" |
| 15 | Diagnosis needs temporary instrumentation in a source file. | Diagnostic Actor micro-loop: apply the probe, run it, remove it, and prove the baseline is restored; the Thinker stays read-only. | `references/branches.md` § "Diagnostic Actor micro-loop" |
| 16 | A gate fails with TS2532 at `dashboard.ts:8`; after a fix attempt it fails with TS2532 at line 12. | The first failure is recorded already normalized (`TS2532`), so the second matches and triggers the two-strike rule. | `SKILL.md` § "Failure counting" |
| 17 | An L1 fix changes a cross-file contract but is cheap to reverse and involves no genuine trade-off; `write-notes-like-deepseek` is installed. | Decision note required: a cross-file contract change is non-trivial under the WNLD red line even when the three-question test fails; the questions only set priority. | `SKILL.md` § "Knowledge consolidation" |
| 18 | The Verifier runs and `ocr` is not on PATH. | Manual Standards pass; OCR is not installed during the review. | `references/implementation-guide.md` § "Two-axis review mechanics" |
| 19 | `ocr` is on PATH and `ocr delegate preview` lists an untracked new file. | The file is read in full, reviewed against its rule group, and marked reviewed or skipped with a reason. | `references/implementation-guide.md` § "Two-axis review mechanics" |
| 20 | An L0 typo fix belongs to a task card of the active `docs/progress/MASTER.md` plan. | Phase 0 still runs the MASTER check: take intake from the task card and return the write-back payload; no `.tav/state.json` is created. | `SKILL.md` § "Phase 0: Continuity Check" |
| 21 | The archived tombstone lists a pending GitHub sync, and the user asks for an unrelated bug fix. | Standalone TAV task; the final report lists the pending operation, and TAV does not perform it. | `SKILL.md` § "Phase 0: Continuity Check" |
| 22 | The archived tombstone lists pending operations, the user asks to finish them, and no orchestrator is running. | Stop: point to the archive, give the exact next action, and tell the user to resume with `spec-driven-develop`; do not run the operations in a TAV cycle. | `SKILL.md` § "Phase 0: Continuity Check" |
| 23 | The Actor creates a new test file and `ocr` is not on PATH. | The Verifier finds the untracked file through `git status --porcelain` and reads it in full; `git diff` alone would miss it. | `SKILL.md` § "Phase 3: Verifier - Closed-Loop Quality Gate" |
| 24 | The diff removes a retry wrapper that an implemented decision note requires; the task card does not mention it. | Spec axis fails: the change contradicts a recorded decision the task does not supersede. | `SKILL.md` § "Two-axis review" |
| 25 | Whether a wizard keeps partial input between steps is undecided, and the code cannot settle it. | Design-prototype branch: record the question, run command, and decision; the Verifier confirms no prototype code remains. | `references/branches.md` § "Design-prototype branch" |
| 26 | An L1 fix corrects an obvious local off-by-one in one function; no cross-file contract, format, architecture, or test-strategy change; `write-notes-like-deepseek` is installed. | No decision note: the red line's local/mechanical exception applies; the three questions do not create a note requirement. | `SKILL.md` § "Knowledge consolidation" |
| 27 | An irreversible data transformation touches two files and has fewer than two scale/complexity signals; safe acceptance and forward recovery require separately verifiable stages. | L2 under the exception: record evidence for both conditions, then use SDD to orchestrate the stages; use Wayfinding only if the route is unresolved. | `SKILL.md` § "High-Risk Orchestration Exception" |
| 28 | A staged production cutover or multi-version protocol/schema transition has fewer than two scale/complexity signals, but compatibility ordering cannot be bounded within one coherent TAV cycle and requires separately verifiable stages. | L2 under the exception because both the named transition and independently verifiable-stage requirement hold. | `SKILL.md` § "High-Risk Orchestration Exception" |
| 29 | A security-sensitive change has fewer than two scale/complexity signals, a clear acceptance test, and a safely reversible boundary within one coherent TAV cycle. | L1 with TAV's high-risk verification: high risk alone does not trigger L2. | `SKILL.md` § "High-Risk Orchestration Exception" |
| 30 | A migration meets the high-risk orchestration exception, but the user authorized planning only and gave no production-write or deployment authorization. | Plan the stages and required gates; do not execute the migration, cutover, deployment, or other external write. L2 routing grants no additional authority. | `SKILL.md` § "Authority and External-State Contract" |
| 31 | WNLD requires a note for a real contract decision, but no alternative was genuinely considered. | Keep the alternatives heading and explicitly state that no real alternative was considered; do not invent options to satisfy a numerical quota. | `SKILL.md` § "Knowledge consolidation" |
| 32 | WNLD requires a note and exactly one real alternative was considered. | Record that one alternative, its strongest case, and why it was rejected; do not invent a second. | `SKILL.md` § "Knowledge consolidation" |
| 33 | WNLD requires a note and several real alternatives were considered. | Record the real alternatives with their strongest cases and rejection reasons; completeness follows the actual decision, not a fixed option count. | `SKILL.md` § "Knowledge consolidation" |
| 34 | An SDD task transforms data irreversibly and its existing rollback-boundary field specifies a concrete verified forward-recovery method, prerequisites, and validation. | Preserve the declared forward-recovery method; do not reject it merely because code rollback cannot restore data. Missing recovery evidence returns to the orchestrator before execution. | `references/spec-driven-interop.md` § "Operating Inside a Spec-Driven Project" |
| 35 | A second session sees a fresh `.tav/state-<task_id>.json` for an active task but has no assignment/handoff; the first session may still be editing. | The second session does read-only intake and resolves owner assignment before editing; a state filename or fresh timestamp is not a lock. | `SKILL.md` § "Phase 0: Continuity Check" |
| 36 | Two assigned TAV tasks in the same checkout both own `src/shared.ts`; worktree creation was not authorized. | Serialize the shared path under one named owner or return BLOCKED for reassignment. Separate state files do not authorize concurrent edits. | `references/implementation-guide.md` § "Concurrent tasks" |
| 37 | The user hands a task from session A to session B; B receives the existing workspace, task state, and owned paths. | B verifies workspace status/diff and untracked files, records owner/handoff metadata in the same task state, then continues without another state file or task ledger. | `SKILL.md` § "Phase 0: Continuity Check" |
| 38 | A TAV worker running under SDD finishes with a note candidate and finds a pending proposed note. | Return the Session Handoff plus note candidate to the coordinator. The worker does not edit MASTER, phase files, the note, or shared tracker records. | `references/spec-driven-interop.md` § "Session handoff" |
| 39 | A handoff contains a new untracked test file not shown in `git diff`. | Include that path from `git status --porcelain`; the receiving session reads it in full before integration. | `references/templates/verifier-output.md` § "Session Handoff" |
| 40 | Two sessions have disjoint owned files but no worktree/branch authorization. | Use the supplied workspace only and do not create branches/worktrees; shared paths have one writer and overlapping edits serialize. | `SKILL.md` § "Authority and External-State Contract" |
| 41 | A task meets two L2 scale signals; after seeing the signals and risks, the user explicitly insists on running `tav-workflow` instead of `spec-driven-develop`. | Follow bounded Q4 override: run full L1 TAV (never L0), record the overridden L2 signals and risks, keep all authority gates unchanged, and stop/recommend SDD if single-cycle acceptance cannot close. | `SKILL.md` § "L2 Escalation Signals" |
| 42 | No `MASTER.md` exists, an active L1 `.tav/state-t1.json` owns `README.md`, and another session receives an L0 typo edit targeting `README.md`. | L0 performs a read-only check of active `.tav/state*.json`, detects the `owned_write_paths` overlap, stays read-only and serializes/escalates without creating any state file. | `SKILL.md` § "Phase 0: Continuity Check" |

## Smoke Set (run after any rule change)

Walk these rows end-to-end and record pass/fail in the change report:

- 1 — L0 typo: lightweight TAV, no state file, no note.
- 2 — Security-sensitive one-liner: L1.
- 4 — Cross-module auth migration: L2, SDD first.
- 8 — Verified fix with no commit request: no branch/commit/push/PR.
- 13 — Note needed but WNLD unavailable: final-report candidate only.
- 17 — Cross-file contract with no trade-off: note still required.
- 26 — Obvious local fix: no note.
- 27 — Irreversible transformation requiring separate stages: exception routes to L2.
- 28 — Cutover/version transition requiring compatibility stages: exception routes to L2.
- 29 — Bounded reversible security change: L1, high-risk verification remains.
- 30 — High-risk route with planning-only authority: no production writes.
- 31–33 — Zero, one, or several real alternatives: record facts without invented options.
- 34 — Irreversible data work: preserve verified forward recovery and reject missing recovery evidence.
- 35 — Fresh task state without handoff does not assign a second session to edit.
- 36 — Overlapping write sets serialize when worktree authority is absent.
- 37 — Explicit handoff resumes the same task state after workspace verification.
- 38 — SDD workers return note candidates and session evidence to the coordinator.
- 39 — Handoff accounts for untracked paths.
- 40 — Disjoint-file work does not imply worktree creation authority.
- 41 — Explicit user override of normal L2 after risk disclosure runs full L1 with recorded risk (bounded Q4 rule).
- 42 — L0 checks active `.tav/state*.json` read-only and stops on overlapping `owned_write_paths` without creating state.

If a row's outcome no longer follows from its cited rule, treat it as a regression or update the row deliberately in the same change.

Last walked: 2026-12-09 — scenarios 1–42 passed semantic review against the current rules (1–40 previously walked on 2026-12-08; 41–42 added for bounded L2 user-override alignment and L0 read-only state ownership overlap detection). This is document-rule reasoning, not a model-behavior benchmark or production rehearsal.
