**[Thinker - Analysis]**
Phase 1 -> Analyzing

### Task Classification
- Tier: L0 / L1 / L2
- Risk level: low / medium / high / critical
- Escalation: use `spec-driven-develop` first? yes / no

### Session Assignment
- Coordinator / task owner: `<session-id>` / `<session-id>`; standalone single-session task may use the same ID for both
- Workspace / branch: `<resolved-workspace-path>` / `<branch-or-none>`
- Owned write paths and protected/shared paths: `<owned>` / `<read-only or coordinator-owned>`
- Handoff recipient at completion/blocker: `<session-id-or-user>`

### Evidence Gathered
- `path/to/file:line-range` - finding
- Search or command evidence - finding
- Related dependencies or affected modules - finding

### Analysis Summary
- Root cause or implementation approach in 2-3 concise sentences.

### Decision Candidates
<!-- Optional. Fill when this cycle may produce a decision note or change facts in an existing note; otherwise write Not applicable. -->
- Candidate: the decision in one line.
  - Class: feature / bug-fix / simplification / architecture / process / testing
  - Alternatives: each real option — strongest case — why it was rejected (or `无` when no real alternative was considered).
  - Evidence: `path:line-range` or command output.
- Existing notes to sync / proposed notes implemented: `<note_path>` — changed facts or lifecycle transition, or `None`.

### Hard-Bug Evidence
<!-- Use when the hard-bug branch applies; otherwise write Not applicable. -->
- Feedback command: `command`
- First observed result / reproduction rate: exact compact evidence.
- Ranked hypotheses:
  1. Cause — falsifiable prediction.
  2. Cause — falsifiable prediction.
- Diagnostic probe: not needed / planned / completed and removed.
  - Prediction, exact files, unique tag, feedback command, pre-probe baseline, cleanup check, observed signal.

### Test Seam
- Highest stable public boundary that proves the behavior, or explicit reason no correct seam exists.

### Design Prototype
<!-- Use when the design-prototype branch applies; otherwise write Not applicable. -->
- Design question: the single question the prototype answers.
- Run command: `command` for the throwaway prototype.
- Validated decision: the answer; only this decision enters the todo list.

### Todo List
1. `file/path` - specific action, expected outcome, risk level.
2. `file/path` - specific action, expected outcome, risk level.
3. `file/path` - specific action, expected outcome, risk level.

### Risks
- Regression, compatibility, security, or operational risks.

### Verification Plan
- Candidate `command` - why this validates the change. (Verifier confirms each still matches the project stack and may add stack-appropriate checks Thinker missed.)
- Original feedback command and minimized regression proof for hard bugs.
- Skipped or unavailable checks - reason.

-> Enter Phase 2: Actor, or stop for clarification/escalation.
