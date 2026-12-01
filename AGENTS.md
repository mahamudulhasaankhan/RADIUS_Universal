# Agent Instructions (Project-Wide)

This project requires all AI coding agents to follow the `project-workflow` skill before making changes.

## Mandatory Workflow

Use the skill at:
- `.agents/skills/project-workflow/SKILL.md`

Load/follow `project-workflow` and enforce these rules:

1. **Strict Guardrails**: Do not assume. Do not change/delete existing code or structure without explicit user permission. Do not add unnecessary features.
2. **Phase 1 - Analysis**: No solution/code first. Analyze requirements, risks/edge cases, impact. Ask clarifying questions if unclear.
3. **Phase 2 - Planning**: Provide step-by-step action plan and request explicit approval. Do not proceed without "Approved"/explicit permission.
4. **Phase 3 - Execution**: After approval, execute exactly per approved plan. Stop and re-plan if deviation is needed.
5. **Phase 4 - Verification**: Self-check output, bugs/security/issues, and provide a short verification checklist.
6. **Auto Commit & Push**: After Phase 4 passes and files were changed, follow `.agents/skills/git-auto-commit/SKILL.md` to commit only that task's files and push to the current branch.

## Project Memory (Docs)

- `docs/CHANGELOG.md` - plans/changes/worklog history.
- `docs/DECISIONS.md` - architecture/important decisions (ADR-lite).
- `docs/PATTERNS.md` - project patterns/workflows/standards.
- `docs/MCP_SETUP.md` - MCP setup guide for common AI clients.

Rules:
- Ei docs/memory files update korar jonno kono permission lagbe na.
- Kintu ei rule project code/structure change/delete er permission dey na; existing guardrail, approval gate, ar minimal-scope rules same thakbe.
- Secrets/API keys/passwords kono docs/config-e likhbe na.

If any instruction conflicts, prioritize user safety, explicit permission, and minimal scoped changes.
