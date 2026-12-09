# Example: Add API Rate Limiting (Full L1 Walkthrough)

Demonstrates a complete single-iteration TAV run including `.tav/state.json` evolution. Role names are responsibilities; use whatever planning/execution/review capability the current platform provides.

## User Request

"Add rate limiting to the user login API to prevent brute force attacks"

## Phase 0: Continuity Check

- `.tav/state.json` not found - fresh start; current session is the sole task owner.
- Task spans multiple files and touches an auth surface: tier L1, and the state file is worth creating because a security review iteration is likely.

## Phase 1: Thinker - Analysis

```markdown
**[Thinker - Analysis]**
Phase 1 -> Analyzing

### Task Classification
- Tier: L1
- Risk level: high (authentication surface)
- Escalation: use `spec-driven-develop` first? no

### Session Assignment
- Coordinator / task owner: `rate-limit-session-1` / `rate-limit-session-1` (standalone single-session task)
- Workspace / branch: `<current repository checkout>` / `none`
- Owned write paths and protected/shared paths: `package.json`, `src/middleware/rateLimiter.ts`, `src/api/auth.ts`, `tests/api/auth.test.ts` / none
- Handoff recipient at completion/blocker: `user`

### Evidence Gathered
- `src/api/auth.ts:23-45` - Express login route, no rate limiting middleware.
- `src/api/auth.ts:67` - separate OAuth callback route; must NOT be rate limited.
- `package.json:15-30` - Express 4.x present; no rate limiting package installed.
- `src/config/redis.ts:1-20` - Redis client already configured; distributed limiting is feasible.
- `src/middleware/` - middleware directory exists with established patterns.

### Analysis Summary
- User-approved availability policy: fail closed. If Redis is unavailable, login returns 500 rather than silently allowing unbounded authentication attempts. Add `express-rate-limit` with a Redis store so limits hold across instances. Apply only to the login route. Thresholds: 5 attempts per 15 minutes per IP (check latest package versions on the registry before pinning).

### Decision Candidates
- Candidate: Apply distributed Redis-backed rate limiting (5 attempts / 15 min / IP, fail-closed on Redis outage) to the login route while exempting the OAuth callback.
  - Class: feature
  - Alternatives: in-memory limiter — zero Redis dependency — rejected because limits would not hold across instances; fail-open on Redis outage — preserves login availability — rejected per user-approved brute-force security policy.
  - Evidence: `src/api/auth.ts:23-45`, `src/config/redis.ts:1-20`.
- Existing notes to sync / proposed notes implemented: `None`.

### Hard-Bug Evidence
- Not applicable: this is a planned security feature, not a diagnosis/debugging task.

### Test Seam
- `tests/api/auth.test.ts` exercises the public login HTTP route with the configured Redis-backed limiter; it can prove the sixth attempt returns 429 while the OAuth callback remains unaffected.

### Design Prototype
- Not applicable: the user-approved fail-closed policy and the limiter API settle the design; no design question is open.

### Todo List
1. `package.json` - add `express-rate-limit` and `rate-limit-redis` (versions from registry).
2. `src/middleware/rateLimiter.ts` - create `loginLimiter` using the existing Redis client, standard headers on, 429 handler.
3. `src/api/auth.ts:23` - apply `loginLimiter` to the login route only.
4. `tests/api/auth.test.ts` - add test: 6th failed attempt returns 429.

### Risks
- Redis unavailability intentionally fails closed (login returns 500); availability impact is accepted to preserve brute-force protection.
- OAuth callback must remain unlimited.
- Auth surface: Verifier must run the security-sensitive branch.

### Verification Plan
- `npm run lint`, `npm run typecheck` - project scripts confirmed in `package.json`.
- `npm test -- auth.test.ts` - new and existing auth tests.
```

### State After Thinker

`.tav/state.json` (abbreviated; full schema in `references/templates/state.json`):

```json
{
  "version": "3.25.0",
  "task_id": "tav-20260706-083000",
  "user_request": "Add rate limiting to the user login API to prevent brute force attacks",
  "task_tier": "L1",
  "coordination": {
    "owner_session_id": "rate-limit-session-1",
    "coordinator_session_id": "rate-limit-session-1",
    "workspace_path": "<current repository checkout>",
    "branch": null,
    "owned_write_paths": ["package.json", "src/middleware/rateLimiter.ts", "src/api/auth.ts", "tests/api/auth.test.ts"],
    "last_handoff": null,
    "next_action": "Implement the approved rate-limit task"
  },
  "current_phase": "actor",
  "current_risk_level": "high",
  "last_update": "2026-07-06T08:35:00Z",
  "todo_list": [
    { "id": 1, "phase": "actor", "file": "package.json", "line": null, "action": "Add express-rate-limit and rate-limit-redis", "risk": "low", "status": "pending" },
    { "id": 2, "phase": "actor", "file": "src/middleware/rateLimiter.ts", "line": null, "action": "Create loginLimiter with Redis store", "risk": "medium", "status": "pending" },
    { "id": 3, "phase": "actor", "file": "src/api/auth.ts", "line": 23, "action": "Apply loginLimiter to login route only", "risk": "medium", "status": "pending" },
    { "id": 4, "phase": "actor", "file": "tests/api/auth.test.ts", "line": null, "action": "Add 429 rate limit test", "risk": "low", "status": "pending" }
  ],
  "completed_steps": [],
  "verification_commands": [
    { "command": "npm run lint", "reason": "script exists in package.json", "status": "pending" },
    { "command": "npm run typecheck", "reason": "script exists in package.json", "status": "pending" },
    { "command": "npm test -- auth.test.ts", "reason": "auth suite covers the change", "status": "pending" }
  ],
  "failure_counts": { "by_blocker": {}, "by_command": {} }
}
```

## Phase 2: Actor - Execution

```markdown
**[Actor - Execution]**
Phase 2 -> Executing

### Session Assignment
- Run/task/batch IDs: `none` / `tav-20260706-083000` / `none`
- Coordinator / owner session: `rate-limit-session-1` / `rate-limit-session-1`
- Workspace / branch: `<current repository checkout>` / `none`
- Owned write paths: `package.json`, `src/middleware/rateLimiter.ts`, `src/api/auth.ts`, `tests/api/auth.test.ts`

### Progress
1. Completed `package.json` - added both dependencies.
2. Completed `src/middleware/rateLimiter.ts` - created loginLimiter.
3. Completed `src/api/auth.ts:23` - middleware applied to login route only.
4. Completed `tests/api/auth.test.ts` - added 429 test.

### Completed Steps
- Todos 1-4 completed without deviating from the approved fail-closed policy.

### Diagnostic Probe Evidence
- Not applicable.

### TDD Evidence
| Slice | RED Command / Result | GREEN Command / Result |
|:------|:---------------------|:-----------------------|
| Sixth login attempt | `npm test -- auth.test.ts` - new assertion fails before middleware | `npm test -- auth.test.ts` - 429 assertion passes after middleware |

### Blocked Items
- None.

### Handoff
- Changed and untracked paths: `package.json`, `src/api/auth.ts`, `tests/api/auth.test.ts` (modified); `src/middleware/rateLimiter.ts` (untracked)
- Checks and results: `npm test -- auth.test.ts` RED -> GREEN verified; full lint/typecheck pending Verifier
- Commit state: uncommitted
- Remaining work and next action/owner: run Verifier review and security branch / `rate-limit-session-1`

### Notes
- No deviation from the Thinker plan.
```

Core new file:

```typescript
// src/middleware/rateLimiter.ts
import rateLimit from 'express-rate-limit'
import RedisStore from 'rate-limit-redis'
import { redisClient } from '../config/redis'

export const loginLimiter = rateLimit({
  store: new RedisStore({ client: redisClient, prefix: 'rl:login:' }),
  windowMs: 15 * 60 * 1000,
  max: 5,
  standardHeaders: true,
  legacyHeaders: false,
  handler: (req, res) => {
    res.status(429).json({
      success: false,
      error: 'Too many login attempts, please try again later'
    })
  }
})
```

State after Actor: `current_phase` -> `"verifier"`, all todo items `"status": "done"`, `completed_steps` filled, `last_update` refreshed.

## Phase 3: Verifier - Review

```markdown
**[Verifier - Review]**
Phase 3 -> Reviewing

### Session Assignment
- Run/task/batch IDs: `none` / `tav-20260706-083000` / `none`
- Coordinator / owner session: `rate-limit-session-1` / `rate-limit-session-1`
- Workspace / branch: `<current repository checkout>` / `none`
- Owned write paths: `package.json`, `src/middleware/rateLimiter.ts`, `src/api/auth.ts`, `tests/api/auth.test.ts`

### Diff Reviewed
- `git diff` shows 3 modified files and `git status --porcelain` shows 1 untracked middleware file, read in full; no unrelated changes.

### Verification Items

| Check | Status | Evidence |
|-------|--------|----------|
| Syntax/type safety | pass | `npm run typecheck` clean |
| Tests/lint | pass | lint clean; auth suite 6/6 |
| Compatibility | pass | grep confirms loginLimiter used only at auth.ts:23; OAuth route untouched |
| Edge cases | pass | user-approved fail-closed policy: Redis outage returns 500 rather than bypassing rate limiting |
| Security | pass | security branch run: no secrets, no injection, headers on, auth flow intact |
| Side effects | pass | no other route consumes the middleware |

### Standards Review
- Status: pass
- Repository-rule evidence: middleware follows the existing directory pattern; lint and typecheck are clean.

### Spec Review
- Status: pass
- Acceptance evidence: only login is rate limited, OAuth remains unlimited, and the user-approved Redis fail-closed policy is preserved.

### Hard-Bug Closure
- Not applicable.

### Prototype Residue
- Not applicable.

### Commands Run
- `npm run lint` - passed.
- `npm run typecheck` - passed.
- `npm test -- auth.test.ts` - passed (6 tests).

### Failed or Skipped Commands
- None.

### Issue Details
- None. Redis outage behavior is an explicit, user-approved fail-closed policy.

### Suggested Fix
- None. A future fail-open policy would change the approved security trade-off and requires a new decision.

### Consolidation Candidates
- None. The Redis policy is recorded in the task definition, and the OAuth exemption is derivable from the route structure (never-capture: code-derivable facts).

### Risk and Independence
- Risk level: high, unchanged from Thinker (authentication surface).
- Verifier independence: the security-sensitive surface calls for an independent reviewer agent when the platform provides one; otherwise the main agent runs Standards and Spec as separate explicit passes.

### Review Result
- Pass and enter Phase 4.

### Change Summary
- Files modified: 3 (from `git diff --stat`); files created: 1 (from `git status --porcelain`)
- Lines changed: +52 -1 (from `git diff --stat`, plus the created file's lines)
- Scope: login rate limiting with Redis-backed store

### Session Handoff
- Changed and untracked paths: `package.json`, `src/api/auth.ts`, `tests/api/auth.test.ts` (modified); `src/middleware/rateLimiter.ts` (untracked)
- Verification commands/results: `npm run lint` PASS; `npm run typecheck` PASS; `npm test -- auth.test.ts` PASS (6/6)
- Status: complete (standalone)
- Remaining work/blocker: none
- Next action/owner: Phase 4 completion and final report / `rate-limit-session-1`
```

## Phase 4: Completion

```markdown
## Summary
- Added distributed Redis-backed rate limiting (5 attempts per 15 minutes per IP) to the login endpoint while leaving the OAuth callback route unaffected.

## Files Changed
- `package.json` (Modified): added `express-rate-limit` and `rate-limit-redis`.
- `src/middleware/rateLimiter.ts` (Added): created the `loginLimiter` middleware with standard headers and a 429 handler.
- `src/api/auth.ts` (Modified): attached `loginLimiter` to the login route only.
- `tests/api/auth.test.ts` (Modified): added 429 rate-limit regression test.

## Verification
- ✅ `npm run lint` passed
- ✅ `npm run typecheck` passed
- ✅ `npm test -- auth.test.ts` passed (6 passing)

## Failed or Skipped Commands
- None.

## Residual Risks
- Under the approved fail-closed policy, a Redis outage returns 500 on login; switching to fail-open requires a new security decision.

## Next Steps
- Evaluate a secondary per-account rate limit to cover distributed credential-stuffing sources.
```

State cleanup: after explicit cleanup authorization, archive `.tav/state.json` to `.tav/archive/` because it belongs to this completed workflow. Without that authorization, preserve it with `current_phase: complete` and `cleanup_status: awaiting_authorization`.

## Alternative Scenarios

**Redis not available in the project** - Thinker plans an in-memory limiter instead and documents the single-instance limitation in the todo list.

**Verifier finds OAuth affected** - `Compatibility: fail`, return to Actor with one item: remove the middleware from the OAuth route.

**Actor finds class-based controllers instead of Express routes** - structural mismatch with the plan; stop, return to Thinker with the evidence, re-plan the middleware attachment point.

---

**End of Example**
