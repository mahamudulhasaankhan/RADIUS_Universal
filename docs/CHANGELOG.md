# Changelog

Project-er changes/plans/worklog history ei file-e thakbe. Purono `.agents/project-log/WORKLOG.md` theke entries migrate kora hoyeche.

## Entry Format

```md
### YYYY-MM-DD - Short title
- Type: Plan | Change | Note
- Status: Planned | Approved | In Progress | Done | Cancelled
- Summary:
  - ...
- Files:
  - ...
- Verification:
  - ...
```

## Entries

### 2026-12-01 - Add project worklog
- Type: Plan/Change
- Status: Done
- Summary:
  - `.agents/project-log/WORKLOG.md` create kora hoyechilo simple Plans/Changes/Notes template diye.
  - `AGENTS.md`-e rule add kora hoyechilo: plan/changes worklog-e save hobe, log update-er jonno permission lagbe na.
- Files:
  - `.agents/project-log/WORKLOG.md`
  - `AGENTS.md`
- Verification:
  - Files exist korechilo ebong requested template/rule chilo.

### 2026-12-01 - Structured docs memory + MCP setup
- Type: Plan/Change
- Status: Done
- Summary:
  - `docs/` folder-e structured memory files add kora hoyeche: `CHANGELOG.md`, `DECISIONS.md`, `PATTERNS.md`, `MCP_SETUP.md`.
  - Existing `.agents/project-log/WORKLOG.md` content `docs/CHANGELOG.md`-e migrate kora hoyeche.
  - MCP config files add kora hoyeche: `opencode.jsonc`, `.mcp.json`.
  - Git repo init kora hoyeche ebong `.gitignore` add kora hoyeche.
- Files:
  - `docs/CHANGELOG.md`
  - `docs/DECISIONS.md`
  - `docs/PATTERNS.md`
  - `docs/MCP_SETUP.md`
  - `opencode.jsonc`
  - `.mcp.json`
  - `.gitignore`
  - `AGENTS.md`
  - `README.md`
- Verification:
  - File structure, references, and git status verify kora hobe.
