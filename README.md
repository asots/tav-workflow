# TAV Workflow - README

English | [简体中文](README.zh-CN.md)

## Overview

TAV (Think-Act-Verify) is a structured workflow for scoped software changes. It separates analysis, execution, and verification so that every non-trivial edit is evidence-based, minimal, and checked before completion.

**Version**: 3.25.1
**Status**: Stable

The authoritative specification lives in [SKILL.md](skills/tav-workflow/SKILL.md). This README is an overview for humans; schemas, command tables, and output contracts are defined once in the skill file and referenced from here.

## Quick Start

Use TAV when a request changes code, configuration, dependencies, tests, workflows, or deployment manifests.

```text
User request: "Fix the checkout validation bug"

TAV workflow:
1. Phase 0 checks `docs/progress/MASTER.md` for an active or archived Spec-Driven plan (every tier) and `.tav/state.json` for resumable work (L1 only).
2. Thinker gathers evidence and writes an atomic plan.
3. Actor applies only the planned changes.
4. Verifier reviews the real diff, runs stack-appropriate checks, and looks for side effects.
5. Completion reports modified files, verification results, skipped checks, and residual risks.
```

## When to Use

### Use TAV for

- Bug fixes.
- Scoped feature implementation.
- Local refactors with known target behavior.
- Configuration updates.
- Dependency or workflow changes.

### Use something else for

- Pure read-only questions: answer directly.
- Transformations meeting the L2 routing rule below: run `spec-driven-develop` first, then use TAV for each scoped implementation task. A rewrite or migration keyword alone is not enough.

## Task Tiers

| Tier | Scope | Workflow |
|------|-------|----------|
| L0 | Micro change or obvious single-file patch | Single-pass lightweight TAV: evidence, edit, baseline check. No state file. |
| L1 | Standard bug fix or feature across multiple files | Full Thinker -> Actor -> Verifier workflow |
| L2 | Two or more escalation signals, or a staged high-risk transition meeting both orchestration-exception conditions | `spec-driven-develop` first, then TAV per scoped task |

`L0/L1/L2` is the TAV task tier for scope and risk. It is independent from Spec-Driven Develop's `Tier 0/1/2` delivery-batch dispatch tier for direct, delegated, or parallel execution.

The default L2 route requires at least two of four signals: 3+ modules or a public contract break; multiple sessions or ~10+ files; architectural decisions; or acceptance beyond one TAV cycle. A single signal routes to TAV unless an irreversible data transformation, staged production cutover, or multi-version protocol/schema transition also requires separately verifiable stages that cannot be safely accepted or recovered within one coherent TAV cycle. Risk alone does not trigger L2; see [SKILL.md](skills/tav-workflow/SKILL.md) for the shared exception and its authority boundary.

## Key Features

- **Role separation**: read-only Thinker, minimal-change Actor, independent Verifier that starts from `git diff`, not from the Actor's summary; security-sensitive or twice-reworked changes escalate to an independent reviewer agent.
- **Hard-bug diagnosis**: difficult, intermittent, and performance failures first get a red-capable feedback loop, minimized reproduction, and falsifiable hypotheses. When a probe needs file edits, a disposable diagnostic Actor applies and removes it before control returns to the read-only Thinker.
- **Planned-seam TDD**: behavior changes advance one vertical red-green slice at a time through the highest stable public seam selected during Thinker analysis.
- **Two-axis review**: after machine gates, Verifier reports repository Standards and task Spec findings separately so correctness on one axis cannot hide failure on the other.
- **State persistence**: `.tav/state.json` enables resuming interrupted L1 work; states older than 7 days are treated as stale. See [SKILL.md](skills/tav-workflow/SKILL.md) Phase 0 for the schema and [references/templates/state.json](skills/tav-workflow/references/templates/state.json) for the full template.
- **Session ownership and handoff**: each task state has one named active writer, owner/workspace/owned-path metadata, and a structured handoff. A second conversation needs an explicit assignment or user-approved transfer; distinct state files do not isolate shared source files. Handoff status derives from the existing task record and TAV state.
- **Independent authority gates**: branch/worktree, commit, push, PR, tracker writes, deployment, and local state cleanup each require explicit authorization; tier selection never grants permission.
- **Native task tracking**: progress maps to the platform's real task tools (in Claude Code: `TaskCreate` / `TaskUpdate`).
- **Stack-aware quality gates**: verification commands are chosen from repository evidence (lockfiles, `pyproject.toml`, `Cargo.toml`, `go.mod`, CI config). The full table is in [Verification Command Selection](skills/tav-workflow/references/verification-commands.md).
- **Error recovery**: plan mismatches return to Thinker, gate failures return to Actor, the same blocker failing twice triggers `[ESCALATION-REPORT]` escalation, and critical security issues block completion.
- **Knowledge consolidation**: after gates pass, durable lessons use the project's resolved memory surface: an existing declaration first, then native project memory, then `docs/memory/` only when it is already declared or explicitly selected. Glossaries, decision notes, and instruction files are type-specific destinations, not competitors in that memory priority order. See [SKILL.md](skills/tav-workflow/SKILL.md) Phase 4.
- **Spec-driven interop**: inside a `spec-driven-develop` project, the mirrored `spec-tav/v1` contract consumes the task's test expectation, affected-file evidence starts, delivery batch, and rollback boundary; resumable state records and validates its Spec origin. Archived MASTER tombstones are never treated as active plans. See [references/spec-driven-interop.md](skills/tav-workflow/references/spec-driven-interop.md).

## Architecture

```text
User request
    |
Phase 0: Continuity Check
    |-- every tier: check `docs/progress/MASTER.md` for an active or archived plan
    |-- L1: load `.tav/state.json` when relevant and fresh
    |
Phase 1: Thinker
    |-- evidence, diagnosis, hard-bug feedback loop when needed
    |-- todo list, risks, test seams, verification plan
    |
Phase 2: Actor
    |-- minimal planned edits; vertical red-green slices when required
    |
Phase 3: Verifier
    |-- git diff, machine gates, Standards/Spec review, security checks
    |
Phase 4: Completion
    |-- knowledge consolidation, final report, authorized state cleanup/archive
```

## State File

Location: `.tav/state.json` (created only when work may span sessions or iterations).

Recommended `.gitignore` entry:

```gitignore
.tav/
```

If `docs/memory/` is selected as the repository's memory surface, commit it with the repo — do **not** add it to `.gitignore`.

## Examples

- [examples/bug-fix.md](skills/tav-workflow/examples/bug-fix.md) - two-iteration loop where Verifier catches an incomplete fix.
- [examples/rate-limiting.md](skills/tav-workflow/examples/rate-limiting.md) - full L1 walkthrough including state file evolution.
- [examples/refactoring.md](skills/tav-workflow/examples/refactoring.md) - behavior-preserving extraction with plan-mismatch recovery.
- [examples/l0-quick-patch.md](skills/tav-workflow/examples/l0-quick-patch.md) - L0 lightweight single-pass flow with no state file.
- [examples/l1-with-ocr-and-note.md](skills/tav-workflow/examples/l1-with-ocr-and-note.md) - focused L1 protocol excerpt with OCR Standards delegation and a Phase 4 decision note.
- [examples/two-strike-escalation.md](skills/tav-workflow/examples/two-strike-escalation.md) - two-strike [ESCALATION-REPORT] with Verifier independence escalation.

## Documentation

- [SKILL.md](skills/tav-workflow/SKILL.md) - complete skill specification (single source of truth).
- [CHANGELOG.md](CHANGELOG.md) - version history.
- [Implementation Guide](skills/tav-workflow/references/implementation-guide.md) - operational guidance.
- [Verification Command Selection](skills/tav-workflow/references/verification-commands.md) - stack and IaC gate selection.
- [State Template](skills/tav-workflow/references/templates/state.json) - durable state schema.
- [Thinker Output](skills/tav-workflow/references/templates/thinker-output.md) / [Actor Output](skills/tav-workflow/references/templates/actor-output.md) / [Verifier Output](skills/tav-workflow/references/templates/verifier-output.md) - phase output formats.
- [Owned-Paths PreToolUse Hook](skills/tav-workflow/scripts/check-owned-paths-hook.py) - optional opt-in packaged write guardrail enforcing `coordination.owned_write_paths` (repository wrapper: [scripts/check-owned-paths-hook.py](scripts/check-owned-paths-hook.py); self-test: [test-owned-paths-hook.py](scripts/test-owned-paths-hook.py)).
- [CONTRIBUTING.md](CONTRIBUTING.md) - how to edit this skill and run the documentation self-check.

## License

[MIT](LICENSE)

---

**TAV Workflow v3.25.1**
*Think-Act-Verify: evidence-based change, minimal execution, verified completion.*
