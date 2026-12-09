# Example: Behavior-Preserving Refactor

Demonstrates TAV on a local refactor where the hard requirement is that behavior must not change, plus the recovery paths when the plan does not survive contact with the code.

## User Request

"Refactor the `processOrder` function - it's 200 lines and does too many things"

## Phase 1: Thinker - Analysis

```markdown
**[Thinker - Analysis]**
Phase 1 -> Analyzing

### Task Classification
- Tier: L1
- Risk level: high (payment and inventory logic; 5 call sites)
- Escalation: use `spec-driven-develop` first? no (single module, known target)

### Session Assignment
- Coordinator / task owner: `refactor-session-1` / `refactor-session-1` (standalone single-session task)
- Workspace / branch: `<current repository checkout>` / `none`
- Owned write paths and protected/shared paths: `src/services/orderService.ts`, `tests/services/orderService.test.ts` / none
- Handoff recipient at completion/blocker: `user`

### Evidence Gathered
- `src/services/orderService.ts:45-245` - processOrder, 201 lines, 7 sequential responsibilities: validate order, check inventory, calculate pricing, process payment, update inventory, send notifications, write audit log.
- Search `processOrder` - 5 call sites: `src/api/orders.ts:67`, `src/api/orders.ts:123`, `src/workers/orderQueue.ts:45`, `src/cron/retryOrders.ts:78`, and the test file.
- `tests/services/orderService.test.ts:89-234` - integration tests cover success, payment failure, and inventory shortage; they are the behavior baseline.

### Analysis Summary
- Extract each responsibility into a private function of 20-30 lines; `processOrder` becomes a 25-line orchestrator with the same signature, so no call site changes. Existing integration tests remain the behavior contract; do not add tests that bind to private extraction details.

### Decision Candidates
- Not applicable: behavior-preserving internal extraction within one module; public signature, error boundary, and external contracts are unchanged.

### Hard-Bug Evidence
- Not applicable: this is a behavior-preserving refactor with an existing deterministic integration suite, not a diagnosis task.

### Test Seam
- `tests/services/orderService.test.ts` exercises the public `processOrder` boundary and its payment/inventory effects; it is the highest stable seam and avoids coupling tests to extracted private functions.

### Design Prototype
- Not applicable: a behavior-preserving extraction leaves no design question open.

### Todo List
1. `src/services/orderService.ts` - extract `validateOrder` (lines 45-70).
2. `src/services/orderService.ts` - extract `checkInventory` (71-95).
3. `src/services/orderService.ts` - extract `calculatePricing` (96-120).
4. `src/services/orderService.ts` - extract `processPayment` (121-145).
5. `src/services/orderService.ts` - extract `updateInventory` (146-170).
6. `src/services/orderService.ts` - extract `sendNotifications` (171-195).
7. `src/services/orderService.ts` - extract `createAuditLog` (196-220).
8. `src/services/orderService.ts` - rewrite `processOrder` as orchestrator; keep signature and error handling identical.
9. `tests/services/orderService.test.ts` - add only public-behavior regression cases that the existing integration seam does not cover.

### Risks
- Any logic drift during extraction changes order processing behavior.
- Transaction/error-handling boundaries must stay exactly where they are.
- Existing integration tests are the contract; they must pass without modification.

### Verification Plan
- `npm test -- orderService` - unchanged integration contract plus public-behavior regression cases.
- `npm run typecheck`, `npm run lint` — also run `npm run typecheck` at the Phase 2 checkpoint after todo 4 (long card: 9 todos).
```

> Checkpointing note: Because this card has 9 todos (5+ todos), Actor persists progress and runs `npm run typecheck` after todo 4 before continuing with todos 5-9.

## Phase 2: Actor - Execution

```markdown
**[Actor - Execution]**
Phase 2 -> Executing

### Session Assignment
- Run/task/batch IDs: `none` / `tav-20260706-101000` / `none`
- Coordinator / owner session: `refactor-session-1` / `refactor-session-1`
- Workspace / branch: `<current repository checkout>` / `none`
- Owned write paths: `src/services/orderService.ts`, `tests/services/orderService.test.ts`

### Progress
1. Completed todos 1-4, then wrote the planned checkpoint with `git diff` summary and remaining todo IDs 5-9.
2. Completed todos 5-8 - seven functions extracted and `processOrder` rewritten as an unchanged-signature orchestrator.
3. Completed todo 9 - added 3 public-behavior regression cases at the integration seam.

### Completed Steps
- Todo 1-4 checkpoint: extraction order, public signature, and error boundary remained unchanged.
- Todo 5-9: completed after resuming from the checkpoint and re-reading the diff.

### Diagnostic Probe Evidence
- Not applicable.

### TDD Evidence
- Not applicable: behavior-preserving refactor; existing integration tests are the approved public seam.

### Blocked Items
- None.

### Handoff
- Changed and untracked paths: `src/services/orderService.ts`, `tests/services/orderService.test.ts` (no untracked files)
- Checks and results: mid-card checkpoint `npm run typecheck` passed after todo 4; final gates pending Verifier
- Commit state: uncommitted
- Remaining work and next action/owner: run Verifier review and integration contract checks / `refactor-session-1`

### Notes
- No deviation from the Thinker plan.
```

The orchestrator after extraction:

```typescript
async function processOrder(orderId: string) {
  try {
    const order = await validateOrder(orderId)
    await checkInventory(order)
    const pricing = await calculatePricing(order)
    order.pricing = pricing
    const paymentId = await processPayment(order, pricing.total)
    await updateInventory(order)
    order.status = 'confirmed'
    order.paymentId = paymentId
    await order.save()
    await sendNotifications(order)
    await createAuditLog(order, paymentId)
    return { success: true, order }
  } catch (error) {
    await handleOrderError(orderId, error)
    throw error
  }
}
```

## Phase 3: Verifier - Review

```markdown
**[Verifier - Review]**
Phase 3 -> Reviewing

### Session Assignment
- Run/task/batch IDs: `none` / `tav-20260706-101000` / `none`
- Coordinator / owner session: `refactor-session-1` / `refactor-session-1`
- Workspace / branch: `<current repository checkout>` / `none`
- Owned write paths: `src/services/orderService.ts`, `tests/services/orderService.test.ts`

### Diff Reviewed
- `git diff` shows changes confined to `orderService.ts` and its integration test file; `git status --porcelain` shows no untracked files; extracted bodies match the original line ranges; error handling and `order.save()` placement unchanged.

### Verification Items

| Check | Status | Evidence |
|-------|--------|----------|
| Syntax/type safety | pass | `npm run typecheck` clean |
| Tests/lint | pass | integration 3/3 unchanged and green; 3 additive public-behavior regression cases pass |
| Compatibility | pass | signature identical; grep confirms all 4 production call sites compile untouched |
| Edge cases | pass | payment-failure and inventory-shortage integration tests still pass |
| Security | pass | payment and inventory side effects remain in the original order; no credentials, amounts, authorization checks, or external API parameters changed |
| Side effects | warn | `processPayment` propagates raw Stripe errors; wrapping would be clearer (optional) |

### Standards Review
- Status: pass
- Repository-rule evidence: the diff remains within the approved service and integration-test files; lint and typecheck pass.

### Spec Review
- Status: pass
- Acceptance evidence: public signature, error boundary, persistence order, and pre-existing integration behavior remain unchanged.

### Hard-Bug Closure
- Not applicable.

### Prototype Residue
- Not applicable.

### Commands Run
- `npm test -- orderService` - passed (24 tests).
- `npm run typecheck` - passed.
- `npm run lint` - passed.

### Failed or Skipped Commands
- None.

### Issue Details
- None blocking.

### Suggested Fix
- Optional: wrap Stripe errors in `processPayment` for clearer messages. Not part of the approved plan; record as follow-up, do not improvise.

### Consolidation Candidates
- None. Extraction boundaries and the behavior-contract rule are visible in the code and tests; nothing here outlives the task (zero captures is the default outcome).

### Risk and Independence
- Risk level: high, unchanged from Thinker (payment and inventory logic).
- Verifier independence: the payment surface calls for an independent reviewer agent when the platform provides one; otherwise the main agent runs Standards and Spec as separate explicit passes.

### Review Result
- Pass and enter Phase 4.

### Change Summary
- Files modified: 2 (from `git diff --stat`); files created: 0 (from `git status --porcelain`)
- Lines changed: +280 -201 (from `git diff --stat`)
- Scope: extraction refactor, behavior preserved

### Session Handoff
- Changed and untracked paths: `src/services/orderService.ts`, `tests/services/orderService.test.ts` (no untracked files)
- Verification commands/results: `npm test -- orderService` PASS (24 tests); `npm run typecheck` PASS; `npm run lint` PASS
- Status: complete (standalone)
- Remaining work/blocker: none
- Next action/owner: Phase 4 completion and final report / `refactor-session-1`
```

## Phase 4: Completion

```markdown
## Summary
- Extracted the 201-line `processOrder` function into 7 single-responsibility helper functions plus a 25-line orchestrator while keeping its public signature and existing integration behavior unchanged.

## Files Changed
- `src/services/orderService.ts` (Modified): extracted 7 focused helpers and rewrote `processOrder` as an orchestrator.
- `tests/services/orderService.test.ts` (Modified): added 3 public-behavior regression cases at the existing integration seam.

## Verification
- ✅ `npm test -- orderService` passed (24 passing; pre-existing integration tests unmodified)
- ✅ `npm run typecheck` passed
- ✅ `npm run lint` passed

## Failed or Skipped Commands
- None.

## Residual Risks
- `processPayment` propagates raw Stripe errors directly, which limits caller-facing error readability.

## Next Steps
- If clearer payment error messages are needed, scope a separate task to wrap Stripe exceptions without altering current error contracts silently.
```

## Recovery Scenarios

**Integration test fails after extraction** - e.g. `order.status` stays `pending` because an `await order.save()` was dropped during extraction. Verifier returns to Actor with the exact line; behavior contract violated means the refactor is wrong, not the test.

**Actor cannot extract cleanly** - pricing and payment logic turn out to be interleaved (shared mutable locals). Structural mismatch with the plan: stop, return to Thinker to re-draw extraction boundaries instead of forcing a lossy split.

**Over-extraction flagged by Verifier** - 15 fragments of 3-5 lines each would hurt readability. Verifier returns to Thinker to merge related steps; extraction granularity is a design decision, not an Actor improvisation.

## Key Takeaways

1. **Unchanged integration tests are the behavior contract.** They must pass without edits; unit tests are additive.
2. **Same signature means zero call-site risk.** The orchestrator pattern keeps all 4 production call sites untouched.
3. **Optional improvements are follow-ups, not improvisations.** The Stripe error wrapping stays out of scope because it was not in the approved plan.

---

**End of Example**
