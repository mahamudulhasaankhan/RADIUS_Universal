# Decisions (ADR-lite)

Project-er important decisions, karon, ebong impact ei file-e record thakbe.

## Format

```md
### YYYY-MM-DD - Decision title
- Status: Proposed | Accepted | Superseded
- Context:
  - ...
- Decision:
  - ...
- Why:
  - ...
- Consequences:
  - ...
```

## Decisions

### 2026-12-01 - Use `docs/` as structured project memory
- Status: Accepted
- Context:
  - AI/agent-ra ager changes, decisions, patterns easily khuje pabe na jodi project-e structured memory na thake.
- Decision:
  - `docs/` folder use kora hobe ebong `CHANGELOG.md`, `DECISIONS.md`, `PATTERNS.md`, `MCP_SETUP.md` rakha hobe.
- Why:
  - Markdown files repo-er vitore thake, portable, human+AI readable.
- Consequences:
  - Agents/docs update discipline maintain korte hobe.

### 2026-12-01 - Migrate `.agents/project-log/WORKLOG.md` to `docs/CHANGELOG.md`
- Status: Accepted
- Context:
  - Worklog already chilo `.agents/project-log/WORKLOG.md`-e; user chaisilo existing memory docs-e shift korte.
- Decision:
  - Existing worklog entries `docs/CHANGELOG.md`-e migrate kora hoyeche; old worklog folder remove kora hobe.
- Why:
  - Ekta canonical change-history location thakle confusion kom hoy.
- Consequences:
  - Purono path reference update korte hobe.

### 2026-12-01 - Universal workflow instructions via `AGENTS.md` + `.agents/skills`
- Status: Accepted
- Context:
  - User universal setup chaisilo, tool-specific duplicate files na.
- Decision:
  - `AGENTS.md` and `.agents/skills/project-workflow/SKILL.md` canonical thakbe.
- Why:
  - Common convention, repo-portable, low duplication.
- Consequences:
  - Kichu tool-specific auto-discovery miss korte pare; `docs/MCP_SETUP.md`-e setup guidance thakbe.

### 2026-12-01 - Provide common MCP config files with safe defaults
- Status: Accepted
- Context:
  - User chaisilo sob AI-er jonno MCP setup kora; all clients same config format use kore na.
- Decision:
  - `opencode.jsonc`, `.mcp.json`, ebong `docs/MCP_SETUP.md` deya hobe; no secrets.
- Why:
  - Practical baseline + documentation beshi portable.
- Consequences:
  - User-er local client onujayi config adapt/enable korte hote pare.
