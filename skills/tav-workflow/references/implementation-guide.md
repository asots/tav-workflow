# TAV Workflow Implementation Guide

This guide covers operational details that go beyond the specification in `SKILL.md`. When this guide and `SKILL.md` disagree, `SKILL.md` wins. Command tables live in `references/verification-commands.md`; the phase-output schemas live only in `references/templates/`, while `SKILL.md` defines when they are required.

## Operating Model

```text
Phase 0: Continuity Check - every tier checks MASTER.md and active .tav/state*.json ownership (read-only for L0); L1 resumes or initializes durable state
Phase 1: Thinker  - read-only analysis and plan
Phase 2: Actor    - minimal planned edits
Phase 3: Verifier - diff review, independent checks, quality gates
Phase 4: Complete - final report and state cleanup/archive
```

## State Lifecycle

### When to create `.tav/state.json`

Create the file only when at least one of these holds:

- The task will likely span more than one session.
- The task needs multiple Actor-Verifier iterations.
- The user explicitly asks for resumable progress.

Otherwise rely on the platform's native task tracker. L0 tasks never create state.

### Creation

1. Read `references/templates/state.json`.
2. Copy the schema exactly - snake_case field names, lowercase phase enums (`thinker|actor|verifier|complete|blocked`).
3. Fill `task_id` as `tav-YYYYMMDD-HHMMSS`, set `start_time` and `last_update` to the current UTC time.
4. In a Spec-Driven project, copy the immutable workflow run ID, task-card/Issue ID, delivery-batch ID, and rollback boundary into `origin`. For standalone TAV work, leave every `origin` field null.
5. Fill `coordination.owner_session_id` from the current named owner assignment; use the supplied coordinator session ID for delegated work, or the current session for standalone work. Record the resolved existing workspace, branch, and owned write paths. These are local handoff metadata, not additions to the `spec-tav/v1` task-card contract.

### Updates

- Update `current_phase`, `completed_steps`, and `last_update` at each phase transition.
- For hard bugs, keep `diagnosis.feedback_command`, the compact baseline result/reproduction rate, ranked hypothesis summaries, and current probe lifecycle (`planned|applied|removed|not_applicable`) recoverable. For test-first work, keep the chosen `tdd.test_seam` plus compact RED/GREEN command evidence. For review, persist separate `review_axes.standards` and `review_axes.spec` statuses and evidence pointers.
- Track repeated failures in `failure_counts.by_blocker` and `failure_counts.by_command`; the blocker key, consecutiveness, and re-plan reset rules are defined in `references/escalation.md` — two consecutive failures of the same key triggers `[ESCALATION-REPORT]`.
- Each map value uses the same compact entry shape: `{ "count": 2, "last_failed_at": "2026-07-28T08:00:00Z", "key_established": "iteration-1" }`. For example, `by_command["pnpm typecheck:TS2532"]` stores a gate-command failure, while `by_blocker["todo-2:missing-null-guard"]` stores a plan/structural failure. A successful comparable check removes or resets that key; a Thinker re-plan removes entries for superseded todos. Never prefix a `by_command` key with a todo ID.
- `phase_outputs` holds compact, recoverable state: the approved plan or next action, evidence pointers, and the verification plan/results needed to resume without chat history. Never duplicate the whole Thinker/Actor/Verifier report or full logs into state; they drift and waste space. Redact secrets, credentials, authorization data, private user data, and sensitive payloads before persisting any evidence pointer or result summary.
- Update `coordination.last_handoff` and `coordination.next_action` only at meaningful checkpoint, completion, blocker, or explicit session-transfer boundaries. A session ID is assignment evidence, never a lock or proof that a previous process stopped.

### Staleness and cleanup

- A state whose `last_update` is older than 7 days is stale: ask the user before resuming or replacing it.
- A state describing a different task: ask the user before replacing or archiving it.
- A non-null `origin.spec_run_id` must match the active non-tombstone MASTER and task card before resume. Treat any run/task/batch/rollback mismatch as different-task evidence.
- A MASTER containing `**Workflow State**: archived` is a tombstone, not an active plan. `Pending Operations: none` means run standalone/fresh; listed operations return to the Spec-Driven orchestrator with the archive pointer and next action.
- On completion, archive to `.tav/archive/` or delete the file only when it belongs to the completed workflow and the user has explicitly authorized cleanup. Otherwise leave `current_phase: complete` with `cleanup_status: awaiting_authorization`.

### Concurrent tasks

`.tav/state.json` tracks a single task. If two L1 tasks run concurrently in the same project, give each its own state file named `.tav/state-<task_id>.json` and resume from the matching file in Phase 0. Never let two cycles write the same state file — the `failure_counts` and `current_phase` of one task must not leak into another.

Each task state has one named active writer. A different session may take over only after an explicit handoff or user reassignment, and verifies the supplied workspace's real `git status --porcelain`, diff, and untracked paths before editing. Distinct tasks with overlapping file ownership require separate, explicitly authorized worktrees; if not available, serialize the overlap under one owner. State-file separation alone does not isolate code edits. L0 tasks also perform a read-only scan of existing active `.tav/state*.json` files (`current_phase` != `complete`) before editing and stay read-only/serialize on overlapping `owned_write_paths` (while still never creating a state file for L0).

#### Optional PreToolUse Write Guardrail (Opt-In)

When you want mechanical enforcement of `coordination.owned_write_paths` for file-editing tools (`Edit`, `Write`, `MultiEdit`, `NotebookEdit`), configure the packaged `<skill-dir>/scripts/check-owned-paths-hook.py` (or the repository wrapper `scripts/check-owned-paths-hook.py`) as an opt-in `PreToolUse` hook in your project's `.claude/settings.local.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python /path/to/<skill-dir>/scripts/check-owned-paths-hook.py"
          }
        ]
      }
    ]
  }
}
```

Behavior: passes through when no active `.tav/state*.json` declares a non-empty `owned_write_paths`; allows non-ownership updates to the task's own state file and edits inside owned paths/globs (including literal route segments such as `app/users/[id]/page.tsx`); blocks self-widening `owned_write_paths`, changing `owner_session_id`/`coordinator_session_id`, editing sibling `.tav/state*.json` files even when `owned_write_paths` includes `.` (unless `TAV_OWNED_PATHS_ALLOW_REASSIGN=1`), or setting `current_phase` to `complete` to self-disable the guardrail (unless `TAV_OWNED_PATHS_ALLOW_COMPLETE=1` or `TAV_OWNED_PATHS_ALLOW_REASSIGN=1`); fails closed (exit `2`) on malformed state edits, invalid/escaping/non-string `owned_write_paths` entries, `NotebookEdit` targeting state files, invalid glob patterns, unowned edits, mismatched `TAV_SESSION_ID` (even with `TAV_OWNED_PATHS_STATE`), outside-repo targets, or ambiguous/broken multi-state setups (set `TAV_SESSION_ID` or `TAV_OWNED_PATHS_STATE` to select one state, `TAV_OWNED_PATHS_STRICT_SESSION=1` to require exact match even against Claude Code's auto-injected UUID `session_id` in single-state mode, `TAV_OWNED_PATHS_EXTRA_WRITE_TOOLS=edit_file,write_file` to add non-Claude-Code write tool names, or `TAV_OWNED_PATHS_MODE=warn` for advisory warnings). By default this guardrail inspects file-editing tools only — it does not inspect arbitrary shell commands (so tests and git commands still run); set `TAV_OWNED_PATHS_DENY_BASH=1` (and include `Bash` in your hook matcher) when you want strict write-only turns that block shell tools (`Bash`/`bash`/`Shell`/`shell`/`run_command`) while an active scope is enforced. This guardrail never replaces explicit coordinator ownership assignment.

## Metrics Rules

Report only measurable facts:

- `files_modified`, `lines_added`, `lines_removed`: take from `git diff --stat` (or the VCS equivalent). `files_created`: count the untracked (`??`) entries in `git status --porcelain` and add their line counts to `lines_added`; `git diff` does not report untracked files.
- `iterations`: count of Actor-Verifier loops actually executed.
- Never estimate or invent token usage, cost, or wall-clock duration. These are not observable from inside the session and must not appear in state files or reports.

## Phase Notes

Eligibility for **Compact L1 mode** is owned by `SKILL.md` Phase 0 ("L1 templates"); this guide does not restate it. The output fields stay identical either way — only `Not applicable` optional branches and session-assignment boilerplate are omitted.

### Thinker

- Determine the tier first; L2 stops here and routes to `spec-driven-develop` by default (an explicit user override after risk disclosure follows the bounded Q4 rules in `references/change-classification.md`: full L1 with recorded risk, never collapsing separately verifiable High-Risk Orchestration Exception stages).
- In Claude Code, native plan mode can host the Thinker phase; the approved plan is the todo list.
- Each todo item carries: target file or symbol, specific action, risk level, expected verification evidence.
- Output contract: `references/templates/thinker-output.md`.
- Hard-bug diagnosis and design-prototype contracts, including their recording rules: `references/branches.md`.

### Actor

- Actor may read target files or snippets when required by the edit mechanism or to confirm exact context. Actor must not perform new requirement discovery.
- Any structural mismatch between plan and code returns to Thinker with evidence.
- Output contract: `references/templates/actor-output.md`.
- Diagnostic Actor micro-loop and TDD execution contracts, including their recording rules: `references/branches.md`.

### Verifier

- Start from `git diff` and `git status --porcelain`, not from the Actor's summary; read untracked files in full.
- Pick verification commands only after inspecting project files; the evidence-to-command table is in `references/verification-commands.md`.
- Do not claim a check passed unless it ran and succeeded. Record unavailable commands under skipped checks.
- Flag consolidation candidates while reviewing — rework lessons and non-obvious root causes surface here, not in Phase 4. Evaluation and capture happen in Phase 4 against the signals in `SKILL.md`.
- Output contract: `references/templates/verifier-output.md`.

#### Two-axis review mechanics

- Run configured machine gates first so the review does not spend judgment on failures tooling already reports precisely.
- Standards evidence cites the repository rule or changed hunk. Generic smell findings are explicitly labeled heuristic and never override a documented project convention.
- Spec evidence cites the task definition or acceptance criterion and the changed hunk or missing behavior. Report missing/partial work, unauthorized scope, and semantically wrong implementations separately.
- Preserve the separation with explicit `Standards Review` and `Spec Review` sections in the Verifier output; do not hide either axis inside a generic verification row. How many reading passes a diff needs is defined by `SKILL.md` § "Two-axis review" (`Materiality`), not here.
- For hard bugs, rerun both the minimized regression proof and the original feedback loop. Search for the instrumentation tag and verify that every diagnostic probe/harness was removed; any persistent regression proof must be a separately planned test in the normal Actor diff, never retained diagnostic residue.
- Optional OCR delegate (open-code-review). Load the `open-code-review-delegate` skill when available; do not use the `open-code-review` skill's LLM review path during a TAV review. Probe `ocr --version` and `ocr delegate --help`; when either is unavailable, skip OCR and do the manual Standards pass, and never install it during a review. Otherwise run `ocr delegate preview --format json` from the repository root to list the reviewable files (staged, unstaged, and untracked by default; `--from <ref> --to <ref>` or `-c <commit>` for a range or commit), then `ocr delegate rule --format json <paths>` for their rule groups.
- Review each reviewable file against its rule group (tracked files through `git diff`, untracked files read in full) and end it as reviewed or skipped with a reason; record that coverage under Standards Review. Delegate mode calls no LLM: OCR only selects files and resolves rules, and the Verifier keeps the judgment, the Spec axis, machine gates, and security review. This paragraph is mirrored in `spec-driven-develop/references/parallel-protocol.md` § "Two-Axis Review Contract"; keep both sides in sync.

## Knowledge Consolidation

The capture signals, never-capture list, and write-target resolution order are defined in `SKILL.md` Phase 4 and are not repeated here. This section covers the mechanics of writing a captured rule.

### Repo-local memory fallback layout

Use this layout only when `docs/memory/` is the project's declared or explicitly selected memory surface:

```text
docs/memory/
  MEMORY.md          # index: one line per entry - [title](file.md) - one-line hook
  <topic-slug>.md    # one entry per file: short frontmatter + the rule
```

Entry file frontmatter keeps five fields (`name`, `description`, `type`, `tags`, `applies_to`); the body carries the rule in the entry format below. `tags` is a list of free-form keywords; `applies_to` is a list of file-path globs or module names the rule concerns. Thinker shortlists entries by their `MEMORY.md` index-line hook, opens only the shortlisted files, and uses `tags`/`applies_to` to confirm relevance — so keep the index hook specific enough to shortlist by. On every capture, add or update the entry file and its `MEMORY.md` index line in the same edit batch. The directory is committed with the repo — do not add it to `.gitignore`.

### Entry format

One rule per entry, with frontmatter plus a short body:

```markdown
---
name: null-guard-at-source
description: Guard nullable values once at the owning call site.
type: rule
tags: [typescript, null-safety]
applies_to: ["src/dashboard/**", "src/api/user.ts"]
---

- <the rule> — Why: <evidence from this cycle>. Apply: <when/how it changes future behavior>.
```

### Write rules

- Check the target surface for an equivalent rule first; update the existing entry instead of appending a duplicate.
- Append or update in place — never rewrite or reorder surrounding content, and never touch user-written sections.
- Match the target surface's existing structure and language (a `CLAUDE.md` rules list, a native memory file's frontmatter conventions, an `AGENTS.md` section layout).
- One write per surface per cycle; batch multiple rules into a single edit.
- Stale-entry maintenance (updating or deleting a recalled entry that no longer holds) follows the same batch-edit rule and is reported like any other capture.

### Anti-patterns

- Capturing to prove the workflow ran — zero captures is the normal outcome.
- Long prose entries; if a rule needs more than ~2 lines, it is probably session context, not durable knowledge.
- Creating ad-hoc capture files (`LEARNINGS.md`, `NOTES.md`) outside the resolved memory surface. If no existing or explicitly selected surface accepts the rule, list the candidate in the final report instead.
- Restating what a linter, type-checker, or the language itself already enforces.

## Native Task Tracking

Use whatever task tracker the current platform actually exposes.

For Claude Code:

- Create one workflow task with `TaskCreate` for non-trivial work.
- Mark it `in_progress` before implementation.
- Use `TaskUpdate` as phases complete.
- Keep `.tav/state.json` as the durable recovery state only when the lifecycle rules above call for it.

Do not write instructions that require unavailable tool names such as `TodoWrite` or `TodoUpdate`.

## Safety Notes

- Never delete or modify `.git` or `.svn` metadata.
- Ask before destructive, external, or hard-to-reverse actions.
- Do not roll back changes without explicit user approval unless the platform provides a safe non-destructive mechanism and the user authorized it.
- Report skipped checks honestly.

---

**End of Implementation Guide**
