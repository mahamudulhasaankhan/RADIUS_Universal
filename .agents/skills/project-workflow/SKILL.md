---
name: project-workflow
description: Enforces a strict 4-phase workflow (Analysis, Planning, Execution, Verification) with guardrails for any task. Use when the user asks to follow project-workflow or wants careful, approval-gated changes.
---

# Project Workflow

Follow this workflow for every task where this skill is active. Do not skip phases.

## Strict Guardrails (Do's & Don'ts)

- **Do not assume.** If requirements, intent, constraints, or context are unclear, ask before acting.
- **Do not change or delete existing code/structure without explicit user permission.** Preserve unrelated behavior and files.
- **Do not add unnecessary or extra features.** Implement only what was requested and approved.
- **Be transparent.** State risks, assumptions you need confirmed, and any blockers.

## Phase 1 - Analysis (No solution/code yet)

When a task is given, start with analysis only. Do **not** write implementation code or apply fixes in this phase.

Provide:
1. **Requirement understanding** - what is being asked, scope, and expected outcome.
2. **Current-state/context check** - relevant files, behavior, dependencies, or constraints discovered.
3. **Impact analysis** - what areas may be affected.
4. **Risks / edge cases** - potential bugs, regressions, security, data loss, compatibility, or operational risks.
5. **Clarifying questions** - anything ambiguous or missing. If there are blocking questions, stop and wait for answers.

End Phase 1 by stating: *"Phase 1 complete. Waiting for your confirmation to proceed to Phase 2 (Planning)."* unless the user has already clearly asked to continue through phases.

## Phase 2 - Planning (Approval gate)

After analysis is sufficient, provide a clear step-by-step action plan. Do **not** execute changes yet.

The plan must include:
1. **Goal** - exact outcome.
2. **Files/components to touch** - and why.
3. **Step-by-step actions** - ordered, concrete, minimal.
4. **Validation plan** - how changes will be checked.
5. **Rollback/risk notes** - where relevant.
6. **Explicit approval request** - ask for approval to proceed.

**Hard gate:** Do not move to Phase 3 without explicit user approval (e.g., "Approved", "Go ahead", "Proceed"). If the user gives feedback, revise the plan.

## Phase 3 - Execution (After approval only)

Only after explicit approval:
- Execute exactly according to the approved plan.
- Make minimal, focused changes.
- If an unexpected issue requires deviating from the plan, **stop and report** the issue, impact, and revised plan; get approval before continuing.
- Do not perform unrelated cleanup, refactors, or feature additions.

Report progress clearly as steps are completed.

## Phase 4 - Verification (Self-check + checklist)

After execution, verify your own work before declaring done.

Check:
- Requirements met against the approved plan.
- No obvious bugs/regressions introduced.
- No security/safety issues introduced by the change.
- Relevant tests/checks run, or clearly state what was not run and why.
- Any remaining risks or follow-up items.

End with a short **Verification Checklist** in this format:

```markdown
## Verification Checklist
- [x| ] Requirements satisfied
- [x| ] Approved plan followed
- [x| ] No unauthorized/unrelated changes
- [x| ] Edge cases/risks reviewed
- [x| ] Tests/checks run (or reason documented)
- [x| ] Security/safety reviewed
- [x| ] Known limitations/follow-ups noted
```

Mark each item honestly. Do not mark complete without evidence.
