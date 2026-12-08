**[Verifier - Review]**
Phase 3 -> Reviewing

### Session Assignment
- Run/task/batch IDs: `<run-id>` / `<task-id>` / `<batch-id-or-none>`
- Coordinator / owner session: `<session-id>` / `<session-id>`
- Workspace / branch: `<resolved-workspace-path>` / `<branch-or-none>`
- Owned write paths: `<paths>`

### Diff Reviewed

- `git diff` and `git status --porcelain` (or VCS equivalents) inspected first: summary of actual changes observed, including untracked files.

### Verification Items

| Check | Status | Evidence |
|-------|--------|----------|
| Syntax/type safety | pass/fail/warn | ... |
| Tests/lint | pass/fail/warn | ... |
| Compatibility | pass/fail/warn | ... |
| Edge cases | pass/fail/warn | ... |
| Security | pass/fail/warn | ... |
| Side effects | pass/fail/warn | ... |

### Standards Review

- Status: pass / fail / warn
- Repository-rule evidence or explicitly labeled heuristic finding: ...

### Spec Review

- Status: pass / fail / warn
- Acceptance evidence for missing/partial behavior, scope creep, or semantic mismatch: ...

### Hard-Bug Closure

<!-- Use when the hard-bug branch applies; otherwise write Not applicable. -->
- Minimized regression proof: `command` - result.
- Original feedback command: `command` - result.
- Diagnostic residue check: tag search plus proof that named probe paths match their pre-probe VCS baseline.

### Prototype Residue

<!-- Use when the design-prototype branch applies; otherwise write Not applicable. -->
- Prototype code check: search evidence that no throwaway prototype file or code remains in the delivered change.

### Commands Run

- `command` - passed/failed, important output summary.

### Failed or Skipped Commands

- `command` - reason or failure summary.

### Issue Details

- `file:line` - issue description, or `None`.

### Suggested Fix

- Specific fix action, or `None`.

### Consolidation Candidates

- Memory / instruction rule candidate + supporting evidence, or `None`. (Evaluated in Phase 4 against the capture signals in `SKILL.md`.)
- Decision-note / fact-sync handoff: `new_decision_candidates`, `existing_notes_to_sync`, or `proposed_notes_to_transition` (non-owner / SDD workers return these to the note owner/coordinator instead of editing `.agents/notes/`), or `None`.

### Risk and Independence

- Risk level: unchanged, escalated, or downgraded from Thinker, with the evidence for any change.
- Verifier independence: same-agent passes or an independent reviewer agent, and why (risk level, security-sensitive surface, rework count).

### Review Result

- Pass only when machine gates and both Standards/Spec axes permit completion; otherwise return to Actor/Thinker with exact reason.

### Change Summary

- Files modified: N (from `git diff --stat`); files created: M (untracked `??` entries in `git status --porcelain`)
- Lines changed: +X -Y (from `git diff --stat`, plus the full line count of each created file)
- Scope: brief description

### Session Handoff
- Changed and untracked paths: `<paths-or-none>`
- Verification commands/results: `<commands and results>`
- Status: ready for batch integration / complete (standalone) / blocked
- Remaining work/blocker: `<items-or-none>`
- Next action/owner: `<action>` / `<session-id-or-coordinator>`
